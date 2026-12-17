"""Auto-create follow-up DRAFTS (never sends) for leads that stayed silent."""
from datetime import datetime, timezone, timedelta

from src import config as C
from src.processor import drafts
from src import llm


def _due(root: dict) -> datetime | None:
    n = drafts.followup_count(root["id"])
    if n >= C.MAX_FOLLOWUPS or drafts.open_followup(root["id"]) or drafts.is_suppressed(root["email"]):
        return None
    last = datetime.fromisoformat(drafts.last_touch(root["id"], root["sent_at"]))
    return last + timedelta(days=C.FOLLOWUP_DAYS)


def due_followups(until: datetime | None = None) -> list[dict]:
    until = until or datetime.now(timezone.utc)
    return [r for r in drafts.awaiting_reply()
            if r["kind"] == "outreach" and r["sent_at"] and (d := _due(r)) and d <= until]


def create_followups() -> int:
    drafts.init_drafts()
    profile, made = C.load_profile(), 0
    for r in due_followups():
        name = llm.short_name(r["company"])
        n = drafts.followup_count(r["id"]) + 1
        body = (f"Hi {name} team,\n\nJust bumping my note from a few days ago in case it got buried. "
                f"{profile['offer']}\n\nEither way, thanks for your time.\n\nBest,\n{profile['name']}\n\n"
                'P.S. If this isn\'t relevant, just reply "no" and I won\'t email again.')
        drafts.add_draft(r["company"], r["url"], r["domain"], r["email"], r["category"], r["evidence"],
                         f"Re: {r['subject']}", body, kind="followup", parent_id=r["id"])
        print(f"🔁 Follow-up #{n} drafted for {r['company']}")
        made += 1
    return made
