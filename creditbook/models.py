from decimal import Decimal
from django.conf import settings
from django.db import models, transaction
from .utils import normalize_phone_number, format_currency


class Shop(models.Model):
    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='shop',
        null=True,
        blank=True,
        help_text="Authenticated shop owner user account"
    )
    name = models.CharField(max_length=150, default="Paulina Store")
    owner_name = models.CharField(max_length=150, default="Madam Paulina Dede Atteh")
    phone_number = models.CharField(max_length=30, unique=True, help_text="Store owner phone (e.g. +233542898745)")
    momo_number = models.CharField(max_length=30, default="0542898745")
    momo_name = models.CharField(max_length=150, default="Paulina Dede Atteh")
    location = models.CharField(max_length=200, default="Manya Block Factory")
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.phone_number = normalize_phone_number(self.phone_number)
        super().save(*args, **kwargs)

    @property
    def total_outstanding_credit(self) -> Decimal:
        """Total sum of remaining unpaid balances across all active credits."""
        total = self.credits.exclude(status='PAID').aggregate(models.Sum('balance'))['balance__sum']
        return total or Decimal('0.00')

    @property
    def total_credit_granted(self) -> Decimal:
        """Total principal amount of all credit ever extended."""
        total = self.credits.aggregate(models.Sum('principal_amount'))['principal_amount__sum']
        return total or Decimal('0.00')

    @property
    def total_payments_collected(self) -> Decimal:
        """Total payments received from customers."""
        total = self.payments.aggregate(models.Sum('amount'))['amount__sum']
        return total or Decimal('0.00')

    @property
    def active_debtors_count(self) -> int:
        """Count of distinct customers who currently owe money."""
        return self.customers.filter(credits__status__in=['PENDING', 'PARTIAL'], credits__balance__gt=0).distinct().count()

    def __str__(self):
        return f"{self.name} ({self.owner_name}) - {self.phone_number}"


class Customer(models.Model):
    shop = models.ForeignKey(Shop, related_name='customers', on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=30, help_text="Customer phone number (e.g. +233541234567)")
    notes = models.TextField(blank=True, help_text="Community/trust notes or landmarks")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('shop', 'phone_number')
        ordering = ['name']

    def save(self, *args, **kwargs):
        self.phone_number = normalize_phone_number(self.phone_number)
        super().save(*args, **kwargs)

    @property
    def current_balance(self) -> Decimal:
        """Current total outstanding balance owed to the shop."""
        total = self.credits.exclude(status='PAID').aggregate(models.Sum('balance'))['balance__sum']
        return total or Decimal('0.00')

    @property
    def has_unpaid_debt(self) -> bool:
        return self.current_balance > Decimal('0.00')

    def record_payment(self, amount: Decimal, payment_method='CASH', reference=''):
        """
        Record a payment and allocate it against oldest unpaid credits (FIFO).
        Returns the created PaymentRecord.
        """
        amount = Decimal(str(amount))
        if amount <= Decimal('0.00'):
            raise ValueError("Payment amount must be greater than zero.")

        with transaction.atomic():
            payment = PaymentRecord.objects.create(
                shop=self.shop,
                customer=self,
                amount=amount,
                payment_method=payment_method,
                reference=reference
            )

            remaining_payment = amount
            unpaid_credits = self.credits.exclude(status='PAID').order_by('created_at')

            for credit in unpaid_credits:
                if remaining_payment <= Decimal('0.00'):
                    break

                if remaining_payment >= credit.balance:
                    remaining_payment -= credit.balance
                    credit.balance = Decimal('0.00')
                    credit.status = 'PAID'
                    credit.save()
                else:
                    credit.balance -= remaining_payment
                    credit.status = 'PARTIAL'
                    credit.save()
                    remaining_payment = Decimal('0.00')

            return payment

    def __str__(self):
        return f"{self.name} ({self.phone_number}) - Owes: {format_currency(self.current_balance)}"


class CreditRecord(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending Payment'),
        ('PARTIAL', 'Partially Paid'),
        ('PAID', 'Fully Paid'),
    ]

    shop = models.ForeignKey(Shop, related_name='credits', on_delete=models.CASCADE)
    customer = models.ForeignKey(Customer, related_name='credits', on_delete=models.CASCADE)
    principal_amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Original credit amount in GHS")
    balance = models.DecimalField(max_digits=10, decimal_places=2, help_text="Remaining unpaid balance in GHS")
    items_description = models.CharField(max_length=255, help_text="e.g. Rice, Mackerel, Soap, Sugar")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if self.balance is None:
            self.balance = self.principal_amount
        if self.balance <= Decimal('0.00'):
            self.status = 'PAID'
            self.balance = Decimal('0.00')
        elif self.balance < self.principal_amount:
            self.status = 'PARTIAL'
        else:
            self.status = 'PENDING'
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Credit: {self.customer.name} - {format_currency(self.principal_amount)} ({self.items_description}) - Balance: {format_currency(self.balance)}"


class PaymentRecord(models.Model):
    PAYMENT_METHOD_CHOICES = [
        ('CASH', 'Cash'),
        ('MOMO', 'Mobile Money'),
    ]

    shop = models.ForeignKey(Shop, related_name='payments', on_delete=models.CASCADE)
    customer = models.ForeignKey(Customer, related_name='payments', on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Amount paid in GHS")
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES, default='CASH')
    reference = models.CharField(max_length=100, blank=True, help_text="MoMo transaction ID or notes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Payment: {self.customer.name} - {format_currency(self.amount)} ({self.payment_method})"


class SMSNotification(models.Model):
    TYPE_CHOICES = [
        ('CREDIT_ALERT', 'New Credit Alert'),
        ('PAYMENT_RECEIPT', 'Payment Receipt'),
        ('REMINDER', 'Payment Reminder'),
        ('STATEMENT', 'Account Statement'),
    ]

    STATUS_CHOICES = [
        ('SENT', 'Sent'),
        ('FAILED', 'Failed'),
        ('SIMULATED', 'Simulated (Dev/Sandbox)'),
    ]

    recipient = models.CharField(max_length=30)
    message = models.TextField()
    notification_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='REMINDER')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='SIMULATED')
    provider_response = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"SMS to {self.recipient} [{self.notification_type}] - {self.status}"
