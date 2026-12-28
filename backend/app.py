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
        s.frontend_origin.rstrip("/"),
        "https://redesigned-space-winner-r4r5gv6j46gwhwr7-5173.app.github.dev",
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
        c=db.table("customers").select("*").eq("id",customer_id).eq("merchant_id",uid).execute().data
        if c:
            db.table("customers").update({"outstanding_balance":float(c[0].get("outstanding_balance") or 0)+pending}).eq("id",customer_id).eq("merchant_id",uid).execute()
            insert("khata_entries",{"customer_id":customer_id,"customer_name":c[0]["name"],"entry_type":"credit","amount":pending,"description":f"Udhaar from invoice {bill.get('invoice_number')}"},uid)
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
        c=db.table("customers").select("*").eq("id",bill["customer_id"]).eq("merchant_id",uid).execute().data
        if c:
            db.table("customers").update({"outstanding_balance":float(c[0].get("outstanding_balance") or 0)+pending}).eq("id",bill["customer_id"]).eq("merchant_id",uid).execute()
            insert("khata_entries",{"customer_id":bill["customer_id"],"customer_name":c[0]["name"],"entry_type":"credit","amount":pending,"description":f"Udhaar confirmed for invoice {bill.get('invoice_number')}"},uid)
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
        if c:
            db.table("customers").update({"outstanding_balance":max(0,float(c[0].get("outstanding_balance") or 0)-p.amount)}).eq("id",bill["customer_id"]).eq("merchant_id",uid).execute()
            insert("khata_entries",{"customer_id":bill["customer_id"],"customer_name":c[0]["name"],"entry_type":"payment","amount":p.amount,"description":f"Repayment against invoice {bill.get('invoice_number')} via {p.method}"},uid)
    return updated

@app.get("/payment-records")
def payment_records(uid: str=Depends(merchant_id)): return rows("payment_records",uid,"created_at")

@app.get("/khata")
def khata_history(uid: str=Depends(merchant_id)):
    return rows("khata_entries", uid, "created_at", 1000)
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


# ---------------------------------------------------------------------------
# VyapaarAI V2: unified assistant, hybrid business search and guarded actions
# ---------------------------------------------------------------------------
import uuid as _uuid

class AgentRequest(BaseModel):
    text: str = Field(min_length=2, max_length=3000)

class AgentConfirm(BaseModel):
    action_id: str

def _norm(value):
    return re.sub(r"[^a-z0-9]+", " ", str(value or "").lower()).strip()

def _business_documents(uid):
    """Build a tenant-scoped search corpus from live business records."""
    docs = []
    for p in rows("products", uid):
        docs.append({"kind":"product","id":p["id"],"title":p["name"],
          "text":f"product inventory {p['name']} sku {p.get('sku') or ''} price {p.get('selling_price')} stock {p.get('stock_qty')} {p.get('unit') or ''} low stock threshold {p.get('low_stock_threshold')}","record":p})
    for c in rows("customers", uid):
        docs.append({"kind":"customer","id":c["id"],"title":c["name"],
          "text":f"customer {c['name']} phone {c.get('phone') or ''} khata udhaar credit outstanding balance {c.get('outstanding_balance',0)}","record":c})
    for b in rows("bills", uid):
        docs.append({"kind":"bill","id":b["id"],"title":b.get("invoice_number") or "Invoice",
          "text":f"bill invoice {b.get('invoice_number')} customer {b.get('customer_name')} total {b.get('total_amount')} received {b.get('amount_received')} pending {b.get('pending_amount')} status {b.get('payment_status')} date {b.get('created_at')}","record":b})
        items=db.table("bill_items").select("*").eq("bill_id",b["id"]).eq("merchant_id",uid).execute().data or []
        for item in items:
            docs.append({"kind":"bill_item","id":item["id"],"title":item["product_name"],
              "text":f"invoice line item {item['product_name']} quantity {item['quantity']} unit price {item['unit_price']} subtotal {item['subtotal']} bill {b.get('invoice_number')} customer {b.get('customer_name')}","record":item})
    for pay in rows("payment_records", uid):
        docs.append({"kind":"payment","id":pay["id"],"title":"Payment "+str(pay.get("method") or ""),
          "text":f"payment receipt {pay.get('amount')} method {pay.get('method')} reference {pay.get('reference')} source {pay.get('source')} status {pay.get('match_status')} bill {pay.get('bill_id')}","record":pay})
    # Khata ledger is optional during migration; search it when installed.
    try:
        entries=db.table("khata_entries").select("*").eq("merchant_id",uid).order("created_at",desc=True).limit(500).execute().data or []
        for e in entries:
            docs.append({"kind":"khata_entry","id":e["id"],"title":e.get("description") or "Khata entry",
              "text":f"khata ledger {e.get('entry_type')} amount {e.get('amount')} customer {e.get('customer_name')} description {e.get('description')} date {e.get('created_at')}","record":e})
    except Exception:
        pass
    return docs

