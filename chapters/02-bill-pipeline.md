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

# Bill Pipeline Timing and Scope

This chapter looks at filing dates, bill types, and national/local scope.

```{code-cell} ipython3
import pandas as pd
import plotly.express as px
from book_utils import api_get, fetch_all
```

```{code-cell} ipython3
stats, _ = api_get("stats")
bills_by_congress = pd.DataFrame(stats["bills_by_congress"]).sort_values("congress")
bills_by_congress.tail()
```

```{code-cell} ipython3
latest_congress = int(bills_by_congress["congress"].max())
documents = pd.DataFrame(fetch_all("documents", congress=latest_congress, sort="date_filed", dir="asc"))
documents["date_filed"] = pd.to_datetime(documents["date_filed"], errors="coerce")
documents["month"] = documents["date_filed"].dt.to_period("M").dt.to_timestamp()
documents[["name", "subtype", "scope", "date_filed", "title"]].head()
```

```{code-cell} ipython3
monthly = (
    documents.dropna(subset=["month"])
    .groupby(["month", "subtype"], as_index=False)
    .size()
    .rename(columns={"size": "bills"})
)

px.line(
    monthly,
    x="month",
    y="bills",
    color="subtype",
    markers=True,
    title=f"Monthly Filing Pace in the {latest_congress}th Congress",
    labels={"month": "Month filed", "bills": "Bills filed", "subtype": "Bill type"},
)
```

```{code-cell} ipython3
scope_mix = (
    documents.assign(scope=documents["scope"].fillna("Unknown").str.title())
    .groupby(["subtype", "scope"], as_index=False)
    .size()
    .rename(columns={"size": "bills"})
)

px.bar(
    scope_mix,
    x="scope",
    y="bills",
    color="subtype",
    barmode="group",
    title=f"National and Local Scope in the {latest_congress}th Congress",
    labels={"scope": "Scope", "bills": "Bills", "subtype": "Bill type"},
)
```

## Questions to Investigate

- Do filing surges cluster around the opening months of a congress?
- Are local bills mostly House-originated, and does that pattern hold across congresses?
- Which months show unusually high Senate filing activity?
