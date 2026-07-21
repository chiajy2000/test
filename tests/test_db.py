import pytest

from lawscraper.db import Database
from lawscraper.models import LawFirm, Review


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.db")
    d.init_schema()
    yield d
    d.close()


def _firm(**kw):
    base = dict(name="Test Firm", phone="4155550142", zip_code="94105",
                practice_areas=["personal injury"], lawyer_count=3)
    base.update(kw)
    return LawFirm(**base)


def test_upsert_returns_new_then_update(db):
    firm = _firm()
    assert db.upsert_firm(firm, "2026-07-20") is True
    assert db.upsert_firm(firm, "2026-07-21") is False
    assert db.count_firms() == 1


def test_first_seen_preserved_on_update(db):
    firm = _firm()
    db.upsert_firm(firm, "2026-07-20")
    db.upsert_firm(firm, "2026-07-25")
    row = db.get_firm(db.key_for(firm))
    assert row["first_seen"] == "2026-07-20"
    assert row["last_seen"] == "2026-07-25"


def test_reviews_stored_and_deduped(db):
    firm = _firm(reviews=[Review(source="google", rating=5, text="Good", author="A")])
    db.upsert_firm(firm, "2026-07-20")
    db.upsert_firm(firm, "2026-07-21")  # same review again
    key = db.key_for(firm)
    rows = db.conn.execute("SELECT * FROM reviews WHERE dedup_key=?", (key,)).fetchall()
    assert len(rows) == 1


def test_row_to_dict_parses_json_lists(db):
    firm = _firm(states_practiced=["ca", "nv"])
    db.upsert_firm(firm, "2026-07-20")
    row = db.all_firms()[0]
    d = Database.row_to_dict(row)
    assert d["practice_areas"] == ["personal injury"]
    assert d["states_practiced"] == ["ca", "nv"]


def test_run_log(db):
    db.log_run("2026-07-20", "fixtures", discovered=5, new_firms=3, updated=0, filtered_out=2)
    stats = db.stats()
    assert stats["recent_runs"][0]["new_firms"] == 3
