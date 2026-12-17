"""Optional n8n connector: OUTBOUND events only. Point it at an n8n 'Webhook' node (env N8N_WEBHOOK_URL or the Integrations tab).
n8n can notify, log to a CRM/Sheet or book a call, but it can never approve or send: approval stays a human click."""
import json
import os
import threading
from datetime import datetime, timezone

import requests

from src import config as C

EVENTS = ("draft.created", "draft.approved", "draft.rejected", "draft.sent", "reply.received", "lead.interested")
SETTINGS_PATH = os.path.join(C.DATA_DIR, "integrations.json")   # written by the dashboard; env vars win if set


# ----------------------------------------------------------------- settings (env first, then dashboard file)
def _saved() -> dict:
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def url() -> str:
    return C.N8N_WEBHOOK_URL or _saved().get("url", "")


def secret() -> str:
    return C.N8N_WEBHOOK_SECRET or _saved().get("secret", "")


def enabled_events() -> list[str]:
    ev = _saved().get("events")
    return [e for e in EVENTS if e in ev] if isinstance(ev, list) else list(EVENTS)


def save_settings(webhook_url: str, webhook_secret: str, events: list[str]):
    os.makedirs(C.DATA_DIR, exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump({"url": webhook_url.strip(), "secret": webhook_secret.strip(), "events": [e for e in events if e in EVENTS]}, f)


# ----------------------------------------------------------------- delivery log (SQLite)
def _log(event: str, company: str | None, ok: bool, detail: str):
    try:
        from src.processor.sent_db import _connect
        with _connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS n8n_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, event TEXT, company TEXT, ok INTEGER, detail TEXT)")
            c.execute("INSERT INTO n8n_log (at,event,company,ok,detail) VALUES (?,?,?,?,?)",
                      (datetime.now(timezone.utc).isoformat(), event, company, int(ok), detail[:200]))
    except Exception:
        pass


def recent_log(n: int = 12) -> list[dict]:
    try:
        from src.processor.sent_db import _connect
        with _connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS n8n_log (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, event TEXT, company TEXT, ok INTEGER, detail TEXT)")
            return [dict(r) for r in c.execute("SELECT * FROM n8n_log ORDER BY id DESC LIMIT ?", (n,))]
    except Exception:
        return []


# ----------------------------------------------------------------- sending
def _send(target: str, body: dict) -> tuple[bool, str]:
    headers = {"Content-Type": "application/json"}
    if secret():
        headers["X-Webhook-Secret"] = secret()
    try:
        r = requests.post(target, data=json.dumps(body), headers=headers, timeout=5)
        ok, detail = r.ok, f"HTTP {r.status_code}"
    except Exception as e:                      # never let an integration break the agent
        ok, detail = False, str(e)[:120]
        print(f"  ⚠️ n8n webhook failed: {e}")
    _log(body.get("event", "?"), body.get("company"), ok, detail)
    return ok, detail


def _run(fn, *a):
    threading.Thread(target=fn, args=a, daemon=True).start()


def emit(event: str, draft: dict | None = None, **extra):
    """Fire-and-forget. Silent no-op when no webhook URL is set or the event is switched off."""
    target = url()
    if not target or event not in EVENTS or event not in enabled_events():
        return
    d = draft or {}
    body = {"event": event, "draft_id": d.get("id"), "company": d.get("company"), "email": d.get("email"),
            "kind": d.get("kind"), "category": d.get("category"), "score": d.get("score"), "status": d.get("status"),
            "reply_class": d.get("reply_class"), **extra}
    _run(_send, target, body)


def send_test() -> tuple[bool, str]:
    """Synchronous test ping from the dashboard (event 'test.ping', not in EVENTS so workflows can filter it out)."""
    target = url()
    if not target:
        return False, "No webhook URL set"
    return _send(target, {"event": "test.ping", "company": "Test", "message": "Hello from Founder Outreach Agent"})
