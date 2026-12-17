"""Dashboard pages. One function per page; `render()` is the router."""
import os
from datetime import datetime, time as dtime, timedelta, timezone

import altair as alt
import pandas as pd
import streamlit as st

from src import analytics, config as C, digest, followups, inbox, llm, n8n, pipeline
from src.processor import drafts
from src.tasks import tomorrow_tasks
from src.ui.theme import ago, empty, esc, header, kpi, pill, score_tone

PAGES = {"overview": "🏠 Overview", "review": "📥 Review", "pipeline": "🗂️ Pipeline", "leads": "🎯 Leads", "tomorrow": "📅 Tomorrow",
         "schedule": "⏰ Schedule", "analytics": "📈 Analytics", "profile": "👤 Profile", "integrations": "🔌 Integrations", "report": "📊 Report"}
KIND_TONE = {"outreach": "blue", "followup": "violet", "reply": "green"}
PRIO = {1: ("Do first", "red"), 2: ("Today", "amber"), 3: ("Scheduled", "blue"), 4: ("Optional", "gray")}


def _stats():
    return drafts.stats(C.MANUAL_MIN_PER_LEAD, C.REVIEW_MIN_PER_DRAFT)


def _local_to_utc(d, t) -> str:
    return datetime.combine(d, t).astimezone(timezone.utc).isoformat()


# ───────────────────────────────────────────────────────────── shell: top nav + sidebar
def go(page: str):
    st.session_state["nav"] = page


def top_nav() -> str:
    s = _stats()
    mode = pill("TEST MODE", "amber") if C.TEST_MODE else pill("LIVE", "red")
    saved = f"{s['est_minutes_saved'] / 60:.1f} h saved"
    llm_badge = pill("LLM: " + llm.get_backend(), "gray") + (pill("n8n ● on", "violet") if n8n.url() else "")
    st.markdown('<div class="topbar"><div class="brand" style="margin:0"><div class="logo">F</div><div><div class="t">Founder Outreach Agent</div>'
                '<div class="s">You decide. The agent does the legwork.</div></div></div>'
                f'<div class="r">{mode}{llm_badge}{pill(saved, "green")}</div></div>',
                unsafe_allow_html=True)
    pend = s["pending"]
    sel = st.segmented_control("nav", list(PAGES), key="nav", label_visibility="collapsed", default="overview",
                               format_func=lambda k: PAGES[k] + (f" ({pend})" if k == "review" and pend else ""))
    if sel:
        st.session_state["_last_nav"] = sel
    return sel or st.session_state.get("_last_nav", "overview")


def sidebar_actions():
    with st.sidebar:
        st.caption("RUN THE AGENT")
        if st.button("🔍 Find leads & draft", width="stretch", help="Scrape leads and draft emails (nothing is sent)"):
            with st.spinner("Scanning leads and drafting…"):
                n = pipeline.draft_leads()
            st.toast(f"{n} new draft(s) in your queue", icon="📝")
            st.rerun()
        if st.button("📨 Check inbox", width="stretch", help="Read replies and draft responses"):
            with st.spinner("Checking inbox…"):
                n = inbox.poll_inbox()
            st.toast(f"{n} new repl{'y' if n == 1 else 'ies'}", icon="📨")
            st.rerun()
        if st.button("🔁 Draft follow-ups", width="stretch"):
            st.toast(f"{followups.create_followups()} follow-up draft(s)", icon="🔁")
            st.rerun()
        cap, today = pipeline.daily_cap(), pipeline.sent_today()
        st.divider()
        st.caption(f"Warm-up send cap today: {today}/{cap}")
        st.progress(min(today / cap, 1.0) if cap else 0.0)


