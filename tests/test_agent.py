from datetime import datetime, timedelta, timezone

from src import config as C, connectors, followups, guard, llm, pipeline, scoring
from src.scrapers import sources

PROFILE = {"name": "Ada", "intro": "I build things.", "offer": "Chat?", "links": {"Site": "https://ada.dev"},
           "proof_points": [], "subject": "Hi {company}", "target_signals": ["Hiring and Team Expansion"]}


def _mk(d, status="pending", email="a@x.com", domain="x.com", **kw):
    i = d.add_draft("X", "https://x.com", domain, email, "Hiring and Team Expansion", "ev", "S", "B", **kw)
    if status != "pending":
        d.set_status(i, status)
    return i


# ---- the human checkpoint ----------------------------------------------------
def test_only_approved_is_sent(db, monkeypatch):
    sent = []
    monkeypatch.setattr(connectors, "send_email", lambda to, s, b: sent.append(to) or True)
    _mk(db, "pending", "p@x.com", "p.com")
    _mk(db, "rejected", "r@x.com", "r.com")
    _mk(db, "approved", "ok@x.com", "ok.com")
    assert pipeline.send_approved() == 1
    assert sent == ["ok@x.com"]


def test_scheduled_mail_waits(db, monkeypatch):
    monkeypatch.setattr(connectors, "send_email", lambda *a: True)
    i = _mk(db, "pending")
    db.set_status(i, "approved", send_at=(datetime.now(timezone.utc) + timedelta(hours=5)).isoformat())
    assert pipeline.send_approved() == 0


def test_suppressed_never_sent(db, monkeypatch):
    sent = []
    monkeypatch.setattr(connectors, "send_email", lambda to, s, b: sent.append(to) or True)
    _mk(db, "approved", "no@x.com")
    db.suppress("NO@x.com")
    pipeline.send_approved()
    assert sent == []


def test_warmup_cap_limits_first_day(db, monkeypatch):
    monkeypatch.setattr(connectors, "send_email", lambda *a: True)
    for n in range(6):
        _mk(db, "approved", f"u{n}@d{n}.com", f"d{n}.com")
    assert pipeline.send_approved() == C.WARMUP_START  # day 0 cap


def test_test_mode_does_not_burn_leads(db, monkeypatch):
    monkeypatch.setattr(C, "TEST_MODE", True)
    monkeypatch.setattr(connectors, "send_email", lambda *a: True)
    i = _mk(db, "approved")
    pipeline.send_approved()
    assert db.list_drafts("tested")[0]["id"] == i and not db.list_drafts("sent")


# ---- follow-ups & replies ----------------------------------------------------
def _sent(db, days_ago, **kw):
    i = _mk(db, "sent", **kw)
    with db._connect() as c:
        c.execute("UPDATE drafts SET sent_at=? WHERE id=?", ((datetime.now(timezone.utc) - timedelta(days=days_ago)).isoformat(), i))
    return i


def test_followup_due_after_silence(db):
    _sent(db, 5)
    assert followups.create_followups() == 1
    assert followups.create_followups() == 0          # an open follow-up already exists


def test_no_followup_if_replied_or_too_soon(db):
    i = _sent(db, 5, email="r@x.com", domain="r.com")
    db.mark_replied(i, "interested", "yes")
    _sent(db, 1, email="s@x.com", domain="s.com")
    assert followups.create_followups() == 0


def test_reply_classifier():
    assert llm.classify_reply("Please remove me from your list") == "unsubscribe"
    assert llm.classify_reply("Sounds good, let's chat next week") == "interested"
    assert llm.classify_reply("What is the pay?") == "question"


# ---- critical-thinking helpers ----------------------------------------------
def test_guard_flags_risky_drafts():
    bad = "Hi, we raised $5M! Visit https://evil.example.com [Company]"
    flags = " | ".join(guard.check(bad, PROFILE, evidence="", lead_url="https://x.com"))
    assert "Unknown link" in flags and "Unfilled placeholder" in flags and "Unverified claim" in flags and "No opt-out" in flags


def test_guard_passes_clean_draft():
    _, body = llm.draft_email(PROFILE, "Acme", "https://acme.com", "Hiring and Team Expansion", "hiring engineers")
    assert guard.check(body, PROFILE, "hiring engineers", "https://acme.com") == []


def test_scoring_prefers_personal_addresses():
    a, _ = scoring.score_lead("Hiring and Team Expansion", "we are hiring engineers", "jane@acme.com", "acme.com", ["Hiring and Team Expansion"])
    b, _ = scoring.score_lead("Hiring and Team Expansion", "we are hiring engineers", "info@acme.com", "acme.com", ["Hiring and Team Expansion"])
    assert a > b


def test_edits_are_recorded_for_learning(db):
    i = _mk(db)
    db.update_content(i, "S", "my own words")
    assert db.recent_edits(1) == ["my own words"] and db.stats(15, 2)["edited_by_human"] == 1


