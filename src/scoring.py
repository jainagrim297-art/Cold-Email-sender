"""Transparent lead score (0-100) with a human-readable reason. The human can always override it."""
GENERIC_PREFIX = {"info", "hello", "hi", "contact", "support", "team", "admin", "sales", "press", "media", "legal"}
GENERIC_HOSTS = {"github.com", "gitlab.com", "codeberg.org", "medium.com", "substack.com", "twitter.com", "linkedin.com", "youtube.com", "reddit.com"}
KEYWORDS = ("hiring", "join", "engineer", "scale", "scaling", "infrastructure", "remote", "growing", "team", "careers")


def score_lead(category: str, evidence: str, email: str, domain: str, target_signals: list[str]) -> tuple[int, str]:
    pts, why = 0, []
    if category in target_signals:
        pts += 40
        why.append(f"signal match: {category}")
    hits = sum(k in (evidence or "").lower() for k in KEYWORDS)
    pts += min(hits, 4) * 5
    if hits:
        why.append(f"{hits} intent keyword(s) on site")
    local = (email or "").split("@")[0]
    if local in GENERIC_PREFIX:
        pts += 10
        why.append("generic inbox (lower reply odds)")
    else:
        pts += 25
        why.append("personal-looking address")
    if domain and domain not in GENERIC_HOSTS and "." in domain:
        pts += 15
        why.append("own company domain")
    return min(pts, 100), "; ".join(why)