_SEARCH_SYNONYMS = {
 "udhaar":["credit","khata","due","pending","owes","outstanding","baaki"],
 "payment":["paid","receipt","received","collection","transaction"],
 "stock":["inventory","quantity","available","items","product"],
 "sales":["revenue","turnover","bills","invoices","business"],
 "customer":["buyer","client","person","party"]
}
def _expanded_query(q):
    terms=set(_norm(q).split())
    for key, vals in _SEARCH_SYNONYMS.items():
        if key in terms or any(v in terms for v in vals):
            terms.add(key); terms.update(vals)
    return terms

def _semantic_query_terms(query):
    """Use Groq for lightweight semantic query expansion; never load local models."""
    if not s.groq_api_key:
        return []
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {s.groq_api_key}"},
            json={
                "model": s.groq_model, "temperature": 0, "max_tokens": 120,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": (
                        "Convert the merchant's search into concise retrieval terms. "
                        "Include synonyms and paraphrases across inventory, customers, "
                        "bills, payments, Khata and sales. Do not answer or invent names "
                        "or values. Return JSON only with a terms array, e.g. terms: [term1, term2]. "
                        "Maximum 12 short terms."
                    )},
                    {"role": "user", "content": query[:1000]}
                ]
            },
            timeout=8
        )
        response.raise_for_status()
        terms = json.loads(response.json()["choices"][0]["message"]["content"]).get("terms", [])
        if not isinstance(terms, list):
            return []
        return [_norm(term) for term in terms[:12] if isinstance(term, str) and term.strip()]
    except Exception as exc:
        print("SEMANTIC QUERY EXPANSION FALLBACK", repr(exc))
        return []


def _hybrid_search(query, docs, limit=12, semantic_terms=None):
    """Memory-light semantic-assisted retrieval using query expansion + BM25."""
    if not docs:
        return []
    qterms = _expanded_query(query)
    for term in (semantic_terms or []):
        qterms.update(_norm(term).split())
    tokenized = [_norm(d["text"]).split() for d in docs]
    n = len(docs)
    avg = sum(map(len, tokenized)) / max(n, 1)
    df = {}
    for tokens in tokenized:
        for term in set(tokens):
            df[term] = df.get(term, 0) + 1
    scores = []
    for i, tokens in enumerate(tokenized):
        tf = {}
        for token in tokens:
            tf[token] = tf.get(token, 0) + 1
        score = 0.0
        for term in qterms:
            freq = tf.get(term, 0)
            if freq:
                idf = __import__("math").log(1 + (n - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))
                score += idf * (freq * 2.2) / (freq + 1.2 * (0.25 + 0.75 * len(tokens) / max(avg, 1)))
        if score:
            scores.append((score, i))
    ranked = [i for _, i in sorted(scores, reverse=True)]
    return [{
        "kind": docs[i]["kind"], "id": docs[i]["id"], "title": docs[i]["title"],
        "snippet": docs[i]["text"][:280], "record": docs[i]["record"]
    } for i in ranked[:limit]]


