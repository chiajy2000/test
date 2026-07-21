import json

import pytest

from lawscraper.config import Config, RateLimitConfig
from lawscraper.db import Database
from lawscraper.models import LawFirm, Review
from lawscraper.pipeline import Pipeline
from lawscraper.sources.base import DiscoverySource, EnrichmentSource
from lawscraper.sources.fixtures import FixtureDiscoverySource


@pytest.fixture
def config(tmp_path):
    return Config(
        practice_areas=["personal injury"],
        states=[],
        min_lawyers=2,
        require_practice_areas=["personal injury"],
        enrichment={"max_sample_reviews": 3},
        rate_limit=RateLimitConfig(min_interval_seconds=0),
        db_path=tmp_path / "test.db",
    )


@pytest.fixture
def db(config):
    d = Database(config.db_path)
    d.init_schema()
    yield d
    d.close()


class FakeReviewEnricher(EnrichmentSource):
    name = "fake"

    def enrich(self, firm: LawFirm) -> None:
        firm.google_rating = 4.7
        firm.google_review_count = 120
        firm.reviews.append(Review(source="google", rating=5, text="Great", author="A"))


def test_pipeline_filters_solo_and_non_pi(config, db):
    pipeline = Pipeline(config, db, FixtureDiscoverySource(), [])
    result = pipeline.run()

    # Fixture has 5 firms: 3 valid PI (>=2 lawyers), 1 solo, 1 estate/tax.
    assert result.discovered == 5
    assert result.new_firms == 3
    assert result.filtered_out == 2
    assert db.count_firms() == 3

    names = set(result.new_firm_names)
    assert "Solo Justice — Law Office of Kevin Tran" not in names
    assert "Meridian Estate & Tax Counsel" not in names


def test_pipeline_is_idempotent_across_days(config, db):
    pipeline = Pipeline(config, db, FixtureDiscoverySource(), [])
    r1 = pipeline.run(run_date="2026-07-20")
    assert r1.new_firms == 3

    r2 = pipeline.run(run_date="2026-07-21")
    # Same firms seen again -> zero new, all updated, no dupes.
    assert r2.new_firms == 0
    assert r2.updated == 3
    assert db.count_firms() == 3


def test_pipeline_records_new_firms_by_date(config, db):
    pipeline = Pipeline(config, db, FixtureDiscoverySource(), [])
    pipeline.run(run_date="2026-07-20")
    new_today = db.new_firms_since("2026-07-20")
    assert len(new_today) == 3
    assert db.new_firms_since("2026-07-21") == []


def test_enricher_populates_reviews(config, db):
    pipeline = Pipeline(config, db, FixtureDiscoverySource(), [FakeReviewEnricher()])
    pipeline.run()
    row = db.all_firms()[0]
    assert row["google_rating"] == 4.7
    assert row["google_review_count"] == 120


def test_derive_counts_fills_non_lawyer(config, db):
    firm = LawFirm(name="X", lawyer_count=9, headcount_total=28,
                   practice_areas=["personal injury"], phone="1", zip_code="1")
    firm.derive_counts()
    assert firm.non_lawyer_count == 19


def test_failing_enricher_does_not_crash_run(config, db):
    class Boom(EnrichmentSource):
        name = "boom"

        def enrich(self, firm):
            raise RuntimeError("boom")

    pipeline = Pipeline(config, db, FixtureDiscoverySource(), [Boom()])
    result = pipeline.run()
    assert result.new_firms == 3  # run survived the exception
