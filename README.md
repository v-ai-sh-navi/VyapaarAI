# Paytm VyapaarAI — deployable hackathon MVP

A merchant-management prototype with voice-assisted sales, inventory-based billing, partial-payment handling, Udhaar/Khata, payment mix and business insights.

## What is included

- React + Vite mobile-friendly web app
- FastAPI backend with Supabase authentication token validation
- Supabase PostgreSQL schema and RLS policies
- Sarvam Saaras speech-to-text (audio MIME type is normalised, e.g. `audio/webm;codecs=opus` → `audio/webm`)
- Groq structured intent extraction using the merchant's product catalogue
- Inventory products and stock tracking
- Itemised invoices generated from inventory prices
- Cash, UPI, card and split payment entry
- Payment shortfall decision: confirm Udhaar or correct the bill/payment amount
- Customer Khata balance and later payment recording API
- Payment records, payment mix, sales summaries and rule-based recommendations

## Important prototype boundaries

- The prototype records merchant-entered payments. It does **not** connect to Paytm's private transaction systems, verify real UPI settlements, process payments, lend money or make credit decisions.
- Payment matching is currently limited to records attached to a bill. Real receipt matching requires authorised payment data and a reconciliation feed.
- AI output is a draft. The merchant must review and confirm it. Do not treat an LLM result as a financial source of truth.
- Inventory stock is reduced when a bill is created/confirmed, even when payment is partial or on credit.
- For a real deployment, add database transactions/RPC for atomic bill + item + stock updates, idempotency, audit logs, rate limiting, monitoring, backups and a security review.

## Free-tier deployment plan

- Frontend: Vercel Hobby (subject to current eligibility/terms and usage limits)
- Backend: Render Free web service (may sleep when idle; cold starts apply)
- Database/Auth: Supabase Free (quotas, pausing and project limits may apply)
- AI: Groq and Sarvam free/trial quotas if available to your account; usage limits and model availability can change.

Free tiers are not a guarantee of uninterrupted production hosting. Check each provider's current pricing and acceptable-use terms before public launch.

## 1. Supabase setup

1. Create a Supabase project.
2. Open SQL Editor and run `database/schema.sql`.
3. In Project Settings → API, copy Project URL, anon/public key and service-role key.
4. Enable Email auth. For a quick demo you may disable email confirmation in Auth settings; re-enable it for real users.
5. Do not expose the service-role key in the browser or commit it to Git.

## 2. Backend local setup

Use Python 3.11 or 3.12 (recommended). From `backend/`:

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# Windows CMD: .venv\\Scripts\\activate.bat
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in:

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `GROQ_API_KEY`
- `SARVAM_API_KEY`
- `FRONTEND_ORIGIN=http://localhost:5173`

Run:

```bash
uvicorn app:app --reload --port 8000
```

Health check: `http://localhost:8000/health`.

## 3. Frontend local setup

From `frontend/`:

```bash
npm install
```

Copy `.env.example` to `.env` and fill in Supabase URL, anon key and `VITE_API_URL=http://localhost:8000`.

Run:

```bash
npm run dev
```

Open `http://localhost:5173`. Microphone recording works on localhost; deployed recording requires HTTPS and browser microphone permission.

## 4. Deploy backend to Render

Create a new Web Service connected to this Git repository:

- Root Directory: `backend`
- Runtime: Python
- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Add all backend environment variables from `.env.example`.
- Set `FRONTEND_ORIGIN` to the final Vercel URL.

Render free services can spin down when idle, so the first request may take time.

## 5. Deploy frontend to Vercel

Import the same Git repository:

- Root Directory: `frontend`
- Framework: Vite
- Build Command: `npm run build`
- Output Directory: `dist`
- Add `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_API_URL` (your Render URL).

After deployment, update Render's `FRONTEND_ORIGIN` with the exact Vercel origin and redeploy/restart the backend.

## Customer-wise billing (added)

- Open **Customers & Billing** in the sidebar.
- Select a customer to load only that customer’s invoices, item lines and payment history.
- Print an invoice from its own invoice card.
- Record a later payment against a specific outstanding invoice; the API prevents collecting more than that invoice’s pending balance and refreshes customer Khata.
- A customer can have multiple independent invoices. Each invoice retains its own total, received amount and pending amount.

## Demo flow

1. Sign up and log in.
2. Add products (e.g. Rice 1 kg ₹60, Oil 1 L ₹150, Sugar 1 kg ₹50) and opening stock.
3. Open Voice Manager and record or type: “Make a bill for Ramesh, two rice one kg and one oil one litre.”
4. Review the extracted items; continue to Billing and check the inventory-matched prices.
5. Enter ₹300 received against a ₹500 bill. On save, the app flags the ₹200 difference and asks whether it is Udhaar or an entry error.
6. Confirm Udhaar or correct the amounts. Stock, invoice and Khata are updated.
7. Review Overview and Payment Intelligence.

## Known MVP limitations to address before production

- Product editing is supported by the API but the initial UI focuses on adding and deleting; add an edit modal if required.
- Customers & Billing now includes customer-wise invoice history, invoice print view, and a receive-payment form that applies collections to a selected invoice.
- Voice billing uses a text review step and inventory matching; ambiguous product names/prices must be corrected by the merchant.
- The business-query intent is extracted by AI but not yet routed to a conversational answer panel.
- Bill creation currently makes multiple database requests rather than one atomic SQL transaction. Use a PostgreSQL function/RPC before handling real merchant financial records.
- The free hosting plan may sleep, pause or hit quotas.
