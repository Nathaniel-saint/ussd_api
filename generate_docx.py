import os
import zipfile
from xml.sax.saxutils import escape

def create_docx(output_path: str):
    """
    Generates a clean, well-formatted Microsoft Word (.docx) document using
    standard OpenXML structure (no external dependencies required).
    """

    content_types_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
    <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
    <Default Extension="xml" ContentType="application/xml"/>
    <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
    <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>"""

    rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

    word_rels_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
    <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

    styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
    <w:docDefaults>
        <w:rPrDefault>
            <w:rPr>
                <w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>
                <w:sz w:val="22"/>
                <w:szCs w:val="22"/>
                <w:color w:val="1F2937"/>
            </w:rPr>
        </w:rPrDefault>
        <w:pPrDefault>
            <w:pPr>
                <w:spacing w:after="120" w:line="276" w:lineRule="auto"/>
            </w:pPr>
        </w:pPrDefault>
    </w:docDefaults>
    <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
        <w:name w:val="Normal"/>
        <w:qFormat/>
    </w:style>
    <w:style w:type="paragraph" w:styleId="Title">
        <w:name w:val="Title"/>
        <w:basedOn w:val="Normal"/>
        <w:qFormat/>
        <w:pPr>
            <w:spacing w:before="240" w:after="120"/>
            <w:jc w:val="center"/>
        </w:pPr>
        <w:rPr>
            <w:b/>
            <w:color w:val="0F172A"/>
            <w:sz w:val="52"/>
            <w:szCs w:val="52"/>
        </w:rPr>
    </w:style>
    <w:style w:type="paragraph" w:styleId="Subtitle">
        <w:name w:val="Subtitle"/>
        <w:basedOn w:val="Normal"/>
        <w:qFormat/>
        <w:pPr>
            <w:spacing w:after="360"/>
            <w:jc w:val="center"/>
        </w:pPr>
        <w:rPr>
            <w:i/>
            <w:color w:val="475569"/>
            <w:sz w:val="28"/>
            <w:szCs w:val="28"/>
        </w:rPr>
    </w:style>
    <w:style w:type="paragraph" w:styleId="Heading1">
        <w:name w:val="heading 1"/>
        <w:basedOn w:val="Normal"/>
        <w:qFormat/>
        <w:pPr>
            <w:keepNext/>
            <w:spacing w:before="360" w:after="140"/>
            <w:pBdr>
                <w:bottom w:val="single" w:sz="8" w:space="4" w:color="2563EB"/>
            </w:pBdr>
        </w:pPr>
        <w:rPr>
            <w:b/>
            <w:color w:val="1E3A8A"/>
            <w:sz w:val="34"/>
            <w:szCs w:val="34"/>
        </w:rPr>
    </w:style>
    <w:style w:type="paragraph" w:styleId="Heading2">
        <w:name w:val="heading 2"/>
        <w:basedOn w:val="Normal"/>
        <w:qFormat/>
        <w:pPr>
            <w:keepNext/>
            <w:spacing w:before="260" w:after="100"/>
        </w:pPr>
        <w:rPr>
            <w:b/>
            <w:color w:val="1D4ED8"/>
            <w:sz w:val="28"/>
            <w:szCs w:val="28"/>
        </w:rPr>
    </w:style>
    <w:style w:type="paragraph" w:styleId="Heading3">
        <w:name w:val="heading 3"/>
        <w:basedOn w:val="Normal"/>
        <w:qFormat/>
        <w:pPr>
            <w:keepNext/>
            <w:spacing w:before="200" w:after="80"/>
        </w:pPr>
        <w:rPr>
            <w:b/>
            <w:color w:val="0F172A"/>
            <w:sz w:val="24"/>
            <w:szCs w:val="24"/>
        </w:rPr>
    </w:style>
    <w:style w:type="paragraph" w:styleId="CodeBlock">
        <w:name w:val="CodeBlock"/>
        <w:basedOn w:val="Normal"/>
        <w:pPr>
            <w:spacing w:before="60" w:after="60" w:line="240" w:lineRule="auto"/>
            <w:ind w:left="360" w:right="360"/>
            <w:shd w:val="clear" w:color="auto" w:fill="F1F5F9"/>
        </w:pPr>
        <w:rPr>
            <w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>
            <w:sz w:val="19"/>
            <w:szCs w:val="19"/>
            <w:color w:val="0F172A"/>
        </w:rPr>
    </w:style>
</w:styles>"""

    body_elements = []

    def add_p(text="", style="Normal", bold=False, italic=False, align=None):
        pPr = f'<w:pStyle w:val="{style}"/>'
        if align:
            pPr += f'<w:jc w:val="{align}"/>'
        rPr = ""
        if bold:
            rPr += "<w:b/>"
        if italic:
            rPr += "<w:i/>"
        rPr_block = f"<w:rPr>{rPr}</w:rPr>" if rPr else ""
        body_elements.append(
            f'<w:p><w:pPr>{pPr}</w:pPr><w:r>{rPr_block}<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'
        )

    def add_labeled_p(label: str, text: str, bullet=False):
        prefix = "• " if bullet else ""
        ind = '<w:ind w:left="360"/>' if bullet else ""
        body_elements.append(
            f'<w:p><w:pPr><w:pStyle w:val="Normal"/>{ind}</w:pPr>'
            f'<w:r><w:rPr><w:b/></w:rPr><w:t xml:space="preserve">{escape(prefix + label)}</w:t></w:r>'
            f'<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'
            f'</w:p>'
        )

    def add_bullet(text: str):
        body_elements.append(
            f'<w:p><w:pPr><w:pStyle w:val="Normal"/><w:ind w:left="360"/></w:pPr>'
            f'<w:r><w:t xml:space="preserve">{escape("• " + text)}</w:t></w:r></w:p>'
        )

    def add_code_block(lines: list):
        for line in lines:
            body_elements.append(
                f'<w:p><w:pPr><w:pStyle w:val="CodeBlock"/></w:pPr>'
                f'<w:r><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>'
            )

    def add_table(headers: list, rows: list):
        tbl_xml = [
            '<w:tbl>',
            '<w:tblPr>',
            '<w:tblW w:w="5000" w:type="pct"/>',
            '<w:tblBorders>',
            '<w:top w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>',
            '<w:left w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>',
            '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>',
            '<w:right w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>',
            '<w:insideH w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>',
            '<w:insideV w:val="single" w:sz="6" w:space="0" w:color="CBD5E1"/>',
            '</w:tblBorders>',
            '</w:tblPr>',
        ]
        # Header Row
        tbl_xml.append('<w:tr>')
        for h in headers:
            tbl_xml.append(
                '<w:tc><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="1E3A8A"/>'
                '<w:tcMar><w:top w:w="100" w:type="dxa"/><w:bottom w:w="100" w:type="dxa"/>'
                '<w:left w:w="140" w:type="dxa"/><w:right w:w="140" w:type="dxa"/></w:tcMar></w:tcPr>'
                f'<w:p><w:r><w:rPr><w:b/><w:color w:val="FFFFFF"/></w:rPr><w:t xml:space="preserve">{escape(h)}</w:t></w:r></w:p></w:tc>'
            )
        tbl_xml.append('</w:tr>')

        # Data Rows
        for idx, r in enumerate(rows):
            fill = "F8FAFC" if idx % 2 == 1 else "FFFFFF"
            tbl_xml.append('<w:tr>')
            for idx_c, cell in enumerate(r):
                bold_tag = "<w:b/>" if idx_c == 0 else ""
                tbl_xml.append(
                    f'<w:tc><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
                    '<w:tcMar><w:top w:w="80" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/>'
                    '<w:left w:w="140" w:type="dxa"/><w:right w:w="140" w:type="dxa"/></w:tcMar></w:tcPr>'
                    f'<w:p><w:r><w:rPr>{bold_tag}</w:rPr><w:t xml:space="preserve">{escape(str(cell))}</w:t></w:r></w:p></w:tc>'
                )
            tbl_xml.append('</w:tr>')

        tbl_xml.append('</w:tbl>')
        body_elements.append("".join(tbl_xml))
        add_p("")

    # =========================================================================
    # DOCUMENT CONTENT
    # =========================================================================

    # Title Section
    add_p("PAYFORWARD CHALLENGE: TECHNICAL & PROJECT DOCUMENTATION", style="Title")
    add_p("Credit Book — USSD & SMS Credit Management System for Community Provision Stores", style="Subtitle")

    add_table(
        ["Project Attribute", "Details"],
        [
            ["Application Name", "Credit Book (USSD & SMS Credit Ledger)"],
            ["Community & Location", "Manya Block Factory, Manya, Ghana"],
            ["Primary Contact / Store Owner", "Madam Paulina Dede Atteh (+233-542-898-745)"],
            ["Language & Field Translation", "Krobo (Translated by Ama Serwaa Akoto during 27/10/26 interviews)"],
            ["Technology Stack", "Python 3.14, Django 6.1, Django REST Framework (DRF), Africa's Talking SDK"],
            ["Payment Channel", "Cash & Mobile Money (MoMo: 0542898745 - Paulina Dede Atteh)"],
        ]
    )

    # 1. Executive Summary & Community Context
    add_p("1. Executive Summary & Community Research", style="Heading1")
    add_p(
        "Credit Book is a basic phone application accessible via USSD and SMS designed to solve unrecorded credit "
        "and delayed debt repayment challenges faced by small provision store owners in Manya, Ghana. The project "
        "was developed following face-to-face community interviews with our contact person, Madam Paulina Dede Atteh, "
        "at Manya Block Factory, alongside eight shop owners, five credit customers, and one wholesale supplier."
    )

    add_p("1.1 Key Field Findings from Madam Paulina's Store", style="Heading2")
    add_labeled_p("Reliance on Paper & Memory: ", "Shop owners extend credit to trusted community customers to maintain good social relationships. Records are kept in physical notebooks or relied upon by memory.", bullet=True)
    add_labeled_p("Delayed Repayments & Cashflow Strain: ", "Customers occasionally delay payment due to financial constraints. When payments are late, Madam Paulina cannot replenish her stock, pay suppliers on time, or cover operational bills.", bullet=True)
    add_labeled_p("Social Friction in Debt Recovery: ", "Asking customers repeatedly for money is stressful ('not easy') and risks damaging long-standing customer relationships.", bullet=True)
    add_labeled_p("Mobile Phone & MoMo Adoption: ", "Both store owners and customers actively use basic mobile phones and Mobile Money (MoMo) for daily transactions.", bullet=True)

    # 2. Project Team & Roles
    add_p("2. Project Team & Responsibilities", style="Heading1")
    add_table(
        ["Team Member", "Role", "Core Responsibilities"],
        [
            [
                "Louis Kwesi Gyan Simpson",
                "Team Lead",
                "Maintains project schedule, provides weekly updates, leads presentations, and edits the final presentation."
            ],
            [
                "Nathaniel Addae Marfo",
                "Product & Prototype Lead",
                "Develops and tests the USSD/DRF prototype, estimates gateway costs and fees, and develops the business model."
            ],
            [
                "Julius McKeown Ofori",
                "Community & Research Lead",
                "Maintains communication with Madam Paulina, organizes and conducts field interviews, and documents research notes."
            ],
        ]
    )

    # 3. System Architecture & Technical Design
    add_p("3. System Architecture & Technology Stack", style="Heading1")
    add_p(
        "The Credit Book prototype is architected as a modular web service combining a stateful USSD session engine, "
        "an automated SMS notification service, and a RESTful API powered by Django REST Framework."
    )
    add_labeled_p("Django & Django REST Framework (DRF): ", "Provides the data models, FIFO payment reconciliation engine, webhook endpoints for Africa's Talking, and REST APIs for web/mobile reporting.", bullet=True)
    add_labeled_p("Africa's Talking (AT) USSD Gateway: ", "Processes real-time mobile USSD sessions (*384*745#) over HTTP POST requests using CON (continue) and END (terminate) plain-text responses.", bullet=True)
    add_labeled_p("Africa's Talking SMS Service: ", "Dispatches instant credit receipts, payment confirmations, account statements, and culturally polite payment reminders with MoMo instructions.", bullet=True)
    add_labeled_p("Interactive CLI Simulator: ", "Includes an offline terminal USSD simulator (simulator.py) enabling live demonstrations and testing without requiring cellular network coverage.", bullet=True)

    add_p("3.1 Workspace Directory Structure", style="Heading2")
    add_code_block([
        "ussd/",
        "├── .env                        # Environment variables & Africa's Talking config",
        "├── manage.py                   # Django CLI entry point",
        "├── simulator.py                # Interactive terminal USSD phone simulator",
        "├── README.md                   # Quickstart & setup guide",
        "├── config/                     # Project configuration (settings.py, urls.py)",
        "└── creditbook/                 # Core application module",
        "    ├── models.py               # Shop, Customer, CreditRecord, PaymentRecord, SMSNotification",
        "    ├── serializers.py          # DRF serializers & validation",
        "    ├── views.py                # USSD Callback View, CRUD ViewSets, Summary & Reminder APIs",
        "    ├── urls.py                 # API routing",
        "    ├── utils.py                # Ghana E.164 phone normalization (+233) & GHS currency formatter",
        "    ├── tests.py                # Automated unit & integration test suite (9 tests)",
        "    ├── management/commands/",
        "    │   └── seed_data.py        # Populates Madam Paulina's store & Manya sample customers",
        "    └── services/",
        "        ├── ussd_engine.py      # Role-based USSD menu state machine",
        "        └── africastalking_service.py # SMS dispatch & local simulation fallback"
    ])

    # 4. Data Models & FIFO Ledger Logic
    add_p("4. Database Schema & FIFO Accounting Logic", style="Heading1")
    add_table(
        ["Model Name", "Key Attributes", "Description"],
        [
            [
                "Shop",
                "name, owner_name, phone_number, momo_number, momo_name, location",
                "Represents Madam Paulina's store at Manya Block Factory and computes real-time store-wide credit aggregates."
            ],
            [
                "Customer",
                "shop, name, phone_number, notes, current_balance",
                "Stores trusted community buyers. Normalizes phone numbers to +233 format automatically."
            ],
            [
                "CreditRecord",
                "shop, customer, principal_amount, balance, items_description, status",
                "Tracks individual credit sales (e.g., Rice, Sugar, Mackerel) and their remaining unpaid balances (PENDING, PARTIAL, PAID)."
            ],
            [
                "PaymentRecord",
                "shop, customer, amount, payment_method (CASH/MOMO), reference",
                "Records repayments and triggers automatic FIFO deduction across the customer's oldest unpaid CreditRecords."
            ],
            [
                "SMSNotification",
                "recipient, message, notification_type, status, provider_response",
                "Audit log of all SMS alerts sent (CREDIT_ALERT, PAYMENT_RECEIPT, REMINDER, STATEMENT)."
            ],
        ]
    )

    add_p("4.1 FIFO (First-In, First-Out) Payment Allocation", style="Heading2")
    add_p(
        "Customers frequently make partial payments rather than clearing their entire debt at once. When Madam Paulina "
        "records a payment via USSD or API, the Customer.record_payment() method wraps the transaction atomically and "
        "iterates through the customer's unpaid CreditRecords from oldest to newest:"
    )
    add_bullet("If the payment covers an entire credit entry, that entry's balance becomes GHS 0.00 and its status updates to PAID.")
    add_bullet("If the remaining payment only covers part of a credit entry, the balance is reduced accordingly and its status updates to PARTIAL.")
    add_bullet("An automated SMS payment receipt is immediately sent to the customer showing the amount paid and their new remaining balance.")

    # 5. USSD Menu Flows
    add_p("5. USSD Menu Flows & User Experience", style="Heading1")
    add_p(
        "The USSD Engine automatically identifies the caller based on their mobile phone number (phoneNumber parameter "
        "from Africa's Talking) and routes them to the appropriate interface."
    )

    add_p("5.1 Store Owner Menu (Madam Paulina: +233542898745)", style="Heading2")
    add_code_block([
        "CON Welcome Madam Paulina Dede Atteh (Paulina Store)",
        "1. Record New Credit",
        "2. Record Payment",
        "3. View Debtors (List)",
        "4. Send Payment Reminder",
        "5. Shop Summary / Cashflow"
    ])

    add_labeled_p("Option 1 — Record New Credit: ", "Prompts for the customer's phone number. If the customer is already registered, displays their name and current debt; if new, prompts for their name. Next, prompts for the credit amount (GHS) and item description (e.g., '5kg Rice, Oil'), shows a confirmation screen, saves the credit, and sends an SMS receipt to the customer.", bullet=True)
    add_labeled_p("Option 2 — Record Payment: ", "Prompts for the customer's phone number, displays their current outstanding debt, accepts the amount paid, asks whether paid via Cash (1) or MoMo (2), updates the ledger via FIFO, and dispatches an SMS payment confirmation.", bullet=True)
    add_labeled_p("Option 3 — View Debtors (List): ", "Displays the top active debtors with their individual balances and the total outstanding credit owed to the shop.", bullet=True)
    add_labeled_p("Option 4 — Send Payment Reminder: ", "Allows Madam Paulina to send a polite, relationship-preserving SMS reminder either to all active debtors at once (Option 1) or to a specific customer (Option 2) containing her MoMo number (0542898745).", bullet=True)
    add_labeled_p("Option 5 — Shop Summary / Cashflow: ", "Displays active debtor count, total outstanding credit stuck outside, total payments collected, and total all-time credit granted.", bullet=True)

    add_p("5.2 Customer Self-Service Menu (When a Customer Dials *384*745#)", style="Heading2")
    add_code_block([
        "CON Welcome Kwame Mensah to Paulina Store Portal",
        "1. Check My Balance",
        "2. How to Pay (MoMo Info)",
        "3. Request Statement via SMS"
    ])
    add_labeled_p("Option 1 — Check My Balance: ", "Displays the customer's exact outstanding balance, most recent credit items, and MoMo payment number.", bullet=True)
    add_labeled_p("Option 2 — How to Pay (MoMo Info): ", "Displays Madam Paulina's Mobile Money details (0542898745 - Paulina Dede Atteh) and reference instructions.", bullet=True)
    add_labeled_p("Option 3 — Request Statement via SMS: ", "Sends a full summary of unpaid items and balances to the customer's phone via SMS.", bullet=True)

    add_p("5.3 Polite SMS Reminder Template", style="Heading2")
    add_p(
        "To address Madam Paulina's concern about preserving customer relationships while recovering late debts, "
        "the automated reminder uses a warm, respectful tone:"
    )
    add_code_block([
        "\"Warm greetings Kwame Mensah. Polite reminder from Madam Paulina Dede Atteh",
        "(Paulina Store, Manya Block Factory): Your outstanding credit is GHS 65.00.",
        "Kindly pay via MoMo to 0542898745 (Paulina Dede Atteh). Thank you!\""
    ])

    # 6. DRF REST API Reference
    add_p("6. Django REST Framework (DRF) API Endpoints", style="Heading1")
    add_table(
        ["HTTP Method", "Endpoint Path", "Purpose & Description"],
        [
            ["POST / GET", "/api/ussd/ or /ussd/", "Africa's Talking USSD webhook callback (accepts sessionId, serviceCode, phoneNumber, text)."],
            ["GET", "/api/summary/", "Returns store financial analytics, total outstanding credit, collected payments, and recovery rate %."],
            ["POST", "/api/reminders/trigger/", "Triggers SMS payment reminders to all active debtors or a specific customer_id."],
            ["GET / POST", "/api/shops/", "List, create, or update shop profiles."],
            ["GET / POST", "/api/customers/", "List or register customers (supports filtering by ?has_debt=true)."],
            ["GET / POST", "/api/credits/", "List or record credit transactions (automatically sends SMS alert on creation)."],
            ["GET / POST", "/api/payments/", "List or record customer repayments (executes FIFO balance deduction & SMS receipt)."],
            ["GET", "/api/sms-logs/", "Read-only audit log of all sent and simulated SMS notifications."],
        ]
    )

    # 7. Setup, Testing & Deployment Guide
    add_p("7. Installation, Testing & Operation Guide", style="Heading1")
    add_p("All commands run inside the pre-configured virtual environment (.venv) in the project workspace:")
    add_code_block([
        "# 1. Activate the virtual environment",
        ".venv\\Scripts\\activate",
        "",
        "# 2. Run database migrations",
        "python manage.py migrate",
        "",
        "# 3. Seed Madam Paulina's store and sample Manya customer records",
        "python manage.py seed_data",
        "",
        "# 4. Run the automated test suite (9 unit & API tests)",
        "python manage.py test",
        "",
        "# 5. Launch the interactive USSD phone simulator in the terminal",
        "python simulator.py",
        "",
        "# 6. Start the Django development server",
        "python manage.py runserver"
    ])

    # 8. Reflections & AI-Use Statement
    add_p("8. Team Reflections & AI-Use Statement", style="Heading1")
    add_labeled_p("Louis Kwesi Gyan Simpson: ", "Realized that managing credit sales in a community store requires balancing customer trust with steady cash flow to replenish inventory and cover store operations.")
    add_labeled_p("Nathaniel Addae Marfo: ", "Observed how vital credit sales are for customers without immediate cash on hand, and how structured tools can help a business balance customer empathy with financial sustainability.")
    add_labeled_p("Julius McKeown Ofori: ", "Learned firsthand the day-to-day difficulties small shop owners face when tracking payments manually, and how reliable record-keeping transforms small enterprise credit management.")
    add_p("")
    add_labeled_p("AI-Use Statement: ", "AI tools were used to assist in structuring our proposal, interview guide, and software prototype implementation. All community data, interview findings, and store observations originate strictly from real conversations with Madam Paulina Dede Atteh and community members in Manya.")

    # Assemble full document.xml
    body_xml = "\n".join(body_elements)
    document_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
    <w:body>
        {body_xml}
        <w:sectPr>
            <w:pgSz w:w="12240" w:h="15840"/>
            <w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>
        </w:sectPr>
    </w:body>
</w:document>"""

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as docx_zip:
        docx_zip.writestr("[Content_Types].xml", content_types_xml)
        docx_zip.writestr("_rels/.rels", rels_xml)
        docx_zip.writestr("word/_rels/document.xml.rels", word_rels_xml)
        docx_zip.writestr("word/styles.xml", styles_xml)
        docx_zip.writestr("word/document.xml", document_xml)

    print(f"Successfully created Word documentation at: {output_path}")

if __name__ == "__main__":
    target_desktop = r"C:\Users\nmarf\OneDrive - JayTech\Desktop\documentation.docx"
    local_copy = os.path.join(os.path.dirname(os.path.abspath(__file__)), "documentation.docx")
    create_docx(local_copy)
    try:
        create_docx(target_desktop)
    except PermissionError as e:
        print(f"Note: Desktop path requires outside-sandbox copy: {e}")