def _groq_json(system, user):
    if not s.groq_api_key: raise HTTPException(503,"Groq is not configured. Add GROQ_API_KEY.")
    try:
        r=httpx.post("https://api.groq.com/openai/v1/chat/completions",
          headers={"Authorization":f"Bearer {s.groq_api_key}"},
          json={"model":s.groq_model,"temperature":0,"response_format":{"type":"json_object"},
            "messages":[{"role":"system","content":system},{"role":"user","content":user}]},timeout=35)
        r.raise_for_status()
        return json.loads(r.json()["choices"][0]["message"]["content"])
    except httpx.HTTPStatusError as e:
        print("GROQ AGENT ERROR",e.response.status_code,e.response.text[:600])
        raise HTTPException(502,"AI provider request failed")
    except HTTPException: raise
    except Exception as e:
        print("GROQ AGENT ERROR",repr(e)); raise HTTPException(502,"Assistant could not process that request")

@app.get("/search")
def business_search(q: str, limit: int=12, uid: str=Depends(merchant_id)):
    if len(q.strip())<2: raise HTTPException(422,"Search query is too short")
    docs=_business_documents(uid)
    semantic_terms=_semantic_query_terms(q)
    hits=_hybrid_search(q,docs,max(1,min(limit,30)),semantic_terms)
    # Exact financial/stock fields are returned from the database record, not inferred from embeddings.
    return {"query":q,"results":[{"kind":h["kind"],"id":h["id"],"title":h["title"],"snippet":h["snippet"],"record":h["record"]} for h in hits]}

