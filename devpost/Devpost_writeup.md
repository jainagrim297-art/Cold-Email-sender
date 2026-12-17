# Founder Outreach Agent: Devpost write-up (copy/paste)

**Tagline:** An outreach agent that does the legwork for founders. A human approves every single send. Runs on free, open-weight models.

## Inspiration
First-touch outreach is the most repetitive step in an early startup: research a lead, find a contact, write something that isn't generic, remember to follow up. By hand it takes roughly 15 minutes per lead (our estimate; configurable). We wanted an agent that removes the legwork but keeps the founder's judgement, and that anyone can run for free.

## What it does
Step automated: **lead research → contact discovery → first-draft outreach → follow-ups → reply drafting → daily report.**
- Finds leads (Show HN, "Who is hiring", RSS feeds, your own CSV), reads each site and classifies the buying/hiring signal.
- Finds a contact email (free scraping + SMTP checks; Hunter/Apollo optional).
- Scores every lead 0-100 with a plain-language reason.
- Drafts an email where the model only writes a short, grounded hook; everything else is the founder's own words from their profile.
- A **quality guard** flags unverified claims ($ amounts, "raised", customer counts), unknown links, placeholders, spammy wording and a missing opt-out line.
- **Human checkpoint:** every email, follow-up and reply is approved, edited, scheduled or rejected (with a reason) by the founder. Flagged drafts cannot be approved until the founder confirms they checked the flags.
- Inbox agent classifies replies (interested / question / not now / unsubscribe) and drafts answers for approval. Unsubscribes go to a suppression list automatically, the only auto-action.
- **n8n integration (outbound):** an Integrations tab connects an n8n Webhook node, lets you pick which events to send (`draft.created`, `draft.approved`, `draft.rejected`, `draft.sent`, `reply.received`, `lead.interested`), sends a test event and shows a delivery log. Use it to log interested leads to Notion/Sheets/HubSpot, hold a calendar slot or ping Slack/WhatsApp. n8n cannot approve or send anything.
- "Tomorrow" planner, scheduled sends, daily report (Slack/Discord/phone), analytics on reply rate by signal and reject reasons.

## Designed for critical thinking
The agent shows the evidence it saw, the score and its reasons, and red flags next to every draft. The founder's edits are stored and fed back as tone examples; reject reasons feed analytics. Flags inform; they never approve.

## How we built it
Python, SQLite, Streamlit dashboard (10 views). An optional n8n webhook connector. A pluggable LLM layer (`src/llm.py`): Ollama → any OpenAI-compatible server (Groq / Gemini / OpenRouter free tiers presets) → local TinyLlama + LoRA adapter → zero-dependency keyword rules. 23 automated tests, Dockerfile, Mermaid architecture diagram.

## Token and cost efficiency
- Runtime cost: **$0** (open-weight or free tiers). `rules` mode uses **0 tokens**.
- About **440 tokens per lead** measured on the demo run (chars ÷ 4 estimate): classifier ≈ 97 tokens in/out, hook ≈ 340.
- Model writes only a ≤55-word hook (max 90 tokens), not the whole email. Classifier output capped at 12 tokens. Evidence truncated (1,500 / 700 chars). Only the 2 most recent edits (≤350 chars) are sent as tone examples.
- Scoring, guard, follow-ups, planner and analytics are plain code.

## Safety
TEST_MODE on by default (mail goes only to you), per-run and daily warm-up caps (3/day, +2 per day, ceiling 20), de-dupe by email and domain, suppression list, opt-out line in every email.

## Challenges
Keeping the model from inventing facts (solved by grounding + guard + human review); staying useful with no paid API; making sending safe for a new sender reputation.

## Accomplishments
A complete, reviewable workflow rather than a drafting toy: discover → approve → send → learn.

## What we learned
The valuable part is not generating email; it is making review fast and trustworthy.

## What's next
Measured time-savings across real users, Slack approve buttons, Razorpay connector, dark mode.

## Honesty note for judges
The demo video uses **synthetic data**: fictional companies and a simulated local model server. Live discovery, email finding, Gmail sending, IMAP and real-model calls were not exercised in the recording. The n8n receiver shown is a local stand-in, not a live n8n instance. The time-saved figures are configurable estimates.

**Built with:** python, streamlit, sqlite, n8n (webhooks), ollama, tinyllama, lora, beautifulsoup, imap/smtp
