---
jupytext:
  text_representation:
    extension: .md
    format_name: myst
    format_version: '0.13'
    jupytext_version: 1.16.0
kernelspec:
  display_name: Python 3
  language: python
  name: python3
---

# API Overview and Data Completeness

This chapter confirms the data contract we build on, introduces the utility
functions reused by every later chapter, and audits **how complete the data is**
across congresses. This first-page audit is a diagnostic, not an archive census.
Knowing where observed gaps occur keeps the rest of the book
honest: some questions can be answered well for recent congresses but not for the
oldest ones.

```{admonition} Goals and hypotheses
:class: tip
**Goals**
- Verify the API surface (endpoints, fields, totals) the analysis chapters depend on.
- Measure completeness of the fields we care about — authors, dates, subjects,
  and Senate coverage — for **every congress from 8 to 20**.
- Give readers an interactive, searchable completeness matrix so they can check
  the data quality behind any specific chart before trusting it.

**Hypotheses**
- **H1.** Author linkage is far more complete for recent congresses than for the
  oldest ones (early records were digitized as flat text, not linked entities).
- **H2.** Senate bills are missing for the earliest congresses, so any House vs.
  Senate comparison is only meaningful from the congress where Senate data begins.
- **H3.** Subject/tag coverage is low and uneven, so keyword topic analysis on raw
  title text will usually beat relying on the structured `subjects` field.
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE SETUP BLOCK ---
# Standard imports plus the project helpers. We extend sys.path so the book can
# import book_utils whether it is executed from the repo root or the chapters dir.
import pandas as pd
import numpy as np
import plotly.express as px
import sys
from pathlib import Path

cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]

from book_utils import api_get, congress_range, searchable_table, field_present, unique_authors, sample_documents

pd.set_option("display.max_columns", 80)
pd.set_option("display.max_colwidth", 120)
```

## Database Totals

The `/stats` endpoint returns database-wide totals. These describe the API archive, not a census of all legislative activity.

```{code-cell} ipython3
:tags: [hide-input]

# Pull top-level totals and show them as a tidy key/value frame.
stats, _ = api_get("stats")
pd.Series(stats).drop("bills_by_congress").to_frame("value")
```

## Main Endpoints Used

```{code-cell} ipython3
:tags: [hide-input]

# Reference table of the endpoints each chapter relies on.
endpoint_notes = pd.DataFrame(
    [
        {"endpoint": "/stats", "use": "Database totals and bills by congress"},
        {"endpoint": "/congresses?include_stats=true", "use": "Congress timeline, members, committees, bill counts"},
        {"endpoint": "/documents", "use": "Bills with filters for congress, chamber, scope, date, author, search"},
        {"endpoint": "/search/documents", "use": "Topic search across bill text and author names"},
        {"endpoint": "/people", "use": "Legislator roster by chamber and congress"},
        {"endpoint": "/people/{id}/documents", "use": "Bills authored by a legislator"},
        {"endpoint": "/people/{id}?include_congresses=true", "use": "Membership history for each legislator"},
    ]
)
endpoint_notes
```

## How Much Data Does Each Congress Have?

Raw bill counts show which congresses the archive spans. But volume is not the
same as completeness. Below we draw a **random sample of whole pages** from each
congress and measure the completion rate of the fields the analysis chapters
depend on.

