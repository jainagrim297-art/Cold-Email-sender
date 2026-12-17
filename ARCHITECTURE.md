# Architecture

```mermaid
flowchart LR
  A[Lead sources<br/>Show HN · RSS feeds · your CSV] --> B[Scrape site text]
  B --> C[Classify signal<br/>free LLM or keyword rules]
  C --> D[Find contact email<br/>free scraping + SMTP check<br/>Hunter/Apollo optional]
  D --> E[Score + explain<br/>'why this lead']
  E --> F[Draft<br/>LLM writes grounded hook only]
  F --> G[Quality guard<br/>flags unverified claims, links, placeholders]
  G --> H{{HUMAN CHECKPOINT<br/>approve · edit · reject+reason · schedule}}
  H -->|approved| I[Warm-up capped sender<br/>scheduled · suppression list]
  I --> J[Inbox agent<br/>classify replies]
  J -->|unsubscribe| K[Suppression list]
  J -->|reply / follow-up| F
  H -->|edits + rejections| L[(Learning: tone examples<br/>+ reject-reason analytics)]
  L --> F
  I & J --> M[Daily report + Tomorrow plan<br/>Slack/Discord · optional read-only Stripe]
```

## Principles
- **Human in charge:** nothing is sent unless a person approved that exact text. The guard flags risks; it never approves.
- **Free to run:** Ollama / any OpenAI-compatible open model / local TinyLlama+LoRA / zero-dependency rules.
- **Grounded generation:** the model only writes a short hook from scraped evidence; everything else is the founder's own words.
- **Measurable:** every draft, edit, reject and reply is stored; time saved = drafts × manual minutes − review minutes (configurable).
- **Safe by default:** TEST_MODE, per-run and daily warm-up caps, dedupe by email+domain, suppression list, opt-out line.

## Modules (`src/`)
| Module | Role |
|---|---|
| `config.py` | env + founder profile |
| `llm.py` | backends, classify, grounded drafting, reply drafting |
| `scrapers/` | `startup_hunter` (discovery), `sources` (RSS/CSV), `email_discovery`, `enrichment` |
| `scoring.py`, `guard.py` | explainable lead score; draft quality flags |
| `pipeline.py` | discover→draft→send with caps |
| `processor/drafts.py` | queue, lifecycle, edits, suppression, metrics (SQLite) |
| `review.py`, `../app.py` | human checkpoint (CLI / Streamlit) |
| `inbox.py`, `followups.py` | reply handling, nudges |
| `tasks.py`, `digest.py`, `analytics.py`, `payments.py` | planner, daily report, insights, revenue |
| `worker.py` | background automation loop |
