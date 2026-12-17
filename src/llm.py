"""
Pluggable, FREE LLM layer. No paid API is ever required.

Backends (LLM_BACKEND, default 'auto' = first that works):
  ollama         local open-weight models via Ollama      (POST /api/chat)
  openai_compat  any OpenAI-compatible server (vLLM, LM Studio, llama.cpp,
                 free-tier hosts) via OPENAI_COMPAT_BASE_URL
  local          TinyLlama + your LoRA adapter (needs requirements-ml.txt)
  rules          keyword fallback - zero dependencies, always works
"""
import os

import requests

from src import config as C

CATEGORIES = [
    "Engineering Infrastructure Scaling",
    "Hiring and Team Expansion",
    "General Company News",
]

CLASSIFY_SYSTEM = (
    "You are a B2B lead generation engine. Classify the following startup engineering blog "
    "snippet into exactly one of these categories: "
    "[Engineering Infrastructure Scaling, Hiring and Team Expansion, General Company News]. "
    "Respond ONLY with the category name."
)
DRAFT_SYSTEM = (
    "You write the opening paragraph of a short, human, non-salesy cold email. "
    "Use ONLY the facts in the EVIDENCE. Never invent funding, metrics, names or features. "
    "If the evidence is thin, say less. 2-3 sentences, max 55 words, no greeting, no sign-off. "
    "Output the paragraph only."
)

_backend = None
_local = None


# ---------------------------------------------------------------- backends
def _ollama_up() -> bool:
    try:
        return requests.get(f"{C.OLLAMA_URL}/api/tags", timeout=1.5).ok
    except Exception:
        return False


def get_backend() -> str:
    global _backend
    if _backend:
        return _backend
    want = C.LLM_BACKEND
    if want == "auto":
        if _ollama_up():
            want = "ollama"
        elif C.OPENAI_COMPAT_BASE_URL and C.OPENAI_COMPAT_MODEL:
            want = "openai_compat"
        elif os.path.exists(C.ADAPTER_PATH):
            try:
                import torch, transformers, peft  # noqa: F401
                want = "local"
            except ImportError:
                want = "rules"
        else:
            want = "rules"
    _backend = want
    print(f"🧠 LLM backend: {_backend}")
    return _backend


def _chat(system: str, user: str, max_tokens: int = 120) -> str | None:
    b = get_backend()
    for attempt in (1, 2):                      # free tiers rate-limit: one polite retry
        out = _chat_once(b, system, user, max_tokens)
        if out != "__429__":
            return out
        import time
        time.sleep(3)
    return None


def _chat_once(b: str, system: str, user: str, max_tokens: int) -> str | None:
    try:
        if b == "ollama":
            r = requests.post(
                f"{C.OLLAMA_URL}/api/chat",
                json={
                    "model": C.OLLAMA_MODEL,
                    "stream": False,
                    "options": {"temperature": 0.2, "num_predict": max_tokens},
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                },
                timeout=120,
            )
            r.raise_for_status()
            return r.json()["message"]["content"].strip()
        if b == "openai_compat":
            headers = {"Authorization": f"Bearer {C.OPENAI_COMPAT_API_KEY}"} if C.OPENAI_COMPAT_API_KEY else {}
            r = requests.post(
                f"{C.OPENAI_COMPAT_BASE_URL}/chat/completions",
                headers=headers,
                json={
                    "model": C.OPENAI_COMPAT_MODEL,
                    "temperature": 0.2,
                    "max_tokens": max_tokens,
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                },
                timeout=120,
            )
            if r.status_code == 429:
                return "__429__"
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        print(f"  ⚠️ LLM call failed ({b}): {e}")
    return None


def _local_generate(system: str, user: str, max_new: int = 12) -> str:
    global _local
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if _local is None:
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"💻 Loading {C.BASE_MODEL} on {dev}...")
        model = AutoModelForCausalLM.from_pretrained(
            C.BASE_MODEL, torch_dtype=torch.float16 if dev == "cuda" else torch.float32
        ).to(dev)
        if os.path.exists(C.ADAPTER_PATH):
            from peft import PeftModel
            model = PeftModel.from_pretrained(model, C.ADAPTER_PATH)
            print("⚡ LoRA adapter loaded.")
        model.eval()
        _local = (model, AutoTokenizer.from_pretrained(C.BASE_MODEL), dev)
    model, tok, dev = _local
    prompt = tok.apply_chat_template(
        [{"role": "system", "content": system}, {"role": "user", "content": user}],
        tokenize=False, add_generation_prompt=True,
    )
    inputs = tok(prompt, return_tensors="pt").to(dev)
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=max_new, do_sample=False)
    return tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


# ---------------------------------------------------------------- classify
def _rules(text: str) -> str:
    t = text.lower()
    hire = sum(k in t for k in ("we're hiring", "we are hiring", "join our team", "open roles", "open positions", "looking for engineers", "careers", "hiring"))
    infra = sum(k in t for k in ("scaling", "scale", "infrastructure", "kubernetes", "latency", "throughput", "migration", "performance", "uptime", "deploy"))
    if hire >= 1 and hire >= infra:
        return CATEGORIES[1]
    if infra >= 2:
        return CATEGORIES[0]
    return CATEGORIES[2]


