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

# Policy Topic Signals

What does Congress actually legislate *about*? This chapter reads bill titles,
long titles, and abstracts to detect recurring policy areas. It deliberately
starts with transparent keyword groups — easy to audit and later swappable for
embeddings or a supervised topic model.

```{admonition} Goals and hypotheses
:class: tip
**Goals**
- Turn free-text bill titles and abstracts into a small set of interpretable
  policy signals (education, health, labor, and so on).
- Compare the topic mix **across congresses 8–20** with an interactive selector.
- Cross-check the keyword signals against the API's structured `subjects` tags.

**Hypotheses**
- **H1.** A handful of perennial topics — education, health, local government,
  infrastructure — dominate the mix in every congress.
- **H2.** The structured `subjects` field is too sparse to rely on alone (we saw
  this in the completeness audit), so title-text keywords carry most of the signal.
- **H3.** The relative ordering of topics is fairly stable across congresses, with
  only modest era-to-era reshuffling.
```

```{admonition} A note on sampling
:class: warning
The cross-congress selector uses a **random sample of whole pages** (up to 100
bills each) per congress, drawn with a fixed seed under a stable bill-number
order, so each bill has the same chance of selection. Shares therefore estimate
congress-wide keyword prevalence; error bars are ±2 cluster standard errors
(pages are the sampling unit). The API's default order is not used because it
puts undated bills first. Multi-label shares may sum above 100%. Blank text
stays in the denominator as an unmatched record. A keyword match is a signal,
not a validated topic label.
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE SETUP BLOCK ---
from collections import Counter

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys
from pathlib import Path

cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]

from book_utils import congress_range, searchable_table, keyword_mask, sample_documents, cluster_share, TOPICS
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE TOPIC-DEFINITION BLOCK ---
# Transparent keyword groups shared with chapter 8 (book_utils.TOPICS). A bill
# matches at word boundaries, with simple plural variants in combined text fields.
topics = TOPICS

TEXT_COLS = ["title", "long_title", "congress_website_title", "congress_website_abstract"]


def build_search_text(frame: pd.DataFrame) -> pd.Series:
    """Concatenate the text fields of each bill into one lowercase search string."""
    present = [c for c in TEXT_COLS if c in frame.columns]
    if not present or frame.empty:
        return pd.Series("", index=frame.index, dtype=str)
    return frame[present].fillna("").astype(str).agg(" ".join, axis=1).str.lower()


def topic_rates(frame: pd.DataFrame, population_pages: int) -> pd.DataFrame:
    """Per topic: estimated share of bills mentioning any keyword, with cluster SE."""
    text = build_search_text(frame)
    pages = frame["sample_page"] if "sample_page" in frame else pd.Series(0, index=frame.index)
    rows = []
    for topic, keywords in topics.items():
        mask = keyword_mask(text, keywords)
        share, se = cluster_share(mask, pages, population_pages)
        rows.append({"topic": topic, "share": share, "se": se, "bills": int(mask.sum()),
                     "retrieved_bills": len(frame), "text_present": int(text.str.strip().ne("").sum())})
    return pd.DataFrame(rows).sort_values("share", ascending=False)
```

## Topic Signals Across Congresses (8–20)

Use the dropdown to switch the congress. Bars show the **estimated share of
bills** that mention each topic; whiskers are ±2 standard errors. Overlapping
whiskers mean the sample cannot distinguish the two shares.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CROSS-CONGRESS SAMPLING BLOCK ---
# For each congress, draw SAMPLE_PAGES random pages and estimate topic shares. We
# keep a consistent topic order (from the latest congress) so the bars line up
# when the dropdown swaps congresses.
import math

SAMPLE_PAGES = 5  # 5 pages x 100 = up to 500 bills per congress

per_congress, samples = {}, {}
for congress in congress_range():
    records, total = sample_documents(congress, pages=SAMPLE_PAGES)
    sample = pd.DataFrame(records)
    samples[congress] = sample
    per_congress[congress] = topic_rates(sample, math.ceil(total / 100))
    print(f"Congress {congress}: {len(sample)} of {total} bills sampled; nonblank text: {int(build_search_text(sample).str.strip().astype(bool).sum())}")

