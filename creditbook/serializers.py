from rest_framework import serializers
from .models import Shop, Customer, CreditRecord, PaymentRecord, SMSNotification
from .utils import normalize_phone_number, format_currency


class ShopSerializer(serializers.ModelSerializer):
    total_outstanding_credit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_credit_granted = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_payments_collected = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    active_debtors_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Shop
        fields = [
            'id', 'name', 'owner_name', 'phone_number',
            'momo_number', 'momo_name', 'location',
            'total_outstanding_credit', 'total_credit_granted',
            'total_payments_collected', 'active_debtors_count',
            'created_at'
        ]


class CustomerSerializer(serializers.ModelSerializer):
    current_balance = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    formatted_balance = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            'id', 'shop', 'name', 'phone_number',
            'notes', 'current_balance', 'formatted_balance', 'created_at'
        ]

    def get_formatted_balance(self, obj):
        return format_currency(obj.current_balance)

    def validate_phone_number(self, value):
        return normalize_phone_number(value)


class CreditRecordSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    customer_phone = serializers.CharField(source='customer.phone_number', read_only=True)
    formatted_principal = serializers.SerializerMethodField()
    formatted_balance = serializers.SerializerMethodField()

    class Meta:
        model = CreditRecord
        fields = [
            'id', 'shop', 'customer', 'customer_name', 'customer_phone',
            'principal_amount', 'balance', 'items_description',
            'status', 'due_date', 'formatted_principal',
            'formatted_balance', 'created_at', 'updated_at'
        ]

    def get_formatted_principal(self, obj):
        return format_currency(obj.principal_amount)

    def get_formatted_balance(self, obj):
        return format_currency(obj.balance)


class PaymentRecordSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    formatted_amount = serializers.SerializerMethodField()

    class Meta:
        model = PaymentRecord
        fields = [
            'id', 'shop', 'customer', 'customer_name',
            'amount', 'payment_method', 'reference',
            'formatted_amount', 'created_at'
        ]

    def get_formatted_amount(self, obj):
        return format_currency(obj.amount)


class SMSNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = SMSNotification
        fields = '__all__'


class USSDCallbackSerializer(serializers.Serializer):
    sessionId = serializers.CharField(required=True)
    serviceCode = serializers.CharField(required=False, default="")
    phoneNumber = serializers.CharField(required=True)
    text = serializers.CharField(required=False, allow_blank=True, default="")

