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

# API Overview

This chapter checks the API surface and provides utility functions reused by
the analysis chapters.

```{code-cell} ipython3
:tags: [remove-cell]

import pandas as pd
from book_utils import API_BASE_URL, api_get, fetch_all

pd.set_option("display.max_columns", 80)
pd.set_option("display.max_colwidth", 120)
```

```{code-cell} ipython3
stats, _ = api_get("stats")
pd.Series(stats).drop("bills_by_congress").to_frame("value")
```

## Main Endpoints Used

```{code-cell} ipython3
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
