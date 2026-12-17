import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def db(tmp_path, monkeypatch):
    """Isolated SQLite DB + rules-based LLM so tests need no network or models."""
    from src import config as C, llm
    from src.processor import drafts, sent_db
    monkeypatch.setattr(sent_db, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(llm, "_backend", "rules")
    monkeypatch.setattr(C, "TEST_MODE", False)
    sent_db.init_db()
    drafts.init_drafts()
    return drafts
