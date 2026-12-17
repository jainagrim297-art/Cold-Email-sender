"""discover → classify → enrich → score → draft(+guard) → [human review] → send(warm-up capped)"""
import csv
import os
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

from src import config as C
from src import connectors, guard, llm, scoring
from src.processor import drafts
from src.processor.sent_db import init_db, already_contacted, already_contacted_domain, record_sent
from src.scrapers.email_discovery import extract_domain
from src.scrapers.enrichment import find_best_email
from src.timeutil import local_day_range

UA = {"User-Agent": "Mozilla/5.0 (compatible; FounderOutreachAgent/1.0)"}


def init():
    init_db()
    drafts.init_drafts()


def scrape_text(url: str) -> str:
    try:
        r = requests.get(url, headers=UA, timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for t in soup(["script", "style", "nav", "footer"]):
            t.extract()
        return " ".join(p.get_text(" ", strip=True) for p in soup.find_all(["p", "h1", "h2", "li"]))[:1500]
    except Exception as e:
        print(f"  ⚠️ Could not read {url}: {e}")
        return ""


def careers_snippet(url: str) -> str:
    """Free hiring confirmation: does the site have a careers/jobs page with open roles?"""
    from urllib.parse import urlparse
    u = urlparse(url)
    base = f"{u.scheme}://{u.netloc}"
    for path in ("/careers", "/jobs"):
        try:
            r = requests.get(base + path, headers=UA, timeout=5)
            if r.ok:
                text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
                if any(k in text.lower() for k in ("open positions", "open roles", "apply", "we're hiring", "join us", "join our team")):
                    return f"CAREERS PAGE ({path}): {text[:300]}"
        except Exception:
            continue
    return ""


def draft_leads(limit: int | None = None) -> int:
    """Create scored, guard-checked drafts for high-intent leads. Sends nothing."""
    init()
    profile = C.load_profile()
    limit = limit or C.MAX_DRAFTS_PER_RUN
    if not os.path.exists(C.LEADS_CSV):
        print("❌ No leads file. Run: python -m src discover   (or import-leads <csv>)")
        return 0
    with open(C.LEADS_CSV, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    made = 0
    for row in rows:
        if made >= limit:
            print(f"🛑 Draft limit ({limit}) reached.")
            break
        company, url, hn = row["Company"], row["URL"], row.get("HN_URL", "")
        domain = extract_domain(url)
        drafts.bump("leads_scanned")
        if already_contacted_domain(domain) or drafts.draft_exists(domain):
            print(f"⏭️  {company}: already handled ({domain})")
            continue
        print(f"\n🔍 {company}")
        text = scrape_text(url)
        if not text:
            continue
        if C.CHECK_CAREERS:
            extra = careers_snippet(url)
            if extra:
                text = (text + " " + extra)[:1900]
                print("💼 careers page found")
        category = llm.classify(text)
        print(f"🎯 {category}")
        if category not in profile["target_signals"]:
            continue
        email = find_best_email(url, hn)
        if not email or already_contacted(email) or drafts.is_suppressed(email):
            print("⏸️  No new contact email — skipped.")
            continue

        subject, body = llm.draft_email(profile, company, url, category, text, examples=drafts.recent_edits(2))
        score, why = scoring.score_lead(category, text, email, domain, profile["target_signals"])
        flags = guard.check(body, profile, text, url)
        did = drafts.add_draft(company, url, domain, email, category, text[:600], subject, body,
                               flags=flags, score=score, why=why)
        print(f"📝 Draft #{did} (score {score}{', ⚠️ ' + '; '.join(flags) if flags else ''}) → {email}")
        made += 1

    if made:
        connectors.notify(f"📝 {made} new outreach draft(s) are waiting for your review.")
    return made


def daily_cap() -> int:
    """Warm-up: start small, grow daily, never exceed MAX_SENDS_PER_DAY. Protects sender reputation."""
    first = drafts._rows("SELECT MIN(sent_at) m FROM drafts WHERE status='sent'")[0]["m"]
    days = (datetime.now(timezone.utc) - datetime.fromisoformat(first)).days if first else 0
    return min(C.MAX_SENDS_PER_DAY, C.WARMUP_START + C.WARMUP_STEP * days)


def sent_today() -> int:
    s, e, _ = local_day_range(0)
    return len(drafts.events("sent_at", s, e, "status='sent'"))


def send_approved() -> int:
    """Send ONLY human-approved drafts whose send_at has arrived, within the warm-up cap."""
    init()
    budget = C.MAX_SENDS_PER_RUN
    if not C.TEST_MODE:
        budget = min(budget, daily_cap() - sent_today())
        if budget <= 0:
            print(f"🛑 Daily warm-up cap reached ({daily_cap()}/day). Remaining mail waits for tomorrow.")
            return 0
    sent = 0
    for d in drafts.due_approved():
        if sent >= budget:
            print("🛑 Send limit reached for this run.")
            break
        if drafts.is_suppressed(d["email"]):
            drafts.set_status(d["id"], drafts.REJECTED, reason="unsubscribed")
            print(f"⛔ #{d['id']} {d['email']} unsubscribed — dropped.")
            continue
        first_touch = (d["kind"] or "outreach") == "outreach"
        if first_touch and not C.TEST_MODE and (already_contacted(d["email"]) or already_contacted_domain(d["domain"])):
            drafts.set_status(d["id"], drafts.REJECTED, reason="duplicate")
            print(f"⏭️  #{d['id']} already contacted — dropped.")
            continue
        if connectors.send_email(d["email"], d["subject"], d["body"]):
            if C.TEST_MODE:
                drafts.mark_sent(d["id"], drafts.TESTED)   # doesn't burn the real lead
            else:
                if first_touch:
                    record_sent(d["email"], d["company"], d["category"], domain=d["domain"])
                drafts.mark_sent(d["id"], drafts.SENT)
            sent += 1
    return sent