# ───────────────────────────────────────────────────────────── overview
def _attention() -> list[tuple]:
    pend = drafts.list_drafts(drafts.PENDING)
    out = []
    hot = [d for d in pend if d["kind"] == "reply" and d["category"] == "interested"]
    if hot:
        out.append(("🔥", f"{len(hot)} interested lead{'s' if len(hot) != 1 else ''} replied", "Answer while they're warm", "review", "Review"))
    flagged = [d for d in pend if d.get("flags")]
    if flagged:
        out.append(("🚩", f"{len(flagged)} draft{'s' if len(flagged) != 1 else ''} have checks to read", "Possible unverified claims or links", "review", "Review"))
    rest = [d for d in pend if d not in hot and d not in flagged]
    if rest:
        out.append(("✍️", f"{len(rest)} draft{'s' if len(rest) != 1 else ''} waiting for approval", f"≈ {len(rest) * C.REVIEW_MIN_PER_DRAFT} min of review", "review", "Review"))
    due = drafts.due_approved()
    if due:
        out.append(("📤", f"{len(due)} approved email{'s' if len(due) != 1 else ''} ready to send", "Sends within your warm-up cap", "schedule", "Schedule"))
    from src.followups import due_followups
    fu = due_followups()
    if fu:
        out.append(("🔁", f"{len(fu)} silent lead{'s' if len(fu) != 1 else ''} due a follow-up", "The agent can draft nudges for you", "review", "Review"))
    if not os.path.exists(C.LEADS_CSV):
        out.append(("🎯", "No leads loaded yet", "Find leads or import a CSV", "leads", "Leads"))
    return out


def _onboarding():
    p = C.load_profile()
    steps = [("Personalise your pitch", p["name"] != "Your Name", "profile"),
             ("Connect email (Gmail app password)", bool(C.SMTP_USER and C.SMTP_PASSWORD), None),
             ("Load leads", os.path.exists(C.LEADS_CSV), "leads"),
             ("Approve your first draft", _stats()["approved"] + _stats()["sent"] > 0, "review")]
    done = sum(1 for _, ok, _ in steps if ok)
    if done == len(steps):
        return
    with st.container(border=True):
        st.markdown(f"**Get set up** · {done}/{len(steps)} complete")
        st.progress(done / len(steps))
        for label, ok, page in steps:
            c = st.columns([10, 2])
            c[0].markdown(f'<div class="check"><div class="b {"y" if ok else "n"}">{"✓" if ok else "·"}</div>{esc(label)}</div>', unsafe_allow_html=True)
            if page and not ok:
                c[1].button("Open", key=f"ob_{page}", on_click=go, args=(page,))


