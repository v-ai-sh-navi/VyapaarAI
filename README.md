# VyapaarAI
### AI-Powered Business Management Assistant for Local Merchants

**Live Application:** https://vyapaar-ai-orcin.vercel.app/  
**GitHub Repository:** https://github.com/v-ai-sh-navi/VyapaarAI

---

## 1. Project Overview

VyapaarAI is an AI-powered business management platform designed to simplify and digitise the everyday operations of small merchants and local businesses.

The platform integrates voice-based business interaction, intelligent billing, customer credit management, payment tracking, and business insights into a unified application.

By leveraging Large Language Models (LLMs) and speech recognition technologies, VyapaarAI enables merchants to perform routine business operations through natural language commands, reducing dependence on manual bookkeeping and fragmented management tools.

## 2. Problem Statement

Small and local businesses frequently rely on manual registers and disconnected digital tools for managing inventory, generating bills, maintaining customer credit records, and tracking payments.

These processes can be time-consuming, difficult to maintain, and prone to human error. Additionally, conventional business applications may present usability challenges for merchants with limited technical familiarity.

VyapaarAI addresses these challenges through an accessible, AI-driven interface that brings essential merchant operations together in one platform.

## 3. Key Features

### 3.1 Voice Business Manager
- Enables merchants to interact with the platform using natural voice commands.
- Converts speech into text using AI-powered speech recognition.
- Uses LLM-based intent recognition and entity extraction to interpret merchant instructions.
- Supports voice-driven billing and customer Khata operations.
- Provides a structured workflow for reviewing and confirming requested actions.

### 3.2 Smart Billing and Inventory Management
- Facilitates digital invoice generation.
- Retrieves product details and prices from stored inventory.
- Supports custom items for products not available in the inventory.
- Maintains customer-wise billing records.
- Updates inventory quantities following bill confirmation.

### 3.3 Customer Khata Management
- Maintains customer profiles and outstanding balances.
- Records credit transactions and payments.
- Provides customer-wise transaction history.
- Digitises traditional ledger-based bookkeeping.

### 3.4 Payment Intelligence
- Maintains payment records associated with invoices.
- Tracks paid, unpaid, and partially paid bills.
- Provides visibility into outstanding customer balances.
- Supports organised payment record management.

### 3.5 Business Insights
- Provides a consolidated view of business activity.
- Displays relevant sales, payment, customer, and inventory information.
- Helps merchants monitor outstanding dues and stock levels.
- Supports informed day-to-day business decisions.

## 4. Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React.js, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| AI / LLM | Groq API, Llama 3.3 70B |
| Speech Recognition | Sarvam AI |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth |
| API Communication | REST APIs |
| Frontend Deployment | Vercel |
| Backend Deployment | Render |
| Version Control | Git, GitHub |

## 5. System Architecture

VyapaarAI follows a client-server architecture with an AI processing layer.

1. **User Interaction:** Merchants interact with the React-based frontend through voice or manual inputs.
2. **Speech Processing:** Sarvam AI converts voice input into text.
3. **Intent Understanding:** Groq LLM processes the input to identify the intended operation and extract relevant entities.
4. **Backend Execution:** FastAPI validates requests and executes the corresponding business logic.
5. **Data Management:** Supabase PostgreSQL stores merchant, customer, inventory, billing, and payment information.
6. **Result Presentation:** Processed information is returned to the frontend for review and display.

## 6. VyapaarAI V2 unified assistant\n\nThe V2 branch adds one text/voice assistant endpoint (`POST /agent`) for cross-module questions and guarded merchant changes, a tenant-scoped `/search` endpoint spanning products, customers, invoices, invoice items, payments and Khata, and an approval flow (`POST /agent/confirm`). Search combines BM25-style lexical ranking with optional SentenceTransformer embeddings (the first embedding request downloads `all-MiniLM-L6-v2`; lexical fallback remains available if the model cannot load). Exact balances, prices and stock are always returned from the database records. Mutations are previews until the merchant confirms.\n\nRun the migration in `database/v2_assistant_migration.sql` after `database/schema.sql`. The assistant supports customer payment recording, inventory additions/adjustments and customer creation. Payment records are merchant-entered, not Paytm-verified.\n\n## 7. Deployment

| Component | Platform |
|---|---|
| Frontend Hosting | Vercel |
| Backend Hosting | Render |
| Database Hosting | Supabase Cloud |
| Source Code Management | GitHub |

**Live Application:** https://vyapaar-ai-orcin.vercel.app/

## 8. Future Scope

### 7.1 Multilingual Voice Interaction
Extend voice-based functionality to support multiple Indian languages and regional dialects, including Hindi, Marathi, Gujarati, Tamil, and Bengali.

### 7.2 Payment Gateway Integration
Integrate authorised Paytm payment APIs and merchant payment services to enable payment verification, transaction reconciliation, and automated payment status updates.

### 7.3 Predictive Business Analytics
Introduce machine learning-based sales forecasting, inventory demand prediction, seasonal trend analysis, and intelligent restocking recommendations.

### 7.4 WhatsApp Business Integration
Enable invoice sharing, automated payment reminders, customer notifications, and merchant interactions through WhatsApp Business APIs.

### 7.5 Advanced Customer Intelligence
Develop customer purchase pattern analysis, credit behaviour insights, repeat-customer identification, and personalised business recommendations.

### 7.6 Multi-Store and Employee Management
Extend the platform to support multiple business locations, employee accounts, role-based access control, and centralised business monitoring.

### 7.7 Offline-First Functionality
Enable essential business operations during network interruptions, with secure data synchronisation when internet connectivity is restored.

### 7.8 Digital Invoicing and Compliance
Explore GST-compliant invoicing, expense categorisation, and integration with relevant digital business ecosystems.

## 9. Project Vision

VyapaarAI aims to make intelligent business management accessible to local merchants by combining conversational AI with practical business tools. The long-term objective is to evolve into a comprehensive digital business assistant that simplifies operations, improves financial visibility, and supports the growth of small businesses.

## 10. Team

**Team Name:** Digital Dukaan

- Vaishnavi Patil
- Anshul Manerkar

---

**Live Demo:** https://vyapaar-ai-orcin.vercel.app/  
**Source Code:** https://github.com/v-ai-sh-navi/VyapaarAI
