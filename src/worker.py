"""Background loop: send due approved mail, poll inbox, draft follow-ups, post daily digest. Ctrl+C to stop."""
import time
from datetime import datetime

from src import config as C
from src import pipeline
from src import inbox
from src import followups
from src import digest


def _in_hours() -> bool:
    a, b = (int(x) for x in C.SEND_HOURS.split("-"))
    return a <= datetime.now().hour < b


def run_worker():
    pipeline.init()
    print(f"🤖 Worker started (TEST_MODE={C.TEST_MODE}). Sending {C.SEND_HOURS}h, inbox every {C.INBOX_POLL_MIN}m, digest at {C.DIGEST_HOUR}:00.")
    last_inbox = last_follow = 0.0
    last_digest_day = None
    while True:
        now = time.time()
        if _in_hours():
            pipeline.send_approved()
        if now - last_inbox > C.INBOX_POLL_MIN * 60:
            inbox.poll_inbox(); last_inbox = now
        if now - last_follow > 3600:
            followups.create_followups(); last_follow = now
        today = datetime.now().date()
        if datetime.now().hour >= C.DIGEST_HOUR and last_digest_day != today:
            digest.run_digest(); last_digest_day = today
        time.sleep(60)
