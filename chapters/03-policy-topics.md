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

This chapter uses bill titles, abstracts, and subject tags to identify recurring
policy areas. It starts with transparent keyword groups that can later be
replaced by embeddings or supervised topic models.

```{code-cell} ipython3
from collections import Counter

import pandas as pd
import plotly.express as px
from book_utils import api_get, fetch_all
```

```{code-cell} ipython3
stats, _ = api_get("stats")
latest_congress = max(row["congress"] for row in stats["bills_by_congress"])
documents = pd.DataFrame(fetch_all("documents", congress=latest_congress))

text_cols = ["title", "long_title", "congress_website_title", "congress_website_abstract"]
documents["search_text"] = documents[text_cols].fillna("").agg(" ".join, axis=1).str.lower()
documents.shape
```

```{code-cell} ipython3
topics = {
    "Education": ["school", "education", "teacher", "student", "university", "learning"],
    "Health": ["health", "hospital", "medical", "patient", "disease", "medicine"],
    "Labor": ["labor", "worker", "employment", "wage", "job", "employee"],
    "Local Government": ["barangay", "municipality", "city", "province", "local government"],
    "Justice": ["court", "penal", "crime", "justice", "law enforcement", "correction"],
    "Economy": ["tax", "business", "trade", "industry", "investment", "enterprise"],
    "Environment": ["environment", "climate", "forest", "water", "waste", "renewable"],
    "Infrastructure": ["road", "bridge", "transport", "airport", "railway", "infrastructure"],
}

def has_topic(text, keywords):
    return any(keyword in text for keyword in keywords)

topic_rows = []
for topic, keywords in topics.items():
    mask = documents["search_text"].map(lambda text: has_topic(text, keywords))
    topic_rows.append({"topic": topic, "bills": int(mask.sum())})

topic_counts = pd.DataFrame(topic_rows).sort_values("bills", ascending=False)
topic_counts
```

```{code-cell} ipython3
px.bar(
    topic_counts,
    x="bills",
    y="topic",
    orientation="h",
    title=f"Keyword Topic Signals in the {latest_congress}th Congress",
    labels={"bills": "Matching bills", "topic": "Topic"},
)
```

```{code-cell} ipython3
subjects = Counter()
for value in documents.get("subjects", pd.Series(dtype=object)).dropna():
    if isinstance(value, list):
        subjects.update(str(item).strip().title() for item in value if str(item).strip())

pd.DataFrame(subjects.most_common(20), columns=["subject", "bills"])
```

## Questions to Investigate

- Which policy areas dominate national bills compared with local bills?
- Do topic signals differ between Senate Bills and House Bills?
- Which subjects recur across multiple congresses, and which are time-specific?
