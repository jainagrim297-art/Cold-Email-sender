"""Lead discovery: Show HN (Algolia API, Playwright fallback) + optional RSS feeds (LEAD_FEEDS) + your imported CSV."""
import time

import requests

from src import config as C
from src.scrapers import sources

MAX_LEADS = 25


def _via_api() -> list[dict]:
    r = requests.get("https://hn.algolia.com/api/v1/search_by_date", params={"tags": "show_hn", "hitsPerPage": 50}, timeout=15)
    r.raise_for_status()
    leads = []
    for h in r.json().get("hits", []):
        url = h.get("url") or ""
        if url.startswith("http") and "news.ycombinator" not in url:
            leads.append({"Company": (h.get("title") or "").removeprefix("Show HN: ").strip(), "URL": url,
                          "HN_URL": f"https://news.ycombinator.com/item?id={h['objectID']}"})
        if len(leads) >= MAX_LEADS:
            break
    return leads


def _via_playwright() -> list[dict]:
    from playwright.sync_api import sync_playwright  # pip install playwright && playwright install chromium

    leads = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto("https://news.ycombinator.com/show", timeout=60000)
            time.sleep(2)
            for row in page.locator("tr.athing").all()[:MAX_LEADS]:
                try:
                    a = row.locator(".titleline > a").first
                    url = a.get_attribute("href")
                    if url and url.startswith("http") and "news.ycombinator" not in url:
                        leads.append({"Company": a.inner_text().strip().removeprefix("Show HN: "), "URL": url,
                                      "HN_URL": f"https://news.ycombinator.com/item?id={row.get_attribute('id')}"})
                except Exception:
                    continue
        finally:
            browser.close()
    return leads


def run_discovery() -> int:
    print("🔍 Discovering fresh leads...")
    hn = []
    try:
        hn = _via_api()
    except Exception as e:
        print(f"⚠️ HN API failed ({e}); trying browser fallback...")
        try:
            hn = _via_playwright()
        except Exception as e2:
            print(f"⚠️ Browser fallback failed: {e2}")
    feeds = sources.fetch_feeds(C.LEAD_FEEDS) if C.LEAD_FEEDS else []
    hiring = sources.fetch_hn_hiring() if C.HN_HIRING else []
    leads = sources.merge(hiring, hn, feeds)      # hiring posts first: they carry the strongest intent
    if not leads:
        print("❌ No leads found (check network, or use: python -m src import-leads data/sample_leads.csv)")
        return 0
    sources.write_leads(leads)
    print(f"💾 Saved {len(leads)} leads → {C.LEADS_CSV}  (hiring posts {len(hiring)}, Show HN {len(hn)}, feeds {len(feeds)})")
    return len(leads)


if __name__ == "__main__":
    run_discovery()
