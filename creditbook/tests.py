from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

from .models import Shop, Customer, CreditRecord, PaymentRecord
from .services.ussd_engine import USSDEngine
from .utils import normalize_phone_number


class ModelAndLedgerTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="paulina", password="password123")
        self.shop = Shop.objects.create(
            owner=self.user,
            name="Paulina Store",
            owner_name="Madam Paulina Dede Atteh",
            phone_number="+233542898745",
            momo_number="0542898745",
            location="Manya Block Factory"
        )
        self.customer = Customer.objects.create(
            shop=self.shop,
            name="Kwame Mensah",
            phone_number="0541112233"  # should auto-normalize to +233541112233
        )

    def test_phone_normalization(self):
        self.assertEqual(self.customer.phone_number, "+233541112233")
        self.assertEqual(normalize_phone_number("0241234567"), "+233241234567")
        self.assertEqual(normalize_phone_number("+233-542-898-745"), "+233542898745")

    def test_credit_and_fifo_payment(self):
        # Credit 1: 50.00
        credit1 = CreditRecord.objects.create(
            shop=self.shop,
            customer=self.customer,
            principal_amount=Decimal('50.00'),
            items_description="Rice and Oil"
        )
        # Credit 2: 30.00
        credit2 = CreditRecord.objects.create(
            shop=self.shop,
            customer=self.customer,
            principal_amount=Decimal('30.00'),
            items_description="Soap and Biscuits"
        )

        self.assertEqual(self.customer.current_balance, Decimal('80.00'))
        self.assertEqual(self.shop.total_outstanding_credit, Decimal('80.00'))
        self.assertEqual(self.shop.active_debtors_count, 1)

        # Partial payment of 60.00 (should fully clear credit1 of 50.00, and leave credit2 with 20.00 balance)
        self.customer.record_payment(Decimal('60.00'), payment_method='MOMO', reference='TEST_REF_1')

        credit1.refresh_from_db()
        credit2.refresh_from_db()

        self.assertEqual(credit1.status, 'PAID')
        self.assertEqual(credit1.balance, Decimal('0.00'))
        self.assertEqual(credit2.status, 'PARTIAL')
        self.assertEqual(credit2.balance, Decimal('20.00'))
        self.assertEqual(self.customer.current_balance, Decimal('20.00'))
        self.assertEqual(self.shop.total_payments_collected, Decimal('60.00'))


class USSDEngineTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="paulina", password="password123")
        self.shop = Shop.objects.create(
            owner=self.user,
            name="Paulina Store",
            owner_name="Madam Paulina Dede Atteh",
            phone_number="+233542898745",
            momo_number="0542898745",
            location="Manya Block Factory"
        )
        self.customer = Customer.objects.create(
            shop=self.shop,
            name="Kwame Mensah",
            phone_number="+233541112233"
        )
        self.engine = USSDEngine()

    def test_store_owner_main_menu(self):
        resp = self.engine.handle_request(
            session_id="S1",
            service_code="*384*745#",
            phone_number="+233542898745",
            text=""
        )
        self.assertTrue(resp.startswith("CON "))
        self.assertIn("Welcome Madam Paulina", resp)
        self.assertIn("1. Record New Credit", resp)
        self.assertIn("2. Record Payment", resp)
        self.assertIn("3. View Debtors", resp)

    def test_store_owner_record_credit_existing_customer(self):
        # Step 1: Select option 1
        r1 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "1")
        self.assertEqual(r1, "CON Enter Customer Phone (e.g. 054XXXXXXX):")

        # Step 2: Enter customer phone
        r2 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "1*0541112233")
        self.assertTrue(r2.startswith("CON Customer: Kwame Mensah"))
        self.assertIn("Enter Credit Amount (GHS):", r2)

        # Step 3: Enter amount
        r3 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "1*0541112233*45")
        self.assertIn("Enter Item(s) description", r3)

        # Step 4: Enter items
        r4 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "1*0541112233*45*5kg Rice")
        self.assertIn("Confirm Credit:", r4)

        # Step 5: Confirm
        r5 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "1*0541112233*45*5kg Rice*1")
        self.assertTrue(r5.startswith("END "))
        self.assertIn("Credit of GHS 45.00 recorded for Kwame Mensah", r5)

        self.assertEqual(self.customer.current_balance, Decimal('45.00'))

    def test_store_owner_record_payment(self):
        # Setup credit first
        CreditRecord.objects.create(
            shop=self.shop,
            customer=self.customer,
            principal_amount=Decimal('50.00'),
            items_description="Sugar and Milk"
        )

        # Step 1: Select option 2
        r1 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "2")
        self.assertEqual(r1, "CON Enter Customer Phone (e.g. 054XXXXXXX):")

        # Step 2: Enter customer phone
        r2 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "2*0541112233")
        self.assertIn("Kwame Mensah", r2)
        self.assertIn("Enter Amount Paid", r2)

        # Step 3: Enter payment amount (30.00)
        r3 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "2*0541112233*30")
        self.assertIn("Confirm Payment:", r3)
        self.assertIn("1. Confirm Cash", r3)

        # Step 4: Confirm cash (option 1)
        r4 = self.engine.handle_request("S1", "*384*745#", "+233542898745", "2*0541112233*30*1")
        self.assertTrue(r4.startswith("END "))
        self.assertIn("Payment of GHS 30.00 (CASH) recorded", r4)
        self.assertEqual(self.customer.current_balance, Decimal('20.00'))

    def test_customer_portal_flow(self):
        CreditRecord.objects.create(
            shop=self.shop,
            customer=self.customer,
            principal_amount=Decimal('40.00'),
            items_description="Mackerel"
        )

        # Customer dials from Kwame's phone
        r0 = self.engine.handle_request("S2", "*384*745#", "+233541112233", "")
        self.assertTrue(r0.startswith("CON Welcome Kwame Mensah"))
        self.assertIn("1. Check My Balance", r0)
        self.assertIn("2. How to Pay (MoMo Info)", r0)

        # Check balance
        r1 = self.engine.handle_request("S2", "*384*745#", "+233541112233", "1")
        self.assertTrue(r1.startswith("END "))
        self.assertIn("Outstanding Balance: GHS 40.00", r1)


class SimpleJWTAndShopIsolationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Shop Owner 1: Madam Paulina
        self.user_paulina = User.objects.create_user(username="paulina", password="paulina123")
        self.shop_paulina = Shop.objects.create(
            owner=self.user_paulina,
            name="Paulina Store",
            owner_name="Madam Paulina Dede Atteh",
            phone_number="+233542898745",
            momo_number="0542898745",
            location="Manya Block Factory"
        )
        self.customer_paulina = Customer.objects.create(
            shop=self.shop_paulina,
            name="Kwame Mensah",
            phone_number="+233541112233"
        )

        # Shop Owner 2: Another Shop Owner (e.g. Grace Store)
        self.user_grace = User.objects.create_user(username="grace", password="grace123")
        self.shop_grace = Shop.objects.create(
            owner=self.user_grace,
            name="Grace Provision Store",
            owner_name="Madam Grace",
            phone_number="+233549998877",
            momo_number="0549998877",
            location="Somanya Market"
        )
        self.customer_grace = Customer.objects.create(
            shop=self.shop_grace,
            name="Yaw Boateng",
            phone_number="+233547776655"
        )

    def authenticate_as(self, username, password):
        url = reverse('token_obtain_pair')
        resp = self.client.post(url, {'username': username, 'password': password}, format='json')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        access_token = resp.data['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        return resp.data

    def test_unauthenticated_access_blocked(self):
        self.client.credentials()  # Clear auth headers
        self.assertEqual(self.client.get(reverse('credit-list')).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(reverse('payment-list')).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(reverse('customer-list')).status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get(reverse('shop-summary')).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_shop_owner_registration_returns_jwt(self):
        url = reverse('auth-register')
        payload = {
            'username': 'comfort',
            'password': 'comfortpassword',
            'shop_name': 'Comfort Enterprise',
            'owner_name': 'Madam Comfort',
            'phone_number': '0548881122',
            'momo_number': '0548881122',
            'location': 'Manya Krobo'
        }
        resp = self.client.post(url, payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', resp.data['tokens'])
        self.assertIn('refresh', resp.data['tokens'])
        self.assertEqual(resp.data['shop']['name'], 'Comfort Enterprise')

    def test_owner_can_add_credit_enter_payment_and_view_own_records(self):
        # Authenticate as Madam Paulina
        self.authenticate_as('paulina', 'paulina123')

        # 1. Add credit for her customer
        credit_url = reverse('credit-list')
        credit_resp = self.client.post(credit_url, {
            'customer': self.customer_paulina.id,
            'principal_amount': '75.00',
            'items_description': 'Rice, Sugar, Mackerel'
        }, format='json')
        self.assertEqual(credit_resp.status_code, status.HTTP_201_CREATED)
        credit_id = credit_resp.data['id']
        self.assertEqual(Decimal(credit_resp.data['balance']), Decimal('75.00'))

        # 2. Enter customer payment for her credit
        payment_url = reverse('payment-list')
        pay_resp = self.client.post(payment_url, {
            'customer': self.customer_paulina.id,
            'amount': '35.00',
            'payment_method': 'MOMO',
            'reference': 'MOMO_TX_001'
        }, format='json')
        self.assertEqual(pay_resp.status_code, status.HTTP_201_CREATED)

        # 3. View updated credit & summary
        credit_detail = self.client.get(reverse('credit-detail', args=[credit_id]))
        self.assertEqual(credit_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(credit_detail.data['balance']), Decimal('40.00'))
        self.assertEqual(credit_detail.data['status'], 'PARTIAL')

        summary_resp = self.client.get(reverse('shop-summary'))
        self.assertEqual(summary_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(Decimal(str(summary_resp.data['metrics']['total_outstanding_credit'])), Decimal('40.00'))
        self.assertEqual(Decimal(str(summary_resp.data['metrics']['total_payments_collected'])), Decimal('35.00'))

    def test_strict_data_isolation_between_shop_owners(self):
        # Paulina creates a credit record and a payment record
        paulina_credit = CreditRecord.objects.create(
            shop=self.shop_paulina,
            customer=self.customer_paulina,
            principal_amount=Decimal('100.00'),
            items_description="Provisions"
        )
        paulina_payment = self.customer_paulina.record_payment(Decimal('25.00'), payment_method='CASH')

        # Now authenticate as Grace (a different shop owner)
        self.authenticate_as('grace', 'grace123')

        # 1. Grace lists credits -> should NOT see Paulina's credits
        credits_resp = self.client.get(reverse('credit-list'))
        self.assertEqual(credits_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(credits_resp.data['count'], 0)

        # 2. Grace tries to retrieve Paulina's specific credit by ID -> 404 Not Found
        detail_resp = self.client.get(reverse('credit-detail', args=[paulina_credit.id]))
        self.assertEqual(detail_resp.status_code, status.HTTP_404_NOT_FOUND)

        # 3. Grace tries to add credit to Paulina's customer -> 400 Validation Error
        cross_credit_resp = self.client.post(reverse('credit-list'), {
            'customer': self.customer_paulina.id,
            'principal_amount': '50.00',
            'items_description': 'Unauthorized credit'
        }, format='json')
        self.assertEqual(cross_credit_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # 4. Grace tries to enter a payment for Paulina's customer -> 404 Not Found
        cross_pay_resp = self.client.post(reverse('payment-list'), {
            'customer': self.customer_paulina.id,
            'amount': '20.00',
            'payment_method': 'CASH'
        }, format='json')
        self.assertEqual(cross_pay_resp.status_code, status.HTTP_404_NOT_FOUND)

        # 5. Grace lists payments -> should NOT see Paulina's payment
        payments_resp = self.client.get(reverse('payment-list'))
        self.assertEqual(payments_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(payments_resp.data['count'], 0)
        self.assertEqual(
            self.client.get(reverse('payment-detail', args=[paulina_payment.id])).status_code,
            status.HTTP_404_NOT_FOUND
        )

    def test_ussd_callback_remains_accessible_without_jwt(self):
        self.client.credentials()  # No JWT header from Africa's Talking webhook
        url = reverse('ussd-callback')
        data = {
            'sessionId': 'AT_SESSION_123',
            'serviceCode': '*384*745#',
            'phoneNumber': '+233542898745',
            'text': ''
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.content.decode('utf-8').startswith("CON "))
