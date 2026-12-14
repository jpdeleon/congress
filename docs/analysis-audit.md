# Analysis audit

The audit reviewed all nine executable chapters, their shared helpers, and the
neighboring `open-congress-api/routes` implementation. The changes below address
method and calculation errors. They do not establish empirical findings about
Congress until the revised chapters execute against an available API.

| Finding | Correction |
|---|---|
| First 100/500 records described as representative | Overview and topic chapters explicitly label ordered extracts and limit inference to retrieved records. Topic extracts report record and text coverage counts. |
| Bounded pagination could silently truncate a census | `fetch_all` now rejects truncation unless `allow_partial=True`, detects stalled pagination and inconsistent final totals. Full-document analyses also reject missing/repeated document IDs. |
| Partial congresses and missing chambers entered performance rankings | Cross-congress ratios and flags exclude ongoing terms and terms without both chamber counts and membership denominators. Raw totals remain visible. |
| Filing volume described as productivity or effort | Revised interpretation distinguishes recorded filings and membership ratios from lawmaking outcomes or effectiveness. |
| Substring topics matched electricity as “city” | Shared matcher uses word boundaries and simple plural forms. It remains an unvalidated heuristic. |
| Author counts and joins depended on names | Authorship and collaboration use stable IDs and count each person once per bill. Empty author results retain table schemas. |
| Author pair volume confused with alliance strength | Collaboration table adds Jaccard overlap and explains large-author-list effects. |
| Gender inferred from names, unknowns defaulted to male | Removed unsupported demographic inference. Verified classifications are required for this question. |
| Surnames labeled political dynasties | Report surname frequencies without inferring family relationships. |
| Unknown scope could produce zero local share and a national label | Retain other/unknown counts and use only explicit Local/National bills in the denominator; no district/sectoral role inferred. |
| Roster prefix treated as a tenure sample | Select without replacement from the full API roster using seed 2026; report returned-history coverage and archive censoring. |
| Monthly lines skipped zero-filing months | Complete the observed monthly grid separately for each bill type before cumulative sums. Undated records remain outside time series. |
| First 100 days used the earliest downloaded bill and included day 101 | Anchor to the congress record's term start; use `[start, start + 100 days)`. Report missing dates, pre-anchor filings, and separate early/later denominators. |
| Normalized title duplicates grouped under raw titles | Group by normalized title with examples, IDs, and counts; do not claim refiling or identical provisions. |
| Disaster counts implied causal response and omitted zero months | Report monthly matches and all-dated-bill denominators, including zero-match months. Require external event data for causal or seasonal claims. |
| Illustrative policy phrases labeled executive alignment | Relabel as selected keyword signals; alignment needs a sourced, dated administration-specific agenda. |
| Recorded download links implied urgency or ingestion speed | Measure link presence only; no claims about reachability, scanning, urgency, or elapsed processing time. |
| First title token assumed to be an action verb | Strip the common “AN ACT” prefix and label the output as a leading-word signal. |
| Republic Act references automatically classified as amendments | Require amendment/repeal wording; retain overlapping creation signals and unclassified titles. |
| Pooled TTR compared unequal-size chamber corpora | Report per-title vocabulary and length with sample counts and explicit length sensitivity; do not infer readability. |

### Second pass (2026-12-14)

Checked against the API source (`open-congress-api/routes`).

| Finding | Correction |
|---|---|
| Default document order is `date_filed DESC`, and Neo4j sorts nulls first in descending order, so "first page" extracts were dominated by undated bills | Overview completeness and topic shares now use `sample_documents`: pages drawn uniformly at random (seed 2026) under a stable `bill_number` order. Topic shares carry ±2 page-cluster standard errors with finite-population correction. |
| `/people` sorts by non-unique names; SKIP/LIMIT can repeat one person and skip another while the total still matches | `fetch_all` rejects IDs repeated across pages for every endpoint. |
| Tenure used a 40-person sample, and H2 (chamber movement) was never computed | Membership is now a census from `/people?congress=N&type=…` (~60 calls, same `MEMBER_OF` links as `congresses_served`). Movers and direction are reported; spans touching the first or latest archived congress are flagged as censored and excluded from the histogram. |
| Pooled bills-per-member mixed House and Senate bills over all members, so the ratio mostly measured the House | Ranking and z-score flags are per chamber, each against its own history. Pooled ratio stays in the table. |
| "Congresses 8–12 have no Senate bills" was hard-coded and unverified | Chapter 1 computes and prints congresses with zero recorded Senate bills. |
| Scope chart showed counts while H2 asks about proportions | Bars show share within bill type, with counts on hover. |
| Chapters 3 and 8 used different topic dictionaries | Shared `book_utils.TOPICS`; added `cityhood`, `highway`, `finance`. |
| Disaster keywords "relief" and "rehabilitation" mostly match tax relief and infrastructure repair | Replaced with hazard terms (earthquake, landslide, volcanic eruption, storm surge). |
| "Top 10 authors" share is not comparable across congresses with different author counts | Also report the top-10%-of-authors share. |

## Remaining limits

- API completeness is unknown. Positive chamber counts and linked members are
  minimum screening checks, not proof of complete coverage. Membership aggregates
  may count a person across multiple groups and do not measure member-years.
- Overview and topic rates are random page samples. Pages hold consecutive bill
  numbers, so they are clusters; standard errors account for this, but small
  page counts give wide intervals. Raise `SAMPLE_PAGES` for tighter estimates.
- Live queries are not immutable snapshots. Retrieval times are printed by full
  document loaders, but builds can observe changing data across requests. Preserve
  a dated API export before publishing empirical findings requiring exact replication.
- Title keywords, leading words, and normalized-title groups need a manually
  reviewed benchmark. No classifier accuracy or statistical significance is claimed.
- Missing dates exclude bills from time series. First and last observed months
  may be partial; an observed zero is not evidence that the archive is complete.
- Recorded memberships are not completed terms or complete career histories.
  A person changing chambers can appear in two person-position histogram rows.
- Outcomes, voting, verified demographic/family relationships, event calendars,
  and sourced executive priority lists are outside these analyses.

## Validation

Run from the repository root with the installed requirements:

```bash
UV_CACHE_DIR=/tmp/congress-book-uv uv run --no-project python -m unittest discover -s tests -v
myst build --html --execute
```

The offline suite executes every chapter's code cells against a synthetic API
fixture and checks the 100-day boundary, normalized-title grouping, identity
counting, unknown scope, no-author results, zero months, and pagination failures.
It validates calculations and execution, not the empirical hypotheses or live
API values. The fixture is used only in tests and never replaces production data.

Live validation on 2026-12-14 reached the public `/stats` endpoint but received
HTTP 500. Full execution against the hosted API therefore remains unverified.

The static HTML build (`myst build --html`, without live execution) completed for
all 13 pages. It reported an existing organization-author metadata warning.
