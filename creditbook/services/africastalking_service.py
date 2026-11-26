import logging
from django.conf import settings
from ..models import SMSNotification, Customer, CreditRecord, PaymentRecord, Shop
from ..utils import format_currency

logger = logging.getLogger(__name__)


class AfricasTalkingService:
    def __init__(self):
        self.username = getattr(settings, 'AT_USERNAME', 'sandbox')
        self.api_key = getattr(settings, 'AT_API_KEY', '')
        self.sender_id = getattr(settings, 'AT_SENDER_ID', 'CreditBook')
        self.is_configured = bool(self.api_key and self.api_key != 'your_africastalking_api_key_here')
        
        self.sms_client = None
        if self.is_configured:
            try:
                import africastalking
                africastalking.initialize(self.username, self.api_key)
                self.sms_client = africastalking.SMS
            except Exception as e:
                logger.warning(f"Could not initialize Africa's Talking SDK: {e}")

    def send_sms(self, recipient: str, message: str, notification_type: str = 'REMINDER') -> dict:
        """
        Sends an SMS via Africa's Talking or logs it in simulated mode.
        """
        # If not live configured, simulate delivery safely
        if not self.is_configured or not self.sms_client:
            log_entry = SMSNotification.objects.create(
                recipient=recipient,
                message=message,
                notification_type=notification_type,
                status='SIMULATED',
                provider_response='Simulated local mode (AT credentials placeholder or unconfigured).'
            )
            logger.info(f"[SIMULATED SMS] To: {recipient} | Message: {message}")
            return {
                'success': True,
                'status': 'SIMULATED',
                'message': message,
                'recipient': recipient,
                'log_id': log_entry.id
            }

        try:
            # Africa's Talking accepts a list of recipients
            kwargs = {
                'message': message,
                'recipients': [recipient]
            }
            if self.sender_id and self.sender_id != 'CreditBook' and self.username != 'sandbox':
                kwargs['sender_id'] = self.sender_id

            response = self.sms_client.send(**kwargs)
            
            status = 'SENT'
            resp_str = str(response)
            
            # Check response details
            recipients_data = response.get('SMSMessageData', {}).get('Recipients', [])
            if recipients_data:
                first = recipients_data[0]
                if first.get('status') not in ['Success', 'Pending']:
                    status = 'FAILED'

            log_entry = SMSNotification.objects.create(
                recipient=recipient,
                message=message,
                notification_type=notification_type,
                status=status,
                provider_response=resp_str
            )
            return {
                'success': status == 'SENT',
                'status': status,
                'response': response,
                'log_id': log_entry.id
            }
        except Exception as e:
            logger.error(f"Africa's Talking SMS failed: {e}")
            log_entry = SMSNotification.objects.create(
                recipient=recipient,
                message=message,
                notification_type=notification_type,
                status='FAILED',
                provider_response=str(e)
            )
            return {
                'success': False,
                'status': 'FAILED',
                'error': str(e),
                'log_id': log_entry.id
            }

    def notify_credit_recorded(self, customer: Customer, credit: CreditRecord, shop: Shop):
        """
        Triggered when a shop owner records a new credit sale.
        """
        msg = (
            f"Hello {customer.name}, a credit of {format_currency(credit.principal_amount)} "
            f"for ({credit.items_description}) was recorded at {shop.name}, {shop.location}. "
            f"Your current total balance is {format_currency(customer.current_balance)}. "
            f"Thank you!"
        )
        return self.send_sms(customer.phone_number, msg, notification_type='CREDIT_ALERT')

    def notify_payment_received(self, customer: Customer, payment: PaymentRecord, shop: Shop):
        """
        Triggered when a payment is recorded.
        """
        msg = (
            f"Payment Received! Hello {customer.name}, {format_currency(payment.amount)} was received by "
            f"{shop.name}. Remaining balance: {format_currency(customer.current_balance)}. "
            f"Thank you for your business!"
        )
        return self.send_sms(customer.phone_number, msg, notification_type='PAYMENT_RECEIPT')

    def send_payment_reminder(self, customer: Customer, shop: Shop):
        """
        Polite, culturally respectful payment reminder.
        Directly addresses Madam Paulina's need to remind customers without spoiling relations.
        """
        balance = customer.current_balance
        if balance <= 0:
            return None

        msg = (
            f"Warm greetings {customer.name}. Polite reminder from {shop.owner_name} ({shop.name}, {shop.location}): "
            f"Your outstanding credit is {format_currency(balance)}. "
            f"Kindly pay via MoMo to {shop.momo_number} ({shop.momo_name}). Thank you!"
        )
        return self.send_sms(customer.phone_number, msg, notification_type='REMINDER')

    def send_customer_statement(self, customer: Customer, shop: Shop):
        """
        Sends account summary to the customer via SMS.
        """
        balance = customer.current_balance
        recent_credits = customer.credits.exclude(status='PAID').order_by('-created_at')[:3]
        item_list = ", ".join([f"{c.items_description} ({format_currency(c.balance)})" for c in recent_credits])
        
        msg = (
            f"Statement from {shop.name}:\n"
            f"Total Outstanding: {format_currency(balance)}.\n"
            f"Unpaid items: {item_list if item_list else 'None'}.\n"
            f"MoMo payment: {shop.momo_number} ({shop.momo_name})."
        )
        return self.send_sms(customer.phone_number, msg, notification_type='STATEMENT')