def page_overview():
    s = _stats()
    items = _attention()
    n = sum(1 for _ in items)
    hr = datetime.now().hour
    greet = "Good morning" if hr < 12 else "Good afternoon" if hr < 18 else "Good evening"
    first = (C.load_profile()["name"] or "there").split()[0]
    head = f"{n} thing{'s' if n != 1 else ''} need{'' if n != 1 else 's'} your decision" if n else "You're all caught up"
    st.markdown(f'<div class="hero"><div><div class="hi">{esc(greet)}, {esc(first)}</div><h2>{esc(head)}</h2>'
                f'<p>The agent finds and drafts. Nothing is sent until you approve it. So far it has saved you an estimated '
                f'{s["est_minutes_saved"] / 60:.1f} hours.</p></div>'
                f'<div class="big"><b>{s["pending"]}</b><span>awaiting review</span></div></div>', unsafe_allow_html=True)
    st.write("")
    c = st.columns(6)
    kpi(c[0], "Leads scanned", s["leads_scanned"]); kpi(c[1], "Drafts", s["drafts_created"], f"{s['pending']} pending")
    kpi(c[2], "Sent", s["sent"], f"{pipeline.sent_today()} today"); kpi(c[3], "Replies", s["replies"], f"{s['reply_rate_pct']}% rate")
    kpi(c[4], "Interested", s["interested"], "leads"); kpi(c[5], "Hours saved", f"{s['est_minutes_saved'] / 60:.1f}", "estimate")

    st.write("")
    _onboarding()
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.markdown('<div class="sec">Needs your attention</div>', unsafe_allow_html=True)
        if not items:
            empty("✅", "Nothing needs you right now", "New replies and drafts will show up here.")
        for i, (ic, title, sub, page, btn) in enumerate(items):
            a, b = st.columns([7, 1.4])
            a.markdown(f'<div class="acard"><div class="ic">{ic}</div><div class="tx">{esc(title)}<div class="sub">{esc(sub)}</div></div></div>', unsafe_allow_html=True)
            b.button(btn, key=f"att{i}", on_click=go, args=(page,), width="stretch")
        st.markdown('<div class="sec">Last 14 days</div>', unsafe_allow_html=True)
        ds = pd.DataFrame(analytics.daily_series(14)).melt("date", var_name="metric", value_name="count")
        with st.container(border=True):
            st.altair_chart(alt.Chart(ds).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
                x=alt.X("date:N", title=None, axis=alt.Axis(labelAngle=0, labelExpr="slice(datum.value,8,10)")),
                y=alt.Y("count:Q", title=None), xOffset="metric:N",
                color=alt.Color("metric:N", scale=alt.Scale(domain=["Drafted", "Sent", "Replies"], range=["#A5B4FC", "#4F46E5", "#10B981"]), legend=alt.Legend(orient="top", title=None)),
                tooltip=["date", "metric", "count"]).properties(height=210), width="stretch")
    with right:
        st.markdown('<div class="sec">Recent activity</div>', unsafe_allow_html=True)
        act = analytics.recent_activity(8)
        with st.container(border=True):
            if not act:
                st.caption("No activity yet. Find leads to get started.")
            else:
                st.markdown('<div class="tl">' + "".join(
                    f'<div class="it">{a["icon"]} {esc(a["text"])}<div class="when">{ago(a["ts"])}</div></div>' for a in act) + '</div>', unsafe_allow_html=True)
        st.markdown('<div class="sec">Tomorrow</div>', unsafe_allow_html=True)
        with st.container(border=True):
            tt = tomorrow_tasks()[:4]
            for t in tt:
                st.markdown(f"- {t['task']}")
            if not tt:
                st.caption("Nothing queued.")
            st.button("Open full plan", key="open_tmr", on_click=go, args=("tomorrow",))


# ───────────────────────────────────────────────────────────── pipeline (kanban)
def page_pipeline():
    header("Pipeline", "Every conversation, from draft to reply.")
    cols = [("Awaiting review", drafts.list_drafts(drafts.PENDING), "amber"),
            ("Approved", drafts.list_drafts(drafts.APPROVED), "blue"),
            ("Sent · waiting", drafts.awaiting_reply(), "violet"),
            ("Replied", drafts._rows("SELECT * FROM drafts WHERE replied=1 ORDER BY replied_at DESC"), "green"),
            ("Closed", drafts.list_drafts(drafts.REJECTED), "gray")]
    ui = st.columns(len(cols), gap="small")
    for col, (title, rows, tone) in zip(ui, cols):
        cards = ""
        for d in rows[:8]:
            extra = pill(d["reply_class"], "green") if d.get("reply_class") and title == "Replied" else (pill(f"score {d['score']}", score_tone(d["score"])) if d["score"] is not None else "")
            cards += (f'<div class="kcard"><div class="kt">{esc(llm.short_name(d["company"])[:30])}</div>'
                      f'<div style="margin-top:5px">{pill(d["kind"], KIND_TONE.get(d["kind"], "gray"))}{extra}</div>'
                      f'<div class="ks">{esc(d["email"])}</div></div>')
        more = f'<div class="ks" style="text-align:center">+{len(rows) - 8} more</div>' if len(rows) > 8 else ""
        col.markdown(f'<div class="kcol"><div class="kh"><span>{esc(title)}</span><span>{len(rows)}</span></div>{cards or "<div class=ks>—</div>"}{more}</div>', unsafe_allow_html=True)


