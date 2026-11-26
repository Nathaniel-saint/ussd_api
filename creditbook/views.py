from decimal import Decimal
from django.http import HttpResponse
from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Shop, Customer, CreditRecord, PaymentRecord, SMSNotification
from .serializers import (
    ShopSerializer, ShopOwnerRegistrationSerializer, CustomerSerializer,
    CreditRecordSerializer, PaymentRecordSerializer, SMSNotificationSerializer
)
from .services.ussd_engine import USSDEngine
from .services.africastalking_service import AfricasTalkingService
from .utils import format_currency


def get_authenticated_owner_shop(user) -> Shop:
    """
    Returns the Shop owned by the authenticated user.
    Raises PermissionDenied if the user does not own a shop.
    """
    shop = Shop.objects.filter(owner=user).first()
    if not shop:
        raise PermissionDenied("Your user account is not associated with any registered shop.")
    return shop


class ShopOwnerRegisterAPIView(APIView):
    """
    Register a new Shop Owner user account and Shop profile, returning JWT tokens.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = ShopOwnerRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        user = result['user']
        shop = result['shop']

        refresh = RefreshToken.for_user(user)
        return Response({
            'username': user.username,
            'shop': ShopSerializer(shop).data,
            'tokens': {
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            }
        }, status=status.HTTP_201_CREATED)


class CurrentShopOwnerAPIView(APIView):
    """
    Retrieve the currently authenticated shop owner's user info and shop profile.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        shop = get_authenticated_owner_shop(request.user)
        return Response({
            'id': request.user.id,
            'username': request.user.username,
            'shop': ShopSerializer(shop).data
        })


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
    """
    A shop owner can only view and manage her own shop.
    """
    serializer_class = ShopSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Shop.objects.filter(owner=self.request.user)

    def perform_create(self, serializer):
        if Shop.objects.filter(owner=self.request.user).exists():
            raise ValidationError("You already have a registered shop.")
        serializer.save(owner=self.request.user)


class CustomerViewSet(viewsets.ModelViewSet):
    """
    A shop owner can only create, view, and manage customers belonging to her own shop.
    """
    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        shop = get_authenticated_owner_shop(self.request.user)
        qs = Customer.objects.filter(shop=shop)
        has_debt = self.request.query_params.get('has_debt')
        if has_debt is not None and has_debt.lower() in ['true', '1']:
            qs = qs.filter(credits__balance__gt=0).distinct()
        return qs

    def perform_create(self, serializer):
        shop = get_authenticated_owner_shop(self.request.user)
        serializer.save(shop=shop)


class CreditRecordViewSet(viewsets.ModelViewSet):
    """
    A shop owner can add credit that ONLY she can retrieve, view, or update.
    """
    serializer_class = CreditRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        shop = get_authenticated_owner_shop(self.request.user)
        qs = CreditRecord.objects.filter(shop=shop)
        customer_id = self.request.query_params.get('customer')
        status_filter = self.request.query_params.get('status')
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs

    def perform_create(self, serializer):
        shop = get_authenticated_owner_shop(self.request.user)
        customer = serializer.validated_data['customer']
        if customer.shop_id != shop.id:
            raise PermissionDenied("You cannot add credit for a customer of another shop.")

        principal = serializer.validated_data['principal_amount']
        credit = serializer.save(shop=shop, balance=principal)

        # Automatically trigger Africa's Talking SMS receipt to the customer
        sms_service = AfricasTalkingService()
        sms_service.notify_credit_recorded(credit.customer, credit, credit.shop)


class PaymentRecordViewSet(viewsets.ModelViewSet):
    """
    A shop owner can enter customer payments ONLY for her own shop's customers/credits
    and can only retrieve/view payments belonging to her shop.
    """
    serializer_class = PaymentRecordSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        shop = get_authenticated_owner_shop(self.request.user)
        qs = PaymentRecord.objects.filter(shop=shop)
        customer_id = self.request.query_params.get('customer')
        if customer_id:
            qs = qs.filter(customer_id=customer_id)
        return qs

    def create(self, request, *args, **kwargs):
        shop = get_authenticated_owner_shop(request.user)
        customer_id = request.data.get('customer')
        amount_raw = request.data.get('amount')
        method = request.data.get('payment_method', 'CASH')
        reference = request.data.get('reference', '')

        if not customer_id:
            return Response({'error': 'customer field is required.'}, status=status.HTTP_400_BAD_REQUEST)

        # Ensure the customer strictly belongs to this authenticated shop owner
        customer = Customer.objects.filter(id=customer_id, shop=shop).first()
        if not customer:
            return Response(
                {'error': 'Customer not found in your shop.'},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            amount = Decimal(str(amount_raw))
            payment = customer.record_payment(amount=amount, payment_method=method, reference=reference)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
        # Trigger SMS receipt
        sms_service = AfricasTalkingService()
        sms_service.notify_payment_received(customer, payment, shop)

        serializer = self.get_serializer(payment)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SMSNotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    A shop owner can only view SMS logs sent to her own shop's customers.
    """
    serializer_class = SMSNotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        shop = get_authenticated_owner_shop(self.request.user)
        customer_phones = shop.customers.values_list('phone_number', flat=True)
        return SMSNotification.objects.filter(recipient__in=customer_phones)


class ShopSummaryAPIView(APIView):
    """
    Financial and operational metrics strictly for the authenticated shop owner.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        shop = get_authenticated_owner_shop(request.user)
        if pk and shop.pk != pk:
            raise PermissionDenied("You do not have permission to view another shop's summary.")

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
    Send payment reminder SMS strictly to debtors of the authenticated shop owner.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request):
        shop = get_authenticated_owner_shop(request.user)
        customer_id = request.data.get('customer_id')
        sms_service = AfricasTalkingService()

        if customer_id:
            customer = Customer.objects.filter(shop=shop, id=customer_id).first()
            if not customer:
                return Response({'error': 'Customer not found in your shop.'}, status=status.HTTP_404_NOT_FOUND)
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
