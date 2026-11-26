from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    USSDCallbackView, ShopViewSet, CustomerViewSet,
    CreditRecordViewSet, PaymentRecordViewSet,
    SMSNotificationViewSet, ShopSummaryAPIView,
    TriggerReminderAPIView
)

router = DefaultRouter()
router.register(r'shops', ShopViewSet, basename='shop')
router.register(r'customers', CustomerViewSet, basename='customer')
router.register(r'credits', CreditRecordViewSet, basename='credit')
router.register(r'payments', PaymentRecordViewSet, basename='payment')
router.register(r'sms-logs', SMSNotificationViewSet, basename='sms-log')

urlpatterns = [
    # Africa's Talking USSD Callback Endpoint
    path('ussd/', USSDCallbackView.as_view(), name='ussd-callback'),
    path('ussd/callback/', USSDCallbackView.as_view(), name='ussd-callback-alt'),
    
    # Shop Owner Analytics & Reminders
    path('summary/', ShopSummaryAPIView.as_view(), name='shop-summary'),
    path('summary/<int:pk>/', ShopSummaryAPIView.as_view(), name='shop-summary-detail'),
    path('reminders/trigger/', TriggerReminderAPIView.as_view(), name='trigger-reminders'),

    # RESTful CRUD APIs
    path('', include(router.urls)),
]

