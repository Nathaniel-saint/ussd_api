from django.contrib import admin
from .models import Shop, Customer, CreditRecord, PaymentRecord, SMSNotification


@admin.register(Shop)
class ShopAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner_name', 'phone_number', 'momo_number', 'location', 'total_outstanding_credit_display', 'active_debtors_count')
    search_fields = ('name', 'owner_name', 'phone_number', 'location')

    def total_outstanding_credit_display(self, obj):
        return f"GHS {obj.total_outstanding_credit:.2f}"
    total_outstanding_credit_display.short_description = 'Outstanding Credit'


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone_number', 'shop', 'current_balance_display', 'created_at')
    search_fields = ('name', 'phone_number')
    list_filter = ('shop',)

    def current_balance_display(self, obj):
        return f"GHS {obj.current_balance:.2f}"
    current_balance_display.short_description = 'Owed Balance'


@admin.register(CreditRecord)
class CreditRecordAdmin(admin.ModelAdmin):
    list_display = ('customer', 'principal_amount', 'balance', 'items_description', 'status', 'created_at')
    list_filter = ('status', 'shop', 'created_at')
    search_fields = ('customer__name', 'customer__phone_number', 'items_description')


@admin.register(PaymentRecord)
class PaymentRecordAdmin(admin.ModelAdmin):
    list_display = ('customer', 'amount', 'payment_method', 'reference', 'created_at')
    list_filter = ('payment_method', 'shop', 'created_at')
    search_fields = ('customer__name', 'customer__phone_number', 'reference')


@admin.register(SMSNotification)
class SMSNotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'notification_type', 'status', 'created_at')
    list_filter = ('status', 'notification_type', 'created_at')
    search_fields = ('recipient', 'message')