@app.post("/agent")
def unified_agent(payload: AgentRequest, uid: str=Depends(merchant_id)):
    """Understand a compound voice/text request and prepare every safe mutation for one review."""
    text=payload.text.strip()
    docs=_business_documents(uid)
    semantic_terms=_semantic_query_terms(text)
    hits=_hybrid_search(text,docs,20,semantic_terms)
    compact=[{"kind":h["kind"],"id":h["id"],"title":h["title"],"record":h["record"]} for h in hits]
    system="""You are VyapaarAI, a careful merchant assistant. Return JSON only.
A single message may contain MULTIPLE independent requests. Extract ALL of them in order.
Return keys: answer, needs_clarification, clarification, actions (array).
Each action is {tool,arguments}. Allowed tools and arguments:
create_sale {customer_name,items:[{product_name,quantity,unit}],payments:{cash,upi,card},pending_reason}. Use this for a customer's purchase or sale. Refer to products by their names exactly as shown in the merchant inventory; NEVER ask the merchant for a product ID. Do not invent a product, price or amount. Do not include a product ID. If a customer name is given, use customer_name; the backend will match an existing customer or offer to create a new record. Phone is optional and must never be requested just to record a sale.
record_customer_payment {customer_id,amount,method,description}
add_inventory {product_name,quantity,unit_price,unit}
create_customer {name,phone}. Phone is OPTIONAL: create the customer with phone=null or omit phone when the merchant has not provided one. NEVER ask for a phone number just to create a customer or open a Khata; ask only if the merchant explicitly wants to save a phone number.
inventory_update {product_id,stock_delta}
add_khata_credit {customer_id,amount,description}
set_khata_balance {customer_id,new_balance,description}
For a sale, extract all explicitly stated payment amounts by method. If the merchant says the remaining amount is udhaar/credit, set pending_reason=udhaar. If payment or credit status is unclear, set needs_clarification=true and ask one short question. Never invent payment amounts or prices.
Use only IDs from supplied tenant records for tools that require IDs. Never invent IDs, amounts, prices, stock or balances.
Udhaar/credit owed => add_khata_credit. Customer repaid/paid against Khata => record_customer_payment. Understand natural Hindi/Hinglish phrasing too: for example, 'Anshul ne 160 rupay de diye', 'Anshul ne paise de diye', 'Anshul paid 160', or 'Anshul has cleared his udhaar' means the customer made a repayment; map it to record_customer_payment with the exact stated amount and method if supplied. Never infer a payment amount if it is not stated; ask for clarification.
Explicitly correct/set/replace total outstanding => set_khata_balance; new_balance is final total.
Inventory additions/stock changes and customer creation are separate actions when requested.
If ANY requested action lacks a uniquely identifiable customer/product or required amount, set needs_clarification=true and ask concise clarification; do not silently omit it or prepare a partial batch.
Do not turn questions/searches into mutations. If no mutation is requested, return actions=[] and answer the question.
For payment commands, state these are merchant-entered records, not independently verified.
Return no more than 10 actions. Do not merge distinct requests unless they are clearly one transaction.
"""
    inventory_catalog=[{"name":p["name"],"unit":p.get("unit") or "piece","selling_price":p.get("selling_price"),"stock_qty":p.get("stock_qty")} for p in rows("products",uid)]
    customer_names=[x["name"] for x in rows("customers",uid)]
    context={"search_results":compact,"inventory_catalog":inventory_catalog,"customer_names":customer_names}
    parsed=_groq_json(system,"Merchant request: "+text+"\\nMerchant records (use product/customer names, never ask for database IDs): "+json.dumps(context,ensure_ascii=False,default=str))
    if parsed.get("needs_clarification"):
        return {"type":"clarification","answer":parsed.get("clarification") or parsed.get("answer") or "Please clarify one detail before I prepare these changes.","needs_confirmation":False,"results":compact[:6]}
    actions=parsed.get("actions") or []
    if not actions:
        return {"type":"answer","answer":parsed.get("answer") or "I couldn't identify a change to make. Could you rephrase?","needs_confirmation":False,"results":compact[:6]}
    if len(actions)>10: raise HTTPException(422,"Please split this into batches of 10 or fewer changes.")
    allowed={"create_sale","record_customer_payment","add_inventory","create_customer","inventory_update","add_khata_credit","set_khata_balance"}
    prepared=[]
    pending_customer_names=[]
    for action in actions:
        tool=action.get("tool"); args=action.get("arguments") or {}
        if tool not in allowed: raise HTTPException(422,"One requested operation is not supported. No changes were made.")
        display={}
        if tool=="create_sale":
            raw_items=args.get("items") or []
            if not raw_items:
                return {"type":"clarification","answer":"Which product and quantity did the customer buy?","needs_confirmation":False,"results":[]}
            inventory=rows("products",uid)
            resolved_items=[]
            for requested in raw_items:
                requested_name=str(requested.get("product_name") or "").strip()
                quantity=float(requested.get("quantity") or 0)
                if not requested_name or quantity<=0:
                    return {"type":"clarification","answer":"Please tell me the product name and quantity for each item.","needs_confirmation":False,"results":[]}
                needle=_norm(requested_name)
                exact=[p for p in inventory if _norm(p.get("name"))==needle]
                matches=exact or [p for p in inventory if needle and (needle in _norm(p.get("name")) or _norm(p.get("name")) in needle)]
                if len(matches)!=1:
                    choices=", ".join(p["name"] for p in inventory[:12]) or "no products yet"
                    question=(f"I couldn't match '{requested_name}' to one inventory item. Your inventory includes: {choices}. Which item did you mean?")
                    return {"type":"clarification","answer":question,"needs_confirmation":False,"results":[]}
                product=matches[0]
                if float(product.get("stock_qty") or 0)<quantity:
                    return {"type":"clarification","answer":f"Only {product.get('stock_qty')} {product.get('unit') or 'units'} of {product['name']} are in stock. Should I record a smaller quantity?","needs_confirmation":False,"results":[]}
                price=float(product.get("selling_price") or 0)
                if price<=0:
                    return {"type":"clarification","answer":f"What is the selling price for {product['name']}? It isn't set in your inventory yet.","needs_confirmation":False,"results":[]}
                resolved_items.append({"product_id":product["id"],"product_name":product["name"],"quantity":quantity,"unit":product.get("unit") or requested.get("unit") or "piece","unit_price":price,"subtotal":round(quantity*price,2)})
            customer_name=str(args.get("customer_name") or "").strip()
            customer_id=None
            customer_label=customer_name or "Walk-in customer"
            if customer_name:
                matches=[x for x in rows("customers",uid) if _norm(x.get("name"))==_norm(customer_name)]
                if len(matches)>1:
                    return {"type":"clarification","answer":f"I found more than one customer named {customer_name}. Please identify the correct customer.","needs_confirmation":False,"results":[]}
                if matches:
                    customer_id=matches[0]["id"]; customer_label=matches[0]["name"]
                else:
                    customer_label=f"{customer_name} (new customer record; no phone required)"
            payments=args.get("payments") or {}
            if not isinstance(payments,dict) or any(k not in {"cash","upi","card"} for k in payments):
                return {"type":"clarification","answer":"Was the payment made by cash, UPI or card, and how much was received?","needs_confirmation":False,"results":[]}
            payments={k:round(float(v or 0),2) for k,v in payments.items() if float(v or 0)>0}
            total=round(sum(x["subtotal"] for x in resolved_items),2)
            received=round(sum(payments.values()),2)
            if received>total:
                return {"type":"clarification","answer":f"The recorded payment ₹{received:.2f} is higher than the bill total ₹{total:.2f}. Please clarify the amount received.","needs_confirmation":False,"results":[]}
            pending=round(total-received,2)
            pending_reason=args.get("pending_reason") if args.get("pending_reason") in {"udhaar","unresolved","none"} else ("none" if pending==0 else "unresolved")
            if pending>0 and pending_reason=="unresolved":
                return {"type":"clarification","answer":f"The bill total is ₹{total:.2f} and ₹{received:.2f} was received. Should I record the remaining ₹{pending:.2f} as Udhaar?","needs_confirmation":False,"results":[]}
            args["_resolved_items"]=resolved_items
            args["_resolved_customer_id"]=customer_id
            args["customer_name"]=customer_name or None
            args["payments"]=payments
            args["pending_reason"]=pending_reason
            display={"customer":customer_label,"items":[{"product":x["product_name"],"quantity":x["quantity"],"unit":x["unit"],"unit_price":x["unit_price"],"subtotal":x["subtotal"]} for x in resolved_items],"bill_total":total,"payments":payments,"amount_received":received,"udhaar":pending if pending_reason=="udhaar" else 0,"remaining":pending}
        elif tool in {"record_customer_payment","add_khata_credit","set_khata_balance"}:
            raw_customer_id=str(args.get("customer_id") or "").strip()
            try:
                _uuid.UUID(raw_customer_id)
                valid_customer_id=True
            except (ValueError, TypeError, AttributeError):
                valid_customer_id=False
            if valid_customer_id:
                customer=db.table("customers").select("*").eq("id",raw_customer_id).eq("merchant_id",uid).execute().data or []
            else:
                # A compound request may refer to a customer created by an earlier
                # action. Resolve the model's placeholder/name to that planned action.
                customer_ref=str(args.get("customer_name") or (pending_customer_names[-1] if len(pending_customer_names)==1 else "")).strip()
                if not customer_ref or _norm(customer_ref) not in {_norm(n) for n in pending_customer_names}:
                    raise HTTPException(422,"I couldn't identify the customer for every request. Please include the customer's full name. No changes were made.")
                args["_customer_name_ref"]=customer_ref
                customer=[{"name":customer_ref,"outstanding_balance":0}]
            if len(customer)!=1: raise HTTPException(422,"I couldn't uniquely identify a customer for every request. Please include the customer's full name. No changes were made.")
            if tool=="record_customer_payment":
                amount=float(args.get("amount") or 0)
                current=float(customer[0].get("outstanding_balance") or 0)
                if amount<=0 or amount>current: raise HTTPException(422,f"Repayment for {customer[0]['name']} must be positive and no greater than their outstanding balance ₹{current:.2f}. No changes were made.")
                display={"customer":customer[0]["name"],"amount":amount,"method":args.get("method") or "cash","current_outstanding":current}
            elif tool=="add_khata_credit":
                amount=float(args.get("amount") or 0)
                if amount<=0: raise HTTPException(422,"Every Udhaar amount must be positive. No changes were made.")
                display={"customer":customer[0]["name"],"credit_amount":amount,"current_outstanding":customer[0].get("outstanding_balance",0),"description":args.get("description") or "Credit added by assistant"}
            else:
                new_balance=float(args.get("new_balance") if args.get("new_balance") is not None else -1)
                if new_balance<0: raise HTTPException(422,"Every corrected balance must be non-negative. No changes were made.")
                current=float(customer[0].get("outstanding_balance") or 0)
                display={"customer":customer[0]["name"],"current_outstanding":current,"new_outstanding":new_balance,"change":round(new_balance-current,2),"description":args.get("description") or "Khata balance adjusted by assistant"}
        elif tool=="inventory_update":
            product=db.table("products").select("*").eq("id",str(args.get("product_id",""))).eq("merchant_id",uid).execute().data or []
            delta=float(args.get("stock_delta") or 0)
            if len(product)!=1 or delta==0 or float(product[0].get("stock_qty") or 0)+delta<0:
                raise HTTPException(422,"A stock update has an invalid product or quantity. No changes were made.")
            display={"product":product[0]["name"],"current_stock":product[0]["stock_qty"],"stock_delta":delta}
        elif tool=="add_inventory":
            qty=float(args.get("quantity") or 0)
            if not str(args.get("product_name") or "").strip() or qty<=0:
                raise HTTPException(422,"An inventory addition is missing its product or positive quantity. No changes were made.")
            display={"product":args["product_name"],"quantity":qty,"unit_price":float(args.get("unit_price") or 0)}
        elif tool=="create_customer":
            if not str(args.get("name") or "").strip(): raise HTTPException(422,"A customer creation is missing a name. No changes were made.")
            pending_customer_names.append(str(args["name"]).strip())
            display={"customer":args["name"],"phone":args.get("phone")}
        action_id=str(_uuid.uuid4())
        insert("assistant_actions",{"action_id":action_id,"status":"pending","tool_name":tool,"arguments":args,"request_text":text,"preview":display},uid)
        prepared.append({"action_id":action_id,"tool":tool,"preview":display})
    return {"type":"action_batch_preview","actions":prepared,"message":"Review every requested change. Nothing has been modified yet.","needs_confirmation":True}

