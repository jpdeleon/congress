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

This chapter investigates the structural integrity and linguistic properties of Philippine legislative data. By auditing metadata completion, analyzing title action verbs, differentiating amendment rates, and evaluating title vocabulary complexity, we construct a data-driven portrait of how laws are drafted and organized.

```{admonition} Goals and hypotheses
:class: tip
**Goals**
- Measure how complete the core metadata fields are for the current congress.
- Classify each bill by the action verb that opens its title (creating, amending, declaring…).
- Quantify how much legislative effort goes to *amending* existing law vs. *creating* new law.
- Compare the vocabulary richness and length of House vs. Senate bill titles.

**Hypotheses**
- **H1.** Completeness is uneven by field: titles and dates are near-complete, while
  structured tags and download links lag well behind.
- **H2.** Creation verbs (`establishing`, `creating`, `declaring`) dominate House
  titles because so many House bills are localized, place-naming bills.
- **H3.** House titles are longer and more repetitive (naming specific schools,
  roads, and towns), giving them a *lower* type-token ratio than Senate titles.
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE DATA PREPARATION BLOCK ---
# We load the necessary packages, establish working directories, and import
# database helpers for retrieving document metadata.
import pandas as pd
import numpy as np
import plotly.express as px
import sys
from pathlib import Path

cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]

from book_utils import api_get, fetch_all
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE DATA INGESTION BLOCK ---
# We retrieve the latest congress number from the database summary stats
# and fetch a representative sample of bill documents for detailed analysis.
stats, _ = api_get("stats")
latest_congress = max(row["congress"] for row in stats["bills_by_congress"])

# Fetch 5 pages (500 records) to ensure highly responsive execution while maintaining
# statistical representation of the legislative session.
documents = pd.DataFrame(fetch_all("documents", congress=latest_congress, max_pages=5))
documents.shape
```

## 1. Metadata Quality Audit (Topic 9)

**Narrative Context**: A transparent democracy relies on searchable, well-structured archives. If dates, authors, or subjects are missing, it creates "open data gaps" that block public auditing. 

In this section, we check the completeness of crucial fields across our dataset. We compute the completion rate (the percentage of non-null records) for titles, dates, scopes, subjects, authors, and download links.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE AUDIT LOGIC BLOCK ---
# Define fields to audit and calculate missing vs completed records.
# We handle list-based fields (subjects, authors, downloads) by checking
# if the arrays are empty.
fields_to_audit = {
    "Title": "title",
    "Long Title": "long_title",
    "Date Filed": "date_filed",
    "Scope": "scope",
    "Subjects/Tags": "subjects",
    "Authors": "authors",
    "Download URL": "download_url_sources"
}

audit_rows = []
total_docs = len(documents)

for field_label, field_name in fields_to_audit.items():
    # Detect missing values depending on data type (lists vs scalar nulls)
    if field_name in ["subjects", "authors", "download_url_sources"]:
        missing_count = documents[field_name].map(lambda x: len(x) == 0 if isinstance(x, list) else True).sum()
    else:
        missing_count = documents[field_name].isna().sum()
        
    completion_rate = (total_docs - missing_count) / total_docs
    audit_rows.append({
        "Field": field_label,
        "Missing Count": int(missing_count),
        "Completion Rate": completion_rate
    })

audit_df = pd.DataFrame(audit_rows)
audit_df.style.format({"Completion Rate": "{:.1%}"})
```

**Interactive Visualization**: Click the dropdown menu below the chart to filter between fields with high completeness (80% and above) and fields with lower completeness that represent data gaps.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHART BUILDING BLOCK ---
# We build a horizontal bar chart of completeness and add client-side
# filtering buttons via Plotly's updatemenus.
fig = px.bar(
    audit_df,
    x="Completion Rate",
    y="Field",
    orientation="h",
    range_x=[0, 1.05],
    title=f"Metadata Completion Rates in the {latest_congress}th Congress",
    text=audit_df["Completion Rate"].map(lambda x: f"{x:.1%}"),
    labels={"Completion Rate": "Completion rate", "Field": "Metadata field"}
)

# High and Low completeness masks for interactive client-side switching
high_mask = audit_df["Completion Rate"] >= 0.80
low_mask = audit_df["Completion Rate"] < 0.80

args_all = [{"x": [audit_df["Completion Rate"].tolist()], "y": [audit_df["Field"].tolist()], "text": [audit_df["Completion Rate"].map(lambda x: f"{x:.1%}").tolist()]}]
args_high = [{"x": [audit_df[high_mask]["Completion Rate"].tolist()], "y": [audit_df[high_mask]["Field"].tolist()], "text": [audit_df[high_mask]["Completion Rate"].map(lambda x: f"{x:.1%}").tolist()]}]
args_low = [{"x": [audit_df[low_mask]["Completion Rate"].tolist()], "y": [audit_df[low_mask]["Field"].tolist()], "text": [audit_df[low_mask]["Completion Rate"].map(lambda x: f"{x:.1%}").tolist()]}]

fig.update_layout(
    updatemenus=[
        dict(
            active=0,
            type="buttons",
            direction="right",
            buttons=[
                dict(label="Show All", method="update", args=args_all),
                dict(label="High Completeness (>=80%)", method="update", args=args_high),
                dict(label="Low Completeness (<80%)", method="update", args=args_low),
            ],
            x=0.5,
            xanchor="center",
            y=1.2,
            yanchor="top"
        )
    ]
)
fig
```

