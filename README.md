# Consumer Law Firm Scraping Engine

A daily pipeline that discovers **consumer law firms** (starting with
**personal injury**), enriches them with public data, filters to firms with
**at least 2 lawyers**, and builds a structured database of:

- Practice areas
- States they practice in
- Year founded
- Total headcount (lawyers + non-lawyers)
- Google reviews (rating + count)
- Yelp reviews (rating + count)

The engine runs on a schedule, deduplicates against what it has already seen,
and records **new firms** discovered each day.

---

## How it works

```
 discover            enrich                       filter            store
┌──────────┐   ┌────────────────────────┐   ┌───────────────┐   ┌─────────┐
│ directory │──▶│ Google Places (reviews)│──▶│ ≥ 2 lawyers   │──▶│ SQLite  │
│ sources   │   │ Yelp Fusion  (reviews) │   │ personal      │   │ + dedup │
│ (firms)   │   │ firm website (details) │   │ injury match  │   │ + daily │
└──────────┘   └────────────────────────┘   └───────────────┘   │ new-set │
                                                                 └─────────┘
```

1. **Discovery** — pluggable sources produce candidate firms (name, address,
   phone, website, and — where the directory exposes it — the roster of
   attorneys). The reference discovery source parses public lawyer-directory
   listings. A `fixtures` source ships sample data so the pipeline runs
   end-to-end offline and in CI.
2. **Enrichment** — each candidate is enriched via:
   - **Google Places API** → rating, review count, sample reviews, canonical
     address/phone.
   - **Yelp Fusion API** → rating, review count, sample reviews.
   - **Firm website** → founded year, headcount, practice areas, states
     (heuristic extraction, robots.txt-respecting).
3. **Filter** — keep firms that (a) have **≥ 2 lawyers** and (b) practice
   **personal injury** (configurable).
4. **Store** — upsert into SQLite keyed by a stable dedup key
   (normalized name + phone + ZIP). Firms not seen before are flagged as
   `is_new` for that run.

## Build phases

The engine is built in priority order, with **reviews last** — so the core
firm dataset is solid before we layer paid-API review data on top:

1. **Discovery + core attributes (active now).** Find firms, group attorneys
   to establish ≥2 lawyers, and extract practice areas, states, founded year
   and headcount. Review enrichers are **disabled by default** in
   `config/config.yaml`.
2. **Reviews (final phase).** Flip `enrichment.google_places` /
   `enrichment.yelp` to `true` and add API keys. The Google Places and Yelp
   Fusion enrichers are already implemented and unit-tested — turning them on
   is the last step, not new development.

## Legal & ethical notes (read this)

- **Reviews use official APIs, not scraping.** Directly scraping Google or
  Yelp review pages violates their Terms of Service, is technically brittle,
  and can get you IP-banned. This engine uses the **Google Places API** and
  the **Yelp Fusion API**. You supply your own keys.
- **Discovery & website enrichment respect `robots.txt`** and rate-limit
  every host. Only publicly accessible pages are fetched.
- Yelp's API terms limit review storage and display; check current Yelp API
  terms before persisting or republishing review text. This engine stores at
  most 3 sample reviews per source and is configurable/disable-able.
- You are responsible for complying with the terms of every source you enable.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then add API keys (optional; runs without)

# Initialise the database
python -m lawscraper.cli init-db

# Run the pipeline offline with bundled sample data
python -m lawscraper.cli run --source fixtures

# Demonstrate the ≥5-firms-per-state coverage target offline (seed dataset)
python -m lawscraper.cli run --source seed --no-enrich

