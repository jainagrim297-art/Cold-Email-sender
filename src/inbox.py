"""Inbox agent (IMAP, free): finds replies from leads, classifies them, drafts replies for approval."""
import email
import imaplib
from email.header import decode_header, make_header
from email.utils import parseaddr

from src import config as C
from src import llm
from src import connectors
from src.processor import drafts


def _text(msg) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "ignore")
        return ""
    return (msg.get_payload(decode=True) or b"").decode(msg.get_content_charset() or "utf-8", "ignore")


def _strip_quote(t: str) -> str:
    out = []
    for line in t.splitlines():
        if line.startswith(">") or line.lower().startswith("on ") and line.rstrip().endswith("wrote:"):
            break
        out.append(line)
    return "\n".join(out).strip()


def poll_inbox(limit: int = 30) -> int:
    """Returns number of lead replies processed. Only mail from people you contacted is touched."""
    drafts.init_drafts()
    if not C.SMTP_USER or not C.SMTP_PASSWORD:
        print("⚠️ Inbox skipped: GMAIL_ADDRESS/GMAIL_PASSWORD missing.")
        return 0
    waiting = {d["email"]: d for d in drafts.awaiting_reply()}
    if not waiting:
        return 0
    profile, n = C.load_profile(), 0
    try:
        imap = imaplib.IMAP4_SSL(C.IMAP_HOST)
        imap.login(C.SMTP_USER, C.SMTP_PASSWORD)
        imap.select("INBOX", readonly=True)
        _, data = imap.search(None, "SINCE", (__import__("datetime").date.today() - __import__("datetime").timedelta(days=14)).strftime("%d-%b-%Y"))
        for num in reversed(data[0].split()[-200:]):
            if n >= limit:
                break
            _, d = imap.fetch(num, "(BODY.PEEK[])")
            msg = email.message_from_bytes(d[0][1])
            sender = parseaddr(msg.get("From", ""))[1].lower()
            mid = msg.get("Message-ID", f"{sender}-{msg.get('Date')}")
            if sender not in waiting or drafts.seen(mid):
                continue
            drafts.mark_seen(mid)
            lead = waiting[sender]
            body = _strip_quote(_text(msg))
            cls = llm.classify_reply(body)
            drafts.mark_replied(lead["id"], cls, body)
            print(f"📨 Reply from {lead['company']}: {cls}")
            if cls == "unsubscribe":
                drafts.suppress(sender)          # the only safe auto-action
                continue
            subj = str(make_header(decode_header(msg.get("Subject", ""))))
            drafts.add_draft(lead["company"], lead["url"], lead["domain"], sender, cls, body[:600],
                             subj if subj.lower().startswith("re:") else f"Re: {subj}",
                             llm.draft_reply(profile, lead["company"], body, cls), kind="reply", parent_id=lead["id"], inbound=body)
            n += 1
        imap.logout()
    except Exception as e:
        print(f"⚠️ Inbox error: {e}")
    if n:
        connectors.notify(f"📨 {n} lead repl{'y' if n == 1 else 'ies'} - reply drafts are waiting for your review.")
    return n
