# Founder Outreach Agent — AI Agents for Founders Challenge

**Step automated:** lead research → contact discovery → first-draft outreach → follow-ups → reply drafting → daily report.
**Measured time saved:** ≈15 min of manual work per lead → ≈2 min of review *(replace with your own timings in `.env`; `python -m src stats` shows the total)*.
**Human checkpoint:** every email, follow-up and reply is approved, edited or rejected (with a reason) by you before sending.
**Free runtime:** open-weight only (Ollama, any OpenAI-compatible open server, local TinyLlama+LoRA) or zero-dependency keyword rules. No paid API needed — Hunter/Apollo are optional.

## Quick start (2 minutes, no network scraping needed)
```bash
pip install -r requirements.txt
cp .env.example .env                                   # Gmail app password; keep TEST_MODE=true
cp data/founder_profile.example.json data/founder_profile.json
python -m src seed-demo && streamlit run app.py        # see the full dashboard with demo data
```
Real run: `python -m src run` (discover → draft → review → send). No internet for discovery? `python -m src import-leads data/sample_leads.csv`.

Commands: `discover | import-leads | draft | review | send | run | inbox | followups | tomorrow | digest | analytics | stats | export | worker | seed-demo | clear-demo` (`python src/main.py <cmd>` also works).

## Designed for critical thinking
- Each draft shows the **evidence the AI saw**, a **score with reasons**, and **🚩 guard flags** (unverified claims, unknown links, placeholders). Flagged drafts need an explicit confirm.
- The LLM only writes a short hook grounded in scraped text; the rest is your own words.
- You reject with a reason; edits and reasons feed analytics, and your edits become tone examples for future drafts.

## Automation (all behind your approval)
Scheduled sends · follow-up drafts after silence · IMAP inbox agent (unsubscribes → suppression list) · "Tomorrow" planner · daily report to Slack/Discord · optional read-only Stripe revenue · warm-up daily send cap.

## Safety & ethics
`TEST_MODE=true` sends only to yourself. Per-run and daily warm-up caps, dedupe by email and domain, opt-out line in every email, suppression list honoured everywhere. Use only for relevant, one-to-one outreach; follow the anti-spam laws of your region.

## Plug in your open-source API
Set `LLM_BACKEND=openai_compat`, `OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_MODEL`.

## Dev
`pip install -r requirements-dev.txt && pytest` (16 tests, no network) · `docker build -t founder-agent . && docker run -p 8501:8501 founder-agent` · see `ARCHITECTURE.md`.
Optional local model: `pip install -r requirements-ml.txt` (`train.py`, `generate_data.py` retrain the LoRA).

## Free integrations (no paid plan needed)
| What | How to enable |
|---|---|
| Free hosted LLMs | `LLM_PROVIDER=groq` + `GROQ_API_KEY`, or `gemini` + `GEMINI_API_KEY`, or `openrouter` (free-tier models). Or run Ollama locally. |
| "Ask HN: Who is hiring?" leads | on by default (`HN_HIRING=true`), companies with a built-in hiring signal |
| Careers-page check | on by default (`CHECK_CAREERS=true`), confirms hiring from `/careers` or `/jobs` |
| Phone alerts | `NTFY_TOPIC=<secret-topic>` (ntfy app, no account) or Telegram bot token + chat id |
| Spam-wording check | built into the draft guard |
| n8n workflows | `N8N_WEBHOOK_URL=<n8n Webhook node URL>`: events `draft.created`, `draft.approved`, `draft.rejected`, `draft.sent`, `reply.received`, `lead.interested` (JSON). Use them to log leads to Notion/Sheets/HubSpot or book a call. n8n cannot approve or send. |
| Setup diagnosis | `python -m src doctor` |