@app.post("/agent/confirm")
def confirm_agent_action(payload: AgentConfirm, uid: str=Depends(merchant_id)):
    found=db.table("assistant_actions").select("*").eq("action_id",payload.action_id).eq("merchant_id",uid).eq("status","pending").execute().data or []
    if len(found)!=1: raise HTTPException(404,"Pending assistant action not found or already used")
    action=found[0]; args=action["arguments"]; tool=action["tool_name"]
    # Revalidate at execution time and use tenant-scoped writes.
    if tool=="create_sale":
        resolved=args.get("_resolved_items") or []
        if not resolved: raise HTTPException(409,"Sale preview is missing resolved inventory items. Please prepare it again.")
        bill_input=BillIn(
            customer_id=args.get("_resolved_customer_id"),
            customer_name=args.get("customer_name"),
            items=[ItemIn(product_id=x["product_id"],product_name=x["product_name"],quantity=float(x["quantity"]),unit=x["unit"],unit_price=float(x["unit_price"])) for x in resolved],
            payments=args.get("payments") or {},
            pending_reason=args.get("pending_reason") or "unresolved"
        )
        sale=create_bill(bill_input,uid)
        result={"customer":args.get("customer_name") or "Walk-in customer","invoice_number":sale["bill"].get("invoice_number"),"bill_total":sale["bill"].get("total_amount"),"amount_received":sale["bill"].get("amount_received"),"remaining":sale["bill"].get("pending_amount"),"payment_status":sale["bill"].get("payment_status"),"items":resolved}
    elif tool=="record_customer_payment":
        cid=str(args.get("customer_id")); amount=round(float(args.get("amount") or 0),2)
        customer_ref=args.get("_customer_name_ref")
        customer=(db.table("customers").select("*").eq("name",customer_ref).eq("merchant_id",uid).execute().data or []) if customer_ref else (db.table("customers").select("*").eq("id",cid).eq("merchant_id",uid).execute().data or [])
        if len(customer)!=1 or amount<=0: raise HTTPException(409,"Customer or amount changed; request a new preview.")
        if customer_ref: cid=str(customer[0]["id"])
        current_balance=round(float(customer[0].get("outstanding_balance") or 0),2)
        if amount>current_balance: raise HTTPException(422,f"Repayment ₹{amount:.2f} exceeds {customer[0]['name']}'s outstanding balance of ₹{current_balance:.2f}.")
        new_balance=round(current_balance-amount,2)
        method=args.get("method") if args.get("method") in ["cash","upi","card"] else None
        description=args.get("description") or "Payment recorded by assistant"
        if method: description=f"{description} (method: {method})"
        # Khata repayments are ledger entries, not bill-linked payment_records.
        # payment_records.bill_id is NOT NULL and is reserved for invoice payments.
        insert("khata_entries",{"customer_id":cid,"customer_name":customer[0]["name"],"entry_type":"payment","amount":amount,"description":description},uid)
        update_owned("customers",cid,{"outstanding_balance":new_balance},uid)
        result={"customer":customer[0]["name"],"payment_recorded":amount,"remaining_outstanding":new_balance,"note":"Merchant-entered record; not independently payment-verified."}
    elif tool=="add_khata_credit":
        cid=str(args.get("customer_id")); amount=round(float(args.get("amount") or 0),2)
        customer_ref=args.get("_customer_name_ref")
        customer=(db.table("customers").select("*").eq("name",customer_ref).eq("merchant_id",uid).execute().data or []) if customer_ref else (db.table("customers").select("*").eq("id",cid).eq("merchant_id",uid).execute().data or [])
        if len(customer)!=1 or amount<=0: raise HTTPException(409,"Customer or amount changed; request a new preview.")
        if customer_ref: cid=str(customer[0]["id"])
        balance=round(float(customer[0].get("outstanding_balance") or 0)+amount,2)
        insert("khata_entries",{"customer_id":cid,"customer_name":customer[0]["name"],"entry_type":"credit","amount":amount,"description":args.get("description") or "Credit added by assistant"},uid)
        update_owned("customers",cid,{"outstanding_balance":balance},uid)
        result={"customer":customer[0]["name"],"credit_added":amount,"outstanding_balance":balance}
    elif tool=="set_khata_balance":
        cid=str(args.get("customer_id")); customer_ref=args.get("_customer_name_ref")
        customer=(db.table("customers").select("*").eq("name",customer_ref).eq("merchant_id",uid).execute().data or []) if customer_ref else (db.table("customers").select("*").eq("id",cid).eq("merchant_id",uid).execute().data or [])
        if customer_ref and len(customer)==1: cid=str(customer[0]["id"])
        new_balance=round(float(args.get("new_balance") if args.get("new_balance") is not None else -1),2)
        if len(customer)!=1 or new_balance<0: raise HTTPException(409,"Customer or balance changed; request a new preview.")
        old_balance=round(float(customer[0].get("outstanding_balance") or 0),2); delta=round(new_balance-old_balance,2)
        if delta:
            direction="increase" if delta>0 else "decrease"
            desc=(args.get("description") or "Khata balance adjusted by assistant")+f" (balance {old_balance} to {new_balance}; {direction})"
            insert("khata_entries",{"customer_id":cid,"customer_name":customer[0]["name"],"entry_type":"adjustment","amount":abs(delta),"description":desc},uid)
        update_owned("customers",cid,{"outstanding_balance":new_balance},uid)
        result={"customer":customer[0]["name"],"previous_outstanding":old_balance,"outstanding_balance":new_balance,"adjustment":delta}
    elif tool=="inventory_update":
        pid=str(args.get("product_id")); product=db.table("products").select("*").eq("id",pid).eq("merchant_id",uid).execute().data or []
        if len(product)!=1: raise HTTPException(409,"Product no longer exists.")
        new_stock=round(float(product[0]["stock_qty"])+float(args.get("stock_delta") or 0),3)
        if new_stock<0: raise HTTPException(409,"This change would make stock negative.")
        update_owned("products",pid,{"stock_qty":new_stock},uid); result={"product":product[0]["name"],"stock_qty":new_stock}
    elif tool=="add_inventory":
        product=insert("products",{"name":str(args["product_name"]),"unit":str(args.get("unit") or "piece"),"selling_price":max(0,float(args.get("unit_price") or 0)),"stock_qty":float(args["quantity"]),"low_stock_threshold":5},uid)
        result={"product":product["name"],"stock_qty":product["stock_qty"]}
    elif tool=="create_customer":
        customer=insert("customers",{"name":str(args["name"]),"phone":args.get("phone"),"outstanding_balance":0},uid)
        result={"customer":customer["name"],"id":customer["id"]}
    else: raise HTTPException(400,"Unsupported action")
    update_owned("assistant_actions",action["id"],{"status":"confirmed","result":result},uid)
    return {"status":"executed","result":result}

@app.get("/agent/actions")
def agent_actions(uid: str=Depends(merchant_id)):
    return rows("assistant_actions",uid,"created_at",50)
