"""End-of-day analyst: numbers → short report → file + Slack/Discord. Recommends only; you decide."""
import os
from datetime import datetime, timezone

from src import config as C
from src import connectors
from src import llm
from src import payments
from src.processor import drafts
from src.tasks import _local_day_range, tomorrow_tasks


def build_digest() -> str:
    drafts.init_drafts()
    start, end, d0 = _local_day_range(0)
    created = drafts.events("created_at", start, end)
    sent = drafts.events("sent_at", start, end, "status='sent'")
    replied = drafts.events("replied_at", start, end)
    reviewed = drafts.events("reviewed_at", start, end)
    s = drafts.stats(C.MANUAL_MIN_PER_LEAD, C.REVIEW_MIN_PER_DRAFT)
    cls = {}
    for r in replied:
        cls[r["reply_class"]] = cls.get(r["reply_class"], 0) + 1
    edited = sum(1 for r in reviewed if r["edited"])
    rej = sum(1 for r in reviewed if r["status"] == "rejected")

    L = [f"# Daily report - {d0:%a %d %b %Y}", "",
         f"- Drafts created: **{len(created)}** · reviewed by you: **{len(reviewed)}** ({edited} edited, {rej} rejected)",
         f"- Emails sent: **{len(sent)}** · replies: **{len(replied)}** {cls or ''}",
         f"- Lifetime: {s['sent']} sent, {s['replies']} replies ({s['reply_rate_pct']}%), {s['interested']} interested",
         f"- Time saved so far (est.): **{s['est_minutes_saved'] / 60:.1f} h**"]
    pay = payments.summary(d0)
    if pay:
        lead_emails = {d["email"] for d in drafts._rows("SELECT email FROM drafts WHERE replied=1")}
        matched = len(pay["emails"] & lead_emails)
        L.append(f"- Payments today: **{pay['revenue']:.2f} {pay['currency']}** from {pay['payments']} charge(s), {pay['failed']} failed, {matched} from outreach leads")

    from src import analytics
    an = analytics.breakdown()
    if an["by_signal"]:
        best = max(an["by_signal"], key=lambda r: r["rate_pct"])
        L.append(f"- Best signal so far: **{best['category']}** ({best['rate_pct']}% reply rate on {best['sent']} sent)")
    if an["reject_reasons"]:
        L.append("- You rejected drafts for: " + ", ".join(f"{r['r']} ×{r['n']}" for r in an["reject_reasons"][:3]))

    tasks = tomorrow_tasks()
    L += ["", "## Tomorrow"] + [f"- {t['task']}" for t in tasks[:8]] if tasks else ["", "## Tomorrow", "- Nothing queued."]
    if llm.get_backend() in ("ollama", "openai_compat"):
        tip = llm._chat("You are a concise sales-ops analyst. From the numbers, give exactly 3 short, concrete suggestions. Do not invent numbers.", "\n".join(L), max_tokens=150)
        if tip:
            L += ["", "## Suggestions (AI - verify before acting)", tip]
    L += ["", f"_Reply rate under ~5% after 20+ sends usually means the hook or targeting needs work - edit rates ({edited}/{len(reviewed) or 1}) show how much you rewrite._"] if len(sent) else []
    return "\n".join(L)


def run_digest() -> str:
    text = build_digest()
    out = os.path.join(C.DATA_DIR, "digests")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{datetime.now():%Y-%m-%d}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    connectors.notify(text[:3500])
    print(text, f"\n\n💾 saved → {path}")
    return text