# ───────────────────────────────────────────────────────────── leads
def page_leads():
    header("Leads", "Where your next conversations come from.")
    from src.scrapers import sources
    from src.scrapers.email_discovery import extract_domain
    a, b = st.columns([3, 2], gap="large")
    with b, st.container(border=True):
        st.markdown("**Add leads**")
        if st.button("🔍 Discover (Show HN + feeds)", width="stretch"):
            from src.scrapers.startup_hunter import run_discovery
            with st.spinner("Discovering…"):
                n = run_discovery()
            st.toast(f"{n} leads found", icon="🎯")
            st.rerun()
        up = st.file_uploader("Import CSV (columns: Company, URL)", type="csv")
        if up is not None and st.button("Import file", width="stretch"):
            path = os.path.join(C.DATA_DIR, "uploaded_leads.csv")
            with open(path, "wb") as f:
                f.write(up.getbuffer())
            st.toast(f"{sources.import_csv(path)} leads in list", icon="✅")
            st.rerun()
    with a:
        if not os.path.exists(C.LEADS_CSV):
            empty("🎯", "No leads yet", "Discover leads automatically or import your own CSV.")
            return
        leads = sources.read_csv(C.LEADS_CSV)
        status = {}
        rank = {"New": 0, "Rejected": 1, "Drafted": 2, "Approved": 3, "Sent": 4, "Replied": 5}
        for d in drafts._rows("SELECT domain,status,replied FROM drafts WHERE kind='outreach'"):
            st_ = "Replied" if d["replied"] else {"pending": "Drafted", "approved": "Approved", "sent": "Sent", "tested": "Sent", "rejected": "Rejected"}.get(d["status"], "New")
            if rank[st_] >= rank.get(status.get(d["domain"], "New"), 0):
                status[d["domain"]] = st_
        df = pd.DataFrame([{"Company": llm.short_name(r["Company"]), "Website": r["URL"], "Status": status.get(extract_domain(r["URL"]), "New")} for r in leads])
        q = st.text_input("Search", placeholder="Filter by company or site", label_visibility="collapsed")
        if q:
            df = df[df.apply(lambda r: q.lower() in f"{r['Company']} {r['Website']}".lower(), axis=1)]
        st.caption(f"{len(df)} leads · {sum(df.Status == 'New')} new")
        st.dataframe(df, hide_index=True, width="stretch", height=min(38 + 35 * len(df), 420),
                     column_config={"Website": st.column_config.LinkColumn("Website", display_text=r"https?://(?:www\.)?([^/]+)"),
                                    "Status": st.column_config.TextColumn("Status")})