def test_reject_reason_and_analytics(db):
    from src import analytics
    i = _mk(db)
    db.set_status(i, "rejected", reason="wrong person")
    assert analytics.breakdown()["reject_reasons"][0]["r"] == "wrong person"


def test_parse_when():
    assert db_parse("") is None
    t = datetime.fromisoformat(db_parse("tomorrow 09:30")).astimezone()
    assert (t.hour, t.minute) == (9, 30) and t > datetime.now().astimezone()


def db_parse(s):
    from src.processor.drafts import parse_when
    return parse_when(s)


# ---- lead sources ------------------------------------------------------------
def test_feed_parsing_rss_and_atom():
    rss = "<rss><channel><item><title>Acme</title><link>https://acme.com</link></item></channel></rss>"
    atom = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Beta</title><link href="https://beta.io"/></entry></feed>'
    assert sources.parse_feed(rss)[0]["URL"] == "https://acme.com"
    assert sources.parse_feed(atom)[0]["URL"] == "https://beta.io"


def test_merge_dedupes_by_domain():
    a = [{"Company": "A", "URL": "https://acme.com/x", "HN_URL": ""}]
    b = [{"Company": "A2", "URL": "https://www.acme.com", "HN_URL": ""}, {"Company": "B", "URL": "https://b.io", "HN_URL": ""}]
    assert len(sources.merge(a, b)) == 2


# ---- free integrations -------------------------------------------------------
def test_provider_presets():
    base, model, key = C.resolve_provider({"LLM_PROVIDER": "groq", "GROQ_API_KEY": "k"})
    assert "groq" in base and model and key == "k"
    assert C.resolve_provider({"LLM_PROVIDER": "groq", "OPENAI_COMPAT_MODEL": "x"})[1] == "x"
    assert C.resolve_provider({}) == ("", "", "")


def test_hn_hiring_comment_parser():
    good = 'Acme Robotics | Berlin | Remote OK | Full-time<p>We build arms. <a href="https://acme.example/jobs?ref=hn">site</a>'
    assert sources.parse_hiring_comment(good, "1")["Company"] == "Acme Robotics"
    assert sources.parse_hiring_comment(good, "1")["URL"].startswith("https://acme.example")
    board_only = 'Beta | NYC<p><a href="https://boards.greenhouse.io/beta">apply</a>'
    assert sources.parse_hiring_comment(board_only, "2") is None


def test_guard_spam_words():
    flags = " ".join(guard.check("ACT NOW!! Limited time GUARANTEE!! BUY TODAY", PROFILE))
    assert "Spammy wording" in flags and "exclamation" in flags


def test_notify_is_silent_without_config():
    connectors.notify("hello")   # no webhook/ntfy/telegram configured → must not raise


# ---- n8n connector (outbound only) -------------------------------------------
def test_n8n_events_fire_and_never_approve(db, monkeypatch):
    from src import n8n
    sent = []
    monkeypatch.setattr(C, "N8N_WEBHOOK_URL", "http://n8n.test/webhook/x")
    monkeypatch.setattr(n8n, "SETTINGS_PATH", "/nonexistent/integrations.json")
    monkeypatch.setattr(n8n, "_run", lambda fn, *a: fn(*a))
    monkeypatch.setattr(n8n, "_send", lambda url, body: sent.append(body["event"]))
    i = _mk(db)
    db.set_status(i, db.APPROVED)
    db.mark_sent(i)
    db.mark_replied(i, "interested", "let's chat")
    assert sent == ["draft.created", "draft.approved", "draft.sent", "reply.received", "lead.interested"]
    assert not hasattr(n8n, "approve")          # n8n has no way to approve


def test_n8n_is_silent_without_url(db, monkeypatch):
    from src import n8n
    monkeypatch.setattr(C, "N8N_WEBHOOK_URL", "")
    monkeypatch.setattr(n8n, "SETTINGS_PATH", "/nonexistent/integrations.json")
    monkeypatch.setattr(n8n, "_run", lambda *a: (_ for _ in ()).throw(AssertionError("should not send")))
    _mk(db)


def test_n8n_dashboard_settings_and_event_toggle(db, monkeypatch, tmp_path):
    from src import n8n
    sent = []
    monkeypatch.setattr(C, "N8N_WEBHOOK_URL", "")
    monkeypatch.setattr(n8n, "SETTINGS_PATH", str(tmp_path / "i.json"))
    monkeypatch.setattr(n8n, "_run", lambda fn, *a: fn(*a))
    monkeypatch.setattr(n8n, "_send", lambda url, body: sent.append(body["event"]))
    n8n.save_settings("http://n8n.test/webhook/y", "", ["draft.approved", "lead.interested"])
    i = _mk(db)                                  # draft.created is switched off
    db.set_status(i, db.APPROVED)
    assert sent == ["draft.approved"]
