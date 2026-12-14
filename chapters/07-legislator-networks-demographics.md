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

# Legislator Collaboration and Scope

This chapter counts linked authors and shared bills in the latest available
congress. Co-authorship indicates a recorded relationship; it does not establish
who drafted a bill, political agreement, or an alliance.

```{admonition} Questions and limits
:class: note
Which author pairs share bills, and what share of each author's bills has local
scope? Counts use stable person IDs, with each person counted once per bill.
Only authors with observed links enter these tables; unlinked and zero-bill
members are outside the denominator. Names do not establish gender or family
relationships, so demographic and dynasty comparisons require verified data.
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

## Shared-bill pairs

Each bill adds one count to each unordered author pair. Large author lists create
many pairs. Jaccard overlap divides shared bills by the union of both authors'
bills and helps distinguish repeated overlap from high individual filing volume.

```{code-cell} ipython3
:tags: [hide-input]

from itertools import combinations
pairs = Counter()
counts = Counter()
metadata = {}
scope_counts = Counter()
for row in documents.to_dict("records"):
    authors = unique_authors(row["authors"])
    ids = sorted(str(a["id"]) for a in authors)
    for author in authors:
        author_id = str(author["id"])
        metadata[author_id] = author
        counts[author_id] += 1
        scope_counts[(author_id, row["scope"])] += 1
    pairs.update(combinations(ids, 2))

pairs_df = pd.DataFrame([
    {"ID A": a, "Author A": full_name(metadata[a]), "ID B": b,
     "Author B": full_name(metadata[b]), "Shared bills": n,
     "Jaccard overlap": n / (counts[a] + counts[b] - n)}
    for (a, b), n in pairs.items()
], columns=["ID A", "Author A", "ID B", "Author B", "Shared bills", "Jaccard overlap"])
pairs_df = pairs_df.sort_values("Shared bills", ascending=False)
searchable_table(pairs_df, caption="Observed co-authorship pairs")
```

```{code-cell} ipython3
:tags: [hide-input]

if pairs_df.empty:
    print("No linked co-author pairs in these records.")
else:
    top = pairs_df.head(15).copy()
    top["Pair"] = top["Author A"] + " & " + top["Author B"]
    px.bar(top, x="Shared bills", y="Pair", orientation="h",
           hover_data=["ID A", "ID B", "Jaccard overlap"],
           title="Most frequent observed co-author pairs").show()
```

## Surname frequencies among observed authors

A shared surname can be coincidental; different surnames can belong to relatives.
This table reports surname frequency only. It does not classify political families.
Blank surnames remain unknown, and spelling variants are not resolved.

```{code-cell} ipython3
:tags: [hide-input]

authors = pd.DataFrame([
    {"ID": pid, "Legislator": full_name(a),
     "Surname": str(a.get("last_name") or "").strip().casefold(), "Linked bills": counts[pid]}
    for pid, a in metadata.items()
], columns=["ID", "Legislator", "Surname", "Linked bills"])
surnames = authors.loc[authors["Surname"].ne(""), "Surname"].value_counts()
authors["Observed authors with surname"] = authors["Surname"].map(surnames).astype("Int64")
searchable_table(authors, caption="Surname frequencies; no family relationship inferred")
```

## Per-author local-scope share

Local share uses only bills explicitly labeled Local or National. Both, Unknown,
and other labels remain outside that denominator and are counted separately.
Authors with no classified bills have an undefined share. This measure does not
identify district, party-list, or Senate membership. Small denominators make
extreme shares easy to obtain; inspect the counts before comparing authors.

```{code-cell} ipython3
:tags: [hide-input]

rows = []
for pid, author in metadata.items():
    local = scope_counts[(pid, "Local")]
    national = scope_counts[(pid, "National")]
    known = local + national
    rows.append({"ID": pid, "Legislator": full_name(author), "Local": local,
                 "National": national, "Other/unknown": counts[pid] - known,
                 "Classified bills": known, "Local share": local / known if known else np.nan})
scope = pd.DataFrame(rows, columns=["ID", "Legislator", "Local", "National", "Other/unknown",
                                    "Classified bills", "Local share"])
searchable_table(scope, caption="Scope among linked bills, with explicit denominators")
```

## Further work

Verified chamber and constituency data could support comparisons by legislative
role. Family and demographic analyses need sourced classifications with unknown
values retained. Neither can be recovered reliably from filing scope or names.