# Inspect
python -m lawscraper.cli stats
python -m lawscraper.cli export --format csv --out data/firms.csv
```

### Finding real firms (recommended): web-search discovery

`--source websearch` finds **real** firms via a general web-search API instead
of scraping directory HTML. Set **one** provider key in `.env`
(`SERPER_API_KEY`, `SERPAPI_API_KEY`, `BRAVE_SEARCH_API_KEY`, `TAVILY_API_KEY`,
or `GOOGLE_CSE_API_KEY` + `GOOGLE_CSE_CX`) — the engine auto-selects it:

```bash
echo "SERPER_API_KEY=sk_..." >> .env
python -m lawscraper.cli run --source websearch --state ca,tx,fl,ny,il
```

How it works: for each state it runs several search queries ("best personal
injury law firm in California", …), drops aggregator/directory domains (Yelp,
Justia, FindLaw, …) so only real firm websites remain, dedupes by domain, then
the website enricher confirms **≥ 2 lawyers** (from stated counts *or* by
counting attorney-bio pages) and fills in practice areas, founding year,
states and headcount. The run stops once each state hits the
`target_per_state` goal.

### Alternative: directory sources

```bash
python -m lawscraper.cli run --source justia --state ca --limit 50
python -m lawscraper.cli run --source avvo   --state tx --limit 50
```

Adding another directory is just a `SelectorSet` + URL template subclassing
`DirectoryDiscoverySource` (see `sources/avvo.py` for the pattern) — the
fetch/parse/group/dedup machinery is shared.

## Configuration

Edit `config/config.yaml`:

- `practice_areas` — the practice area(s) to target (default: personal injury)
- `states` — states to crawl for discovery
- `filters.min_lawyers` — minimum lawyer count (default: 2)
- `filters.require_practice_areas` — practice areas a firm must match
- `discovery.target_per_state` — coverage goal; directory sources page each
  state until they reach it, and every run prints per-state coverage and flags
  any state below the target (default: 5)
- `discovery.max_pages` — max listing pages fetched per state (default: 10)
- `rate_limit` — per-host request pacing and user agent
- `enrichment` — toggle Google / Yelp / website enrichment

Environment variables (`.env`):

| Variable | Purpose |
| --- | --- |
| `GOOGLE_PLACES_API_KEY` | Google Places API (reviews, place details) |
| `YELP_API_KEY` | Yelp Fusion API (reviews) |
| `LAWSCRAPER_DB` | Override DB path (default `data/lawfirms.db`) |

## Daily automation

`.github/workflows/daily-scrape.yml` runs the pipeline every day, exports a
CSV/JSON snapshot, and uploads it as a build artifact. Add
`GOOGLE_PLACES_API_KEY` and `YELP_API_KEY` as GitHub Actions **secrets** to
enable live enrichment.

## Data model

See [`docs/SCHEMA.md`](docs/SCHEMA.md) for the full table layout. In short:

- `firms` — one row per firm with all attributes above.
- `reviews` — sample reviews (source, rating, text, time).
- `run_log` — one row per pipeline run (counts of discovered / new / updated).

## Project layout

```
lawscraper/
  cli.py            command-line entrypoint
  pipeline.py       orchestration: discover → enrich → filter → store
  db.py             SQLite storage layer
  models.py         dataclasses (LawFirm, Attorney, Review)
  normalize.py      name/address normalisation + dedup keys
  extractors.py     heuristics: founded year, headcount, practice areas, states
  ratelimit.py      polite per-host rate limiting + robots.txt
  sources/
    base.py         DiscoverySource / EnrichmentSource interfaces
    fixtures.py     offline sample discovery source
    websearch.py    web-search discovery (finds real firms) — recommended
    search_clients.py  Serper/SerpAPI/Brave/Tavily/Google CSE clients
    directory.py    shared directory fetch/parse/group + base class
    justia.py       Justia directory discovery (selectors only)
    avvo.py         Avvo directory discovery (selectors only)
    google_places.py  Google Places enrichment
    yelp.py         Yelp Fusion enrichment
    website.py      firm-website detail extraction
tests/              pytest suite (runs fully offline)
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

The suite runs entirely offline (no network, no API keys).
