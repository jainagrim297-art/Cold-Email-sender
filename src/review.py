"""Human checkpoint CLI: approve / edit / reject (with reason) every draft before anything is sent."""
import os
import subprocess
import tempfile

from src.processor import drafts


def _edit(text: str) -> str:
    editor = os.getenv("EDITOR") or ("notepad" if os.name == "nt" else "nano")
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False, encoding="utf-8") as f:
        f.write(text)
        path = f.name
    subprocess.call([editor, path])
    with open(path, "r", encoding="utf-8") as f:
        out = f.read()
    os.remove(path)
    return out.strip()


def _reason() -> str:
    for i, r in enumerate(drafts.REJECT_REASONS, 1):
        print(f"  {i}. {r}")
    pick = input("Why? (number, Enter=other) > ").strip()
    return drafts.REJECT_REASONS[int(pick) - 1] if pick.isdigit() and 1 <= int(pick) <= len(drafts.REJECT_REASONS) else "other"


def review_loop():
    drafts.init_drafts()
    queue = drafts.list_drafts(drafts.PENDING)
    if not queue:
        print("📭 Nothing to review.")
        return
    for i, d in enumerate(queue, 1):
        print("\n" + "═" * 70)
        print(f"[{i}/{len(queue)}] #{d['id']} [{d['kind']}]  {d['company']}  →  {d['email']}")
        print(f"Signal: {d['category']}   Score: {d['score']}   Site: {d['url']}")
        if d.get("why"):
            print(f"Why this lead: {d['why']}")
        print(f"Their reply: {d['inbound'][:300]}" if d.get("inbound") else f"Evidence the AI saw: {(d['evidence'] or '')[:300]}...")
        print("─" * 70 + f"\nSubject: {d['subject']}\n\n{d['body']}\n" + "─" * 70)
        if d.get("flags"):
            print(f"🚩 CHECK: {d['flags']}")
        print("⚠️  Is every claim true? Is this the right person?")
        while True:
            a = input("[a]pprove  [e]dit  [r]eject  [s]kip  [q]uit > ").strip().lower()
            if a == "a":
                if d.get("flags") and input("Flags present - approve anyway? (y/N) > ").strip().lower() != "y":
                    continue
                when = input("Send when? (Enter=now, 'HH:MM', or 'tomorrow HH:MM') > ")
                drafts.set_status(d["id"], drafts.APPROVED, send_at=drafts.parse_when(when)); print("✅ approved"); break
            if a == "e":
                new = _edit(d["body"])
                if new and new != d["body"]:
                    drafts.update_content(d["id"], d["subject"], new)
                    d["body"], d["flags"] = new, None
                    print("✏️  updated (flags cleared - re-read it):\n" + new)
                continue
            if a == "r":
                drafts.set_status(d["id"], drafts.REJECTED, reason=_reason()); print("🗑️  rejected"); break
            if a == "s":
                break
            if a == "q":
                return
