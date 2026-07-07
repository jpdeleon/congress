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

# Legislative Activity Across Congresses

This chapter compares bill volume, chamber mix, membership counts, and committee
counts across congresses.

```{code-cell} ipython3
import pandas as pd
import plotly.express as px
from book_utils import fetch_all
```

```{code-cell} ipython3
congresses = pd.DataFrame(fetch_all("congresses", include_stats="true"))
congresses = congresses.sort_values("congress_number")
congresses[
    [
        "congress_number",
        "ordinal",
        "year_range",
        "total_senators",
        "total_representatives",
        "total_committees",
        "total_bills",
        "total_house_bills",
        "total_senate_bills",
    ]
].tail(10)
```

```{code-cell} ipython3
bill_cols = ["total_house_bills", "total_senate_bills"]
activity = congresses.melt(
    id_vars=["congress_number", "ordinal", "year_range"],
    value_vars=bill_cols,
    var_name="bill_type",
    value_name="count",
)
activity["bill_type"] = activity["bill_type"].map(
    {"total_house_bills": "House Bills", "total_senate_bills": "Senate Bills"}
)

px.bar(
    activity,
    x="ordinal",
    y="count",
    color="bill_type",
    barmode="group",
    title="Bills Filed by Congress and Chamber",
    labels={"ordinal": "Congress", "count": "Bills filed", "bill_type": "Bill type"},
)
```

```{code-cell} ipython3
congresses["bills_per_member"] = congresses["total_bills"] / (
    congresses["total_senators"].fillna(0) + congresses["total_representatives"].fillna(0)
)

px.scatter(
    congresses,
    x="total_committees",
    y="total_bills",
    size="bills_per_member",
    hover_name="ordinal",
    hover_data=["year_range", "total_senators", "total_representatives"],
    title="Bill Volume, Committee Count, and Bills per Member",
    labels={
        "total_committees": "Committees",
        "total_bills": "Bills filed",
        "bills_per_member": "Bills per member",
    },
)
```

## Questions to Investigate

- Did bill volume rise because there were more legislators, more committees, or
  higher output per member?
- Which congresses have unusually high Senate Bill or House Bill shares?
- Are committee counts a useful proxy for the complexity of the legislative agenda?