---

## 2. Bill Title Action Verbs (Topic 15)

**Narrative Context**: In the Philippine Congress, the first word of a bill's title is highly predictive of its action type. Verbs like `establishing`, `creating`, or `declaring` signify brand new programs, facilities, or memorials, while `amending` and `repealing` indicate administrative reforms.

By isolating the first word of each bill title, we can classify and compare the primary policy mechanisms used in each chamber.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE VERB EXTRACTION BLOCK ---
# Extract first words from titles, clean punctuation, and count them
# separately by chamber (subtype == 'HB' vs 'SB').
def get_action_verb(title):
    if not isinstance(title, str) or not title.strip():
        return "unknown"
    words = title.strip().split()
    if not words:
        return "unknown"
    return "".join(c for c in words[0] if c.isalnum()).lower()

# Process titles and group by chamber
df_verbs = documents[["subtype", "title"]].copy()
df_verbs["action_verb"] = df_verbs["title"].fillna("").map(get_action_verb)
df_verbs = df_verbs[df_verbs["action_verb"] != "unknown"]

# Compute global counts
global_counts = df_verbs["action_verb"].value_counts().head(10)

# Compute chamber counts
house_counts = df_verbs[df_verbs["subtype"] == "HB"]["action_verb"].value_counts().reindex(global_counts.index, fill_value=0)
senate_counts = df_verbs[df_verbs["subtype"] == "SB"]["action_verb"].value_counts().reindex(global_counts.index, fill_value=0)

verbs_summary = pd.DataFrame({
    "All": global_counts,
    "House": house_counts,
    "Senate": senate_counts
}).reset_index()
verbs_summary.columns = ["Action Verb", "All", "House Bills", "Senate Bills"]
```

**Interactive Visualization**: Use the buttons below to switch the view between action verbs for **All Bills**, **House Bills (HB)**, or **Senate Bills (SB)**.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHART BUILDING BLOCK ---
# Render verb counts with interactive buttons to toggle between data series
fig = px.bar(
    verbs_summary,
    x="All",
    y="Action Verb",
    orientation="h",
    title=f"Top Action Verbs in Bill Titles ({latest_congress}th Congress)",
    labels={"All": "Number of bills", "Action Verb": "First word in title"}
)

fig.update_layout(
    updatemenus=[
        dict(
            type="dropdown",
            direction="down",
            showactive=True,
            buttons=[
                dict(
                    label="All Bills",
                    method="update",
                    args=[{"x": [verbs_summary["All"].tolist()], "y": [verbs_summary["Action Verb"].tolist()]},
                          {"title": f"Top Action Verbs - All Bills ({latest_congress}th Congress)"}]
                ),
                dict(
                    label="House Bills (HB) Only",
                    method="update",
                    args=[{"x": [verbs_summary["House Bills"].tolist()], "y": [verbs_summary["Action Verb"].tolist()]},
                          {"title": f"Top Action Verbs - House Bills ({latest_congress}th Congress)"}]
                ),
                dict(
                    label="Senate Bills (SB) Only",
                    method="update",
                    args=[{"x": [verbs_summary["Senate Bills"].tolist()], "y": [verbs_summary["Action Verb"].tolist()]},
                          {"title": f"Top Action Verbs - Senate Bills ({latest_congress}th Congress)"}]
                )
            ],
            x=1.02,
            y=1.15
        )
    ]
)
fig
```

