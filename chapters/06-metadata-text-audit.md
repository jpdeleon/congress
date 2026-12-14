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

# Metadata and Text Quality Audit

This chapter measures metadata presence and title wording in the latest available
congress. It uses the complete API result and reports the retrieval time and
coverage below. Bill filings measure proposals, not enacted laws or drafting effort.

```{admonition} Questions and limits
:class: note
Are metadata gaps different by field? Do title wording and length differ by bill
type? These are descriptive questions. Text flags require manual validation before
they can be interpreted as legislative intent. Blank fields are missing; a present
date or URL is not necessarily valid or reachable.
```

```{code-cell} ipython3
:tags: [hide-input]

import sys
from pathlib import Path
import pandas as pd
import numpy as np
import plotly.express as px
from collections import Counter
cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]
from book_utils import (api_get, fetch_all, load_documents, latest_congress_number,
                        field_present, unique_authors, full_name, keyword_mask,
                        monthly_counts, searchable_table)
latest_congress = latest_congress_number()
documents = load_documents(latest_congress)
```

## Metadata presence

Each row reports its denominator and missing count. Fields absent from the API
response count as missing. Lists must be nonempty and scalar text nonblank.

```{code-cell} ipython3
:tags: [hide-input]

fields = {"Title": "title", "Long title": "long_title", "Date filed": "date_filed",
          "Scope": "scope", "Subjects": "subjects", "Linked authors": "authors",
          "Download links": "download_url_sources"}
audit_rows = []
for label, field in fields.items():
    present = documents[field].map(field_present).astype(bool)
    if field == "scope":
        present = documents[field].ne("Unknown")
    audit_rows.append({"Field": label, "Bills": len(documents),
                       "Present": int(present.sum()), "Missing": int((~present).sum()),
                       "Completion": present.mean()})
audit = pd.DataFrame(audit_rows)
searchable_table(audit, caption="Metadata presence; rates use all retrieved bills")
px.bar(audit, x="Completion", y="Field", orientation="h", range_x=[0, 1],
       title="Metadata presence", hover_data=["Present", "Missing", "Bills"])
```

## Title action signals

Titles often begin with “AN ACT”, so the first token is not an action verb.
The table removes that prefix and counts the next word. These are wording
frequencies, not validated classifications of legal effect.

```{code-cell} ipython3
:tags: [hide-input]

import re

def action_word(title):
    words = re.findall(r"[^\W\d_]+", str(title).casefold()) if field_present(title) else []
    if words[:2] == ["an", "act"]:
        words = words[2:]
    return words[0] if words else "Unknown"

documents["action_word"] = documents["title"].map(action_word)
actions = documents.groupby(["subtype", "action_word"], dropna=False).size().reset_index(name="Bills")
searchable_table(actions.sort_values("Bills", ascending=False), caption="Leading title words by bill type")
```

## Amendment and creation wording

Amendment/repeal and creation flags can overlap. A reference to a Republic Act
alone is insufficient evidence of amendment. Unmatched titles remain unclassified;
missing titles are reported separately. These flags do not establish passage,
novelty, or time spent drafting.

```{code-cell} ipython3
:tags: [hide-input]

titles = documents["title"].fillna("")
amend = keyword_mask(titles, ["amend", "amending", "amendment", "repeal", "repealing"])
create = keyword_mask(titles, ["establishing", "creating", "declaring", "converting", "granting"])
documents["wording"] = np.select(
    [~titles.map(field_present).astype(bool), amend & create, amend, create],
    ["Missing title", "Both signals", "Amendment/repeal signal", "Creation signal"],
    default="Unclassified")
intent = documents.groupby(["subtype", "wording"], dropna=False).size().reset_index(name="Bills")
intent["Share within type"] = intent["Bills"] / intent.groupby("subtype")["Bills"].transform("sum")
px.bar(intent, x="wording", y="Share within type", color="subtype", barmode="group",
       hover_data=["Bills"], title="Title wording shares within each bill type")
```

## Title length and vocabulary

Missing titles are excluded, rather than treated as zero-length text. Tokens are
case-folded words with punctuation removed. Pooled type-token ratios decline as
corpora grow, so they cannot support an unequal-size chamber comparison. The
summary instead reports per-title TTR and length; per-title TTR is also sensitive
to length and is not a readability score.

```{code-cell} ipython3
:tags: [hide-input]

valid_titles = documents[documents["title"].map(field_present).astype(bool)].copy()
valid_titles["tokens"] = valid_titles["title"].map(lambda t: re.findall(r"[^\W\d_]+", str(t).casefold()))
valid_titles["word_count"] = valid_titles["tokens"].map(len)
valid_titles["title_ttr"] = valid_titles["tokens"].map(lambda w: len(set(w)) / len(w) if w else np.nan)
summary = valid_titles.groupby("subtype").agg(
    titled_bills=("title", "size"), median_words=("word_count", "median"),
    median_title_ttr=("title_ttr", "median"))
summary
```

```{code-cell} ipython3
:tags: [hide-input]

px.box(valid_titles, x="subtype", y="word_count", color="subtype",
       title="Word counts among nonblank titles", labels={"subtype": "Bill type"})
```