# ───────────────────────────────────────────────────────────── review
def page_review():
    s = _stats()
    header("Review queue", "Every message needs your approval. Best leads first.")
    c = st.columns(5)
    kpi(c[0], "Awaiting you", s["pending"], "drafts")
    kpi(c[1], "Approved", s["approved"], "ready to send")
    kpi(c[2], "Sent", s["sent"], f"{s['replies']} replies · {s['reply_rate_pct']}%")
    kpi(c[3], "Interested", s["interested"], "leads")
    kpi(c[4], "You edited", s["edited_by_human"], "drafts")
    st.write("")

    pending = drafts.list_drafts(drafts.PENDING)
    if not pending:
        empty("🎉", "Inbox zero", "Nothing waiting for review. Use “Find leads” in the sidebar to draft new outreach.")
        return
    ids = [d["id"] for d in pending]
    if st.session_state.get("sel") not in ids:
        st.session_state["sel"] = ids[0]

    left, right = st.columns([2, 5], gap="large")
    with left:
        st.caption(f"{len(pending)} DRAFT{'S' if len(pending) != 1 else ''}")
        for d in pending:
            sel = d["id"] == st.session_state["sel"]
            if st.button(f"{llm.short_name(d['company'])[:26]}  ·  {d['score'] if d['score'] is not None else '–'}",
                         key=f"pick{d['id']}", width="stretch", type="primary" if sel else "secondary"):
                st.session_state["sel"] = d["id"]
                st.rerun()
            st.markdown(pill(d["kind"], KIND_TONE.get(d["kind"], "gray")) + (pill("flagged", "red") if d.get("flags") else ""),
                        unsafe_allow_html=True)

    d = next(x for x in pending if x["id"] == st.session_state["sel"])
    with right, st.container(border=True):
        st.markdown(f"### {esc(llm.short_name(d['company']))}")
        st.markdown(pill(d["kind"], KIND_TONE.get(d["kind"], "gray")) + pill(f"score {d['score']}" if d["score"] is not None else "unscored", score_tone(d["score"]))
                    + pill(d["category"] or "—", "gray") + f'<span class="meta">to {esc(d["email"])} · <a href="{esc(d["url"])}" target="_blank">{esc(d["url"])}</a></span>',
                    unsafe_allow_html=True)
        t_draft, t_prev, t_ev, t_flag = st.tabs(["✍️ Draft", "👁 Preview", "🔎 Evidence & reasoning", f"🚩 Checks ({len((d.get('flags') or '').split('; ')) if d.get('flags') else 0})"])
        with t_draft:
            subj = st.text_input("Subject", d["subject"], key=f"s{d['id']}")
            body = st.text_area("Message", d["body"], height=320, key=f"b{d['id']}")
        with t_prev:
            pv_s, pv_b = st.session_state.get(f"s{d['id']}", d["subject"]), st.session_state.get(f"b{d['id']}", d["body"])
            st.markdown(f'<div class="mail"><div class="mailhead"><b>From</b>{esc(C.SMTP_USER or "you")}<br><b>To</b>{esc(d["email"])}<br><b>Subject</b>{esc(pv_s)}</div>{esc(pv_b)}</div>', unsafe_allow_html=True)
        with t_ev:
            if d.get("inbound"):
                st.markdown("**Their reply**")
                st.markdown(f'<div class="mail">{esc(d["inbound"][:1200])}</div>', unsafe_allow_html=True)
            else:
                st.markdown("**What the AI read on their site**")
                st.markdown(f'<div class="mail">{esc((d["evidence"] or "")[:900])}</div>', unsafe_allow_html=True)
            if d.get("why"):
                st.markdown(f"**Why this lead:** {esc(d['why'])}")
        with t_flag:
            if d.get("flags"):
                for f in d["flags"].split("; "):
                    st.markdown(f'<div class="flag">🚩 {esc(f)}</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="ok">✓ No automatic flags. Still read it: is every claim true, and is this the right person?</div>', unsafe_allow_html=True)

        st.divider()
        ack = True
        if d.get("flags"):
            ack = st.checkbox("I've checked the flags and the recipient", key=f"k{d['id']}")
        mode = st.radio("When", ["Send now", "Schedule"], horizontal=True, key=f"m{d['id']}", label_visibility="collapsed")
        send_at = None
        if mode == "Schedule":
            tom = datetime.now() + timedelta(days=1)
            c1, c2 = st.columns(2)
            day = c1.date_input("Date", tom.date(), key=f"d{d['id']}")
            tm = c2.time_input("Time", dtime(9, 0), key=f"t{d['id']}")
            send_at = _local_to_utc(day, tm)
        a, r, sk = st.columns([2, 2, 1])
        if a.button("✅ Approve" + (" & schedule" if send_at else ""), type="primary", width="stretch", disabled=not ack, key=f"ok{d['id']}"):
            if (subj, body) != (d["subject"], d["body"]):
                drafts.update_content(d["id"], subj, body)
            drafts.set_status(d["id"], drafts.APPROVED, send_at=send_at)
            st.toast("Approved" + (" and scheduled" if send_at else ""), icon="✅")
            st.rerun()
        with r.popover("🗑️ Reject", width="stretch"):
            reason = st.selectbox("Why?", drafts.REJECT_REASONS, key=f"x{d['id']}")
            if st.button("Confirm reject", key=f"rej{d['id']}", width="stretch"):
                drafts.set_status(d["id"], drafts.REJECTED, reason=reason)
                st.toast("Rejected", icon="🗑️")
                st.rerun()
        if sk.button("Skip", width="stretch", key=f"skip{d['id']}"):
            st.session_state["sel"] = ids[(ids.index(d["id"]) + 1) % len(ids)]
            st.rerun()