---

## 3. Amendments vs. New Statutes (Topic 22)

**Narrative Context**: Does Congress spend more time drafting entirely new codes or adjusting existing ones? Identifying the proportion of amendment bills versus new statute creations helps trace whether legislative efforts focus on systemic continuity or creating new institutional programs.

* **Amendments / Repealers** are identified by keyword flags such as `amending`, `repeal`, `amendment`, or `republic act`.
* **New Statutes / Creation** represent program or site initiations (e.g., `establishing`, `creating`, `declaring`, `providing`).

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CLASSIFICATION BLOCK ---
# Map bills to intents based on keyword heuristics and group by chamber.
def classify_bill_intent(text):
    text = str(text).lower()
    if any(w in text for w in ["amending", "repeal", "amendment", "republic act", "ra no"]):
        return "Amendment / Repeal"
    elif any(w in text for w in ["establishing", "creating", "declaring", "converting", "granting", "charter"]):
        return "New Statute / Creation"
    else:
        return "Other / Administrative"

documents["legislative_intent"] = documents["title"].fillna("").map(classify_bill_intent)
intent_counts = documents.groupby(["subtype", "legislative_intent"]).size().reset_index(name="count")
```

**Interactive Visualization**: Toggle the visibility of House vs. Senate workloads to see how each chamber approaches code adjustments versus institutional expansion.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHART BUILDING BLOCK ---
# Double-trace bar chart with interactive visibility toggles.
fig = px.bar(
    intent_counts,
    x="legislative_intent",
    y="count",
    color="subtype",
    barmode="group",
    title=f"Legislative Intent Mix: New Statutes vs. Amendments ({latest_congress}th Congress)",
    labels={"legislative_intent": "Legislative Intent", "count": "Count", "subtype": "Chamber"}
)

fig.update_layout(
    updatemenus=[
        dict(
            type="buttons",
            direction="right",
            buttons=[
                dict(label="Show Both Chambers", method="update", args=[{"visible": [True, True]}]),
                dict(label="House (HB) Only", method="update", args=[{"visible": [True, False]}]),
                dict(label="Senate (SB) Only", method="update", args=[{"visible": [False, True]}]),
            ],
            x=0.5,
            xanchor="center",
            y=1.15
        )
    ]
)
fig
```

---

## 4. Title Vocabulary Complexity (Topic 25)

**Narrative Context**: Legislative precision often requires wordy titles, but excessive complexity can make bills harder to read. Here, we analyze the distribution of word count in bill titles and compare their linguistic richness.

The **Type-Token Ratio (TTR)** (the number of unique words divided by the total number of words) is used to measure vocabulary diversity. A higher TTR indicates that the vocabulary is more varied and less repetitive.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE METRICS COMPUTATION BLOCK ---
# Calculate word length, character length, and vocabulary richness per chamber
documents["word_count"] = documents["title"].fillna("").map(lambda x: len(str(x).split()))
documents["char_count"] = documents["title"].fillna("").map(lambda x: len(str(x)))

all_words_by_chamber = {}
for chamber in ["HB", "SB"]:
    chamber_docs = documents[documents["subtype"] == chamber]
    words = []
    for title in chamber_docs["title"].dropna():
        words.extend([w.strip().lower() for w in str(title).split() if w.strip()])
    
    total_tokens = len(words)
    unique_types = len(set(words))
    ttr = unique_types / total_tokens if total_tokens > 0 else 0
    all_words_by_chamber[chamber] = {
        "Total Words (Tokens)": total_tokens,
        "Unique Words (Types)": unique_types,
        "Type-Token Ratio (TTR)": ttr
    }

pd.DataFrame(all_words_by_chamber).T.style.format({"Type-Token Ratio (TTR)": "{:.3f}"})
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHART BUILDING BLOCK ---
# Render box plots comparing word counts across chambers
px.box(
    documents,
    x="subtype",
    y="word_count",
    color="subtype",
    title="Distribution of Bill Title Word Counts by Chamber",
    labels={"subtype": "Chamber", "word_count": "Word count per title"}
)
```

## Questions to Investigate

* Do localized House bills (naming specific schools or roads) inflate the word count compared to Senate bills?
* Does the metadata completeness rate improve in later stages of a congress?
* How does vocabulary richness (TTR) compare between bills that pass into law vs. those that stall?
