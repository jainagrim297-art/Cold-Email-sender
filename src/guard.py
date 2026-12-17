"""Draft-quality guard: flags things the human should double-check. Flags inform; they never replace review."""
import json
import re

URL_RE = re.compile(r"https?://[^\s)>\]]+")
PLACEHOLDER_RE = re.compile(r"\[[A-Za-z ]{2,30}\]|\{[a-z_]+\}|TODO|lorem ipsum", re.I)
CLAIM_PATTERNS = [r"\$\s?\d[\d,.]*\s?[kmb]?", r"\b\d[\d,]*\s?(users|customers|employees|engineers)\b",
                  r"\b(raised|series [abc]|funding|acquired|valuation)\b"]


SPAM_WORDS = ["free money", "act now", "limited time", "guarantee", "100%", "click here", "buy now", "winner", "urgent",
              "risk-free", "no obligation", "make money", "once in a lifetime", "cash bonus"]


def check(body: str, profile: dict, evidence: str = "", lead_url: str = "", kind: str = "outreach") -> list[str]:
    flags = []
    words = len(body.split())
    if words > 220:
        flags.append(f"Long ({words} words)")
    if PLACEHOLDER_RE.search(body):
        flags.append("Unfilled placeholder")
    allowed = [a for a in [lead_url, profile.get("calendar_link", ""), *profile.get("links", {}).values()] if a]
    for u in URL_RE.findall(body):
        u = u.rstrip(".,;")
        if not any(u.startswith(a.rstrip("/")) for a in allowed):
            flags.append(f"Unknown link: {u[:45]}")
    known = (evidence + " " + json.dumps(profile)).lower()
    for pat in CLAIM_PATTERNS:
        m = re.search(pat, body, re.I)
        if m and m.group(0).lower() not in known:
            flags.append(f"Unverified claim: '{m.group(0)}'")
    if kind in ("outreach", "followup") and "won't email again" not in body.lower():
        flags.append("No opt-out line")
    low = body.lower()
    hits = [w for w in SPAM_WORDS if w in low]
    if hits:
        flags.append("Spammy wording: " + ", ".join(hits[:3]))
    if body.count("!") > 1:
        flags.append("Too many exclamation marks")
    if len([w for w in re.findall(r"\b[A-Z]{4,}\b", body)]) >= 3:
        flags.append("Lots of ALL-CAPS words")
    return flags
