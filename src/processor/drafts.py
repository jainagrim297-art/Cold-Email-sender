"""Draft queue + lead lifecycle + metrics. Human checkpoint: only status 'approved' is ever sent."""
from datetime import datetime, timezone, timedelta

from src.processor.sent_db import _connect

PENDING, APPROVED, REJECTED, SENT, TESTED = "pending", "approved", "rejected", "sent", "tested"
_EXTRA = {"kind": "TEXT DEFAULT 'outreach'", "send_at": "TEXT", "sent_at": "TEXT", "parent_id": "INTEGER",
          "replied": "INTEGER DEFAULT 0", "replied_at": "TEXT", "reply_class": "TEXT", "inbound": "TEXT",
          "flags": "TEXT", "score": "INTEGER", "why": "TEXT", "reject_reason": "TEXT"}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_drafts():
    with _connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, company TEXT, url TEXT, domain TEXT, email TEXT,
            category TEXT, evidence TEXT, subject TEXT, body TEXT,
            status TEXT DEFAULT 'pending', created_at TEXT, reviewed_at TEXT, edited INTEGER DEFAULT 0)""")
        for col, ddl in _EXTRA.items():
            try:
                c.execute(f"ALTER TABLE drafts ADD COLUMN {col} {ddl}")
            except Exception:
                pass
        c.execute("CREATE TABLE IF NOT EXISTS metrics (key TEXT PRIMARY KEY, value INTEGER DEFAULT 0)")
        c.execute("CREATE TABLE IF NOT EXISTS suppressed (email TEXT PRIMARY KEY, reason TEXT, at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS edits (id INTEGER PRIMARY KEY AUTOINCREMENT, draft_id INTEGER, before TEXT, after TEXT, at TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS seen_msgs (msg_id TEXT PRIMARY KEY)")
        c.execute("CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, done INTEGER DEFAULT 0, created_at TEXT)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_draft_domain ON drafts(domain)")


def parse_when(s: str) -> str | None:
    """'' / 'now' -> None (send asap). 'HH:MM' or 'tomorrow HH:MM' (local time) -> UTC iso."""
    s = (s or "").strip().lower()
    if s in ("", "now"):
        return None
    local = datetime.now().astimezone()
    tomorrow = s.startswith("tomorrow")
    if tomorrow:
        s = s[8:].strip()
    h, m = (s or "9:00").split(":")
    t = (local + timedelta(days=1 if tomorrow else 0)).replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    if t <= local:
        t += timedelta(days=1)
    return t.astimezone(timezone.utc).isoformat()


# ------------------------------------------------------------ drafts
def draft_exists(domain: str) -> bool:
    with _connect() as c:
        return c.execute("SELECT 1 FROM drafts WHERE domain=? AND kind='outreach' AND status IN ('pending','approved','sent') LIMIT 1",
                         (domain,)).fetchone() is not None


def add_draft(company, url, domain, email, category, evidence, subject, body, kind="outreach", parent_id=None, inbound=None, flags=None, score=None, why=None) -> int:
    with _connect() as c:
        new_id = c.execute(
            "INSERT INTO drafts (company,url,domain,email,category,evidence,subject,body,created_at,kind,parent_id,inbound,flags,score,why) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (company, url, domain, email.lower(), category, evidence, subject, body, now_iso(), kind, parent_id, inbound, "; ".join(flags) if flags else None, score, why)).lastrowid
    _emit("draft.created", new_id)
    return new_id


def _emit(event: str, draft_id: int, **extra):
    """Notify the optional n8n connector. Never raises."""
    try:
        from src import n8n
        row = _rows("SELECT * FROM drafts WHERE id=?", (draft_id,))
        n8n.emit(event, row[0] if row else {"id": draft_id}, **extra)
    except Exception:
        pass


def _rows(sql, args=()):
    with _connect() as c:
        return [dict(r) for r in c.execute(sql, args)]


def list_drafts(status: str, kind: str | None = None) -> list[dict]:
    order = "COALESCE(score,0) DESC, id"   # best leads first
    if kind:
        return _rows(f"SELECT * FROM drafts WHERE status=? AND kind=? ORDER BY {order}", (status, kind))
    return _rows(f"SELECT * FROM drafts WHERE status=? ORDER BY {order}", (status,))


def due_approved() -> list[dict]:
    return _rows("SELECT * FROM drafts WHERE status='approved' AND (send_at IS NULL OR send_at<=?) ORDER BY id", (now_iso(),))


def scheduled_between(start: str, end: str) -> list[dict]:
    return _rows("SELECT * FROM drafts WHERE status='approved' AND send_at>=? AND send_at<? ORDER BY send_at", (start, end))


REJECT_REASONS = ["wrong person", "bad hook / inaccurate", "not a fit", "too salesy", "other"]


def set_status(draft_id: int, status: str, send_at: str | None = None, reason: str | None = None):
    with _connect() as c:
        c.execute("UPDATE drafts SET status=?, reviewed_at=?, send_at=COALESCE(?, send_at), reject_reason=COALESCE(?, reject_reason) WHERE id=?",
                  (status, now_iso(), send_at, reason, draft_id))
    if status in (APPROVED, REJECTED):
        _emit("draft.approved" if status == APPROVED else "draft.rejected", draft_id, reject_reason=reason)


def mark_sent(draft_id: int, status: str = SENT):
    with _connect() as c:
        c.execute("UPDATE drafts SET status=?, sent_at=? WHERE id=?", (status, now_iso(), draft_id))
    _emit("draft.sent", draft_id, test_mode=(status == TESTED))


def update_content(draft_id: int, subject: str, body: str):
    with _connect() as c:
        old = c.execute("SELECT body FROM drafts WHERE id=?", (draft_id,)).fetchone()
        if old and old["body"] != body:
            c.execute("INSERT INTO edits (draft_id,before,after,at) VALUES (?,?,?,?)", (draft_id, old["body"], body, now_iso()))
        c.execute("UPDATE drafts SET subject=?, body=?, edited=1 WHERE id=?", (subject, body, draft_id))


def recent_edits(n: int = 2) -> list[str]:
    """The founder's own rewrites - used as tone examples for future drafts."""
    return [r["after"] for r in _rows("SELECT after FROM edits ORDER BY id DESC LIMIT ?", (n,))]


