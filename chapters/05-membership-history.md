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

# Membership History and Tenure

How long do legislators stay, and do they move between the House and the Senate?
This chapter samples legislators and expands their congress memberships to study
tenure. It uses a modest sample so local previews stay responsive.

```{admonition} Goals and hypotheses
:class: tip
**Goals**
- Reconstruct each sampled legislator's tenure from their `congresses_served` history.
- Distinguish long-serving veterans from single-term members.
- Provide a **searchable tenure table** so any legislator can be looked up by name.

**Hypotheses**
- **H1.** Tenure is right-skewed: most legislators serve only one or two congresses,
  while a small veteran tail serves many.
- **H2.** Some legislators appear in both `Representative` and `Senator` positions,
  evidence of House-to-Senate (or Senate-to-House) movement.
- **H3.** Position mix matters — Senators, being fewer, show up less often but tend
  toward longer recorded tenures.
```

```{admonition} A note on sampling
:class: warning
Expanding membership history requires one API call per legislator, so this chapter
works from a **sample** (`SAMPLE_SIZE`) rather than the full 1,000+ roster. Raise
`SAMPLE_SIZE` for a fuller picture at the cost of a slower build.
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE SETUP BLOCK ---
import pandas as pd
import plotly.express as px
import sys
from pathlib import Path

cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]

from book_utils import api_get, fetch_all, full_name, wrap_label, searchable_table
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE ROSTER BLOCK ---
# Pull one page of the legislator roster. full_name is available directly here.
people = pd.DataFrame(fetch_all("people", page_size=100, max_pages=1))
people[["id", "full_name", "first_name", "last_name"]].head()
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE MEMBERSHIP-EXPANSION BLOCK ---
# For each sampled legislator, fetch their full record with congress memberships,
# then emit one row per (person, congress) served. This "long" shape makes tenure
# and position analysis straightforward.
SAMPLE_SIZE = 40

membership_rows = []
for person_id in people["id"].dropna().head(SAMPLE_SIZE):
    person, _ = api_get(f"people/{person_id}", include_congresses="true")
    name = full_name(person)
    for membership in person.get("congresses_served") or []:
        membership_rows.append(
            {
                "person_id": person_id,
                "name": name,
                "congress_number": membership.get("congress_number"),
                "congress_ordinal": membership.get("congress_ordinal"),
                "position": membership.get("position"),
            }
        )

memberships = pd.DataFrame(membership_rows)
memberships.head()
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE TENURE BLOCK ---
# Collapse memberships to one row per (person, position), counting the distinct
# congresses served. Sorting descending surfaces the longest-serving members.
tenure = (
    memberships.groupby(["person_id", "name", "position"], as_index=False)
    .agg(congresses_served=("congress_number", "nunique"))
    .sort_values("congresses_served", ascending=False)
)
tenure.head(20)
```

## Search the Tenure Table

Type a name to find any sampled legislator, or sort by `Congresses served` to see
the veterans first.

```{code-cell} ipython3
:tags: [hide-input]

# Client-side searchable tenure table.
tenure_display = tenure.rename(
    columns={"name": "Legislator", "position": "Position", "congresses_served": "Congresses served"}
)[["Legislator", "Position", "Congresses served"]]
searchable_table(tenure_display, caption="Sampled legislator tenure (searchable)")
```

## Longest-Serving in the Sample

Names are wrapped so long compound surnames and suffixes stay readable.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE TOP-TENURE CHART BLOCK ---
# Take the longest-serving members in the sample and wrap their names for the axis.
top_tenure = tenure.head(15).sort_values("congresses_served").copy()
top_tenure["label"] = top_tenure["name"].map(lambda n: wrap_label(n, width=24))

fig = px.bar(
    top_tenure,
    x="congresses_served",
    y="label",
    color="position",
    orientation="h",
    custom_data=["name"],
    title="Longest-Serving Legislators (Sampled)",
    labels={"congresses_served": "Congresses served", "label": "Legislator", "position": "Position"},
)
fig.update_traces(hovertemplate="%{customdata[0]}<br>Congresses served: %{x}<extra></extra>")
fig.update_layout(margin={"l": 160}, yaxis_title="")
fig
```

## Tenure Distribution

The histogram shows how many legislators served how many congresses, split by
position. A tall bar at one or two congresses with a thin veteran tail is the
right-skew predicted by **H1**.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE DISTRIBUTION BLOCK ---
px.histogram(
    tenure,
    x="congresses_served",
    color="position",
    barmode="group",
    title="Sampled Legislator Tenure Distribution",
    labels={"congresses_served": "Congresses served", "count": "Legislators", "position": "Position"},
)
```

## Questions to Investigate

- Which legislators have served in the most congresses?
- How often do legislators move between House and Senate roles?
- Do longer-serving legislators author more bills after adjusting for congress count?
