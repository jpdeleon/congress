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

# Filing Windows, Repeated Titles, and Event Signals

This chapter describes filing dates, repeated titles, disaster keywords, and
selected policy keywords in the latest available congress. It uses the complete
API result, including all bill types returned. An ongoing congress is observed
only through retrieval; the charts do not represent its eventual full term.

```{admonition} Questions and limits
:class: note
How much dated filing falls near the recorded term start? How often do normalized
titles recur? Are disaster and selected policy phrases present? Dates and keyword
matches alone cannot establish disaster response, executive alignment, urgency,
or legislators' motives. Those questions need dated external events and reviewed
policy lists.
```

```{code-cell} ipython3
:tags: [hide-input]

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import plotly.express as px
from collections import Counter
cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]
from book_utils import (api_get, fetch_all, load_documents, latest_congress_number,
                        field_present, unique_authors, full_name, keyword_mask,
                        monthly_counts, searchable_table)
latest_congress = latest_congress_number()
documents = load_documents(latest_congress)
```

## First 100 calendar days from the recorded term start

Use `start_date` from the congress record, not the earliest date in the documents.
This is a term-date anchor, not an assertion about the first sitting or first day
of filing. The window includes the start and excludes start + 100 days. The share
uses only dated bills; missing dates and filings before the anchor are reported.
If the recorded start is absent, the analysis stops rather than inventing a date.

```{code-cell} ipython3
:tags: [hide-input]

congresses = pd.DataFrame(fetch_all("congresses"))
record = congresses.loc[pd.to_numeric(congresses["congress_number"]) == latest_congress].iloc[0]
start = pd.to_datetime(record.get("start_date"), errors="coerce", utc=True)
if pd.isna(start):
    raise ValueError("Congress start_date is missing; first-100-days analysis requires an explicit anchor")
start = start.tz_convert(None).normalize()
cutoff = start + pd.Timedelta(days=100)
dated = documents.dropna(subset=["date_filed"])
early = dated[(dated["date_filed"] >= start) & (dated["date_filed"] < cutoff)]
later = dated[dated["date_filed"] >= cutoff]
print(f"Anchor: {start.date()}, exclusive cutoff: {cutoff.date()}")
print(f"Dated bills: {len(dated)}; missing dates: {len(documents) - len(dated)}")
print(f"Before anchor: {(dated['date_filed'] < start).sum()}; early: {len(early)}; later: {len(later)}")
print(f"Early share of dated bills: {len(early) / len(dated):.1%}" if len(dated) else "No dated bills")
print("Window elapsed at retrieval:", pd.Timestamp.now(tz="UTC").tz_convert(None) >= cutoff)
```

Topic shares compare early and later dated filings with separate denominators.
The groups do not overlap; a bill may match several topics. Unequal observation
lengths and an unfinished term limit comparisons.

```{code-cell} ipython3
:tags: [hide-input]

from book_utils import TOPICS as topics  # same dictionary as chapter 3
rows = []
for label, frame in [("First 100 days", early), ("Later observed filings", later)]:
    for topic, keywords in topics.items():
        n = int(keyword_mask(frame["title"], keywords).sum())
        rows.append({"Window": label, "Topic": topic, "Matches": n, "Dated bills": len(frame),
                     "Share": n / len(frame) if len(frame) else np.nan})
comparison = pd.DataFrame(rows)
px.bar(comparison, x="Topic", y="Share", color="Window", barmode="group",
       hover_data=["Matches", "Dated bills"], title="Title keyword shares by filing window")
```

## Repeated normalized titles within this congress

Punctuation is replaced with spaces and whitespace collapsed. Grouping uses the
normalized key, so punctuation variants remain together. Repeated titles are
candidates for review, not proof of duplicate text or cross-congress refiling.

```{code-cell} ipython3
:tags: [hide-input]

import re

def clean_title(value):
    return " ".join(re.sub(r"[^\w\s]", " ", str(value).casefold()).split()) if field_present(value) else ""

documents["normalized_title"] = documents["title"].map(clean_title)
repeated = (documents.loc[documents["normalized_title"].ne("")]
            .groupby("normalized_title").agg(Filings=("id", "size"),
                                             Example=("title", "first"),
                                             IDs=("id", lambda values: ", ".join(map(str, values))))
            .reset_index())
repeated = repeated[repeated["Filings"] > 1].sort_values("Filings", ascending=False)
searchable_table(repeated, caption="Repeated normalized titles; inspect source text before merging")
```

## Disaster keyword timeline

Keywords are limited to hazard and calamity terms; generic words such as
"relief" and "rehabilitation" were dropped because they mostly match tax relief
and road or building rehabilitation. Matches can still include false positives. Monthly rates use all dated bills in that month and include
zero-match months. The first and last observed months may be partial. Without an
event calendar and a comparison design, these plots cannot test disaster causation
or seasonal effects.

```{code-cell} ipython3
:tags: [hide-input]

monthly = monthly_counts(documents)
totals = monthly.groupby("month")["bills"].sum()
mask = keyword_mask(documents["title"], ["typhoon", "calamity", "disaster", "flood", "earthquake", "landslide", "volcanic eruption", "storm surge"])
matched = documents.loc[mask].dropna(subset=["date_filed"]).copy()
matched["month"] = matched["date_filed"].dt.to_period("M").dt.to_timestamp()
series = matched.groupby("month").size().reindex(totals.index, fill_value=0)
disaster = pd.DataFrame({"All dated bills": totals, "Keyword matches": series})
disaster["Share"] = disaster["Keyword matches"] / disaster["All dated bills"].replace(0, np.nan)
disaster["Cumulative matches"] = disaster["Keyword matches"].cumsum()
searchable_table(disaster.reset_index(), caption="Disaster keyword filings and monthly denominators")
px.line(disaster.reset_index(), x="month", y="Keyword matches", markers=True,
        title="Monthly disaster keyword matches", hover_data=["All dated bills", "Share"])
```

## Selected policy keyword signals

This illustrative dictionary is not a dated SONA or LEDAC priority list. A match
measures wording only; it does not demonstrate executive support or alignment.
Assessing alignment requires a sourced, administration-specific priority list and
manual matching of bill provisions.

```{code-cell} ipython3
:tags: [hide-input]

policy_keywords = {
    "Tax reform": ["tax reform", "train law", "corporate recovery", "create act"],
    "Constitutional reform": ["charter change", "cha-cha", "constituent assembly", "constitutional convention"],
    "Investment funds": ["maharlika", "sovereign wealth fund", "investment fund"],
    "Healthcare": ["universal health care", "healthcare", "philhealth"],
    "Disaster institutions": ["department of disaster", "disaster resilience"],
}
policy = pd.DataFrame([
    {"Policy wording": label, "Matches": int(keyword_mask(documents["title"], words).sum()),
     "All bills": len(documents)} for label, words in policy_keywords.items()
])
searchable_table(policy, caption="Illustrative policy wording matches; categories may overlap")
```

## Download-link presence by scope

A nonempty source list means a link is recorded. It does not show that a PDF is
reachable, scanned, ingested, or processed quickly. No urgency flag or processing
timestamp is available in this analysis.

```{code-cell} ipython3
:tags: [hide-input]

documents["has_link"] = documents["download_url_sources"].map(field_present)
links = documents.groupby("scope").agg(Bills=("id", "size"), With_link=("has_link", "sum"),
                                       Link_share=("has_link", "mean")).reset_index()
searchable_table(links, caption="Recorded download-link presence by scope")
```
