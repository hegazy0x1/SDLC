"""Safe version of the banking sample: parameterized SQL, Decimal, secrets from env vars."""
import logging
import os
import sqlite3
from decimal import Decimal

import jwt
import requests

logger = logging.getLogger(__name__)

PAYMENT_API_KEY = os.environ.get("PAYMENT_API_KEY")
JWT_SECRET = os.environ.get("JWT_SECRET")


def get_customer(customer_id):
    conn = sqlite3.connect("bank.db")
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM customers WHERE id = ?", (customer_id,))
    return cursor.fetchone()


def read_session(session_jwt):
    return jwt.decode(session_jwt, JWT_SECRET, algorithms=["HS256"])


def send_transfer(beneficiary, amount_text, transfer_id):
    transfer_amount = Decimal(amount_text)
    logger.info("Sending transfer %s", transfer_id)
    return requests.post(
        "https://payments.example.test/transfer",
        json={"beneficiary": beneficiary, "amount": str(transfer_amount)},
        headers={"Authorization": PAYMENT_API_KEY},
        timeout=10,
    )
