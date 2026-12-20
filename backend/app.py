import json, os, re
from datetime import date, datetime, timezone
from typing import Optional, Literal
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from supabase import create_client

class Settings(BaseSettings):
    supabase_url: str
    supabase_anon_key: str
    supabase_service_role_key: str
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    sarvam_api_key: str = ""
    frontend_origin: str = "http://localhost:5173"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

s = Settings()
db = create_client(s.supabase_url, s.supabase_service_role_key)
auth = create_client(s.supabase_url, s.supabase_anon_key)
app = FastAPI(title="Paytm VyapaarAI API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

async def merchant_id(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "): raise HTTPException(401, "Missing session token")
    try:
        user = auth.auth.get_user(authorization[7:].strip()).user
        if not user: raise ValueError("No user")
        return str(user.id)
    except Exception: raise HTTPException(401, "Invalid or expired session")

def rows(table, uid, order=None, limit=500):
    q = db.table(table).select("*").eq("merchant_id", uid)
    if order: q = q.order(order, desc=True)
    return q.limit(limit).execute().data or []
def insert(table, data, uid):
    data["merchant_id"] = uid
    result = db.table(table).insert(data).execute()
    if not result.data: raise HTTPException(500, f"Could not save {table}")
    return result.data[0]
def update_owned(table, row_id, data, uid):
    result = db.table(table).update(data).eq("id", row_id).eq("merchant_id", uid).execute()
    if not result.data: raise HTTPException(404, "Record not found")
    return result.data[0]

class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    sku: Optional[str] = None
    unit: str = "piece"
    selling_price: float = Field(ge=0)
    stock_qty: float = Field(ge=0)
    low_stock_threshold: float = Field(default=5, ge=0)
class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: Optional[str] = None
class ItemIn(BaseModel):
    product_id: Optional[str] = None
    product_name: str
    quantity: float = Field(gt=0)
    unit: str = "piece"
    unit_price: float = Field(ge=0)
class BillIn(BaseModel):
    customer_id: Optional[str] = None
    customer_name: Optional[str] = None
    items: list[ItemIn] = Field(min_length=1)
    payments: dict[str, float] = {}
    pending_reason: Optional[Literal["udhaar", "unresolved", "none"]] = "unresolved"
    notes: Optional[str] = None
class DecisionIn(BaseModel):
    decision: Literal["udhaar", "error"]
    corrected_received: Optional[float] = None
    corrected_total: Optional[float] = None
class PaymentIn(BaseModel):
    bill_id: str
    amount: float = Field(gt=0)
    method: Literal["cash", "upi", "card"]
    reference: Optional[str] = None

@app.get("/health")
def health(): return {"status":"ok", "service":"Paytm VyapaarAI"}

@app.get("/products")
def get_products(uid: str=Depends(merchant_id)): return rows("products", uid, "created_at")
@app.post("/products")
def create_product(p: ProductIn, uid: str=Depends(merchant_id)): return insert("products", p.model_dump(), uid)
@app.patch("/products/{pid}")
def edit_product(pid: str, p: ProductIn, uid: str=Depends(merchant_id)): return update_owned("products", pid, p.model_dump(), uid)
@app.delete("/products/{pid}")
def delete_product(pid: str, uid: str=Depends(merchant_id)):
    r=db.table("products").delete().eq("id",pid).eq("merchant_id",uid).execute(); return {"deleted":bool(r.data)}

@app.get("/customers")
def get_customers(uid: str=Depends(merchant_id)): return rows("customers",uid,"created_at")
@app.post("/customers")
def create_customer(c: CustomerIn, uid: str=Depends(merchant_id)): return insert("customers",c.model_dump(),uid)

@app.get("/bills")
def get_bills(uid: str=Depends(merchant_id)): return rows("bills",uid,"created_at")
@app.get("/customers/{cid}/bills")
def customer_bills(cid: str, uid: str=Depends(merchant_id)):
    customer=db.table("customers").select("*").eq("id",cid).eq("merchant_id",uid).execute().data
    if not customer: raise HTTPException(404,"Customer not found")
    bills=db.table("bills").select("*").eq("customer_id",cid).eq("merchant_id",uid).order("created_at",desc=True).execute().data or []
    for bill in bills:
        bill["items"]=db.table("bill_items").select("*").eq("bill_id",bill["id"]).eq("merchant_id",uid).execute().data or []
        bill["payments"]=db.table("payment_records").select("*").eq("bill_id",bill["id"]).eq("merchant_id",uid).order("created_at",desc=True).execute().data or []
    return {"customer":customer[0],"bills":bills}

@app.get("/bills/{bid}")
def get_bill(bid: str, uid: str=Depends(merchant_id)):
    b=db.table("bills").select("*").eq("id",bid).eq("merchant_id",uid).single().execute().data
    if not b: raise HTTPException(404,"Bill not found")
    b["items"]=db.table("bill_items").select("*").eq("bill_id",bid).eq("merchant_id",uid).execute().data or []
    return b

@app.post("/bills")
def create_bill(b: BillIn, uid: str=Depends(merchant_id)):
    products=rows("products",uid)
    byid={p["id"]:p for p in products}
    customer_id=b.customer_id
    if not customer_id and b.customer_name:
        existing=db.table("customers").select("*").eq("merchant_id",uid).ilike("name",b.customer_name).execute().data or []
        customer_id=existing[0]["id"] if existing else insert("customers",{"name":b.customer_name,"phone":None,"outstanding_balance":0},uid)["id"]
    total=0.0; normalized=[]
    for item in b.items:
        p=byid.get(item.product_id) if item.product_id else next((x for x in products if x["name"].lower()==item.product_name.lower()),None)
        if p:
            if p["stock_qty"] < item.quantity: raise HTTPException(409,f"Insufficient stock for {p['name']}. Available: {p['stock_qty']}")
            name=p["name"]; price=float(p["selling_price"]); unit=p.get("unit") or item.unit; pid=p["id"]
        else:
            name=item.product_name; price=float(item.unit_price); unit=item.unit; pid=None
        subtotal=round(price*item.quantity,2); total+=subtotal
        normalized.append({"product_id":pid,"product_name":name,"quantity":item.quantity,"unit":unit,"unit_price":price,"subtotal":subtotal})
    if any(float(v or 0)<0 for v in b.payments.values()): raise HTTPException(422,"Payment amounts cannot be negative")
    received=round(sum(float(v or 0) for v in b.payments.values()),2)
    if any(k not in {"cash","upi","card"} for k in b.payments): raise HTTPException(422,"Invalid payment method")
    if received-total > 0.009: raise HTTPException(422,"Payments received cannot exceed bill total")
    pending=round(total-received,2)
    status="paid" if pending < .01 else ("needs_review" if b.pending_reason=="unresolved" else "partial")
    bill=insert("bills",{"customer_id":customer_id,"customer_name":b.customer_name,"total_amount":round(total,2),"amount_received":received,"pending_amount":pending,"payment_status":status,"pending_reason":b.pending_reason if pending else "none","notes":b.notes,"invoice_number":"VD-"+datetime.now().strftime("%y%m%d%H%M%S")},uid)
    for item in normalized: insert("bill_items",{"bill_id":bill["id"],**item},uid)
    for method,amount in b.payments.items():
        if amount>0: insert("payment_records",{"bill_id":bill["id"],"amount":amount,"method":method,"source":"merchant_entered","match_status":"matched"},uid)
    # Inventory is reduced on confirmed bill creation, including credit/partial bills.
    for item in normalized:
        if item["product_id"]:
            p=byid[item["product_id"]]
            db.table("products").update({"stock_qty":float(p["stock_qty"])-item["quantity"]}).eq("id",p["id"]).eq("merchant_id",uid).execute()
    if pending and customer_id and b.pending_reason=="udhaar":
        c=db.table("customers").select("outstanding_balance").eq("id",customer_id).eq("merchant_id",uid).execute().data
        if c: db.table("customers").update({"outstanding_balance":float(c[0].get("outstanding_balance") or 0)+pending}).eq("id",customer_id).eq("merchant_id",uid).execute()
    return {"bill":bill,"items":normalized,"payment_discrepancy":pending>0,"requires_merchant_decision":pending>0 and b.pending_reason=="unresolved"}

@app.post("/bills/{bid}/resolve")
def resolve_bill(bid: str, d: DecisionIn, uid: str=Depends(merchant_id)):
    result=db.table("bills").select("*").eq("id",bid).eq("merchant_id",uid).execute().data
    if not result: raise HTTPException(404,"Bill not found")
    bill=result[0]; total=float(d.corrected_total if d.corrected_total is not None else bill["total_amount"]); received=float(d.corrected_received if d.corrected_received is not None else bill["amount_received"])
    if total<0 or received<0 or received>total: raise HTTPException(422,"Corrected amounts are invalid")
    pending=round(total-received,2)
    if d.decision=="error":
        if d.corrected_total is None and d.corrected_received is None: raise HTTPException(422,"Enter corrected bill total or received amount")
        reason="none" if pending==0 else "unresolved"
    else: reason="udhaar"
    status="paid" if pending==0 else "partial"
    updated=update_owned("bills",bid,{"total_amount":total,"amount_received":received,"pending_amount":pending,"pending_reason":reason,"payment_status":status},uid)
    if d.decision=="udhaar" and pending>0 and bill.get("customer_id"):
        c=db.table("customers").select("outstanding_balance").eq("id",bill["customer_id"]).eq("merchant_id",uid).execute().data
        if c: db.table("customers").update({"outstanding_balance":float(c[0].get("outstanding_balance") or 0)+pending}).eq("id",bill["customer_id"]).eq("merchant_id",uid).execute()
    return updated

@app.post("/bills/{bid}/payments")
def add_payment(bid: str,p: PaymentIn,uid: str=Depends(merchant_id)):
    found=db.table("bills").select("*").eq("id",bid).eq("merchant_id",uid).execute().data
    if not found: raise HTTPException(404,"Bill not found")
    bill=found[0]; pending=float(bill["pending_amount"])
    if p.amount>pending: raise HTTPException(422,"Payment exceeds outstanding amount")
    insert("payment_records",{"bill_id":bid,"amount":p.amount,"method":p.method,"reference":p.reference,"source":"merchant_entered","match_status":"matched"},uid)
    new_received=float(bill["amount_received"])+p.amount; new_pending=round(pending-p.amount,2)
    updated=update_owned("bills",bid,{"amount_received":new_received,"pending_amount":new_pending,"payment_status":"paid" if new_pending==0 else "partial","pending_reason":"none" if new_pending==0 else bill.get("pending_reason")},uid)
    if bill.get("customer_id"):
        c=db.table("customers").select("outstanding_balance").eq("id",bill["customer_id"]).eq("merchant_id",uid).execute().data
        if c: db.table("customers").update({"outstanding_balance":max(0,float(c[0].get("outstanding_balance") or 0)-p.amount)}).eq("id",bill["customer_id"]).eq("merchant_id",uid).execute()
    return updated

@app.get("/payment-records")
def payment_records(uid: str=Depends(merchant_id)): return rows("payment_records",uid,"created_at")
@app.get("/insights")
def insights(uid: str=Depends(merchant_id)):
    bills=rows("bills",uid,"created_at"); tx=[]
    for b in bills: tx.append(b)
    total=sum(float(x.get("total_amount") or 0) for x in tx); received=sum(float(x.get("amount_received") or 0) for x in tx); pending=sum(float(x.get("pending_amount") or 0) for x in tx)
    payments=rows("payment_records",uid,"created_at")
    mix={k:sum(float(x.get("amount") or 0) for x in payments if x.get("method")==k) for k in ["cash","upi","card"]}
    customers=rows("customers",uid); products=rows("products",uid)
    daily={}
    for b in bills:
        day=(b.get("created_at") or "")[:10] or str(date.today()); daily[day]=daily.get(day,0)+float(b.get("total_amount") or 0)
    recommendations=[]
    if pending>0: recommendations.append(f"Follow up on ₹{pending:,.0f} in outstanding customer balances.")
    if total and mix["upi"]/max(received,1)<.35: recommendations.append("Your recorded UPI share is below 35%. Consider displaying your Paytm QR prominently.")
    low=[p["name"] for p in products if float(p.get("stock_qty") or 0)<=float(p.get("low_stock_threshold") or 5)]
    if low: recommendations.append("Restock soon: "+", ".join(low[:4])+".")
    if not recommendations: recommendations.append("Your records look healthy. Keep recording each sale to improve your insights.")
    return {"bill_count":len(bills),"sales_total":round(total,2),"received_total":round(received,2),"outstanding":round(pending,2),"payment_mix":mix,"daily_sales":[{"date":k,"amount":v} for k,v in sorted(daily.items())[-7:]],"customer_count":len(customers),"product_count":len(products),"recommendations":recommendations,"data_notice":"Insights are calculated from merchant-entered/demo records, not verified Paytm settlement data."}

@app.post("/ai/transcribe")
async def transcribe(file: UploadFile=File(...), uid: str=Depends(merchant_id)):
    if not s.sarvam_api_key: raise HTTPException(503,"Sarvam is not configured. Add SARVAM_API_KEY.")
    audio=await file.read()
    if not audio: raise HTTPException(400,"Recording is empty")
    if len(audio)>12*1024*1024: raise HTTPException(413,"Audio must be under 12 MB")
    mime=(file.content_type or "audio/webm").split(";",1)[0].strip().lower()
    filename=file.filename or ("merchant-voice.webm" if mime=="audio/webm" else "merchant-voice.audio")
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            r=await client.post("https://api.sarvam.ai/speech-to-text",headers={"api-subscription-key":s.sarvam_api_key},files={"file":(filename,audio,mime)},data={"model":"saaras:v4","mode":"transcribe","language_code":"unknown"})
            r.raise_for_status(); payload=r.json(); transcript=(payload.get("transcript") or "").strip()
            if not transcript: raise HTTPException(422,"No speech detected. Please record again.")
            return {"transcript":transcript,"language_code":payload.get("language_code")}
    except HTTPException: raise
    except httpx.HTTPStatusError as e:
        print("SARVAM ERROR",e.response.status_code,e.response.text[:800]); raise HTTPException(502,f"Speech provider error ({e.response.status_code}). Check backend logs.")
    except Exception as e: print("SARVAM ERROR",repr(e)); raise HTTPException(502,"Speech transcription failed")

@app.post("/ai/understand")
async def understand(payload: dict, uid: str=Depends(merchant_id)):
    if not s.groq_api_key: raise HTTPException(503,"Groq is not configured. Add GROQ_API_KEY.")
    text=str(payload.get("text") or "").strip()
    if len(text)<2 or len(text)>3000: raise HTTPException(422,"Enter a voice transcript or text command")
    products=rows("products",uid)
    catalog=[{"id":p["id"],"name":p["name"],"price":p["selling_price"],"unit":p.get("unit"),"stock":p["stock_qty"]} for p in products]
    system="""You are a merchant assistant. Return ONLY JSON. Interpret the full utterance, not isolated keywords. Choose intent from sale, create_bill, inventory_query, business_query, unknown. Extract customer_name, items [{product_name,quantity,unit}], bill_total (only if explicitly stated; otherwise null), payments {cash,upi,card}, pending_reason (udhaar, unresolved, none), query. Never invent a price or product. If user explicitly says udhaar/credit/baaki they owe, pending_reason=udhaar. If amount paid is less than bill and reason is not explicit, pending_reason=unresolved. If amounts are missing, use null/empty. For bill creation, use catalog product names when possible; do not infer prices from catalog in the JSON. JSON keys: intent,customer_name,items,bill_total,payments,pending_reason,query,clarification."""
    try:
        async with httpx.AsyncClient(timeout=35) as client:
            r=await client.post("https://api.groq.com/openai/v1/chat/completions",headers={"Authorization":f"Bearer {s.groq_api_key}"},json={"model":s.groq_model,"temperature":0,"response_format":{"type":"json_object"},"messages":[{"role":"system","content":system+"\nMerchant inventory: "+json.dumps(catalog,ensure_ascii=False)},{"role":"user","content":text}]})
            r.raise_for_status(); data=json.loads(r.json()["choices"][0]["message"]["content"])
            return data
    except httpx.HTTPStatusError as e: print("GROQ ERROR",e.response.status_code,e.response.text[:800]); raise HTTPException(502,f"AI provider error ({e.response.status_code})")
    except Exception as e: print("GROQ ERROR",repr(e)); raise HTTPException(502,"Could not understand the command. Please try again or enter manually.")
