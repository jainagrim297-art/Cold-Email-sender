"""Central configuration. Everything tunable lives in .env (see .env.example)."""
import json
import os
import sys

from dotenv import load_dotenv

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))

DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)
LEADS_CSV = os.path.join(DATA_DIR, "target_leads.csv")
ADAPTER_PATH = os.path.join(BASE_DIR, "my-b2b-adapter")
BASE_MODEL = "TinyLlama/TinyLlama-1.1B-Chat-v1.0"


def _bool(name: str, default: bool) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


# --- Safety ---------------------------------------------------------------
TEST_MODE = _bool("TEST_MODE", True)            # True: approved mails go to YOU, not the lead
MAX_DRAFTS_PER_RUN = _int("MAX_DRAFTS_PER_RUN", 5)
MAX_SENDS_PER_RUN = _int("MAX_SENDS_PER_RUN", 5)
MAX_SENDS_PER_DAY = _int("MAX_SENDS_PER_DAY", 20)  # hard ceiling
WARMUP_START = _int("WARMUP_START", 3)             # day-0 daily cap; grows by WARMUP_STEP per day
WARMUP_STEP = _int("WARMUP_STEP", 2)
LEAD_FEEDS = [u.strip() for u in os.getenv("LEAD_FEEDS", "").split(",") if u.strip()]  # extra RSS/Atom lead sources

# --- LLM (all free: local open-weight, Ollama, or any OpenAI-compatible endpoint)
# auto | local | ollama | openai_compat | rules
LLM_BACKEND = os.getenv("LLM_BACKEND", "auto").strip().lower()
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
# Free-tier presets (all expose an OpenAI-compatible API). Model names change over time: override with OPENAI_COMPAT_MODEL.
PROVIDER_PRESETS = {
    "groq": ("https://api.groq.com/openai/v1", "llama-3.1-8b-instant"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.5-flash"),
    "openrouter": ("https://openrouter.ai/api/v1", ""),   # pick a ':free' model yourself
}


def resolve_provider(env) -> tuple[str, str, str]:
    """(base_url, model, api_key) from LLM_PROVIDER preset + explicit overrides."""
    prov = (env.get("LLM_PROVIDER") or "").strip().lower()
    base, model = PROVIDER_PRESETS.get(prov, ("", ""))
    return ((env.get("OPENAI_COMPAT_BASE_URL") or base).rstrip("/"),
            env.get("OPENAI_COMPAT_MODEL") or model,
            env.get("OPENAI_COMPAT_API_KEY") or (env.get(f"{prov.upper()}_API_KEY", "") if prov else ""))


OPENAI_COMPAT_BASE_URL, OPENAI_COMPAT_MODEL, OPENAI_COMPAT_API_KEY = resolve_provider(os.environ)

# --- Mail -------------------------------------------------------------------
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = _int("SMTP_PORT", 587)
SMTP_USER = os.getenv("GMAIL_ADDRESS", "")
SMTP_PASSWORD = os.getenv("GMAIL_PASSWORD", "")

IMAP_HOST = os.getenv("IMAP_HOST", "imap.gmail.com")
FOLLOWUP_DAYS = _int("FOLLOWUP_DAYS", 3)
MAX_FOLLOWUPS = _int("MAX_FOLLOWUPS", 2)
INBOX_POLL_MIN = _int("INBOX_POLL_MIN", 10)
DIGEST_HOUR = _int("DIGEST_HOUR", 20)           # local hour for the daily report
SEND_HOURS = os.getenv("SEND_HOURS", "9-18")    # worker only sends inside this local window
STRIPE_API_KEY = os.getenv("STRIPE_API_KEY", "")  # use a RESTRICTED read-only key

# --- Connectors -------------------------------------------------------------
NTFY_TOPIC = os.getenv("NTFY_TOPIC", "")            # free phone push via ntfy.sh - no account needed
NTFY_SERVER = os.getenv("NTFY_SERVER", "https://ntfy.sh").rstrip("/")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
HN_HIRING = _bool("HN_HIRING", True)                # "Ask HN: Who is hiring?" as a lead source
CHECK_CAREERS = _bool("CHECK_CAREERS", True)        # look for /careers or /jobs to confirm hiring
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "")        # optional: n8n Webhook node URL (outbound events only)
N8N_WEBHOOK_SECRET = os.getenv("N8N_WEBHOOK_SECRET", "")  # optional: sent as X-Webhook-Secret
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL", "")
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY", "")
APOLLO_API_KEY = os.getenv("APOLLO_API_KEY", "")

# --- Time-saved metric (estimates; tune to your own measured numbers) --------
MANUAL_MIN_PER_LEAD = _int("MANUAL_MIN_PER_LEAD", 15)   # research + find email + write, by hand
REVIEW_MIN_PER_DRAFT = _int("REVIEW_MIN_PER_DRAFT", 2)  # human review of one draft

DEFAULT_PROFILE = {
    "name": "Your Name",
    "role": "Founder",
    "intro": "I'm building something and wanted to reach out personally.",
    "offer": "I'd love to chat for 5 minutes next week.",
    "proof_points": [],
    "links": {},
    "cta": "",
    "target_signals": ["Hiring and Team Expansion", "Engineering Infrastructure Scaling"],
    "subject": "Quick note for {company}",
}


def load_profile() -> dict:
    """data/founder_profile.json (private, gitignored) -> falls back to the .example file."""
    profile = dict(DEFAULT_PROFILE)
    for fname in ("founder_profile.json", "founder_profile.example.json"):
        path = os.path.join(DATA_DIR, fname)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                profile.update(json.load(f))
            break
    return profile


def save_profile(profile: dict):
    with open(os.path.join(DATA_DIR, "founder_profile.json"), "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)
