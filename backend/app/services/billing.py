"""Razorpay integration (orders + checkout signature verification)."""

import hashlib
import hmac
import logging

import httpx

from app.config import Settings

log = logging.getLogger(__name__)

_RAZORPAY_ORDERS_URL = "https://api.razorpay.com/v1/orders"


class BillingError(Exception):
    pass


def create_order(settings: Settings, *, amount_paise: int, receipt: str) -> str:
    """Create a Razorpay order and return its id."""
    try:
        response = httpx.post(
            _RAZORPAY_ORDERS_URL,
            auth=(settings.razorpay_key_id or "", settings.razorpay_key_secret or ""),
            json={"amount": amount_paise, "currency": "INR", "receipt": receipt},
            timeout=20,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        log.warning("Razorpay order creation failed: %s", type(exc).__name__)
        raise BillingError("Could not start the payment. Please try again.") from exc
    order_id = response.json().get("id")
    if not isinstance(order_id, str):
        raise BillingError("Could not start the payment. Please try again.")
    return order_id


def verify_payment_signature(*, order_id: str, payment_id: str, signature: str, key_secret: str) -> bool:
    expected = hmac.new(key_secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)