# ───────────────────────────────────────────────────────────── tomorrow
def page_tomorrow():
    tasks = tomorrow_tasks()
    header("Tomorrow", "A prioritised plan built from your pipeline.")
    total = sum(t["min"] for t in tasks)
    c = st.columns(3)
    kpi(c[0], "Tasks", len(tasks)); kpi(c[1], "Focus time", f"{total} min", "estimated"); kpi(c[2], "Top priority", sum(1 for t in tasks if t["p"] == 1), "do first")
    st.write("")
    if not tasks:
        empty("☀️", "Clear day", "Nothing queued for tomorrow. Add your own tasks below.")
    for p in (1, 2, 3, 4):
        group = [t for t in tasks if t["p"] == p]
        if not group:
            continue
        label, tone = PRIO[p]
        st.markdown(pill(label, tone), unsafe_allow_html=True)
        with st.container(border=True):
            for t in group:
                row = st.columns([12, 1, 3])
                row[0].write(t["task"])
                row[2].caption(f"~{t['min']} min" if t["min"] else "")
                if t.get("todo_id") and row[1].button("✓", key=f"done{t['todo_id']}", help="Mark done"):
                    drafts.finish_todo(t["todo_id"])
                    st.rerun()
    with st.form("addtodo", clear_on_submit=True):
        c1, c2 = st.columns([6, 1])
        new = c1.text_input("Add a task", placeholder="e.g. Prepare investor update", label_visibility="collapsed")
        if c2.form_submit_button("Add", width="stretch") and new.strip():
            drafts.add_todo(new.strip())
            st.rerun()


# ───────────────────────────────────────────────────────────── schedule
def page_schedule():
    header("Schedule", "Approved mail waiting to go out.")
    rows = drafts.list_drafts(drafts.APPROVED)
    cap, today = pipeline.daily_cap(), pipeline.sent_today()
    c = st.columns(3)
    kpi(c[0], "Queued", len(rows)); kpi(c[1], "Sent today", f"{today}/{cap}", "warm-up cap")
    kpi(c[2], "Due now", len(drafts.due_approved()))
    st.write("")
    if not rows:
        empty("⏰", "Nothing scheduled", "Approve a draft in the review queue — choose “Schedule” to pick a send time.")
        return
    df = pd.DataFrame([{"Lead": r["company"], "To": r["email"], "Type": r["kind"],
                        "Sends": datetime.fromisoformat(r["send_at"]).astimezone().strftime("%a %d %b, %H:%M") if r["send_at"] else "Next send run"}
                       for r in rows])
    st.dataframe(df, hide_index=True, width="stretch")
    if drafts.due_approved() and st.button("📤 Send due mail now", type="primary"):
        with st.spinner("Sending…"):
            n = pipeline.send_approved()
        st.toast(f"Sent {n}", icon="📤")
        st.rerun()
    st.caption("Run `python -m src worker` to send on schedule, poll replies and post the daily report automatically.")


