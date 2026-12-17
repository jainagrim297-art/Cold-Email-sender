"""'Tomorrow' planner: turns the agent's state into a prioritised to-do list."""
from datetime import datetime, timedelta, timezone

from src import config as C
from src.processor import drafts
from src.followups import due_followups


from src.timeutil import local_day_range as _local_day_range


def tomorrow_tasks() -> list[dict]:
    drafts.init_drafts()
    start, end, _ = _local_day_range(1)
    t = []
    replies = drafts.list_drafts(drafts.PENDING, "reply")
    for r in replies:
        icon = "🔥" if r["category"] == "interested" else "💬"
        t.append({"p": 1 if r["category"] == "interested" else 2, "task": f"{icon} Review reply to {r['company']} ({r['category']})", "min": C.REVIEW_MIN_PER_DRAFT})
    for r in drafts._rows("SELECT * FROM drafts WHERE reply_class='interested' AND status='sent'"):
        t.append({"p": 1, "task": f"📞 Book a call with {r['company']} (they replied interested)", "min": 10})
    pend = [d for d in drafts.list_drafts(drafts.PENDING) if d["kind"] != "reply"]
    if pend:
        t.append({"p": 2, "task": f"✍️ Review {len(pend)} outreach/follow-up draft(s)", "min": len(pend) * C.REVIEW_MIN_PER_DRAFT})
    for d in drafts.scheduled_between(start, end):
        t.append({"p": 3, "task": f"⏰ Scheduled send: {d['company']} at {datetime.fromisoformat(d['send_at']).astimezone():%H:%M}", "min": 0})
    due = due_followups(datetime.now(timezone.utc) + timedelta(days=1))
    if due:
        t.append({"p": 3, "task": f"🔁 {len(due)} follow-up(s) will be drafted for silent leads", "min": 0})
    if drafts.stats(1, 1)["pending"] + len(drafts.list_drafts(drafts.APPROVED)) == 0:
        t.append({"p": 4, "task": "🔍 Queue is empty - run discovery for fresh leads", "min": 3})
    for td in drafts.list_todos():
        t.append({"p": 3, "task": f"📝 {td['title']}", "min": 0, "todo_id": td["id"]})
    return sorted(t, key=lambda x: x["p"])