def _match(raw: str) -> str | None:
    low = raw.lower()
    for c in CATEGORIES:
        if c.lower() in low:
            return c
    if "hiring" in low:
        return CATEGORIES[1]
    if "infrastructure" in low or "scaling" in low:
        return CATEGORIES[0]
    return None


def classify(text: str) -> str:
    """Return one of CATEGORIES. Never raises; falls back to keyword rules."""
    b = get_backend()
    raw = None
    try:
        if b == "local":
            raw = _local_generate(CLASSIFY_SYSTEM, text[:1500])
        elif b in ("ollama", "openai_compat"):
            raw = _chat(CLASSIFY_SYSTEM, text[:1500], max_tokens=12)
    except Exception as e:
        print(f"  ⚠️ classify failed ({b}): {e}")
    return (_match(raw) if raw else None) or _rules(text)


# ---------------------------------------------------------------- drafting
def short_name(company: str) -> str:
    for sep in (" – ", " — ", " - ", ": ", " | "):
        if sep in company:
            return company.split(sep)[0].strip()
    return company.strip()


_HOOKS = {
    CATEGORIES[1]: "your site suggests you're growing the team",
    CATEGORIES[0]: "your site suggests you're scaling your infrastructure",
}


def draft_email(profile: dict, company: str, url: str, category: str, evidence: str, examples: list[str] | None = None, use_llm: bool = True) -> tuple[str, str]:
    """Returns (subject, body). LLM writes only the grounded hook; the rest is the founder's own words."""
    name = short_name(company)
    hook = None
    if use_llm and get_backend() in ("ollama", "openai_compat"):
        hook = _chat(DRAFT_SYSTEM, f"COMPANY: {name}\nSIGNAL: {category}\nEVIDENCE: {evidence[:700]}"
                     + ("\nTONE EXAMPLES (emails the founder wrote/edited; match tone only, never copy facts):\n" + "\n---\n".join(e[:350] for e in examples) if examples else ""),
                     max_tokens=90)
    if not hook:
        hook = f"I came across {name} ({url}) and {_HOOKS.get(category, 'it caught my eye')}."

    parts = [f"Hi {name} team,", "", hook, "", profile["intro"], "", profile["offer"]]
    if profile.get("proof_points"):
        parts += ["", "A few things I've shipped:"] + [f"- {p}" for p in profile["proof_points"]]
    if profile.get("links"):
        parts += [""] + [f"{k}: {v}" for k, v in profile["links"].items()]
    if profile.get("cta"):
        parts += ["", profile["cta"]]
    parts += ["", "Best,", profile["name"], "", 'P.S. If this isn\'t relevant, just reply "no" and I won\'t email again.']
    return profile["subject"].format(company=name), "\n".join(parts)


# ---------------------------------------------------------------- replies
REPLY_CLASSES = ["interested", "question", "not_now", "unsubscribe", "other"]


def classify_reply(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ("unsubscribe", "remove me", "stop emailing", "don't email", "do not email", "not interested")) or t.strip().startswith("no"):
        return "unsubscribe"
    raw = None
    if get_backend() in ("ollama", "openai_compat"):
        raw = _chat("Classify this email reply to a cold outreach as exactly one of: interested, question, not_now, unsubscribe, other. Answer with the label only.", text[:1200], max_tokens=6)
    if raw:
        for c in REPLY_CLASSES:
            if c in raw.lower():
                return c
    if any(k in t for k in ("let's chat", "lets chat", "happy to", "send your resume", "call", "schedule", "interested", "sounds good", "tell me more")):
        return "interested"
    if "?" in t:
        return "question"
    if any(k in t for k in ("not now", "later", "next quarter", "no openings", "not hiring")):
        return "not_now"
    return "other"


def draft_reply(profile: dict, company: str, inbound: str, cls: str) -> str:
    name = short_name(company)
    body = None
    if get_backend() in ("ollama", "openai_compat"):
        body = _chat(
            "You draft a brief, warm email reply for a founder. Use ONLY facts from PROFILE; never invent availability, prices or commitments. "
            "If a question can't be answered from PROFILE, say you'll follow up. Max 70 words. Output the body only, no greeting or sign-off.",
            f"PROFILE: {profile.get('intro','')} {profile.get('offer','')} Calendar: {profile.get('calendar_link','')}\nTHEIR REPLY ({cls}): {inbound[:900]}",
            max_tokens=140)
    if not body:
        body = {"interested": "Thanks for getting back to me - great to hear from you!",
                "not_now": "Thanks for letting me know - I'll check back another time.",
                "question": "Thanks for the question - let me get back to you with a proper answer shortly."}.get(cls, "Thanks for your reply!")
        if cls == "interested" and profile.get("calendar_link"):
            body += f" Here's my calendar if a quick call works: {profile['calendar_link']}"
    return f"Hi {name} team,\n\n{body}\n\nBest,\n{profile['name']}"
