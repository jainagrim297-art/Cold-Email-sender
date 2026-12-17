"""`python -m src doctor` — checks your setup and says exactly what to fix."""
import importlib.util
import imaplib
import os
import smtplib
import sys

import requests

from src import config as C

OK, WARN, BAD = "✅", "⚠️ ", "❌"


def _line(icon, msg, fix=""):
    print(f"{icon} {msg}" + (f"\n     → {fix}" if fix else ""))


def run():
    print("🩺 Founder Outreach Agent — setup check\n")
    _line(OK if sys.version_info >= (3, 10) else BAD, f"Python {sys.version.split()[0]}", "" if sys.version_info >= (3, 10) else "Use Python 3.10+")
    p = C.load_profile()
    _line(OK if p["name"] != "Your Name" else WARN, "Founder profile", "" if p["name"] != "Your Name" else "Edit data/founder_profile.json or the Profile page")
    _line(OK if os.path.exists(C.LEADS_CSV) else WARN, "Leads file", "" if os.path.exists(C.LEADS_CSV) else "python -m src discover  (or import-leads data/sample_leads.csv)")
    _line(OK if C.TEST_MODE else WARN, "TEST_MODE on" if C.TEST_MODE else "TEST_MODE is OFF — mail goes to real leads", "" if C.TEST_MODE else "Set TEST_MODE=true until you trust the drafts")

    # LLM
    from src import llm
    b = llm.get_backend()
    _line(OK if b != "rules" else WARN, f"LLM backend: {b}", "" if b != "rules" else
          "Free options: install Ollama, or set LLM_PROVIDER=groq|gemini + its API key (see .env.example). Rules mode still works.")
    if C.OPENAI_COMPAT_BASE_URL:
        _line(OK if C.OPENAI_COMPAT_API_KEY or "localhost" in C.OPENAI_COMPAT_BASE_URL else WARN, f"OpenAI-compatible endpoint: {C.OPENAI_COMPAT_BASE_URL} · model '{C.OPENAI_COMPAT_MODEL or '?'}'",
              "" if C.OPENAI_COMPAT_MODEL else "Set OPENAI_COMPAT_MODEL")

    # mail
    if not (C.SMTP_USER and C.SMTP_PASSWORD):
        _line(BAD, "Gmail credentials missing", "Add GMAIL_ADDRESS and a Gmail *app password* (GMAIL_PASSWORD) to .env")
    else:
        try:
            with smtplib.SMTP(C.SMTP_HOST, C.SMTP_PORT, timeout=10) as s:
                s.starttls(); s.login(C.SMTP_USER, C.SMTP_PASSWORD)
            _line(OK, "SMTP login works")
        except Exception as e:
            _line(BAD, f"SMTP login failed: {e}", "Use an app password (2-step verification on), not your normal password")
        try:
            m = imaplib.IMAP4_SSL(C.IMAP_HOST, timeout=10) if "timeout" in imaplib.IMAP4_SSL.__init__.__code__.co_varnames else imaplib.IMAP4_SSL(C.IMAP_HOST)
            m.login(C.SMTP_USER, C.SMTP_PASSWORD); m.logout()
            _line(OK, "IMAP login works (inbox agent ready)")
        except Exception as e:
            _line(WARN, f"IMAP login failed: {e}", "Enable IMAP in Gmail settings (needed only for reply handling)")
        dom = C.SMTP_USER.split("@")[-1]
        if dom not in ("gmail.com", "googlemail.com"):
            try:
                import dns.resolver
                spf = any("v=spf1" in str(r) for r in dns.resolver.resolve(dom, "TXT"))
                dmarc = any("v=DMARC1" in str(r) for r in dns.resolver.resolve(f"_dmarc.{dom}", "TXT"))
                _line(OK if spf else WARN, f"SPF for {dom}", "" if spf else "Add an SPF TXT record or mail may land in spam")
                _line(OK if dmarc else WARN, f"DMARC for {dom}", "" if dmarc else "Add a _dmarc TXT record")
            except Exception as e:
                _line(WARN, f"Could not check SPF/DMARC for {dom}: {e}")

    # connectors
    for name, on in (("Slack webhook", C.SLACK_WEBHOOK_URL), ("Discord webhook", C.DISCORD_WEBHOOK_URL),
                     ("ntfy phone alerts", C.NTFY_TOPIC), ("Telegram", C.TELEGRAM_BOT_TOKEN and C.TELEGRAM_CHAT_ID),
                     ("Stripe (read-only)", C.STRIPE_API_KEY)):
        _line(OK if on else "·  ", f"{name}: {'configured' if on else 'not set (optional)'}")
    if C.NTFY_TOPIC or C.TELEGRAM_BOT_TOKEN:
        _line(OK, "Alerts will reach your phone")
    _line(OK if importlib.util.find_spec("playwright") else "·  ", "Playwright " + ("installed" if importlib.util.find_spec("playwright") else "not installed (optional fallback)"))
    try:
        requests.get("https://hn.algolia.com/api/v1/search?query=test&hitsPerPage=1", timeout=8).raise_for_status()
        _line(OK, "Internet + HN API reachable")
    except Exception as e:
        _line(WARN, f"HN API not reachable: {e}", "Check network/proxy; you can still use import-leads")
    print("\nDone. Fix the ❌ items first; ⚠️ items are optional improvements.")
