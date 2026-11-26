from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)
from .views import (
    ShopOwnerRegisterAPIView, CurrentShopOwnerAPIView,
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
    # SimpleJWT Authentication & Shop Owner Registration
    path('auth/register/', ShopOwnerRegisterAPIView.as_view(), name='auth-register'),
    path('auth/login/', TokenObtainPairView.as_view(), name='auth-login'),
    path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('auth/me/', CurrentShopOwnerAPIView.as_view(), name='auth-me'),

    # Africa's Talking USSD Callback Endpoint (with and without trailing slash)
    path('ussd', USSDCallbackView.as_view(), name='ussd-callback-no-slash'),
    path('ussd/', USSDCallbackView.as_view(), name='ussd-callback'),
    path('ussd/callback', USSDCallbackView.as_view(), name='ussd-callback-alt-no-slash'),
    path('ussd/callback/', USSDCallbackView.as_view(), name='ussd-callback-alt'),
    
    # Shop Owner Analytics & Reminders
    path('summary/', ShopSummaryAPIView.as_view(), name='shop-summary'),
    path('summary/<int:pk>/', ShopSummaryAPIView.as_view(), name='shop-summary-detail'),
    path('reminders/trigger/', TriggerReminderAPIView.as_view(), name='trigger-reminders'),

    # Authenticated Owner-Scoped CRUD APIs
    path('', include(router.urls)),
]
