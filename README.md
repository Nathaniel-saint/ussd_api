# PayForward Challenge: Credit Book (USSD & DRF)

**Credit Book** is a USSD and SMS-driven credit recording and debt recovery application built for community provision stores in Ghana. Designed for **Madam Paulina Dede Atteh** (store owner at **Manya Block Factory**, Phone: `+233-542-898-745`), this application addresses the critical challenge of late payments, unrecorded credit, and manual paper ledger stress.

Built with **Django REST Framework (DRF)** and integrated with **Africa's Talking (AT) USSD & SMS Gateway**.

---

## 🌟 Key Features

1. **Store Owner USSD Flow (Madam Paulina's Menu)**
   - **Record New Credit**: Records goods taken on credit with customer name, phone number, GHS amount, and items description. Automatically sends an SMS notification receipt to the customer.
   - **Record Payment**: Allows full or partial repayments via Cash or Mobile Money (MoMo). Automatically deducts credit using a **FIFO (First-In, First-Out)** ledger and sends an SMS receipt.
   - **View Debtors (Active List)**: Instantly lists community members with outstanding balances and the total store credit stuck outside.
   - **Send Payment Reminders**: Dispatches culturally respectful, polite SMS reminders to all active debtors or a specific customer with Madam Paulina's MoMo details (`0542898745`).
   - **Shop Cashflow Summary**: Real-time view of active debtors, total credit owed, all-time payments received, and total credit issued.

2. **Customer USSD Portal (Self-Service)**
   - If a customer dials the USSD code from their registered mobile phone:
     - **Check My Balance**: Shows their outstanding balance and latest items bought.
     - **How to Pay (MoMo Info)**: Shows Madam Paulina's MoMo number and name for easy repayment.
     - **Request Statement**: Triggers an itemized SMS statement to their phone.

3. **Africa's Talking (AT) Integration**
   - **USSD Callback Engine**: Handles the `sessionId`, `serviceCode`, `phoneNumber`, and `text` state machine returning `CON` and `END` responses.
   - **SMS Service**: Automatically alerts customers on credit recorded, payments received, polite reminders, and statements. Gracefully switches between Africa's Talking Live/Sandbox API and simulated dev logging.

4. **Django REST Framework (DRF) APIs**
   - Public USSD callback endpoint: `/api/ussd/` or `/ussd/`
   - Store Management: `/api/shops/`
   - Customer Management: `/api/customers/`
   - Credit Ledger: `/api/credits/`
   - Payment Ledger: `/api/payments/`
   - Analytics Summary: `/api/summary/`
   - Bulk Reminder Trigger: `/api/reminders/trigger/`
   - SMS Audit Logs: `/api/sms-logs/`

---

## 🚀 Quick Start Guide

### 1. Activate Virtual Environment
```bash
.venv\Scripts\activate
```

### 2. Environment Configuration (`.env`)
Copy `.env.example` to `.env` and set your credentials:
```env
AT_USERNAME=sandbox
AT_API_KEY=your_africastalking_api_key_here
AT_SENDER_ID=CreditBook
AT_ENVIRONMENT=sandbox

SHOP_NAME=Paulina Store
SHOP_OWNER=Madam Paulina Dede Atteh
SHOP_PHONE=+233542898745
SHOP_LOCATION=Manya Block Factory
SHOP_MOMO_NUMBER=0542898745
SHOP_MOMO_NAME=Paulina Dede Atteh
```

### 3. Apply Migrations & Seed Sample Data
```bash
python manage.py migrate
python manage.py seed_data
```

### 4. Run Automated Test Suite
```bash
python manage.py test
```

### 5. Test Interactively via Terminal USSD Simulator
No active telco or internet shortcode is required for testing! Run:
```bash
python simulator.py
```
Select persona:
- **1**: Store Owner (**Madam Paulina Dede Atteh**: `+233542898745`)
- **2**: Customer in Debt (**Kwame Mensah**: `+233541112233`)
- **3**: Customer with Partial Debt (**Kofi Annan**: `+233543334455`)
- **4**: Custom Phone Number

---

## 📡 Africa's Talking Setup & Configuration

1. Log into your [Africa's Talking Dashboard](https://account.africastalking.com/).
2. Under **USSD** > **Create Channel**:
   - Set Channel Shortcode (e.g., `*384*745#`).
   - Set Callback URL to:
     ```
     https://<your-ngrok-or-domain>/api/ussd/
     ```
3. Under **SMS**:
   - Generate your API key in **Settings > API Key**.
   - Put your API key in `.env` as `AT_API_KEY`.

---

## 👥 Project Team (PayForward Challenge)

| Name | Role |
| :--- | :--- |
| **Louis Kwesi Gyan Simpson** | Team Lead |
| **Nathaniel Addae Marfo** | Product and Prototype Lead |
| **Julius McKeown Ofori** | Community and Research Lead |

