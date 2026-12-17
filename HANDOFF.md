# Project Handoff: Founder Outreach Agent
*Written 17 Dec 2026 so another LLM or developer can continue without the original chat. Project folder: `D:\1styearproject` (Windows).*

## 1. Goal and constraints
**Hackathon:** "AI Agents for Founders Challenge" (higher-ed students). Build an AI agent that saves **measurable time on one concrete step** of an entrepreneurial project, while a **human stays in charge**.
Hard rules from the brief:
- Must run on models anyone can use **for free** (open-weight or free tiers). No paid credits or subscriptions at runtime.
- Must include **at least one human checkpoint**. Teams that design for critical thinking are rewarded.

**The project:** a cold-outreach agent for founders. It finds leads, reads their sites, classifies buying/hiring signals, finds a contact email, drafts a grounded email, and only sends after a human approves. It also handles follow-ups, replies, scheduling, a "tomorrow" to-do plan and a daily report.

**User's working instructions (keep following):** be fast and token-efficient, don't hallucinate API details, don't ask useless questions, add worthwhile features and connectors. The user will plug in an external open-source LLM API later (see §6).

## 2. What the original project was
Original code (by the user): `main.py` sent a hardcoded personal internship pitch to emails found for Show HN startups. It used a TinyLlama + LoRA classifier (`my-b2b-adapter/`, trained by `train.py` on `dataset.jsonl` from `generate_data.py`), Playwright discovery, and a custom email finder (`email_discovery.py`: mailto scraping, name→pattern guessing with SMTP RCPT checks, DuckDuckGo mining) with Hunter/Apollo fallbacks (`enrichment.py`). It had **no human checkpoint** (only `TEST_MODE`), a hardcoded pitch, and an incomplete `requirements.txt`.

## 3. What was built (all committed to the project folder)
- **Human checkpoint:** drafts go into a queue; only `approved` drafts are ever sent. Approve / edit / reject (with reason) / schedule, in a CLI or a Streamlit dashboard.
- **Pluggable free LLM layer** (`src/llm.py`): `ollama` → `openai_compat` → `local` (TinyLlama+LoRA) → `rules` (keyword fallback, zero deps). The LLM only writes a short **grounded hook** from scraped evidence; everything else is the founder's own words from `data/founder_profile.json`.
- **Scoring + explanation** (`scoring.py`): 0–100 lead score with a plain-language "why".
- **Quality guard** (`guard.py`): flags placeholders, unknown links, unverified claims ($, "raised", customers…), long text, missing opt-out. Flagged drafts need an explicit confirm.
- **Learning from edits:** the founder's rewrites are stored (`edits` table) and fed back as tone examples (LLM backends only).
- **Reject reasons + analytics** (`analytics.py`): reply rate by signal and score band, reject reasons, edit rate.
- **Scheduling:** approve with a send time; `worker` sends when due within `SEND_HOURS`.
- **Follow-ups:** after `FOLLOWUP_DAYS` of silence, a nudge **draft** is created (max `MAX_FOLLOWUPS`), needing approval.
- **Inbox agent** (`inbox.py`, IMAP): matches replies by exact sender email, classifies (interested/question/not_now/unsubscribe/other), drafts replies for approval. Unsubscribes go to a suppression list automatically (the only auto-action).
- **Tomorrow planner** (`tasks.py`), **daily report** (`digest.py`, posts to Slack/Discord webhook), optional **read-only Stripe** summary (`payments.py`).
- **Safe sending:** `TEST_MODE`, per-run cap, daily **warm-up cap** (start 3/day, +2/day, ceiling 20), dedupe by email and domain, suppression list, opt-out line.
- **Lead sources:** Show HN (Algolia API, Playwright fallback), RSS/Atom feeds (`LEAD_FEEDS`), CSV import.
- **Dashboard** (`app.py` + `src/ui/`): 6 pages (Review queue master-detail, Tomorrow, Schedule, Analytics, Profile with live preview, Daily report), custom theme, KPI cards, status pills, funnel chart.
- **Dev:** 16 pytest tests (`tests/`), Dockerfile, `ARCHITECTURE.md` (Mermaid diagram), README, demo data (`seed-demo`).

## 4. Architecture / data flow
`sources → scrape site text → classify signal → find email → score → draft (LLM hook + template) → guard flags → HUMAN REVIEW → warm-up capped send → inbox agent (replies) → follow-ups / reply drafts → daily report + tomorrow plan`.
Draft status lifecycle: `pending → approved → sent` (or `rejected`; `tested` when sent in TEST_MODE, so test sends never burn a real lead). Draft `kind`: `outreach | followup | reply`.

## 5. File map (`src/` is a package; run `python -m src <cmd>` or `python src/main.py <cmd>`)
| File | Role |
|---|---|
| `config.py` | env vars, paths, `load_profile()/save_profile()` |
| `llm.py` | backends, `classify`, `draft_email(use_llm=)`, `classify_reply`, `draft_reply`, `short_name` |
| `pipeline.py` | `draft_leads()`, `send_approved()`, `daily_cap()`, `sent_today()` |
| `processor/drafts.py` | SQLite queue + lifecycle, edits, suppression, todos, metrics, `stats()`, `parse_when()` |
| `processor/sent_db.py` | original sent-email DB (`outreach.db`), `_connect()` shared by drafts |
| `scrapers/startup_hunter.py` | discovery; `sources.py` RSS/CSV merge; `email_discovery.py` + `enrichment.py` email finding (Hunter/Apollo optional) |
| `guard.py`, `scoring.py`, `analytics.py` | quality flags, lead score, insights |
| `review.py` | CLI review loop |
| `inbox.py`, `followups.py` | replies, nudges |
| `tasks.py`, `digest.py`, `payments.py`, `worker.py`, `demo.py`, `timeutil.py` | planner, report, Stripe, background loop, demo data, time helpers |
| `cli.py`, `__main__.py`, `main.py` | entry points |
| `ui/theme.py`, `ui/pages.py`, `../app.py` | dashboard |
| `data/founder_profile.json` (private, gitignored), `founder_profile.example.json`, `sample_leads.csv` | profile + sample leads |

