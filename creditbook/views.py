from decimal import Decimal
from django.http import HttpResponse
from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny

from .models import Shop, Customer, CreditRecord, PaymentRecord, SMSNotification
from .serializers import (
    ShopSerializer, CustomerSerializer, CreditRecordSerializer,
    PaymentRecordSerializer, SMSNotificationSerializer, USSDCallbackSerializer
)
from .services.ussd_engine import USSDEngine
from .services.africastalking_service import AfricasTalkingService
from .utils import normalize_phone_number, format_currency


class USSDCallbackView(APIView):
    """
    USSD Callback endpoint for Africa's Talking.
    Accepts POST (and GET for development) with parameters:
      - sessionId
      - serviceCode
      - phoneNumber
      - text
    Returns a plain text response starting with CON or END.
    """
    permission_classes = [AllowAny]
    authentication_classes = []  # Public endpoint accessed by Africa's Talking gateway

    def post(self, request, *args, **kwargs):
        return self._process_ussd(request)

    def get(self, request, *args, **kwargs):
        return self._process_ussd(request)

    def _process_ussd(self, request):
        data = request.data if request.method == 'POST' and request.data else request.query_params
        
        session_id = data.get('sessionId') or data.get('session_id', 'TEST_SESSION')
        service_code = data.get('serviceCode') or data.get('service_code', '*384*745#')
        phone_number = data.get('phoneNumber') or data.get('phone_number', '')
        text = data.get('text', '')

        if not phone_number:
            return HttpResponse("END Missing phone number.", content_type='text/plain; charset=utf-8')

        engine = USSDEngine()
        response_text = engine.handle_request(
            session_id=session_id,
            service_code=service_code,
            phone_number=phone_number,
            text=text
        )

        return HttpResponse(response_text, content_type='text/plain; charset=utf-8')


class ShopViewSet(viewsets.ModelViewSet):
    queryset = Shop.objects.all()
    serializer_class = ShopSerializer


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    filterset_fields = ['shop', 'phone_number']

    def get_queryset(self):
        qs = super().get_queryset()
        shop_id = self.request.query_params.get('shop')
        has_debt = self.request.query_params.get('has_debt')
        if shop_id:
            qs = qs.filter(shop_id=shop_id)
        if has_debt is not None:
            if has_debt.lower() in ['true', '1']:
                qs = qs.filter(credits__balance__gt=0).distinct()
        return qs


class CreditRecordViewSet(viewsets.ModelViewSet):
    queryset = CreditRecord.objects.all()
    serializer_class = CreditRecordSerializer
    filterset_fields = ['shop', 'customer', 'status']

    def perform_create(self, serializer):
        credit = serializer.save()
        # Automatically trigger Africa's Talking SMS receipt to the customer
        sms_service = AfricasTalkingService()
        sms_service.notify_credit_recorded(credit.customer, credit, credit.shop)


class PaymentRecordViewSet(viewsets.ModelViewSet):
    queryset = PaymentRecord.objects.all()
    serializer_class = PaymentRecordSerializer
    filterset_fields = ['shop', 'customer', 'payment_method']

    def create(self, request, *args, **kwargs):
        customer_id = request.data.get('customer')
        amount_raw = request.data.get('amount')
        method = request.data.get('payment_method', 'CASH')
        reference = request.data.get('reference', '')

        try:
            customer = Customer.objects.get(id=customer_id)
            amount = Decimal(str(amount_raw))
        except (Customer.DoesNotExist, Exception) as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        payment = customer.record_payment(amount=amount, payment_method=method, reference=reference)
        
        # Trigger SMS
        sms_service = AfricasTalkingService()
        sms_service.notify_payment_received(customer, payment, customer.shop)

        serializer = self.get_serializer(payment)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SMSNotificationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SMSNotification.objects.all()
    serializer_class = SMSNotificationSerializer


class ShopSummaryAPIView(APIView):
    """
    Financial and operational metrics for the shop owner (Madam Paulina).
    """
    def get(self, request, pk=None):
        shop = Shop.objects.filter(pk=pk).first() if pk else Shop.objects.first()
        if not shop:
            return Response({'error': 'No shop found.'}, status=status.HTTP_404_NOT_FOUND)

        outstanding = shop.total_outstanding_credit
        collected = shop.total_payments_collected
        total_granted = shop.total_credit_granted
        active_debtors = shop.active_debtors_count

        return Response({
            'shop_id': shop.id,
            'shop_name': shop.name,
            'owner_name': shop.owner_name,
            'location': shop.location,
            'phone_number': shop.phone_number,
            'momo_number': shop.momo_number,
            'metrics': {
                'active_debtors_count': active_debtors,
                'total_outstanding_credit': outstanding,
                'formatted_outstanding': format_currency(outstanding),
                'total_payments_collected': collected,
                'formatted_collected': format_currency(collected),
                'total_credit_granted': total_granted,
                'formatted_total_credit': format_currency(total_granted),
                'recovery_rate_percentage': round((collected / total_granted * 100), 2) if total_granted > 0 else 0
            }
        })


class TriggerReminderAPIView(APIView):
    """
    Send payment reminder SMS to debtors.
    Can target all debtors or a specific customer id.
    """
    def post(self, request):
        shop = Shop.objects.first()
        if not shop:
            return Response({'error': 'No shop configured.'}, status=status.HTTP_404_NOT_FOUND)

        customer_id = request.data.get('customer_id')
        sms_service = AfricasTalkingService()

        if customer_id:
            customer = Customer.objects.filter(shop=shop, id=customer_id).first()
            if not customer:
                return Response({'error': 'Customer not found.'}, status=status.HTTP_404_NOT_FOUND)
            if customer.current_balance <= 0:
                return Response({'message': f'{customer.name} has no outstanding debt.'}, status=status.HTTP_200_OK)

            res = sms_service.send_payment_reminder(customer, shop)
            return Response({'message': f'Reminder sent to {customer.name}.', 'details': res})
        else:
            debtors = Customer.objects.filter(shop=shop, credits__balance__gt=0).distinct()
            sent_count = 0
            for d in debtors:
                sms_service.send_payment_reminder(d, shop)
                sent_count += 1
            return Response({'message': f'Reminders sent to {sent_count} active debtors.'})
