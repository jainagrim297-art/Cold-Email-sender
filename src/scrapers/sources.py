"""Extra free lead sources: any RSS/Atom feed (LEAD_FEEDS) and CSV import. Feed links should point at company sites."""
import csv
import html as _html
import os
import re
import xml.etree.ElementTree as ET

import requests

from src import config as C
from src.scrapers.email_discovery import extract_domain

UA = {"User-Agent": "Mozilla/5.0 (compatible; FounderOutreachAgent/1.0)"}


def parse_feed(xml_text: str) -> list[dict]:
    out = []
    for it in ET.fromstring(xml_text).iter():
        if it.tag.split("}")[-1] not in ("item", "entry"):
            continue
        title = link = ""
        for ch in it:
            t = ch.tag.split("}")[-1]
            if t == "title":
                title = (ch.text or "").strip()
            elif t == "link" and not link:
                link = (ch.get("href") or ch.text or "").strip()
        if title and link.startswith("http"):
            out.append({"Company": title, "URL": link, "HN_URL": ""})
    return out


def fetch_feeds(urls: list[str]) -> list[dict]:
    leads = []
    for u in urls:
        try:
            r = requests.get(u, headers=UA, timeout=15)
            r.raise_for_status()
            leads += parse_feed(r.text)
        except Exception as e:
            print(f"⚠️ Feed failed ({u}): {e}")
    return leads


def read_csv(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8-sig") as f:
        return [{"Company": r.get("Company") or r.get("company") or r.get("name", ""),
                 "URL": r.get("URL") or r.get("url") or r.get("website", ""), "HN_URL": r.get("HN_URL", "")}
                for r in csv.DictReader(f)]


def merge(*lists: list[dict]) -> list[dict]:
    seen, out = set(), []
    for lst in lists:
        for r in lst:
            d = extract_domain(r["URL"]) if r.get("URL") else ""
            if r.get("URL", "").startswith("http") and d and d not in seen:
                seen.add(d)
                out.append(r)
    return out


def write_leads(leads: list[dict], path: str = C.LEADS_CSV):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["Company", "URL", "HN_URL"])
        w.writeheader()
        w.writerows(leads)


def import_csv(path: str) -> int:
    """Add your own leads (Company,URL columns) on top of the current list."""
    cur = read_csv(C.LEADS_CSV) if os.path.exists(C.LEADS_CSV) else []
    merged = merge(read_csv(path), cur)
    write_leads(merged)
    return len(merged)


# ------------------------------------------------------------------ HN "Ask HN: Who is hiring?"
JOB_BOARDS = ("greenhouse.io", "lever.co", "ashbyhq.com", "workable.com", "jobs.", "linkedin.com", "wellfound.com",
              "angel.co", "news.ycombinator.com", "notion.site", "docs.google.com", "boards.", "recruitee.com", "smartrecruiters.com")


def parse_hiring_comment(comment_html: str, object_id: str) -> dict | None:
    """Top-level 'Who is hiring' comments start 'Company | Location | Role ...' and usually link the company site."""
    if not comment_html:
        return None
    first = re.split(r"<p>|\n", comment_html, maxsplit=1)[0]
    name = _html.unescape(re.sub(r"<[^>]+>", "", first)).split("|")[0].strip()
    if not name or len(name) > 60:
        return None
    for href in re.findall(r'href="([^"]+)"', comment_html):
        url = _html.unescape(href)
        if url.startswith("http") and not any(b in url for b in JOB_BOARDS):
            return {"Company": name, "URL": url, "HN_URL": f"https://news.ycombinator.com/item?id={object_id}"}
    return None


def fetch_hn_hiring(max_items: int = 40) -> list[dict]:
    """Companies actively hiring this month (free HN Algolia API). Built-in intent signal."""
    try:
        r = requests.get("https://hn.algolia.com/api/v1/search_by_date",
                         params={"tags": "story,author_whoishiring", "hitsPerPage": 5}, headers=UA, timeout=15)
        r.raise_for_status()
        story = next(h for h in r.json()["hits"] if "who is hiring" in (h.get("title") or "").lower())
        sid = story["objectID"]
        r = requests.get("https://hn.algolia.com/api/v1/search", params={"tags": f"comment,story_{sid}", "hitsPerPage": 100},
                         headers=UA, timeout=20)
        r.raise_for_status()
    except Exception as e:
        print(f"⚠️ HN 'Who is hiring' unavailable: {e}")
        return []
    out = []
    for h in r.json().get("hits", []):
        if str(h.get("parent_id")) != str(sid):      # top-level posts only
            continue
        lead = parse_hiring_comment(h.get("comment_text", ""), h["objectID"])
        if lead:
            out.append(lead)
        if len(out) >= max_items:
            break
    return out
