# VyapaarAI
### AI-Powered Business Management Assistant for Local Merchants

**Live Application:** https://vyapaar-ai-orcin.vercel.app/  
**GitHub Repository:** https://github.com/v-ai-sh-navi/VyapaarAI

---

## 1. Overview

VyapaarAI is an AI-assisted business management platform designed to bring everyday merchant operations—billing, inventory, customer records, credit (Khata) tracking and payment records—into one application.

The goal is to make these tasks easier for small merchants through a conversational interface, including voice input, while keeping important business data in structured records.

## 2. The Problem

Many small merchants manage sales, stock and customer credit through paper registers or separate tools. This can make it difficult to maintain consistent records, check outstanding dues, track inventory and understand day-to-day business activity.

VyapaarAI explores how a conversational assistant can make common business workflows easier to access without requiring merchants to navigate multiple screens or remember technical identifiers.

## 3. Development Journey

### Built during the Paytm AI Hackathon

The hackathon version focused on establishing the core merchant-management experience:

- **Merchant dashboard:** A consolidated view of key business information.
- **Billing:** Create and manage customer bills using product and pricing information.
- **Inventory management:** Maintain product and stock information and reflect stock changes after billing.
- **Customer management:** Maintain customer profiles and their business records.
- **Khata:** Track customer credit and outstanding amounts.
- **AI-assisted interaction:** Explore natural-language interaction for merchant tasks.
- **Voice input:** Integrate speech-to-text to make interaction more accessible.

This was the initial prototype and the foundation for the work that followed.

### Improvements made after the hackathon

After the hackathon, the application was extended and its workflows were consolidated. These changes were developed in a separate feature branch, reviewed, and merged into the main codebase through a GitHub pull request.

**Unified AI assistant**
- Added a unified `POST /agent` endpoint for text-based assistant requests and voice transcripts.
- Expanded supported actions to include customer creation, inventory additions and adjustments, customer credit updates, and recording customer repayments.
- Added an approval workflow: proposed changes are shown to the merchant for review and confirmation before execution.
- Added support for requests containing multiple business actions, with a preview of the proposed actions.

**Natural-language sales workflow**
- Added support for describing a sale in everyday language rather than entering internal product or customer IDs.
- The backend uses the merchant's inventory and customer records to resolve product and customer names, check available stock, and prepare a sale preview.
- The merchant can review the products, quantities, bill total and payment split before confirming the sale.
- Confirmed sales use the existing billing flow to create the bill and update related records.

**Business-record search**
- Added a tenant-scoped `POST /search` endpoint covering products, customers, invoices, invoice items, payments and Khata records.
- Added query expansion using Groq and lightweight BM25-style lexical ranking to help match everyday wording, synonyms and merchant terminology.
- Search results use stored business records for factual values such as prices, stock and balances; the language model is not used to invent these values.
- Included a lexical fallback so basic search can still operate when AI query expansion is unavailable.

**Backend and data workflow improvements**
- Added backend handling and validation for the new assistant actions.
- Extended the database setup with a V2 assistant migration.
- Fixed the Khata repayment flow so repayments are recorded in the Khata ledger and the customer's outstanding balance is updated, rather than attempting to create an invoice payment record without a bill.
- Improved the frontend to display readable action and sale previews instead of exposing internal identifiers.

## 4. Key Features

### Voice and text business assistant
- Accepts typed instructions and voice transcripts.
- Uses Groq-powered language understanding to identify the requested operation and extract relevant details.
- Presents proposed changes for merchant review before confirmation.

### Billing and inventory
- Creates digital bills using stored product details and prices.
- Supports inventory-linked products and custom bill items.
- Updates stock through the billing workflow after confirmation.
- Supports natural-language descriptions of sales.

### Customer and Khata management
- Maintains customer profiles and outstanding balances.
- Records customer credit and repayments in the Khata workflow.
- Provides customer-wise transaction history.

### Business-record search
- Searches across key merchant records, including products, customers, invoices, payments and Khata.
- Uses query expansion and lexical ranking to improve matching of natural-language queries.

### Business dashboard
- Brings sales, payment, customer and inventory information into a consolidated merchant view.

