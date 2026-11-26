from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, include
from creditbook.views import USSDCallbackView


def home_status_view(request):
    """
    Root health check and API overview endpoint for Render deployment.
    """
    return JsonResponse({
        'status': 'online',
        'service': 'PayForward Credit Book - USSD & DRF API',
        'store': 'Paulina Store (Manya Block Factory)',
        'endpoints': {
            'ussd_callback': '/api/ussd/',
            'ussd_callback_root': '/ussd/',
            'auth_register': '/api/auth/register/',
            'auth_login': '/api/auth/login/',
            'auth_token_refresh': '/api/auth/token/refresh/',
            'auth_me': '/api/auth/me/',
            'shops': '/api/shops/',
            'customers': '/api/customers/',
            'credits': '/api/credits/',
            'payments': '/api/payments/',
            'summary': '/api/summary/',
            'trigger_reminders': '/api/reminders/trigger/',
            'sms_logs': '/api/sms-logs/',
            'admin_panel': '/admin/',
        }
    })


urlpatterns = [
    path('', home_status_view, name='home-status'),
    path('admin/', admin.site.urls),
    # USSD callback directly at /ussd or /ussd/ (with and without trailing slash)
    path('ussd', USSDCallbackView.as_view(), name='root-ussd-callback-no-slash'),
    path('ussd/', USSDCallbackView.as_view(), name='root-ussd-callback'),
    path('ussd/callback', USSDCallbackView.as_view(), name='root-ussd-callback-alt-no-slash'),
    path('ussd/callback/', USSDCallbackView.as_view(), name='root-ussd-callback-alt'),
    # Full DRF API under /api/
    path('api/', include('creditbook.urls')),
]
