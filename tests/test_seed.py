"""Seed-data coverage: the bundled seed set must supply >= target firms per
configured state, and the pipeline must store them per state."""

import json
from collections import Counter

import pytest

from lawscraper.config import Config, RateLimitConfig
from lawscraper.db import Database
from lawscraper.pipeline import Pipeline
from lawscraper.sources.fixtures import SEED_FIXTURE, FixtureDiscoverySource

STATES = ["ca", "tx", "fl", "ny", "il"]
TARGET = 5


def test_seed_file_has_target_per_state():
    firms = json.loads(SEED_FIXTURE.read_text())
    qualifying = [
        f for f in firms
        if (f.get("lawyer_count") or len(f.get("attorneys", []))) >= 2
        and any("personal injury" in p.lower() for p in f.get("practice_areas", []))
    ]
    counts = Counter(f["state"] for f in qualifying)
    for st in STATES:
        assert counts[st] >= TARGET, f"{st} has {counts[st]} qualifying firms (< {TARGET})"


@pytest.fixture
def config(tmp_path):
    return Config(
        practice_areas=["personal injury"],
        states=STATES,
        min_lawyers=2,
        require_practice_areas=["personal injury"],
        target_per_state=TARGET,
        enrichment={"max_sample_reviews": 3},
        rate_limit=RateLimitConfig(min_interval_seconds=0),
        db_path=tmp_path / "seed.db",
    )


def test_pipeline_meets_target_per_state(config):
    db = Database(config.db_path)
    db.init_schema()
    result = Pipeline(config, db, FixtureDiscoverySource(SEED_FIXTURE), []).run()

    for st in STATES:
        assert result.per_state_new[st] >= TARGET

    by_state = db.stats()["by_state"]
    for st in STATES:
        assert by_state[st] >= TARGET
    db.close()
