"""Demo data so dashboard/digest can be shown without real sends. All rows use domain 'demo.test'."""
from datetime import datetime, timedelta, timezone

from src.processor import drafts
from src.processor.sent_db import _connect


def seed():
    drafts.init_drafts()
    now = datetime.now(timezone.utc)
    iso = lambda d: (now - timedelta(days=d)).isoformat()
    tmr9 = (datetime.now().astimezone().replace(hour=9, minute=0, second=0) + timedelta(days=1)).astimezone(timezone.utc).isoformat()
    rows = [("DEMO Acme", "Hiring and Team Expansion", 4, True), ("DEMO Beta", "Hiring and Team Expansion", 5, False),
            ("DEMO Gamma", "Engineering Infrastructure Scaling", 1, False)]
    for name, cat, age, replied in rows:
        i = drafts.add_draft(name, "https://demo.test", "demo.test", f"{name.split()[1].lower()}@demo.test", cat, "demo evidence", "Hello", "Hi")
        drafts.set_status(i, drafts.SENT); drafts.mark_sent(i)
        with _connect() as c:
            c.execute("UPDATE drafts SET sent_at=? WHERE id=?", (iso(age), i))
        if replied:
            drafts.mark_replied(i, "interested", "Sounds good, let's chat next week!")
            drafts.add_draft(name, "https://demo.test", "demo.test", f"{name.split()[1].lower()}@demo.test", "interested", "Sounds good", "Re: Hello", "Thanks!", kind="reply", parent_id=i)
    drafts.add_draft("DEMO Delta", "https://demo.test", "demo.test", "delta@demo.test", "Hiring and Team Expansion", "demo", "Hello", "Hi")
    j = drafts.add_draft("DEMO Echo", "https://demo.test", "demo.test", "echo@demo.test", "Hiring and Team Expansion", "demo", "Hello", "Hi")
    drafts.set_status(j, drafts.APPROVED, send_at=tmr9)
    print("🌱 Demo data added (domain demo.test). Remove with: python -m src clear-demo")


def clear():
    with _connect() as c:
        c.execute("DELETE FROM drafts WHERE domain='demo.test'")
    print("🧹 Demo data removed.")
