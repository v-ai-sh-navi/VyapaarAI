# Paytm VyapaarAI 🚀
### Your AI-Powered Business Assistant for Smarter Merchant Management

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Visit%20VyapaarAI-blue?style=for-the-badge)](https://vyapaar-ai-orcin.vercel.app/)

## 🌐 Live Application
**Try VyapaarAI:** https://vyapaar-ai-orcin.vercel.app/

## 📌 Overview
Paytm VyapaarAI is an AI-powered business management assistant designed to simplify everyday operations for small merchants and local businesses. It combines voice-based interaction, intelligent payment management, billing, and customer credit tracking into a unified platform.

The goal is to make business management more accessible, efficient, and intuitive through conversational AI.

## ✨ Key Features

### 1. 🎙️ Voice Business Manager
- Interact with the platform using natural voice commands.
- Convert speech into text using Sarvam AI.
- Understand merchant requests using an LLM.
- Support voice-driven billing and Khata operations.

### 2. 🧾 Smart Billing & Inventory
- Create and manage customer bills.
- Match products with stored inventory and pricing.
- Support custom bill items.
- Track inventory and stock levels.

### 3. 📒 Digital Khata
- Maintain customer-wise outstanding balances.
- Record credit entries and payments.
- Track customer transaction history.

### 4. 📊 Payment Intelligence & Business Insights
- Track recorded payments and outstanding amounts.
- View business summaries and payment information.
- Support better day-to-day business decisions.

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React.js, Vite, JavaScript, CSS |
| Backend | Python, FastAPI |
| AI / LLM | Groq API, Llama 3.3 70B |
| Speech Recognition | Sarvam AI |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth |
| APIs | REST APIs |
| Cloud Deployment | Vercel, Render |
| Version Control | Git, GitHub |

## 🏗️ Architecture

```text
Merchant
   |
   v
React + Vite Frontend
   |
   +---- Voice Input
   |        |
   |        v
   |     Sarvam AI
   |   Speech-to-Text
   |        |
   |        v
   |     Groq LLM
   |   Intent & Entity Extraction
   |
   v
FastAPI Backend
   |
   v
Supabase PostgreSQL
   |
   v
Billing | Inventory | Khata | Insights
```

## 🚀 Deployment

- **Frontend:** Vercel
- **Backend:** Render
- **Database:** Supabase

**Live Demo:** https://vyapaar-ai-orcin.vercel.app/

## 🔮 Future Scope

- **Paytm Payment Integration:** Integrate authorised Paytm payment APIs to enable transaction reconciliation and payment status verification.
- **Multilingual Voice Support:** Expand voice interaction to support multiple Indian languages and regional dialects.
- **Advanced Business Analytics:** Introduce sales forecasting, demand prediction, customer behaviour analysis, and inventory recommendations.
- **WhatsApp Integration:** Enable merchants to share invoices, payment reminders, and customer updates through WhatsApp.
- **AI Business Recommendations:** Generate personalised suggestions based on sales trends, cash flow, inventory, and customer credit patterns.
- **Offline-First Capabilities:** Support essential billing and transaction recording during internet connectivity interruptions, with secure synchronisation when connectivity returns.
- **GST & Digital Invoicing:** Explore GST-compliant invoicing and integration with relevant digital business ecosystems.

## 👥 Team

**Team Digital Dukaan**

- Vaishnavi Patil
- Anshul Manerkar

## 🎯 Vision

To empower India's small merchants with accessible AI-powered tools that simplify business operations, improve financial visibility, and support sustainable business growth.

---

*Built with ❤️ for smarter and more inclusive digital commerce.*
