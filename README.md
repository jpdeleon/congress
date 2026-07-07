# Philippine Congress Analysis Book

This repository contains a Jupyter Book v2 / MyST site for reproducible analysis
of Philippine Congress data served by the neighboring
`../open-congress-api` project.

## Local preview

The book uses the hosted Open Congress API by default:
`https://open-congress-api.bettergov.ph/api`.

Build or preview the book:

```bash
cd ../congress-book
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm install -g mystmd
myst start --execute
```

Set `OPEN_CONGRESS_API_BASE_URL` only when you want to point the book at a
different API instance.

## Full-text ingestion

The API exposes bill metadata and source PDF links. To create analysis-ready
full-text datasets, run:

```bash
python -m scripts.ingest_full_text --congress 20 --limit 25
```

Outputs are written to `data/ingested/` and include download manifests,
extracted text files, and `processed/tables/bill_texts.csv|jsonl|parquet`.
See `docs/full-text-ingestion.md` for the full pipeline.

## GitHub Pages

The workflow in `.github/workflows/deploy.yml` builds the static HTML site and
publishes it to GitHub Pages. In the repository settings, set Pages to deploy
from GitHub Actions.

For CI builds, the workflow defaults to the hosted API. You can override it with
the repository variable `OPEN_CONGRESS_API_BASE_URL`.
