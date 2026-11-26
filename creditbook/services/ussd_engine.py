from decimal import Decimal
import logging
from ..models import Shop, Customer, CreditRecord, PaymentRecord
from ..utils import normalize_phone_number, format_currency
from .africastalking_service import AfricasTalkingService

logger = logging.getLogger(__name__)


class USSDEngine:
    def __init__(self):
        self.sms_service = AfricasTalkingService()

    def handle_request(self, session_id: str, service_code: str, phone_number: str, text: str) -> str:
        """
        Main entry point for Africa's Talking USSD requests.
        Returns a string starting with either 'CON ' or 'END '.
        """
        normalized_phone = normalize_phone_number(phone_number)
        inputs = [p.strip() for p in text.split('*')] if text else []
        
        # Determine caller role: Store Owner, Customer, or Guest
        shop = Shop.objects.filter(phone_number=normalized_phone).first()
        if shop:
            return self._handle_store_owner(shop, inputs)
            
        customer = Customer.objects.filter(phone_number=normalized_phone).first()
        if customer:
            return self._handle_customer(customer, inputs)
            
        return self._handle_guest(inputs)

    # =========================================================================
    # STORE OWNER FLOW (Madam Paulina)
    # =========================================================================
    def _handle_store_owner(self, shop: Shop, inputs: list) -> str:
        if not inputs:
            return (
                f"CON Welcome {shop.owner_name} ({shop.name})\n"
                "1. Record New Credit\n"
                "2. Record Payment\n"
                "3. View Debtors (List)\n"
                "4. Send Payment Reminder\n"
                "5. Shop Summary / Cashflow"
            )

        option = inputs[0]

        if option == "1":
            return self._owner_record_credit(shop, inputs[1:])
        elif option == "2":
            return self._owner_record_payment(shop, inputs[1:])
        elif option == "3":
            return self._owner_view_debtors(shop)
        elif option == "4":
            return self._owner_send_reminders(shop, inputs[1:])
        elif option == "5":
            return self._owner_summary(shop)
        else:
            return "END Invalid option selected. Please try again."

    def _owner_record_credit(self, shop: Shop, args: list) -> str:
        # Step 1: Prompt for customer phone number
        if len(args) == 0:
            return "CON Enter Customer Phone (e.g. 054XXXXXXX):"

        cust_phone = normalize_phone_number(args[0])
        existing_cust = Customer.objects.filter(shop=shop, phone_number=cust_phone).first()

        if existing_cust:
            # Case A: Existing Customer
            # args[1]: amount
            # args[2]: items description
            # args[3]: confirmation (1 = yes, 2 = cancel)
            if len(args) == 1:
                return (
                    f"CON Customer: {existing_cust.name}\n"
                    f"Current Debt: {format_currency(existing_cust.current_balance)}\n"
                    "Enter Credit Amount (GHS):"
                )
            if len(args) == 2:
                try:
                    amount = Decimal(args[1])
                    if amount <= 0:
                        return "END Invalid amount. Must be greater than 0."
                except Exception:
                    return "END Invalid amount format. Enter numbers only."
                return "CON Enter Item(s) description (e.g. Rice, Soap, Sugar):"

            if len(args) == 3:
                amount = Decimal(args[1])
                items = args[2]
                return (
                    f"CON Confirm Credit:\n"
                    f"Customer: {existing_cust.name}\n"
                    f"Amount: {format_currency(amount)}\n"
                    f"Items: {items}\n"
                    "1. Confirm & Send SMS\n"
                    "2. Cancel"
                )

            if len(args) >= 4:
                confirm = args[3]
                if confirm == "1":
                    amount = Decimal(args[1])
                    items = args[2]
                    credit = CreditRecord.objects.create(
                        shop=shop,
                        customer=existing_cust,
                        principal_amount=amount,
                        balance=amount,
                        items_description=items
                    )
                    # Send SMS notification
                    self.sms_service.notify_credit_recorded(existing_cust, credit, shop)
                    return (
                        f"END Credit of {format_currency(amount)} recorded for {existing_cust.name}.\n"
                        f"New Total Balance: {format_currency(existing_cust.current_balance)}.\n"
                        "SMS receipt sent to customer."
                    )
                else:
                    return "END Credit entry cancelled."

        else:
            # Case B: New Customer
            # args[1]: customer name
            # args[2]: amount
            # args[3]: items description
            # args[4]: confirmation (1 = yes, 2 = cancel)
            if len(args) == 1:
                return f"CON New customer ({args[0]}).\nEnter Customer Name:"
            if len(args) == 2:
                return f"CON Customer: {args[1]}\nEnter Credit Amount (GHS):"
            if len(args) == 3:
                try:
                    amount = Decimal(args[2])
                    if amount <= 0:
                        return "END Invalid amount. Must be greater than 0."
                except Exception:
                    return "END Invalid amount format. Enter numbers only."
                return "CON Enter Item(s) description (e.g. Rice, Milk):"
            if len(args) == 4:
                name = args[1]
                amount = Decimal(args[2])
                items = args[3]
                return (
                    f"CON Confirm New Customer Credit:\n"
                    f"Name: {name}\n"
                    f"Phone: {args[0]}\n"
                    f"Amount: {format_currency(amount)}\n"
                    f"Items: {items}\n"
                    "1. Confirm & Send SMS\n"
                    "2. Cancel"
                )
            if len(args) >= 5:
                if args[4] == "1":
                    name = args[1]
                    amount = Decimal(args[2])
                    items = args[3]
                    cust = Customer.objects.create(
                        shop=shop,
                        name=name,
                        phone_number=cust_phone
                    )
                    credit = CreditRecord.objects.create(
                        shop=shop,
                        customer=cust,
                        principal_amount=amount,
                        balance=amount,
                        items_description=items
                    )
                    self.sms_service.notify_credit_recorded(cust, credit, shop)
                    return (
                        f"END Customer {cust.name} registered & Credit of {format_currency(amount)} recorded.\n"
                        "SMS receipt sent!"
                    )
                else:
                    return "END Credit registration cancelled."

    def _owner_record_payment(self, shop: Shop, args: list) -> str:
        if len(args) == 0:
            return "CON Enter Customer Phone (e.g. 054XXXXXXX):"

        cust_phone = normalize_phone_number(args[0])
        cust = Customer.objects.filter(shop=shop, phone_number=cust_phone).first()

        if not cust:
            return f"END Customer with phone {args[0]} not found in {shop.name}."

        balance = cust.current_balance
        if balance <= Decimal('0.00'):
            return f"END {cust.name} currently has no unpaid credit (Balance: GHS 0.00)."

        if len(args) == 1:
            return (
                f"CON Customer: {cust.name}\n"
                f"Outstanding Debt: {format_currency(balance)}\n"
                "Enter Amount Paid (GHS):"
            )

        if len(args) == 2:
            try:
                amount = Decimal(args[1])
                if amount <= 0:
                    return "END Invalid amount. Must be greater than 0."
            except Exception:
                return "END Invalid amount. Enter numbers only."

            new_balance = max(Decimal('0.00'), balance - amount)
            return (
                f"CON Confirm Payment:\n"
                f"Customer: {cust.name}\n"
                f"Amount Paid: {format_currency(amount)}\n"
                f"Remaining Balance: {format_currency(new_balance)}\n"
                "1. Confirm Cash\n"
                "2. Confirm MoMo\n"
                "3. Cancel"
            )

        if len(args) >= 3:
            choice = args[2]
            if choice in ["1", "2"]:
                method = "CASH" if choice == "1" else "MOMO"
                amount = Decimal(args[1])
                payment = cust.record_payment(amount=amount, payment_method=method)
                # Send SMS receipt
                self.sms_service.notify_payment_received(cust, payment, shop)
                return (
                    f"END Payment of {format_currency(amount)} ({method}) recorded for {cust.name}.\n"
                    f"New Balance: {format_currency(cust.current_balance)}.\n"
                    "SMS receipt sent."
                )
            else:
                return "END Payment cancelled."

    def _owner_view_debtors(self, shop: Shop) -> str:
        debtors = (
            Customer.objects.filter(shop=shop, credits__balance__gt=0)
            .distinct()
            .order_by('-credits__created_at')
        )

        if not debtors.exists():
            return "END Great news! There are currently no outstanding customer debts."

        lines = ["END Active Debtors:"]
        total_debt = Decimal('0.00')
        count = 0

        for cust in debtors[:5]:  # Limit top 5 to fit USSD screen length
            bal = cust.current_balance
            total_debt += bal
            count += 1
            lines.append(f"{count}. {cust.name}: {format_currency(bal)}")

        total_outstanding = shop.total_outstanding_credit
        lines.append(f"\nTotal Owed: {format_currency(total_outstanding)}")
        if debtors.count() > 5:
            lines.append(f"(+{debtors.count() - 5} more customers)")

        return "\n".join(lines)

    def _owner_send_reminders(self, shop: Shop, args: list) -> str:
        if len(args) == 0:
            debtors_count = shop.active_debtors_count
            return (
                f"CON Payment Reminders:\n"
                f"1. Send to All Debtors ({debtors_count})\n"
                "2. Send to One Customer"
            )

        choice = args[0]
        if choice == "1":
            debtors = Customer.objects.filter(shop=shop, credits__balance__gt=0).distinct()
            count = 0
            for d in debtors:
                self.sms_service.send_payment_reminder(d, shop)
                count += 1
            return f"END Polite payment reminders queued & sent to {count} customer(s)."

        elif choice == "2":
            if len(args) == 1:
                return "CON Enter Customer Phone Number:"
            cust_phone = normalize_phone_number(args[1])
            cust = Customer.objects.filter(shop=shop, phone_number=cust_phone).first()
            if not cust:
                return f"END Customer with number {args[1]} not found."
            if cust.current_balance <= 0:
                return f"END {cust.name} has no outstanding balance."

            self.sms_service.send_payment_reminder(cust, shop)
            return (
                f"END Polite reminder sent to {cust.name}.\n"
                f"Balance: {format_currency(cust.current_balance)}.\n"
                f"MoMo details included in SMS."
            )

        return "END Invalid choice."

    def _owner_summary(self, shop: Shop) -> str:
        outstanding = shop.total_outstanding_credit
        collected = shop.total_payments_collected
        total_credit = shop.total_credit_granted
        debtor_count = shop.active_debtors_count

        return (
            f"END {shop.name} Summary:\n"
            f"- Active Debtors: {debtor_count}\n"
            f"- Outstanding Credit: {format_currency(outstanding)}\n"
            f"- Payments Collected: {format_currency(collected)}\n"
            f"- Total Credit Given: {format_currency(total_credit)}"
        )

    # =========================================================================
    # CUSTOMER FLOW (When customer dials from their phone)
    # =========================================================================
    def _handle_customer(self, customer: Customer, inputs: list) -> str:
        shop = customer.shop
        if not inputs:
            return (
                f"CON Welcome {customer.name} to {shop.name} Portal\n"
                "1. Check My Balance\n"
                "2. How to Pay (MoMo Info)\n"
                "3. Request Statement via SMS"
            )

        choice = inputs[0]
        if choice == "1":
            balance = customer.current_balance
            recent = customer.credits.exclude(status='PAID').order_by('-created_at').first()
            item_info = f"\nLast item: {recent.items_description}" if recent else ""
            return (
                f"END Hello {customer.name}.\n"
                f"Outstanding Balance: {format_currency(balance)}.{item_info}\n"
                f"Pay via MoMo: {shop.momo_number} ({shop.momo_name})."
            )
        elif choice == "2":
            return (
                f"END MoMo Payment Instructions:\n"
                f"Shop: {shop.name} ({shop.location})\n"
                f"Recipient: {shop.momo_name}\n"
                f"MoMo Number: {shop.momo_number}\n"
                f"Reference: Use your Name or Phone number."
            )
        elif choice == "3":
            self.sms_service.send_customer_statement(customer, shop)
            return f"END A detailed statement has been sent to your phone ({customer.phone_number}) via SMS."
        else:
            return "END Invalid option selected."

    # =========================================================================
    # GUEST / PUBLIC FLOW (Unrecognized number)
    # =========================================================================
    def _handle_guest(self, inputs: list) -> str:
        shop = Shop.objects.first()
        shop_name = shop.name if shop else "Paulina Store"
        location = shop.location if shop else "Manya Block Factory"
        owner = shop.owner_name if shop else "Madam Paulina Dede Atteh"
        phone = shop.phone_number if shop else "+233542898745"

        if not inputs:
            return (
                f"CON Welcome to Credit Book ({location})\n"
                f"1. About {shop_name}\n"
                "2. Contact Shop Owner"
            )

        choice = inputs[0]
        if choice == "1":
            return (
                f"END {shop_name} provides community groceries and credit services at {location}."
            )
        elif choice == "2":
            return (
                f"END Owner: {owner}\n"
                f"Store Phone: {phone}\n"
                f"Location: {location}."
            )
        return "END Thank you for using Credit Book."

