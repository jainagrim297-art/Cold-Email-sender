"""What's working? Reply rate by signal, reject reasons, edit rate, score vs replies."""
from src.processor import drafts


def breakdown() -> dict:
    drafts.init_drafts()
    by_cat = drafts._rows("""SELECT category, COUNT(*) sent, SUM(replied) replies FROM drafts
                             WHERE status='sent' AND kind='outreach' GROUP BY category""")
    for r in by_cat:
        r["replies"] = r["replies"] or 0
        r["rate_pct"] = round(100 * r["replies"] / r["sent"], 1) if r["sent"] else 0.0
    reasons = drafts._rows("SELECT reject_reason r, COUNT(*) n FROM drafts WHERE status='rejected' AND reject_reason IS NOT NULL GROUP BY r ORDER BY n DESC")
    tot = drafts._rows("SELECT COUNT(*) n, SUM(edited) e FROM drafts WHERE status!='pending'")[0]
    bands = drafts._rows("""SELECT CASE WHEN score>=70 THEN 'high (70+)' WHEN score>=45 THEN 'mid (45-69)' ELSE 'low (<45)' END band,
                            COUNT(*) sent, SUM(replied) replies FROM drafts WHERE status='sent' AND score IS NOT NULL GROUP BY band""")
    return {"by_signal": by_cat, "reject_reasons": reasons,
            "edit_rate_pct": round(100 * (tot["e"] or 0) / tot["n"], 1) if tot["n"] else 0.0, "score_bands": bands}


def daily_series(days: int = 14) -> list[dict]:
    """Drafted / Sent / Replies per day (UTC date) for the last N days."""
    from datetime import date, timedelta
    drafts.init_drafts()
    def by_day(col):
        return {r["d"]: r["n"] for r in drafts._rows(f"SELECT substr({col},1,10) d, COUNT(*) n FROM drafts WHERE {col} IS NOT NULL GROUP BY d")}
    c, s_, r = by_day("created_at"), by_day("sent_at"), by_day("replied_at")
    out = []
    for i in range(days - 1, -1, -1):
        d = (date.today() - timedelta(days=i)).isoformat()
        out.append({"date": d, "Drafted": c.get(d, 0), "Sent": s_.get(d, 0), "Replies": r.get(d, 0)})
    return out


def recent_activity(n: int = 8) -> list[dict]:
    drafts.init_drafts()
    ev = []
    for d in drafts._rows("SELECT * FROM drafts"):
        nm = d["company"]
        if d["created_at"]:
            ev.append((d["created_at"], "📝", f"Drafted {d['kind'] or 'outreach'} for {nm}"))
        if d["sent_at"]:
            ev.append((d["sent_at"], "📤", f"Sent to {nm}" + (" (test)" if d["status"] == "tested" else "")))
        if d["replied_at"]:
            ev.append((d["replied_at"], "💬", f"{nm} replied ({d['reply_class']})"))
        if d["status"] == "rejected" and d["reviewed_at"]:
            ev.append((d["reviewed_at"], "🗑️", f"You rejected {nm}" + (f" – {d['reject_reason']}" if d["reject_reason"] else "")))
        if d["status"] == "approved" and d["reviewed_at"]:
            ev.append((d["reviewed_at"], "✅", f"You approved {nm}"))
    ev.sort(reverse=True)
    return [{"ts": t, "icon": i, "text": x} for t, i, x in ev[:n]]