# ------------------------------------------------------------ replies / follow-ups
def awaiting_reply() -> list[dict]:
    return _rows("SELECT * FROM drafts WHERE status='sent' AND replied=0 AND kind IN ('outreach','followup') ORDER BY id")


def followup_count(root_id: int) -> int:
    with _connect() as c:
        return c.execute("SELECT COUNT(*) FROM drafts WHERE parent_id=? AND kind='followup' AND status!='rejected'", (root_id,)).fetchone()[0]


def open_followup(root_id: int) -> bool:
    with _connect() as c:
        return c.execute("SELECT 1 FROM drafts WHERE parent_id=? AND kind='followup' AND status IN ('pending','approved')", (root_id,)).fetchone() is not None


def last_touch(root_id: int, root_sent_at: str) -> str:
    with _connect() as c:
        r = c.execute("SELECT MAX(sent_at) FROM drafts WHERE parent_id=? AND kind='followup' AND status='sent'", (root_id,)).fetchone()[0]
    return r or root_sent_at


def mark_replied(draft_id: int, cls: str, inbound: str):
    with _connect() as c:
        c.execute("UPDATE drafts SET replied=1, replied_at=?, reply_class=?, inbound=? WHERE id=?", (now_iso(), cls, inbound[:2000], draft_id))
    _emit("reply.received", draft_id, reply_excerpt=inbound[:300])
    if cls == "interested":
        _emit("lead.interested", draft_id)


def seen(msg_id: str) -> bool:
    with _connect() as c:
        return c.execute("SELECT 1 FROM seen_msgs WHERE msg_id=?", (msg_id,)).fetchone() is not None


def mark_seen(msg_id: str):
    with _connect() as c:
        c.execute("INSERT OR IGNORE INTO seen_msgs VALUES (?)", (msg_id,))


def suppress(email: str, reason: str = "unsubscribe"):
    with _connect() as c:
        c.execute("INSERT OR REPLACE INTO suppressed VALUES (?,?,?)", (email.lower(), reason, now_iso()))


def is_suppressed(email: str) -> bool:
    with _connect() as c:
        return c.execute("SELECT 1 FROM suppressed WHERE email=?", (email.lower(),)).fetchone() is not None


# ------------------------------------------------------------ todos + metrics
def add_todo(title: str):
    with _connect() as c:
        c.execute("INSERT INTO todos (title, created_at) VALUES (?,?)", (title, now_iso()))


def list_todos() -> list[dict]:
    return _rows("SELECT * FROM todos WHERE done=0 ORDER BY id")


def finish_todo(todo_id: int):
    with _connect() as c:
        c.execute("UPDATE todos SET done=1 WHERE id=?", (todo_id,))


def bump(key: str, n: int = 1):
    with _connect() as c:
        c.execute("INSERT INTO metrics(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=value+?", (key, n, n))


def events(field: str, start: str, end: str, where: str = "1=1") -> list[dict]:
    assert field in ("created_at", "sent_at", "replied_at", "reviewed_at")
    return _rows(f"SELECT * FROM drafts WHERE {field}>=? AND {field}<? AND {where}", (start, end))


def stats(manual_min: int, review_min: int, other_manual_min: int = 4) -> dict:
    with _connect() as c:
        m = {r["key"]: r["value"] for r in c.execute("SELECT key,value FROM metrics")}
        rows = c.execute("SELECT kind, status, COUNT(*) n FROM drafts GROUP BY kind, status").fetchall()
        edited = c.execute("SELECT COUNT(*) FROM drafts WHERE edited=1").fetchone()[0]
        replies = c.execute("SELECT COUNT(*) FROM drafts WHERE replied=1").fetchone()[0]
        interested = c.execute("SELECT COUNT(*) FROM drafts WHERE reply_class='interested'").fetchone()[0]
    by_status, saved, created = {}, 0, 0
    for r in rows:
        n = r["n"]
        by_status[r["status"]] = by_status.get(r["status"], 0) + n
        created += n
        saved += n * (manual_min if (r["kind"] or "outreach") == "outreach" else other_manual_min)
        if r["status"] != PENDING:
            saved -= n * review_min
    delivered = by_status.get(SENT, 0)
    return {
        "leads_scanned": m.get("leads_scanned", 0), "drafts_created": created,
        "pending": by_status.get(PENDING, 0), "approved": by_status.get(APPROVED, 0),
        "sent": delivered, "rejected": by_status.get(REJECTED, 0), "edited_by_human": edited,
        "replies": replies, "interested": interested,
        "reply_rate_pct": round(100 * replies / delivered, 1) if delivered else 0.0,
        "est_minutes_saved": max(saved, 0),
    }