# ───────────────────────────────────────────────────────────── analytics
def page_analytics():
    header("Analytics", "What's working, and where your time goes.")
    s, a = _stats(), analytics.breakdown()
    c = st.columns(4)
    kpi(c[0], "Hours saved", f"{s['est_minutes_saved'] / 60:.1f}"); kpi(c[1], "Reply rate", f"{s['reply_rate_pct']}%", f"{s['replies']} of {s['sent']}")
    kpi(c[2], "You edit", f"{a['edit_rate_pct']}%", "of reviewed drafts"); kpi(c[3], "Rejected", s["rejected"])
    st.write("")
    funnel = pd.DataFrame({"stage": ["Scanned", "Drafted", "Approved", "Sent", "Replied", "Interested"],
                           "n": [s["leads_scanned"], s["drafts_created"], s["approved"] + s["sent"], s["sent"], s["replies"], s["interested"]]})
    l, r = st.columns(2, gap="large")
    with l, st.container(border=True):
        st.markdown("**Pipeline funnel**")
        st.altair_chart(alt.Chart(funnel).mark_bar(cornerRadiusEnd=6, color="#4F46E5").encode(
            y=alt.Y("stage:N", sort=list(funnel.stage), title=None), x=alt.X("n:Q", title=None),
            tooltip=["stage", "n"]).properties(height=240), width="stretch")
    with r, st.container(border=True):
        st.markdown("**Why you reject drafts**")
        if a["reject_reasons"]:
            rr = pd.DataFrame(a["reject_reasons"]).rename(columns={"r": "reason", "n": "count"})
            st.altair_chart(alt.Chart(rr).mark_bar(cornerRadiusEnd=6, color="#F59E0B").encode(
                y=alt.Y("reason:N", sort="-x", title=None), x=alt.X("count:Q", title=None)).properties(height=240), width="stretch")
        else:
            st.caption("No rejections yet.")
    l2, r2 = st.columns(2, gap="large")
    with l2, st.container(border=True):
        st.markdown("**Reply rate by signal**")
        st.dataframe(pd.DataFrame(a["by_signal"]) if a["by_signal"] else pd.DataFrame({"info": ["Send some mail first"]}), hide_index=True, width="stretch")
    with r2, st.container(border=True):
        st.markdown("**Reply rate by lead score**")
        st.dataframe(pd.DataFrame(a["score_bands"]) if a["score_bands"] else pd.DataFrame({"info": ["Send some mail first"]}), hide_index=True, width="stretch")
    st.caption("Time saved is an estimate: drafts × manual minutes − review minutes. Set your own measured values in .env.")


# ───────────────────────────────────────────────────────────── profile
def page_profile():
    header("Profile", "Your words, used in every draft. The AI only writes a short grounded opening.")
    p = C.load_profile()
    form, prev = st.columns([3, 2], gap="large")
    with form, st.form("profile"):
        name = st.text_input("Your name", p["name"]); role = st.text_input("Role", p.get("role", ""))
        intro = st.text_area("Intro", p["intro"], height=110); offer = st.text_area("Offer / ask", p["offer"], height=80)
        subject = st.text_input("Subject line", p["subject"], help="{company} is replaced automatically")
        cal = st.text_input("Calendar link", p.get("calendar_link", ""))
        pp = st.text_area("Proof points (one per line)", "\n".join(p.get("proof_points", [])), height=90)
        lk = st.text_area("Links (Name: url, one per line)", "\n".join(f"{k}: {v}" for k, v in p.get("links", {}).items()), height=80)
        sig = st.multiselect("Signals to target", ["Hiring and Team Expansion", "Engineering Infrastructure Scaling", "General Company News"], p["target_signals"])
        if st.form_submit_button("Save profile", type="primary"):
            p.update(name=name, role=role, intro=intro, offer=offer, subject=subject, calendar_link=cal, target_signals=sig,
                     proof_points=[x.strip() for x in pp.splitlines() if x.strip()],
                     links={k.strip(): v.strip() for k, _, v in (l.partition(": ") for l in lk.splitlines()) if k and v})
            C.save_profile(p)
            st.toast("Profile saved", icon="✅")
            st.rerun()
    with prev:
        st.caption("LIVE PREVIEW (saved profile)")
        subj, body = llm.draft_email(p, "Acme Labs", "https://acme.example", "Hiring and Team Expansion", "", use_llm=False)
        st.markdown(f'<div class="mail"><b>{esc(subj)}</b>\n\n{esc(body)}</div>', unsafe_allow_html=True)


