from decimal import Decimal
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from creditbook.models import Shop, Customer, CreditRecord
from creditbook.utils import normalize_phone_number


class Command(BaseCommand):
    help = "Seeds initial database records for Madam Paulina's store in Manya, Ghana"

    def handle(self, *args, **kwargs):
        self.stdout.write("Seeding data for PayForward Credit Book...")

        # 0. Create or get Madam Paulina's authenticated user account (also admin for easy Render login)
        user, u_created = User.objects.get_or_create(
            username='paulina',
            defaults={
                'first_name': 'Paulina',
                'last_name': 'Dede Atteh',
                'is_staff': True,
                'is_superuser': True,
            }
        )
        if u_created or not user.is_superuser:
            user.is_staff = True
            user.is_superuser = True
            user.set_password('paulina123')
            user.save()
            self.stdout.write(self.style.SUCCESS("Configured shop owner & admin user: paulina (password: paulina123)"))

        # 1. Create or get Madam Paulina's Shop linked to her user account
        shop, created = Shop.objects.get_or_create(
            phone_number=normalize_phone_number("+233-542-898-745"),
            defaults={
                'owner': user,
                'name': 'Paulina Store',
                'owner_name': 'Madam Paulina Dede Atteh',
                'momo_number': '0542898745',
                'momo_name': 'Paulina Dede Atteh',
                'location': 'Manya Block Factory',
            }
        )
        if not shop.owner:
            shop.owner = user
            shop.save()

        if created:
            self.stdout.write(self.style.SUCCESS(f"Created store: {shop}"))
        else:
            self.stdout.write(f"Store already exists: {shop}")

        # 2. Seed Community Customers
        sample_customers = [
            {
                'name': 'Kwame Mensah',
                'phone': '+233541112233',
                'notes': 'Carpenter near block factory, regular weekly customer',
                'credits': [
                    {'amount': Decimal('65.00'), 'items': '5kg Rice, Tomato Paste, Oil'}
                ],
                'payments': []
            },
            {
                'name': 'Akosua Serwaa',
                'phone': '+233542223344',
                'notes': 'Teacher at local primary school',
                'credits': [
                    {'amount': Decimal('45.00'), 'items': 'Sugar, Milk, Milo'}
                ],
                'payments': []
            },
            {
                'name': 'Kofi Annan',
                'phone': '+233543334455',
                'notes': 'Mason, paid half last Friday',
                'credits': [
                    {'amount': Decimal('80.00'), 'items': 'Key Soap, Geisha Mackerel, Biscuits'}
                ],
                'payments': [
                    {'amount': Decimal('40.00'), 'method': 'MOMO', 'ref': 'MM26102701'}
                ]
            },
            {
                'name': 'Ama Boateng',
                'phone': '+233544445566',
                'notes': 'Neighbor, prompt payer',
                'credits': [
                    {'amount': Decimal('30.00'), 'items': 'Bread, Butter'}
                ],
                'payments': [
                    {'amount': Decimal('30.00'), 'method': 'CASH', 'ref': 'Cleared on Sunday'}
                ]
            }
        ]

        for item in sample_customers:
            cust, c_created = Customer.objects.get_or_create(
                shop=shop,
                phone_number=normalize_phone_number(item['phone']),
                defaults={
                    'name': item['name'],
                    'notes': item['notes']
                }
            )
            if c_created:
                self.stdout.write(f"Added customer: {cust.name}")

                for c_data in item['credits']:
                    CreditRecord.objects.create(
                        shop=shop,
                        customer=cust,
                        principal_amount=c_data['amount'],
                        balance=c_data['amount'],
                        items_description=c_data['items']
                    )

                for p_data in item['payments']:
                    cust.record_payment(
                        amount=p_data['amount'],
                        payment_method=p_data['method'],
                        reference=p_data['ref']
                    )

        self.stdout.write(self.style.SUCCESS(
            f"Successfully seeded database!\n"
            f"Shop: {shop.name} (Owner Username: {user.username})\n"
            f"Owner Phone: {shop.phone_number}\n"
            f"Active Debtors: {shop.active_debtors_count}\n"
            f"Total Outstanding Credit: GHS {shop.total_outstanding_credit:.2f}\n"
            f"Total Payments Received: GHS {shop.total_payments_collected:.2f}"
        ))
