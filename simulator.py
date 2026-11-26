#!/usr/bin/env python
"""
USSD Interactive Simulator for Africa's Talking USSD Gateway.
Lets you test the USSD flow directly in your terminal without needing a live shortcode.
"""
import os
import sys
import django

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from creditbook.services.ussd_engine import USSDEngine
from creditbook.models import Shop, Customer
from creditbook.utils import normalize_phone_number


def run_session(phone_number: str, service_code="*384*745#"):
    engine = USSDEngine()
    session_id = f"SIM_{os.urandom(4).hex()}"
    text_history = ""
    step = 0

    print("\n" + "=" * 55)
    print(f"📞 DIALING {service_code} FROM {phone_number}...")
    print("=" * 55)

    while True:
        step += 1
        response = engine.handle_request(
            session_id=session_id,
            service_code=service_code,
            phone_number=phone_number,
            text=text_history
        )

        if response.startswith("CON "):
            screen_content = response[4:]
            print("\n┌── [ USSD PHONE SCREEN ] ──────────────────────┐")
            for line in screen_content.splitlines():
                print(f"│  {line:<45} │")
            print("└───────────────────────────────────────────────┘")
            
            try:
                user_input = input("👉 Enter response: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n[Session Aborted by User]")
                break

            if text_history:
                text_history += f"*{user_input}"
            else:
                text_history = user_input

        elif response.startswith("END "):
            screen_content = response[4:]
            print("\n┌── [ SESSION ENDED ] ──────────────────────────┐")
            for line in screen_content.splitlines():
                print(f"│  {line:<45} │")
            print("└───────────────────────────────────────────────┘\n")
            break
        else:
            print(f"Unexpected response: {response}")
            break


def main():
    print("""
======================================================
   PAYFORWARD CREDIT BOOK - USSD TERMINAL SIMULATOR
   Community Provision Store Credit & Repayment System
======================================================
Choose caller persona:
  1. Store Owner: Madam Paulina Dede Atteh (+233542898745)
  2. Customer in Debt: Kwame Mensah (+233541112233)
  3. Customer with Partial Debt: Kofi Annan (+233543334455)
  4. Custom Phone Number
  5. Exit
""")
    choice = input("Select persona (1-5): ").strip()
    if choice == "1":
        run_session("+233542898745")
    elif choice == "2":
        run_session("+233541112233")
    elif choice == "3":
        run_session("+233543334455")
    elif choice == "4":
        custom = input("Enter custom phone number (e.g. 0541234567): ").strip()
        run_session(normalize_phone_number(custom))
    elif choice == "5":
        print("Goodbye!")
        sys.exit(0)
    else:
        print("Invalid option.")

if __name__ == '__main__':
    main()

