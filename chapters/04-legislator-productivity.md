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

# Legislator Bill Authorship

Who files the most bills? This chapter ranks legislators by authored bills in a
chosen congress. It uses the `authors` attached to each `/documents` record, so a
co-authored bill counts for every listed author.

```{admonition} Goals and hypotheses
:class: tip
**Goals**
- Rank legislators by authored-bill volume for a selectable congress.
- Break the top authors down by chamber (House vs. Senate).
- Let readers **search for any legislator by name** in a live, sortable table.

**Hypotheses**
- **H1.** Authorship is highly concentrated: a small group of legislators accounts
  for a disproportionate share of filed bills.
- **H2.** The most prolific authors cluster in one chamber (the House files far
  more bills overall).
- **H3.** Author linkage is thin for the oldest congresses, so this analysis is
  sensitive to linkage gaps in every congress (see the completeness audit).
```

```{admonition} Interactivity
:class: note
Change `SELECTED_CONGRESS` to any value from **8 to 20**, and use the **search box**
in the table to find a specific legislator. Author data is sparse before the 13th
Congress, so the default is the most recent congress.
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE SETUP BLOCK ---
from collections import Counter

import pandas as pd
import plotly.express as px
import sys
from pathlib import Path

cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]

from book_utils import api_get, fetch_all, full_name, wrap_label, searchable_table, load_documents, unique_authors
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE PARAMETER BLOCK ---
# Pick the congress to analyze (8-20). Author linkage improves sharply from the
# 13th Congress onward, so the most recent congress is the default.
stats, _ = api_get("stats")
available = sorted(int(row["congress"]) for row in stats["bills_by_congress"])
SELECTED_CONGRESS = available[-1]          # <-- edit this (e.g. 17, 18, 19)
if SELECTED_CONGRESS not in available:
    raise ValueError(f"Choose a congress from {available}")
print(f"Analyzing the {SELECTED_CONGRESS}th Congress")
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE INGESTION BLOCK ---
documents = load_documents(SELECTED_CONGRESS)
documents[["name", "subtype", "date_filed", "authors"]].head()
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE AUTHOR-TALLY BLOCK ---
# Walk every bill's author list. Each author gets credit for the bill (co-authors
# included). We keep two counters: overall bills per author, and bills per author
# split by chamber (subtype), keyed by a stable (id, name) tuple.
author_counts = Counter()
author_chamber_counts = Counter()
author_names = {}

for _, row in documents.iterrows():
    for author in unique_authors(row.get("authors")):
        author_id = author.get("id")
        name = full_name(author)
        if author_id is not None:
            key = str(author_id)
            author_names[key] = name or key
            author_counts[key] += 1
            author_chamber_counts[(key, row.get("subtype") or "Unknown")] += 1

top_authors = pd.DataFrame(
    [{"author_id": key, "author": author_names[key], "authored_bills": value} for key, value in author_counts.items()],
    columns=["author_id", "author", "authored_bills"]
).sort_values("authored_bills", ascending=False)

print(f"Distinct authors with at least one linked bill: {len(top_authors)}")
top_authors.head(20)
```

If `top_authors` is nearly empty here, inspect the reported author-link coverage before interpreting the ranking.
An empty table alone cannot establish why links are missing.

## Search Every Author

The table below is fully **searchable and sortable** in your browser. Type a
surname to find a legislator, or sort by `authored_bills` to see the leaders.

```{code-cell} ipython3
:tags: [hide-input]

# Client-side searchable roster of every author and their bill count.
roster = top_authors.rename(
    columns={"author": "Legislator", "authored_bills": "Authored bills", "author_id": "ID"}
)[["Legislator", "Authored bills", "ID"]]
searchable_table(roster, caption=f"All bill authors in the {SELECTED_CONGRESS}th Congress (searchable)")
```

## Top Authors

Long Philippine names — compound surnames, quoted nicknames, and suffixes such as
`Jr.` or `III` — are wrapped onto two lines so they stay readable on the axis; the
full name is preserved on hover.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE TOP-AUTHOR CHART BLOCK ---
# wrap_label breaks long names across lines so they do not overflow the y-axis;
# we keep the untruncated name available for the hover tooltip.
top25 = top_authors.head(25).sort_values("authored_bills").copy()
top25["label"] = top25["author"].map(lambda n: wrap_label(n, width=24))

fig = px.bar(
    top25,
    x="authored_bills",
    y="label",
    orientation="h",
    custom_data=["author"],
    title=f"Top Bill Authors in the {SELECTED_CONGRESS}th Congress",
    labels={"authored_bills": "Authored bills", "label": "Legislator"},
)
# Show the full, unwrapped name in the tooltip.
fig.update_traces(hovertemplate="%{customdata[0]}<br>Authored bills: %{x}<extra></extra>")
# Extra left margin gives the wrapped names room to breathe.
fig.update_layout(margin={"l": 160}, yaxis_title="")
fig
```

Authorship credits can exceed the number of bills because co-authors each
receive credit. The following statistic measures concentration among observed
credits; unlinked and zero-bill legislators are excluded. It is not a share of
unique bills or a measure of legislative effectiveness.

```{code-cell} ipython3
:tags: [hide-input]

# "Top 10" depends on how many authors there are; the top-10%-of-authors share
# is comparable across congresses of different sizes.
credits = top_authors["authored_bills"].sum()
if credits:
    top_decile = max(1, round(len(top_authors) * 0.1))
    print(f"Top 10 authors' share of observed credits: {top_authors.head(10)['authored_bills'].sum() / credits:.1%}")
    print(f"Top 10% of authors ({top_decile}) share of observed credits: {top_authors.head(top_decile)['authored_bills'].sum() / credits:.1%}")
else:
    print("No linked authorship credits")
```

## Top Authors by Chamber

Color splits each author's linked bills by bill type. Bill type describes the
document; it does not independently establish the author's chamber membership.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHAMBER-SPLIT CHART BLOCK ---
# Expand the (author, chamber) counter into a tidy frame, keep only the top 15
# authors, and wrap their names for the axis.
by_type = pd.DataFrame(
    [
        {"author_id": author_id, "author": author_names[author_id], "bill_type": subtype, "bills": count}
        for (author_id, subtype), count in author_chamber_counts.items()
    ], columns=["author_id", "author", "bill_type", "bills"]
)
top_author_ids = top_authors.head(15)["author_id"]
by_type = by_type[by_type["author_id"].isin(top_author_ids)].copy()
by_type["label"] = by_type["author"].map(lambda n: wrap_label(n, width=24))

fig = px.bar(
    by_type,
    x="bills",
    y="label",
    color="bill_type",
    orientation="h",
    custom_data=["author"],
    title=f"Top Authors by Bill Type ({SELECTED_CONGRESS}th Congress)",
    labels={"bills": "Authored bills", "label": "Legislator", "bill_type": "Bill type"},
)
fig.update_traces(hovertemplate="%{customdata[0]}<br>Bills: %{x}<extra></extra>")
fig.update_layout(margin={"l": 160}, yaxis_title="")
fig
```

Assess chamber membership using verified membership records before interpreting
this bill-type split as a chamber comparison.

## Questions to Investigate

- Are the highest-volume authors concentrated in one chamber?
- Do prolific authors focus on local bills, national bills, or both?
- Which authors appear frequently across multiple congresses?
