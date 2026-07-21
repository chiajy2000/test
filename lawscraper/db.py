"""SQLite storage layer.

One row per firm keyed by ``dedup_key``. Lists (practice areas, states) are
stored as JSON text and queried with SQLite's JSON1 functions where needed.
An upsert returns whether the firm was newly inserted so the pipeline can
count *new* firms per run.
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from .models import LawFirm, Review
from .normalize import dedup_key

SCHEMA = """
CREATE TABLE IF NOT EXISTS firms (
    dedup_key           TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    website             TEXT,
    phone               TEXT,
    address             TEXT,
    city                TEXT,
    state               TEXT,
    zip_code            TEXT,
    practice_areas      TEXT,   -- JSON array
    states_practiced    TEXT,   -- JSON array
    founded_year        INTEGER,
    headcount_total     INTEGER,
    lawyer_count        INTEGER,
    non_lawyer_count    INTEGER,
    google_rating       REAL,
    google_review_count INTEGER,
    google_place_id     TEXT,
    google_url          TEXT,
    yelp_rating         REAL,
    yelp_review_count   INTEGER,
    yelp_id             TEXT,
    yelp_url            TEXT,
    source              TEXT,
    first_seen          TEXT NOT NULL,   -- ISO date of first discovery
    last_seen           TEXT NOT NULL    -- ISO date most recently seen
);

CREATE TABLE IF NOT EXISTS reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    dedup_key   TEXT NOT NULL REFERENCES firms(dedup_key) ON DELETE CASCADE,
    source      TEXT NOT NULL,
    rating      REAL,
    text        TEXT,
    author      TEXT,
    time        TEXT,
    UNIQUE(dedup_key, source, author, text)
);

CREATE TABLE IF NOT EXISTS run_log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date     TEXT NOT NULL,
    source       TEXT,
    discovered   INTEGER DEFAULT 0,
    new_firms    INTEGER DEFAULT 0,
    updated      INTEGER DEFAULT 0,
    filtered_out INTEGER DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_firms_state ON firms(state);
CREATE INDEX IF NOT EXISTS idx_firms_first_seen ON firms(first_seen);
"""

_LIST_FIELDS = ("practice_areas", "states_practiced")


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    def init_schema(self) -> None:
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        try:
            yield self.conn
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # -- firms ------------------------------------------------------------
    def key_for(self, firm: LawFirm) -> str:
        return dedup_key(firm.name, firm.phone, firm.zip_code)

    def get_firm(self, key: str) -> Optional[sqlite3.Row]:
        cur = self.conn.execute("SELECT * FROM firms WHERE dedup_key = ?", (key,))
        return cur.fetchone()

    def upsert_firm(self, firm: LawFirm, run_date: str) -> bool:
        """Insert or update a firm. Returns True if it was newly inserted."""
        key = self.key_for(firm)
        existing = self.get_firm(key)
        is_new = existing is None
        first_seen = run_date if is_new else existing["first_seen"]

        payload = {
            "dedup_key": key,
            "name": firm.name,
            "website": firm.website,
            "phone": firm.phone,
            "address": firm.address,
            "city": firm.city,
            "state": firm.state,
            "zip_code": firm.zip_code,
            "practice_areas": json.dumps(firm.practice_areas),
            "states_practiced": json.dumps(firm.states_practiced),
            "founded_year": firm.founded_year,
            "headcount_total": firm.headcount_total,
            "lawyer_count": firm.lawyer_count,
            "non_lawyer_count": firm.non_lawyer_count,
            "google_rating": firm.google_rating,
            "google_review_count": firm.google_review_count,
            "google_place_id": firm.google_place_id,
            "google_url": firm.google_url,
            "yelp_rating": firm.yelp_rating,
            "yelp_review_count": firm.yelp_review_count,
            "yelp_id": firm.yelp_id,
            "yelp_url": firm.yelp_url,
            "source": firm.source,
            "first_seen": first_seen,
            "last_seen": run_date,
        }
        cols = ", ".join(payload.keys())
        placeholders = ", ".join(f":{k}" for k in payload)
        updates = ", ".join(
            f"{k}=excluded.{k}" for k in payload if k not in ("dedup_key", "first_seen")
        )
        with self._tx() as conn:
            conn.execute(
                f"INSERT INTO firms ({cols}) VALUES ({placeholders}) "
                f"ON CONFLICT(dedup_key) DO UPDATE SET {updates}",
                payload,
            )
            for rv in firm.reviews:
                self._insert_review(conn, key, rv)
        return is_new

    @staticmethod
    def _insert_review(conn: sqlite3.Connection, key: str, rv: Review) -> None:
        conn.execute(
            "INSERT OR IGNORE INTO reviews (dedup_key, source, rating, text, author, time) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (key, rv.source, rv.rating, rv.text, rv.author, rv.time),
        )

    # -- run log ----------------------------------------------------------
    def log_run(
        self,
        run_date: str,
        source: str,
        discovered: int,
        new_firms: int,
        updated: int,
        filtered_out: int,
    ) -> None:
        with self._tx() as conn:
            conn.execute(
                "INSERT INTO run_log (run_date, source, discovered, new_firms, updated, filtered_out) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (run_date, source, discovered, new_firms, updated, filtered_out),
            )

    # -- queries ----------------------------------------------------------
    def count_firms(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM firms").fetchone()[0]

    def new_firms_since(self, date_iso: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM firms WHERE first_seen >= ? ORDER BY first_seen DESC",
            (date_iso,),
        ).fetchall()

    def all_firms(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM firms ORDER BY name").fetchall()

    def stats(self) -> dict:
        total = self.count_firms()
        by_state = self.conn.execute(
            "SELECT state, COUNT(*) c FROM firms GROUP BY state ORDER BY c DESC"
        ).fetchall()
        last_runs = self.conn.execute(
            "SELECT * FROM run_log ORDER BY id DESC LIMIT 5"
        ).fetchall()
        return {
            "total_firms": total,
            "by_state": {r["state"] or "?": r["c"] for r in by_state},
            "recent_runs": [dict(r) for r in last_runs],
        }

    @staticmethod
    def row_to_dict(row: sqlite3.Row) -> dict:
        d = dict(row)
        for f in _LIST_FIELDS:
            if d.get(f):
                try:
                    d[f] = json.loads(d[f])
                except (json.JSONDecodeError, TypeError):
                    d[f] = []
        return d
