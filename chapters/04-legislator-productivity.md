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

This chapter ranks legislators by authored bills in a chosen congress. It uses
the `authors` attached to `/documents` responses, so co-authored bills count for
each listed author.

```{code-cell} ipython3
from collections import Counter

import pandas as pd
import plotly.express as px
from book_utils import api_get, fetch_all, full_name
```

```{code-cell} ipython3
stats, _ = api_get("stats")
latest_congress = max(row["congress"] for row in stats["bills_by_congress"])
documents = pd.DataFrame(fetch_all("documents", congress=latest_congress))
documents[["name", "subtype", "date_filed", "authors"]].head()
```

```{code-cell} ipython3
author_counts = Counter()
author_chamber_counts = Counter()

for _, row in documents.iterrows():
    for author in row.get("authors") or []:
        author_id = author.get("id")
        name = full_name(author)
        if author_id and name:
            key = (author_id, name)
            author_counts[key] += 1
            author_chamber_counts[(author_id, name, row.get("subtype"))] += 1

top_authors = pd.DataFrame(
    [{"author_id": key[0], "author": key[1], "authored_bills": value} for key, value in author_counts.items()]
).sort_values("authored_bills", ascending=False)

top_authors.head(20)
```

```{code-cell} ipython3
px.bar(
    top_authors.head(25).sort_values("authored_bills"),
    x="authored_bills",
    y="author",
    orientation="h",
    title=f"Top Bill Authors in the {latest_congress}th Congress",
    labels={"authored_bills": "Authored bills", "author": "Legislator"},
)
```

```{code-cell} ipython3
by_type = pd.DataFrame(
    [
        {"author_id": author_id, "author": author, "bill_type": subtype, "bills": count}
        for (author_id, author, subtype), count in author_chamber_counts.items()
    ]
)
top_author_ids = top_authors.head(15)["author_id"]
by_type = by_type[by_type["author_id"].isin(top_author_ids)]

px.bar(
    by_type,
    x="bills",
    y="author",
    color="bill_type",
    orientation="h",
    title="Top Authors by Bill Type",
    labels={"bills": "Authored bills", "author": "Legislator", "bill_type": "Bill type"},
)
```

## Questions to Investigate

- Are the highest-volume authors concentrated in one chamber?
- Do prolific authors focus on local bills, national bills, or both?
- Which authors appear frequently across multiple congresses?