# Fix a stable topic ordering based on the most recent congress.
latest_congress = congress_range()[-1]
topic_order = per_congress[latest_congress]["topic"].tolist()


def ordered(frame: pd.DataFrame) -> pd.DataFrame:
    return frame.set_index("topic").reindex(topic_order).reset_index()


# Default trace: latest congress.
default = ordered(per_congress[latest_congress])
fig = go.Figure(
    go.Bar(
        x=default["share"],
        y=default["topic"],
        orientation="h",
        marker_color="#2b6cb0",
        error_x={"type": "data", "array": (2 * default["se"]).tolist()},
        text=[f"{s:.0%}" for s in default["share"]],
        textposition="outside",
    )
)

# One dropdown button per congress.
buttons = []
for congress in congress_range():
    frame = ordered(per_congress[congress])
    buttons.append(
        dict(
            label=f"{congress}th Congress",
            method="update",
            args=[
                {"x": [frame["share"].tolist()],
                 "error_x": [{"type": "data", "array": (2 * frame["se"]).tolist()}],
                 "text": [[f"{s:.0%}" for s in frame["share"]]]},
                {"title": f"Policy Topic Signals - {congress}th Congress (random page sample)"},
            ],
        )
    )

fig.update_layout(
    title=f"Policy Topic Signals - {latest_congress}th Congress (random page sample)",
    xaxis_title="Estimated share of bills mentioning the topic",
    xaxis_tickformat=".0%",
    yaxis={"categoryorder": "array", "categoryarray": topic_order[::-1]},
    updatemenus=[
        dict(
            buttons=buttons,
            direction="down",
            showactive=True,
            x=1.02,
            xanchor="left",
            y=1.0,
            yanchor="top",
            active=len(buttons) - 1,
        )
    ],
)
fig
```

Differences larger than the whiskers are unlikely to be sampling noise, but can
still reflect changing title conventions, missing text, or keyword false
positives. Keyword prevalence is evidence about H1 and H3 only to the extent the
dictionary is valid; it has not been checked against a hand-labeled benchmark.

## Structured Subject Tags (Latest Congress)

The API also exposes a structured `subjects` list. Where present, it supplies a separate
indexing signal that also needs validation — but the completeness audit showed it is often
missing, so we treat it as a supplement, not a replacement.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE SUBJECTS BLOCK ---
# Tally the most common structured subject tags in the latest congress. Many bills
# carry no subjects at all (see the completeness chapter), so this counts only the
# tagged minority.
latest_docs = samples[latest_congress]  # reuse the random sample drawn above
# Presence of nonblank combined text is reported above; inspect matches manually
# before interpreting rankings as policy attention.

subjects = Counter()
for value in latest_docs.get("subjects", pd.Series(dtype=object)).dropna():
    if isinstance(value, list):
        subjects.update({str(item).strip().title() for item in value if str(item).strip()})

subjects_df = pd.DataFrame(subjects.most_common(30), columns=["subject", "bills"])
tagged = latest_docs.get("subjects", pd.Series(index=latest_docs.index, dtype=object)).map(lambda v: bool(v) if isinstance(v, list) else False).mean()
print(f"Share of sampled bills carrying at least one subject tag: {tagged:.0%}")
```

The searchable table below lets you look up any subject tag directly.

```{code-cell} ipython3
:tags: [hide-input]

# Searchable/sortable subject-tag table.
if subjects_df.empty:
    print("No structured subject tags were present in this sample.")
else:
    searchable_table(subjects_df, caption="Structured subject tags (searchable)", page_length=10)
```

## Questions to Investigate

- Which policy areas dominate national bills compared with local bills?
- Do topic signals differ between Senate Bills and House Bills?
- Which subjects recur across multiple congresses, and which are time-specific?
