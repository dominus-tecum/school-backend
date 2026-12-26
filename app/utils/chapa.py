import hashlib
import hmac
import json
import urllib.error
import urllib.request

from app.config import settings


class ChapaError(Exception):
    pass


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}",
        "Content-Type": "application/json",
    }


def _request(method: str, path: str, payload: dict | None = None) -> dict:
    url = f"{settings.CHAPA_API_URL}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {}
        raise ChapaError(body.get("message") or f"Chapa HTTP {e.code}")
    except urllib.error.URLError as e:
        raise ChapaError(f"Chapa unreachable: {e.reason}")


def initialize_transaction(*, tx_ref: str, amount: float, email: str,
                          first_name: str, last_name: str,
                          callback_url: str, return_url: str,
                          title: str = "School fee") -> str:
    data = _request("POST", "/transaction/initialize", {
        "amount": f"{amount:.2f}",
        "currency": "ETB",
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "tx_ref": tx_ref,
        "callback_url": callback_url,
        "return_url": return_url,
        "customization": {"title": title[:50]},
    })
    if data.get("status") != "success":
        raise ChapaError(data.get("message") or "Chapa initialization failed")
    return data["data"]["checkout_url"]


def verify_transaction(tx_ref: str) -> dict:
    data = _request("GET", f"/transaction/verify/{tx_ref}")
    if data.get("status") != "success":
        raise ChapaError(data.get("message") or "Chapa verification failed")
    return data


def verify_webhook(payload_body: bytes, signature: str) -> bool:
    if not signature:
        return False
    secret = settings.CHAPA_WEBHOOK_SECRET or settings.CHAPA_SECRET_KEY
    if not secret:
        return False
    expected = hmac.new(secret.encode("utf-8"), payload_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)