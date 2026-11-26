from django.contrib import admin
from django.urls import path, include
from creditbook.views import USSDCallbackView

urlpatterns = [
    path('admin/', admin.site.urls),
    # USSD callback directly at /ussd/ or /ussd/callback/
    path('ussd/', USSDCallbackView.as_view(), name='root-ussd-callback'),
    path('ussd/callback/', USSDCallbackView.as_view(), name='root-ussd-callback-alt'),
    # Full DRF API under /api/
    path('api/', include('creditbook.urls')),
]
