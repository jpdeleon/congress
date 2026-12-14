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
This chapter builds the complete recorded membership table — every legislator in
every congress the API serves — and studies tenure and chamber movement.

```{admonition} Goals and hypotheses
:class: tip
**Goals**
- Reconstruct every recorded legislator's tenure from per-congress membership rosters.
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

```{admonition} Coverage, not sampling
:class: warning
The roster for each congress and chamber comes from `/people?congress=N&type=…`,
which uses the same membership links as each person's `congresses_served`
history. This is a census of **recorded** memberships (about 60 API calls), not a
sample. Counts are recorded congresses, not completed terms or years served.
Tenure is censored at the archive edges: someone recorded in the first or latest
archived congress may have served before or after it. Those people are flagged.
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

from book_utils import fetch_all, full_name, wrap_label, searchable_table, congress_range
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE MEMBERSHIP CENSUS BLOCK ---
# One complete roster per (congress, chamber) yields one row per recorded
# (person, congress, position). fetch_all refuses truncated or repeated pages.
available = congress_range()
membership_rows = []
for congress in available:
    for position in ["representative", "senator"]:
        for person in fetch_all("people", congress=congress, type=position):
            membership_rows.append({"person_id": str(person["id"]), "name": full_name(person),
                                    "congress_number": congress, "position": position.title()})

memberships = pd.DataFrame(membership_rows, columns=["person_id", "name", "congress_number", "position"]).drop_duplicates()
print(f"Recorded memberships: {len(memberships):,}; distinct people: {memberships['person_id'].nunique():,}")
memberships.head()
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE TENURE BLOCK ---
# Collapse memberships to one row per (person, position), counting the distinct
# congresses served. Flag spans that touch the archive edges (censored tenure).
tenure = (
    memberships.groupby(["person_id", "name", "position"], as_index=False)
    .agg(congresses_served=("congress_number", "nunique"),
         first_congress=("congress_number", "min"), last_congress=("congress_number", "max"))
    .sort_values("congresses_served", ascending=False)
)
person_span = memberships.groupby("person_id")["congress_number"].agg(["min", "max"])
edge = person_span["min"].eq(min(available)) | person_span["max"].eq(max(available))
tenure["censored"] = tenure["person_id"].map(edge).fillna(False).astype(bool)
tenure.head(20)
```

## Chamber Movement (H2)

A person is a *mover* when they hold recorded memberships in both chambers. The
direction compares the first congress in each chamber.

```{code-cell} ipython3
:tags: [hide-input]

firsts = (memberships.groupby(["person_id", "position"])["congress_number"].min()
          .unstack().reindex(columns=["Representative", "Senator"]))
both = firsts.dropna()
direction = (both["Senator"] - both["Representative"]).map(
    lambda gap: "House first" if gap > 0 else "Senate first" if gap < 0 else "Same congress")
people_total = memberships["person_id"].nunique()
print(f"People recorded in both chambers: {len(both):,} of {people_total:,}"
      + (f" ({len(both) / people_total:.1%})" if people_total else ""))
print(direction.value_counts().to_string() if len(direction) else "No chamber movers recorded")
```

## Search the Tenure Table

Type a name to find any recorded legislator, or sort by `Congresses served` to see
the veterans first. `Censored` marks spans touching the first or latest archived
congress.

```{code-cell} ipython3
:tags: [hide-input]

# Client-side searchable tenure table.
tenure_display = tenure.rename(
    columns={"name": "Legislator", "position": "Position", "congresses_served": "Congresses served",
             "first_congress": "First", "last_congress": "Last", "censored": "Censored"}
)[["Legislator", "Position", "Congresses served", "First", "Last", "Censored"]]
searchable_table(tenure_display, caption="Recorded legislator tenure (searchable)")
```

## Longest-Serving Legislators

Names are wrapped so long compound surnames and suffixes stay readable.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE TOP-TENURE CHART BLOCK ---
# Take the longest-serving members and wrap their names for the axis.
top_tenure = tenure.head(15).sort_values("congresses_served").copy()
top_tenure["label"] = top_tenure["name"].map(lambda n: wrap_label(n, width=24))

fig = px.bar(
    top_tenure,
    x="congresses_served",
    y="label",
    color="position",
    orientation="h",
    custom_data=["name"],
    title="Longest-Serving Legislators (recorded congresses)",
    labels={"congresses_served": "Congresses served", "label": "Legislator", "position": "Position"},
)
fig.update_traces(hovertemplate="%{customdata[0]}<br>Congresses served: %{x}<extra></extra>")
fig.update_layout(margin={"l": 160}, yaxis_title="")
fig
```

## Tenure Distribution

The histogram shows how many legislators served how many congresses, split by
position, **excluding censored spans** so archive edges do not pile up short
tenures. The unit is a person-position combination: a chamber switcher can appear
twice. Missing history can still shorten observed tenure, so this histogram does
not establish full-career tenure or term-limit compliance.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE DISTRIBUTION BLOCK ---
px.histogram(
    tenure.loc[~tenure["censored"]],
    x="congresses_served",
    color="position",
    barmode="group",
    title="Recorded Legislator Tenure Distribution",
    labels={"congresses_served": "Congresses served", "count": "Legislators", "position": "Position"},
)
```

## Questions to Investigate

- Which legislators have served in the most congresses?
- How often do legislators move between House and Senate roles?
- Do longer-serving legislators author more bills after adjusting for congress count?
