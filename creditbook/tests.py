from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status

from .models import Shop, Customer, CreditRecord, PaymentRecord, SMSNotification
from .services.ussd_engine import USSDEngine
from .utils import normalize_phone_number


class ModelAndLedgerTests(TestCase):
    def setUp(self):
        self.shop = Shop.objects.create(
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
        self.shop = Shop.objects.create(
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


class DRFAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.shop = Shop.objects.create(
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

    def test_ussd_callback_endpoint(self):
        url = reverse('ussd-callback')
        # Africa's Talking POST payload
        data = {
            'sessionId': 'AT_SESSION_123',
            'serviceCode': '*384*745#',
            'phoneNumber': '+233542898745',
            'text': ''
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'text/plain; charset=utf-8')
        self.assertTrue(response.content.decode('utf-8').startswith("CON "))

    def test_shop_summary_endpoint(self):
        CreditRecord.objects.create(
            shop=self.shop,
            customer=self.customer,
            principal_amount=Decimal('100.00'),
            items_description="Provisions"
        )
        url = reverse('shop-summary')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['metrics']['active_debtors_count'], 1)
        self.assertEqual(float(response.data['metrics']['total_outstanding_credit']), 100.0)

    def test_trigger_reminder_endpoint(self):
        CreditRecord.objects.create(
            shop=self.shop,
            customer=self.customer,
            principal_amount=Decimal('50.00'),
            items_description="Oil"
        )
        url = reverse('trigger-reminders')
        response = self.client.post(url, {'customer_id': self.customer.id}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("Reminder sent", response.data['message'])