Commands: `discover | import-leads <csv> | draft | review | send | run | inbox | followups | tomorrow | digest | analytics | stats | export | worker | seed-demo | clear-demo`. Dashboard: `streamlit run app.py` (needs `streamlit>=1.50`).

## 6. Configuration (`.env`, see `.env.example`; never commit it)
`TEST_MODE` (default true), `MAX_DRAFTS_PER_RUN`, `MAX_SENDS_PER_RUN`, `MAX_SENDS_PER_DAY`, `WARMUP_START/STEP`, `GMAIL_ADDRESS`, `GMAIL_PASSWORD` (Gmail **app password**; used for SMTP and IMAP), `SMTP_HOST/PORT`, `IMAP_HOST`, `LLM_BACKEND` (auto|ollama|openai_compat|local|rules), `OLLAMA_URL/MODEL`, `OPENAI_COMPAT_BASE_URL/MODEL/API_KEY`, `SLACK_WEBHOOK_URL`, `DISCORD_WEBHOOK_URL`, `HUNTER_API_KEY`, `APOLLO_API_KEY`, `STRIPE_API_KEY` (restricted read-only), `FOLLOWUP_DAYS`, `MAX_FOLLOWUPS`, `INBOX_POLL_MIN`, `DIGEST_HOUR`, `SEND_HOURS`, `LEAD_FEEDS`, `MANUAL_MIN_PER_LEAD` (15), `REVIEW_MIN_PER_DRAFT` (2).
**To plug in the user's external open-source API later:** set `LLM_BACKEND=openai_compat` plus `OPENAI_COMPAT_BASE_URL` (…/v1), `OPENAI_COMPAT_MODEL`, optional key. It must expose OpenAI-style `/chat/completions`. If the API differs, edit `_chat()` in `src/llm.py`.

## 7. Status: what is and isn't verified
**Verified (in a sandbox):** 16 pytest tests pass; CLI flows with demo data (follow-ups, tomorrow, digest, analytics, stats); Streamlit app loads on all 6 pages with no exceptions; approve flow; screenshots checked for Review and Analytics.
**NOT verified (sandbox had no network):** live discovery (HN Algolia/Playwright), email finding (SMTP port 25 is often blocked), Gmail SMTP send, IMAP inbox, Ollama / OpenAI-compatible calls, local LoRA load, Slack/Discord webhooks, Stripe response fields (written from memory), Hunter/Apollo (untouched original code; Apollo endpoint may be outdated).

## 8. Known issues / caveats
- Replies are matched by exact sender email only; a lead replying from another address is missed.
- In `TEST_MODE`, sends are marked `tested`, so follow-ups/replies only work on real sends or demo data.
- Company names come from Show HN titles and can be messy; `short_name()` trims at separators.
- RSS leads only work if feed links point at company sites.
- Time saved is an **estimate** (drafts × manual min − review min); the user must replace the defaults with measured numbers.
- Light theme only; mobile layout is whatever Streamlit gives.
- `data/founder_profile.json` holds the user's personal pitch (name, resume link). Keep it private; don't paste it into other tools unless intended. The pitch is still the original internship pitch and should be reworded for a founder audience.
- Dead code the user should delete (the tool could not): `scratch.py`, `scratch2.py`, `scratch3.py`, `check_env.py`, `check_model.py`, `test_gpu.py`, `src/scrapers/discovery.py`, `base.py`, `blog_scrapper.py`, `scrappers.py`, `src/processor/database.py`, `models.py`, `classifier.py`.
- The Dockerfile has not been built or run.

## 9. Remaining to-do before submission
1. `pip install -r requirements.txt`; copy `.env.example` → `.env`; run the manual test checklist: discover → draft → review → send (TEST_MODE) → worker scheduling → inbox (IMAP enabled) → follow-ups.
2. Time 5 leads by hand vs with the agent; put real minutes into `.env`; quote them in the README.
3. Rewrite `founder_profile.json` for the hackathon pitch; read 3 real drafts for accuracy.
4. Record a 2-minute demo (`seed-demo` → Review with a flagged draft → Schedule → Analytics → Daily report).
5. Check `git status` for secrets (`.env`, profile, `*.db`) before pushing; delete dead files.
6. Optional: Razorpay connector, Slack approve buttons (needs a Slack app + public URL), dark mode, Docker verification.

## 10. Environment note for any assistant working on this
The user's machine shell was unavailable (not enough disk space), so work was done by staging files to a cloud sandbox, editing there, and committing back with `device_commit_files`. A tool could not delete files on the device.

## 11. Addendum (17 Dec 2026, later): free integrations + fixes
- Added `LLM_PROVIDER` presets (groq / gemini / openrouter via their OpenAI-compatible endpoints; default model names may go stale, override with `OPENAI_COMPAT_MODEL`), 429 retry in `_chat`.
- Added HN "Who is hiring" lead source (`sources.fetch_hn_hiring`, parser unit-tested; live API untested), careers-page signal (`pipeline.careers_snippet`), ntfy + Telegram alerts (`connectors.notify`), spam-wording flags in `guard.py`, and `python -m src doctor` (`src/doctor.py`).
- UI: top tab bar (Overview, Review, Pipeline, Leads, Tomorrow, Schedule, Analytics, Profile, Report); the sidebar only holds run buttons. Fixed a Python <3.12 f-string syntax error; code now compiles on 3.11. Tests: 20 passing.
