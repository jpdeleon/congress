# Philippine Congress Data Analysis

This book turns the Open Congress API into a set of reproducible, extensible
analysis chapters about Philippine legislative activity.

The current chapter set is organized around questions the API can answer well:

- How legislative output changes across congresses
- How House Bills and Senate Bills differ in volume, timing, and scope
- Which policy topics appear most often in bill titles, abstracts, and subjects
- Which legislators author the most bills, and how productivity varies by chamber
- How membership histories can be used to study tenure and chamber movement

The chapters are executable. They call the API configured by
`OPEN_CONGRESS_API_BASE_URL`, defaulting to
`https://open-congress-api.bettergov.ph/api`.

```{warning}
GitHub Pages hosts the static book. For fully executed charts and tables in CI,
the Open Congress API must be reachable from GitHub Actions. Otherwise the book
still builds with source cells and methodological notes.
```

## API-backed chapters

Start with the API overview to confirm the data contract, then move into the
analysis chapters. Each chapter keeps its data wrangling code close to the
visualization and interpretation so the work can be audited and extended.
