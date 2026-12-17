"""Outbound connectors: SMTP mail, Slack/Discord/Telegram/ntfy alerts, CSV export."""
import csv
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import requests

from src import config as C


def send_email(to: str, subject: str, body: str) -> bool:
    if not C.SMTP_USER or not C.SMTP_PASSWORD:
        print("❌ GMAIL_ADDRESS / GMAIL_PASSWORD (app password) missing in .env")
        return False
    recipient = C.SMTP_USER if C.TEST_MODE else to
    if C.TEST_MODE:
        subject = f"[TEST → {to}] {subject}"
    msg = MIMEMultipart()
    msg["From"], msg["To"], msg["Subject"] = C.SMTP_USER, recipient, subject
    msg.attach(MIMEText(body, "plain", "utf-8"))
    try:
        with smtplib.SMTP(C.SMTP_HOST, C.SMTP_PORT, timeout=30) as s:
            s.starttls()
            s.login(C.SMTP_USER, C.SMTP_PASSWORD)
            s.send_message(msg)
        print(f"✅ Sent to {recipient}" + (" (TEST MODE)" if C.TEST_MODE else ""))
        return True
    except Exception as e:
        print(f"❌ Send failed: {e}")
        return False


def notify(text: str):
    """Ping Slack and/or Discord (incoming webhooks) if configured. Silent otherwise."""
    _push_extra(text)
    for url, key in ((C.SLACK_WEBHOOK_URL, "text"), (C.DISCORD_WEBHOOK_URL, "content")):
        if url:
            try:
                requests.post(url, json={key: text}, timeout=10)
            except Exception as e:
                print(f"  ⚠️ webhook failed: {e}")


def _push_extra(text: str):
    if C.NTFY_TOPIC:
        try:
            requests.post(f"{C.NTFY_SERVER}/{C.NTFY_TOPIC}", data=text[:3500].encode("utf-8"), headers={"Title": "Founder Outreach Agent"}, timeout=10)
        except Exception as e:
            print(f"  ⚠️ ntfy failed: {e}")
    if C.TELEGRAM_BOT_TOKEN and C.TELEGRAM_CHAT_ID:
        try:
            requests.post(f"https://api.telegram.org/bot{C.TELEGRAM_BOT_TOKEN}/sendMessage",
                          json={"chat_id": C.TELEGRAM_CHAT_ID, "text": text[:4000]}, timeout=10)
        except Exception as e:
            print(f"  ⚠️ telegram failed: {e}")


def export_csv(rows: list[dict], path: str):
    if not rows:
        return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"📄 Exported {len(rows)} rows → {path}")
