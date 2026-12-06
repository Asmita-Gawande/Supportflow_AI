"""
Pretends to be a customer channel (email or chat) that sends messages
automatically to the SupportFlow AI webhook.

Run:  python auto_intake_demo.py 5      (sends 5 messages)
"""

import os
import random
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_URL = os.getenv("WEBHOOK_URL", "http://127.0.0.1:8001/webhook/inbound")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
DELAY_SECONDS = 8

CUSTOMERS = ["Asha", "Ravi", "Meera", "Karan", "Sana", "Vikram"]

SAMPLE_MESSAGES = [
    "Where is my order? The delivery has not arrived yet.",
    "I want to return the shoes I bought last week.",
    "Please cancel my order, I ordered it by mistake.",
    "I am very frustrated, my refund is still pending!",
    "What is your return policy for damaged items?",
    "Hello, I have a question about my account.",
    "My order arrived late and the box was damaged.",
    "I need a refund immediately, this is urgent.",
]


def main():
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    headers = {"X-Webhook-Secret": WEBHOOK_SECRET} if WEBHOOK_SECRET else {}

    for number in range(1, count + 1):
        payload = {
            "customer_name": random.choice(CUSTOMERS),
            "message": random.choice(SAMPLE_MESSAGES),
            "order_id": f"ORD-{random.randint(1000, 9999)}",
        }

        try:
            response = requests.post(
                WEBHOOK_URL, json=payload, headers=headers, timeout=120
            )
        except requests.exceptions.RequestException:
            print("Cannot reach the API. Is uvicorn running on port 8001?")
            break

        if response.status_code == 200:
            ticket = response.json()
            print(
                f"[{number}/{count}] Ticket #{ticket['ticket_id']} created -> "
                f"{ticket['intent']} / {ticket['decision']}"
            )
        else:
            print(f"[{number}/{count}] Failed: {response.status_code} {response.text}")

        if number < count:
            time.sleep(DELAY_SECONDS)


if __name__ == "__main__":
    main()