Why not just the first page? The API's default order is `date_filed`
descending, and the database sorts missing values *first* in descending order, so
the first page is dominated by undated bills. Pages are instead chosen uniformly
at random (fixed seed) under a stable `bill_number` order, so every bill has the
same chance of selection.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE VOLUME BLOCK ---
# bills_by_congress gives API archive totals (no sampling here).
# Senate share describes recorded chamber mix; it is not a completeness test.
volume = pd.DataFrame(stats["bills_by_congress"]).sort_values("congress")
volume["senate_share"] = np.where(
    volume["total"] > 0,
    volume["senate_bills"] / volume["total"],
    0.0,
)
volume.rename(
    columns={
        "congress": "Congress",
        "total": "Total bills",
        "house_bills": "House bills",
        "senate_bills": "Senate bills",
    }
)[["Congress", "Total bills", "House bills", "Senate bills", "senate_share"]].style.format(
    {"senate_share": "{:.0%}"}
)
```

Inspect the `Senate bills` column for coverage gaps. A zero means no bills are
recorded in this API; it does not establish that the chamber filed no bills.
Positive counts alone do not establish complete coverage.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE COMPLETENESS SAMPLING BLOCK ---
# For each congress we draw SAMPLE_PAGES random pages (up to 100 bills each) and
# measure the completion rate of key fields. Random pages avoid the null-first
# default ordering; small congresses are covered in full.
#
# List-valued fields (authors, subjects, download_url_sources) are "present" only
# when the list is non-empty; scalar fields (date_filed) are "present" when non-null.
LIST_FIELDS = {"authors", "subjects", "download_url_sources"}


def completion_rate(frame: pd.DataFrame, field: str) -> float:
    if field not in frame.columns or len(frame) == 0:
        return np.nan
    values = frame[field]
    if field == "authors":
        return float(values.map(unique_authors).map(bool).mean())
    return float(values.map(field_present).mean())


fields = {
    "Authors linked": "authors",
    "Date filed": "date_filed",
    "Subjects/tags": "subjects",
    "Download URL": "download_url_sources",
}

SAMPLE_PAGES = 3  # ~300 bills per congress; raise for tighter estimates

rows = []
for congress in congress_range():
    records, total = sample_documents(congress, pages=SAMPLE_PAGES)
    sample = pd.DataFrame(records)
    row = {"Congress": congress, "Retrieved bills": len(sample), "Congress total": total}
    for label, field in fields.items():
        row[label] = completion_rate(sample, field)
    rows.append(row)

completeness = pd.DataFrame(rows).sort_values("Congress")
completeness.style.format({label: "{:.0%}" for label in fields}).background_gradient(
    cmap="RdYlGn", subset=list(fields), vmin=0, vmax=1
)
```

**Interactive completeness matrix.** The heatmap below turns the same numbers into
a visual grid. Hover any cell for the exact rate. Greener means more complete;
redder means a data gap you should account for before drawing conclusions.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE HEATMAP BLOCK ---
# Reshape the completeness frame to long form and render it as a heatmap so the
# gaps are obvious at a glance (dark red = missing, green = complete).
heat = completeness.melt(
    id_vars=["Congress", "Retrieved bills", "Congress total"],
    value_vars=list(fields),
    var_name="Field",
    value_name="Completion",
)

fig = px.density_heatmap(
    heat,
    x="Congress",
    y="Field",
    z="Completion",
    histfunc="avg",
    color_continuous_scale="RdYlGn",
    range_color=[0, 1],
    title="Field Completeness by Congress (random page sample)",
    labels={"Completion": "Completion rate"},
)
fig.update_xaxes(dtick=1)
fig.update_coloraxes(colorbar_tickformat=".0%")
fig
```

**Searchable version.** The same table below is fully searchable and sortable in
your browser — type a congress number or sort by any field to find the weakest
coverage.

```{code-cell} ipython3
:tags: [hide-input]

# Render the completeness table as a client-side searchable/sortable table.
display_completeness = completeness.copy()
for label in fields:
    display_completeness[label] = (display_completeness[label] * 100).round(0).astype("Int64").astype(str) + "%"
searchable_table(display_completeness, caption="Field completeness by congress (searchable)")
```

## What This Means for the Rest of the Book

The field audit uses a **random sample of whole pages** per congress, so the
rates estimate congress-wide completeness, with sampling error. Pages hold runs of
consecutive bill numbers, which tend to be similar, so the effective sample is
smaller than the bill count suggests; treat differences of a few points as noise.
Missing fields in the response produce undefined rates; blank strings and empty
author links are absent. These rates describe the API record, not the underlying
legislative archive.

Author analyses must report observed linkage coverage. Chamber comparisons need
coverage checks for both chambers. Keyword matches can supplement missing subject
tags, but sparse tags alone do not establish keyword accuracy. Validate topic
matches manually before drawing policy conclusions.
