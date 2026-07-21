# Database schema

SQLite. Path defaults to `data/lawfirms.db` (override with `LAWSCRAPER_DB`).

## `firms`

One row per firm, keyed by a stable `dedup_key` (SHA-1 of normalised
name + phone + ZIP). This is what makes daily runs idempotent — a firm seen
again updates its row and `last_seen` rather than creating a duplicate.

| Column | Type | Notes |
| --- | --- | --- |
| `dedup_key` | TEXT PK | normalised-name + phone + ZIP hash |
| `name` | TEXT | firm name |
| `website` | TEXT | |
| `phone` | TEXT | |
| `address` | TEXT | |
| `city` | TEXT | |
| `state` | TEXT | primary/home state (2-letter) |
| `zip_code` | TEXT | |
| `practice_areas` | TEXT | JSON array |
| `states_practiced` | TEXT | JSON array of 2-letter codes |
| `founded_year` | INTEGER | |
| `headcount_total` | INTEGER | lawyers + non-lawyers |
| `lawyer_count` | INTEGER | ≥ 2 to be stored (configurable) |
| `non_lawyer_count` | INTEGER | derived = total − lawyers |
| `google_rating` | REAL | 0–5 |
| `google_review_count` | INTEGER | |
| `google_place_id` | TEXT | |
| `google_url` | TEXT | |
| `yelp_rating` | REAL | 0–5 |
| `yelp_review_count` | INTEGER | |
| `yelp_id` | TEXT | |
| `yelp_url` | TEXT | |
| `source` | TEXT | discovery source name |
| `first_seen` | TEXT | ISO date first discovered (**new-firm** marker) |
| `last_seen` | TEXT | ISO date most recently seen |

## `reviews`

Sample reviews (aggregates live on `firms`). Deduped by
`(dedup_key, source, author, text)`.

| Column | Type |
| --- | --- |
| `id` | INTEGER PK |
| `dedup_key` | TEXT FK → firms |
| `source` | TEXT (`google` \| `yelp`) |
| `rating` | REAL |
| `text` | TEXT |
| `author` | TEXT |
| `time` | TEXT |

## `run_log`

One row per pipeline run — the audit trail for "what did we find each day".

| Column | Type |
| --- | --- |
| `id` | INTEGER PK |
| `run_date` | TEXT |
| `source` | TEXT |
| `discovered` | INTEGER |
| `new_firms` | INTEGER |
| `updated` | INTEGER |
| `filtered_out` | INTEGER |

## Common queries

```sql
-- Firms discovered today
SELECT name, state, lawyer_count FROM firms WHERE first_seen = date('now');

-- Personal-injury firms in CA with a Google rating, best first
SELECT name, google_rating, google_review_count
FROM firms
WHERE state = 'ca' AND practice_areas LIKE '%personal injury%'
ORDER BY google_rating DESC;

-- Daily discovery trend
SELECT run_date, SUM(new_firms) FROM run_log GROUP BY run_date ORDER BY run_date;
```