# ───────────────────────────────────────────────────────────── report
def page_report():
    header("Daily report", "The analyst's end-of-day summary. It recommends; you decide.")
    text = digest.build_digest()
    with st.container(border=True):
        st.markdown(text)
    a, b, _ = st.columns([2, 2, 4])
    a.download_button("⬇️ Download .md", text, file_name=f"report-{datetime.now():%Y-%m-%d}.md", width="stretch")
    if b.button("📣 Save & post to Slack/Discord", width="stretch"):
        digest.run_digest()
        st.toast("Report saved" + (" and posted" if (C.SLACK_WEBHOOK_URL or C.DISCORD_WEBHOOK_URL) else " (no webhook configured)"), icon="📊")


# ───────────────────────────────────────────────────────────── integrations
N8N_RECIPES = [("lead.interested", "Create a CRM row (Notion / Sheets / HubSpot) and a calendar hold"),
               ("reply.received", "Ping #sales on Slack or WhatsApp with the reply excerpt"),
               ("draft.created", "Alert you on your phone that new drafts need review"),
               ("draft.sent", "Append to a Google Sheet for your own reporting")]


def page_integrations():
    header("Integrations", "Connect n8n so your own workflows react to the agent. Events go out only: n8n can never approve or send.")
    log = n8n.recent_log(12)
    ok_n = sum(1 for r in log if r["ok"])
    c = st.columns(3)
    kpi(c[0], "n8n", "Connected" if n8n.url() else "Not set", "webhook URL saved" if n8n.url() else "paste a Webhook node URL")
    kpi(c[1], "Events on", len(n8n.enabled_events()), f"of {len(n8n.EVENTS)} event types")
    kpi(c[2], "Recent deliveries", f"{ok_n}/{len(log)}" if log else "–", "succeeded (last 12)")
    st.write("")
    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            st.markdown("##### 🔌 n8n webhook")
            wurl = st.text_input("Webhook URL", n8n.url(), placeholder="http://localhost:5678/webhook/founder-outreach", disabled=bool(C.N8N_WEBHOOK_URL),
                                 help="Create a Webhook node in n8n (POST) and paste its Production URL. Set via .env to lock this field.")
            wsec = st.text_input("Secret (optional, sent as X-Webhook-Secret)", n8n.secret(), type="password", disabled=bool(C.N8N_WEBHOOK_SECRET))
            evs = st.multiselect("Send these events", list(n8n.EVENTS), n8n.enabled_events())
            a, b, _ = st.columns([2, 2, 3])
            if a.button("💾 Save", type="primary", width="stretch"):
                n8n.save_settings(wurl, wsec, evs)
                st.toast("Integration saved", icon="✅")
                st.rerun()
            if b.button("📡 Send test event", width="stretch"):
                ok, detail = n8n.send_test()
                st.toast(("Delivered · " if ok else "Failed · ") + detail, icon="✅" if ok else "⚠️")
                st.rerun()
        st.markdown("##### Recent deliveries")
        if log:
            rows = [{"When": ago(r["at"]), "Event": r["event"], "Lead": r["company"] or "–", "Result": ("✅ " if r["ok"] else "⚠️ ") + r["detail"]} for r in log]
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            empty("📡", "No deliveries yet", "Save a webhook URL, then send a test event or approve a draft.")
    with right:
        with st.container(border=True):
            st.markdown("##### Ideas for your n8n workflow")
            for ev, idea in N8N_RECIPES:
                st.markdown(pill(ev, "violet") + f'<span class="meta">{esc(idea)}</span>', unsafe_allow_html=True)
                st.write("")
            st.caption("Payload: event, draft_id, company, email, kind, category, score, status, reply_class. Filter out `test.ping` with an IF node.")
        st.markdown('<div class="ok">🔒 Human checkpoint preserved: this connector has no way to approve, edit or send.</div>', unsafe_allow_html=True)


PAGE_FUNCS = {"overview": page_overview, "pipeline": page_pipeline, "leads": page_leads, "review": page_review, "tomorrow": page_tomorrow, "schedule": page_schedule,
              "analytics": page_analytics, "profile": page_profile, "integrations": page_integrations, "report": page_report}


def render():
    pipeline.init()
    sidebar_actions()
    page = top_nav()
    st.write("")
    PAGE_FUNCS[page]()
