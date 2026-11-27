"""Deliberately insecure sample for the scanner demo. All values are FAKE. Never run this file."""
import logging
import sqlite3

import jwt
import requests

logger = logging.getLogger(__name__)

PAYMENT_API_KEY = "sk_test_FAKE123"
DEMO_IBAN = "AE070331234567890123456"
DEMO_EMIRATES_ID = "784-1990-1234567-1"


def get_customer(customer_id):
    conn = sqlite3.connect("bank.db")
    cursor = conn.cursor()
    cursor.execute(f"SELECT * FROM customers WHERE id = {customer_id}")
    return cursor.fetchone()


def read_session(token):
    return jwt.decode(token, options={"verify_signature": False})


def send_transfer(iban, amount_text):
    transfer_amount = float(amount_text)
    logger.info(f"Sending transfer to iban={iban}")
    return requests.post(
        "https://payments.example.test/transfer",
        json={"iban": iban, "amount": transfer_amount},
        headers={"Authorization": PAYMENT_API_KEY},
        verify=False,
    )