## 5. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, Vite, JavaScript, CSS, Nginx |
| Backend | Python, FastAPI |
| Language model | Groq API, Llama 3.3 70B |
| Speech-to-text | Sarvam AI |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth |
| API communication | REST APIs |
| Frontend hosting | Vercel |
| Backend hosting | Render |
| Containerization | Docker, Docker Compose |\n| Version control | Git, GitHub |

## 6. Architecture

1. **User input:** The merchant enters a typed instruction or provides voice input through the frontend.
2. **Speech recognition:** Voice input is sent to Sarvam AI for transcription.
3. **Language understanding:** The backend uses Groq to interpret the request and identify the intended action or search query.
4. **Record resolution and validation:** The backend checks the merchant's stored records and validates the requested operation.
5. **Review and confirmation:** For supported changes, the proposed action is returned to the frontend for merchant approval.
6. **Execution and persistence:** After confirmation, FastAPI executes the relevant business logic and stores changes in Supabase PostgreSQL.
7. **Response:** The result is returned to the frontend for display.

## 7. Known Limitations

VyapaarAI is a prototype, and the following limitations should be considered when evaluating or using it:

- **Speech recognition reliability:** Voice input depends on the external Sarvam AI service. Transcription has encountered service-side errors and audio-format compatibility issues during development; voice interaction should not be assumed to work reliably in every environment.
- **No verified payment processing:** Payment entries are recorded from merchant-provided information. The application does not independently verify that a UPI, card or other payment was actually received, and it is not a payment gateway integration.
- **Confirmation is not a full transaction:** The review-and-confirm flow reduces accidental execution, but a request containing multiple actions is currently confirmed sequentially. If a later action fails, earlier confirmed actions may already have been applied; the batch is not an atomic all-or-nothing transaction.
- **Natural-language ambiguity:** Product and customer matching depends on the names and information in the merchant's records. Similar names, missing details, unclear quantities or ambiguous payment instructions can require clarification and may still need merchant review.
- **External AI dependency:** Language understanding and query expansion depend on Groq availability. Search has a lexical fallback, but AI-assisted interpretation may be degraded when the service is unavailable.
- **Internet dependency:** The current application relies on hosted services and does not provide a complete offline-first workflow.
- **Production readiness:** The project has been developed as a hackathon prototype and extended afterwards. It has not been established here as a production-audited financial or accounting system. Real merchant data and financial records should be used only after appropriate end-to-end testing, security review, backups and operational checks.

## 8. Setup Notes

The database setup includes the base schema and a V2 assistant migration. Apply them in this order:

1. `database/schema.sql`
2. `database/v2_assistant_migration.sql`

Configure the required frontend and backend environment variables before running the application. Keep Supabase service-role credentials and external API keys on the backend; do not expose them in the frontend.

The backend exposes a health endpoint at `/health`.

## 9. Docker

The repository includes Dockerfiles for the FastAPI backend and React frontend, along with a Docker Compose configuration to run both services together. The frontend is built as a static Vite production bundle and served by Nginx.

### Run locally with Docker Compose

1. Create `backend/.env` using `backend/.env.example` and fill in the required Supabase and AI service credentials.
2. Export the frontend build-time variables in your shell (or place them in a root `.env` file):

```env
VITE_API_URL=http://localhost:8000
VITE_SUPABASE_URL=your_supabase_project_url
VITE_SUPABASE_ANON_KEY=your_supabase_anon_key
```

3. From the repository root, build and start both services:

```bash
docker compose up --build
```

4. Open the frontend at `http://localhost:5173`. The backend health endpoint is available at `http://localhost:8000/health`.

Stop the services with `docker compose down`.

## 10. Future Scope

- Improve multilingual speech recognition and resilience to varied audio formats.
- Integrate authorised payment APIs and reconciliation, where available.
- Make multi-action execution transactional, with rollback or clear recovery for partial failures.
- Add stronger automated tests and end-to-end validation across billing, inventory and Khata workflows.
- Explore offline support and reliable synchronisation.
- Extend analytics, forecasting and inventory recommendations.
- Explore GST-compliant invoicing and additional merchant integrations.

## 11. Team

**Team Name:** Digital Dukaan

- Vaishnavi Patil
- Anshul Manerkar

---

**Live Demo:** https://vyapaar-ai-orcin.vercel.app/  
**Source Code:** https://github.com/v-ai-sh-navi/VyapaarAI
