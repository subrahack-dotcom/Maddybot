"""PanelPay REST API client for Maddy X Store."""
import asyncio
import io
import re
import aiohttp
import qrcode
from config import PANELPAY_API_KEY, PANELPAY_API_URL

BASE_URL = PANELPAY_API_URL.rstrip("/")
_session = None
_session_lock = asyncio.Lock()

def _timeout():
    return aiohttp.ClientTimeout(total=25, connect=6, sock_connect=6, sock_read=18)

async def _get_session():
    global _session
    if _session is None or _session.closed:
        async with _session_lock:
            if _session is None or _session.closed:
                connector = aiohttp.TCPConnector(limit=30, limit_per_host=20, ttl_dns_cache=600, keepalive_timeout=45)
                _session = aiohttp.ClientSession(timeout=_timeout(), connector=connector, headers={"Accept": "application/json", "Authorization": f"Bearer {PANELPAY_API_KEY}"})
    return _session

async def close_panelpay_session():
    global _session
    if _session is not None and not _session.closed:
        await _session.close()
    _session = None

def _require_config():
    if not PANELPAY_API_KEY:
        raise RuntimeError("PANELPAY_API_KEY is not configured in Railway Variables")
    if not BASE_URL.startswith("https://"):
        raise RuntimeError("PANELPAY_API_URL must be a public HTTPS URL")

async def _request(method: str, path: str, **kwargs):
    _require_config()
    session = await _get_session()
    async with session.request(method, f"{BASE_URL}{path}", **kwargs) as response:
        try:
            body = await response.json(content_type=None)
        except Exception as exc:
            raise RuntimeError(f"PanelPay returned invalid JSON (HTTP {response.status})") from exc
        if response.status >= 400:
            message = body.get("error") if isinstance(body, dict) else None
            raise RuntimeError(f"PanelPay API HTTP {response.status}: {str(message or 'request failed')[:200]}")
        if not isinstance(body, dict) or not isinstance(body.get("data"), dict):
            raise RuntimeError("PanelPay returned an unexpected API response")
        return body["data"]

async def create_qr(amount: float, customer_name: str = "Customer", customer_phone: str = "", note: str = ""):
    """Create a PanelPay order and generate a Telegram-ready QR image from its UPI link."""
    amount = round(float(amount), 2)
    if amount <= 0:
        raise ValueError("Payment amount must be greater than zero")
    reference = re.sub(r"[^A-Za-z0-9_-]", "_", str(note or "MaddyXStore"))[:64]
    data = await _request("POST", "/api/public/v1/orders", json={"amount": f"{amount:.2f}", "order_reference": reference})
    order_id = str(data.get("id") or "")
    upi_link = str(data.get("upi_link") or "")
    try:
        returned_amount = round(float(data.get("amount")), 2)
    except (TypeError, ValueError):
        raise RuntimeError("PanelPay returned an invalid order amount")
    if not re.fullmatch(r"ord_[A-Za-z0-9_-]{1,40}", order_id) or not upi_link.startswith("upi://pay?"):
        raise RuntimeError("PanelPay response is missing a valid order ID or UPI payment link")
    if abs(returned_amount - amount) >= 0.005:
        raise RuntimeError("PanelPay returned an amount that does not match the Maddy X Store order")
    qr = qrcode.make(upi_link)
    output = io.BytesIO()
    qr.save(output, format="PNG")
    return {"order_id": order_id, "amount": returned_amount, "upi_link": upi_link, "payment_url": str(data.get("payment_url") or ""), "qr_bytes": output.getvalue(), "expires_at": data.get("expires_at")}

async def verify_payment(panelpay_order_id: str, expected_amount: float):
    """Read an order; PanelPay checks its verified receiving-account payment alerts when pending."""
    panelpay_order_id = str(panelpay_order_id or "").strip()
    if not re.fullmatch(r"ord_[A-Za-z0-9_-]{1,40}", panelpay_order_id):
        raise ValueError("Invalid PanelPay order ID")
    data = await _request("GET", f"/api/public/v1/orders/{panelpay_order_id}")
    returned_id = str(data.get("id") or "")
    status = str(data.get("status") or "unknown").lower()
    try:
        paid_amount = round(float(data.get("amount") or 0), 2)
    except (TypeError, ValueError):
        paid_amount = 0.0
    if returned_id != str(panelpay_order_id):
        raise RuntimeError("PanelPay verification mismatch: order ID does not match")
    amount_matches = abs(paid_amount - round(float(expected_amount), 2)) < 0.005
    is_paid = status == "paid" and amount_matches
    if status == "paid" and not amount_matches:
        raise RuntimeError("PanelPay verification mismatch: paid amount does not match")
    if status in ("expired", "late_payment", "failed", "cancelled"):
        return False, status.upper(), paid_amount
    return is_paid, status.upper(), paid_amount
