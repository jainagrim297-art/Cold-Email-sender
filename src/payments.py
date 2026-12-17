"""Optional READ-ONLY Stripe summary (use a restricted key with read access to Charges). Never moves money."""
from datetime import datetime, timezone

import requests

from src import config as C


def summary(since: datetime) -> dict | None:
    if not C.STRIPE_API_KEY:
        return None
    try:
        r = requests.get("https://api.stripe.com/v1/charges", params={"limit": 100, "created[gte]": int(since.timestamp())},
                         headers={"Authorization": f"Bearer {C.STRIPE_API_KEY}"}, timeout=15)
        r.raise_for_status()
        ch = r.json().get("data", [])
    except Exception as e:
        print(f"⚠️ Stripe error: {e}")
        return None
    ok = [c for c in ch if c.get("paid") and not c.get("refunded")]
    cur = (ok[0]["currency"] if ok else "usd").upper()
    emails = {((c.get("billing_details") or {}).get("email") or c.get("receipt_email") or "").lower() for c in ok} - {""}
    return {"currency": cur, "revenue": sum(c["amount"] for c in ok) / 100, "payments": len(ok),
            "failed": sum(1 for c in ch if c.get("status") == "failed"), "emails": emails}
