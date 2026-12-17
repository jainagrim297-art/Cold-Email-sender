"""
Founder Outreach Agent — saves founders hours of lead research + first drafts; a human approves everything.

  python -m src discover | import-leads <csv> | draft | review | send | run
  python -m src inbox | followups | tomorrow | digest | analytics | stats | export | worker
  python -m src seed-demo | clear-demo
"""
import argparse
import os

from src import config as C
from src import connectors, pipeline
from src.processor import drafts


def show_stats():
    pipeline.init()
    s = drafts.stats(C.MANUAL_MIN_PER_LEAD, C.REVIEW_MIN_PER_DRAFT)
    print("\n📊 Agent impact")
    for k, v in s.items():
        print(f"  {k:<18} {v}")
    print(f"  ≈ {s['est_minutes_saved'] / 60:.1f} hours saved (assumes {C.MANUAL_MIN_PER_LEAD} min manual vs {C.REVIEW_MIN_PER_DRAFT} min review per lead)")


def show_analytics():
    from src import analytics
    a = analytics.breakdown()
    print("\n📈 What's working")
    for r in a["by_signal"]:
        print(f"  {r['category']:<38} sent {r['sent']:>3}  replies {r['replies']:>3}  ({r['rate_pct']}%)")
    for r in a["score_bands"]:
        print(f"  score {r['band']:<14} sent {r['sent']:>3}  replies {r['replies'] or 0:>3}")
    print("  reject reasons:", {r["r"]: r["n"] for r in a["reject_reasons"]} or "none yet")
    print(f"  you edit {a['edit_rate_pct']}% of drafts you review")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["discover", "import-leads", "draft", "review", "send", "run", "inbox", "followups", "tomorrow",
                                   "digest", "analytics", "stats", "export", "worker", "seed-demo", "clear-demo", "doctor"])
    p.add_argument("path", nargs="?", help="CSV path for import-leads")
    p.add_argument("--limit", type=int, help="max drafts this run")
    a = p.parse_args()
    c = a.cmd

    if c == "discover":
        from src.scrapers.startup_hunter import run_discovery; run_discovery()
    elif c == "import-leads":
        from src.scrapers import sources
        print(f"✅ {sources.import_csv(a.path or os.path.join(C.DATA_DIR, 'sample_leads.csv'))} leads in list")
    elif c == "draft":
        pipeline.draft_leads(a.limit)
    elif c == "review":
        from src.review import review_loop; review_loop()
    elif c == "send":
        print(f"sent {pipeline.send_approved()}")
    elif c == "stats":
        show_stats()
    elif c == "analytics":
        show_analytics()
    elif c == "export":
        pipeline.init()
        rows = [d for st in ("pending", "approved", "sent", "tested", "rejected") for d in drafts.list_drafts(st)]
        connectors.export_csv(rows, os.path.join(C.DATA_DIR, "drafts_export.csv"))
    elif c == "inbox":
        from src import inbox; inbox.poll_inbox()
    elif c == "followups":
        from src import followups; pipeline.init(); followups.create_followups()
    elif c == "tomorrow":
        from src.tasks import tomorrow_tasks
        for t in tomorrow_tasks():
            print(f"P{t['p']}  {t['task']}  (~{t['min']} min)")
    elif c == "digest":
        from src import digest; digest.run_digest()
    elif c == "worker":
        from src.worker import run_worker; run_worker()
    elif c == "doctor":
        from src import doctor; doctor.run()
    elif c == "seed-demo":
        from src import demo; demo.seed()
    elif c == "clear-demo":
        from src import demo; demo.clear()
    elif c == "run":
        from src.review import review_loop
        from src.scrapers.startup_hunter import run_discovery
        run_discovery(); pipeline.draft_leads(a.limit); review_loop(); pipeline.send_approved(); show_stats()


if __name__ == "__main__":
    main()
