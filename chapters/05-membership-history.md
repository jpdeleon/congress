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

This chapter samples legislators and expands their congress memberships. It is
intended as a starting point for tenure, returnee, and chamber-transition
analysis.

```{code-cell} ipython3
import pandas as pd
import plotly.express as px
from book_utils import api_get, fetch_all, full_name
```

```{code-cell} ipython3
people = pd.DataFrame(fetch_all("people"))
people[["id", "full_name", "first_name", "last_name"]].head()
```

```{code-cell} ipython3
membership_rows = []
for person_id in people["id"].dropna().head(200):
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
tenure = (
    memberships.groupby(["person_id", "name", "position"], as_index=False)
    .agg(congresses_served=("congress_number", "nunique"))
    .sort_values("congresses_served", ascending=False)
)
tenure.head(20)
```

```{code-cell} ipython3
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
