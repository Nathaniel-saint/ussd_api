from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers
from .models import Shop, Customer, CreditRecord, PaymentRecord, SMSNotification
from .utils import normalize_phone_number, format_currency


class ShopSerializer(serializers.ModelSerializer):
    owner_username = serializers.CharField(source='owner.username', read_only=True)
    total_outstanding_credit = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_credit_granted = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    total_payments_collected = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    active_debtors_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Shop
        fields = [
            'id', 'owner', 'owner_username', 'name', 'owner_name', 'phone_number',
            'momo_number', 'momo_name', 'location',
            'total_outstanding_credit', 'total_credit_granted',
            'total_payments_collected', 'active_debtors_count',
            'created_at'
        ]
        read_only_fields = ['owner']


class ShopOwnerRegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=6)
    shop_name = serializers.CharField(max_length=150)
    owner_name = serializers.CharField(max_length=150)
    phone_number = serializers.CharField(max_length=30)
    momo_number = serializers.CharField(max_length=30)
    momo_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    location = serializers.CharField(max_length=200, default="Manya")

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate_phone_number(self, value):
        normalized = normalize_phone_number(value)
        if Shop.objects.filter(phone_number=normalized).exists():
            raise serializers.ValidationError("A shop with this phone number is already registered.")
        return normalized

    def create(self, validated_data):
        with transaction.atomic():
            user = User.objects.create_user(
                username=validated_data['username'],
                password=validated_data['password']
            )
            momo_name = validated_data.get('momo_name') or validated_data['owner_name']
            shop = Shop.objects.create(
                owner=user,
                name=validated_data['shop_name'],
                owner_name=validated_data['owner_name'],
                phone_number=validated_data['phone_number'],
                momo_number=validated_data['momo_number'],
                momo_name=momo_name,
                location=validated_data.get('location', 'Manya')
            )
            return {'user': user, 'shop': shop}


class CustomerSerializer(serializers.ModelSerializer):
    current_balance = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    formatted_balance = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            'id', 'shop', 'name', 'phone_number',
            'notes', 'current_balance', 'formatted_balance', 'created_at'
        ]
        read_only_fields = ['shop']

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
        read_only_fields = ['shop', 'balance', 'status']

    def get_formatted_principal(self, obj):
        return format_currency(obj.principal_amount)

    def get_formatted_balance(self, obj):
        return format_currency(obj.balance)

    def validate_customer(self, customer):
        request = self.context.get('request')
        if request and request.user and request.user.is_authenticated:
            user_shop = getattr(request.user, 'shop', None)
            if not user_shop or customer.shop_id != user_shop.id:
                raise serializers.ValidationError(
                    "You can only add credit for customers belonging to your own shop."
                )
        return customer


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
        read_only_fields = ['shop']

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
