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

# Recorded Bill Activity Across Congresses

This chapter compares recorded bill activity across the 8th through 20th Philippine Congresses — raw bill volume,
the House/Senate mix, bills per member, committee density, and which congresses
differ in recorded filing ratios after a minimum coverage screen.

```{admonition} Goals and hypotheses
:class: tip
**Goals**
- Chart legislative output across all congresses the API covers (8–20).
- Separate *raw* volume from *per-member* productivity, so a big chamber is not
  mistaken for an unusually hard-working one.
- Let readers pick **any single congress from 8 to 20** and inspect its chamber
  profile interactively, and search the underlying table directly.

**Hypotheses**
- **H1.** Raw bill volume tracks chamber size, so congresses with more members
  file more bills — but the *per-member* ranking looks quite different.
- **H2.** The House dominates raw counts in every congress; the interesting
  variation is in *how much* the House/Senate split shifts over time.
- **H3.** A few congresses are genuine per-member outliers (high or low) even
  after normalizing, and deserve closer qualitative review.
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE SETUP BLOCK ---
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import sys
from pathlib import Path

cwd = Path.cwd().resolve()
sys.path[:0] = [str(cwd), str(cwd.parent)]

from book_utils import fetch_all, searchable_table
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE DATA PREPARATION BLOCK ---
# Pull every congress with its aggregate stats. These are API aggregates,
# not verified totals of all legislative activity or unique membership.
congresses = pd.DataFrame(fetch_all("congresses", include_stats="true"))
congresses = congresses.sort_values("congress_number")

# Coerce count columns to numbers so arithmetic and ranking behave predictably.
count_cols = [
    "total_senators",
    "total_representatives",
    "total_committees",
    "total_bills",
    "total_house_bills",
    "total_senate_bills",
]
for col in count_cols:
    congresses[col] = pd.to_numeric(congresses[col], errors="coerce")

# Derived productivity metrics. np.where guards against divide-by-zero for any
# congress with missing membership or committee counts.
congresses["total_members"] = congresses["total_senators"] + congresses["total_representatives"]
congresses["bills_per_member"] = np.where(
    congresses["total_members"] > 0,
    congresses["total_bills"] / congresses["total_members"],
    np.nan,
)
congresses["bills_per_committee"] = np.where(
    congresses["total_committees"] > 0,
    congresses["total_bills"] / congresses["total_committees"],
    np.nan,
)
congresses["house_bill_share"] = np.where(
    congresses["total_bills"] > 0,
    congresses["total_house_bills"] / congresses["total_bills"],
    np.nan,
)
congresses["senate_bill_share"] = np.where(
    congresses["total_bills"] > 0,
    congresses["total_senate_bills"] / congresses["total_bills"],
    np.nan,
)
# Restrict the cross-congress ranking to ended terms with nonzero coverage in
# both chambers and both membership denominators. This is a minimum screen,
# not proof of archive completeness. Preserve the raw counts for every term.
end_dates = pd.to_datetime(congresses["end_date"], errors="coerce", utc=True)
ended = end_dates.notna() & end_dates.lt(pd.Timestamp.now(tz="UTC").normalize())
congresses["comparison_eligible"] = ended & congresses[
    ["total_house_bills", "total_senate_bills", "total_representatives", "total_senators"]
].gt(0).all(axis=1)
congresses.loc[~congresses["comparison_eligible"], "bills_per_member"] = np.nan
congresses["house_bills_per_recorded_member"] = congresses["total_house_bills"] / congresses["total_representatives"].where(congresses["total_representatives"] > 0)
congresses["senate_bills_per_recorded_member"] = congresses["total_senate_bills"] / congresses["total_senators"].where(congresses["total_senators"] > 0)
congresses["productivity_rank"] = congresses["bills_per_member"].rank(method="min", ascending=False)
```

The overview table below is **searchable and sortable** — sort by `bills_per_member`
to inspect the recorded filing ratios, or type a year to jump to an era.

```{code-cell} ipython3
:tags: [hide-input]

# Render the full congress overview as a client-side searchable table.
overview = congresses[
    [
        "congress_number",
        "ordinal",
        "year_range",
        "total_members",
        "total_senators",
        "total_representatives",
        "total_committees",
        "total_bills",
        "total_house_bills",
        "total_senate_bills",
        "comparison_eligible",
        "house_bills_per_recorded_member",
        "senate_bills_per_recorded_member",
        "bills_per_member",
        "bills_per_committee",
    ]
].copy()
overview["bills_per_member"] = overview["bills_per_member"].round(1)
overview["bills_per_committee"] = overview["bills_per_committee"].round(1)
searchable_table(overview, caption="Congress overview (searchable & sortable)", page_length=13)
```

## Pick a Congress: Chamber Profile (8–20)

Use the dropdown to select **any congress from 8 to 20** and see its House vs.
Senate output. This is the direct way to answer "what did the *n*th Congress look
like?" without scrolling a chart. Congresses listed below have **no Senate bills
recorded** in the API; their Senate bar is zero by data availability, which is
not evidence that the Senate filed nothing.

```{code-cell} ipython3
:tags: [hide-input]

no_senate = congresses.loc[congresses["total_senate_bills"].fillna(0).eq(0), "ordinal"].tolist()
print("Congresses with zero recorded Senate bills:", ", ".join(no_senate) or "none")
```

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CONGRESS-SELECTOR BLOCK ---
# Build one interactive figure whose dropdown swaps in a different congress.
# We pre-compute a [House, Senate] pair per congress and attach one button each,
# so the whole thing works client-side in the static HTML with no live kernel.
selector = congresses.sort_values("congress_number")
chambers = ["House Bills", "Senate Bills"]

# Default view: the most recent congress.
default_row = selector.iloc[-1]
fig = go.Figure(
    go.Bar(
        x=chambers,
        y=[default_row["total_house_bills"], default_row["total_senate_bills"]],
        marker_color=["#2b6cb0", "#c05621"],
        text=[default_row["total_house_bills"], default_row["total_senate_bills"]],
        textposition="outside",
    )
)

# One dropdown button per congress updates the bar heights and the title.
buttons = []
for _, row in selector.iterrows():
    label = f"{row['ordinal']} ({row['year_range']})"
    buttons.append(
        dict(
            label=label,
            method="update",
            args=[
                {"y": [[row["total_house_bills"], row["total_senate_bills"]]],
                 "text": [[row["total_house_bills"], row["total_senate_bills"]]]},
                {"title": f"Bills Filed by Chamber - {label} · "
                          f"{row['total_members']:g} members · "
                          f"coverage screen: {row['comparison_eligible']}"},
            ],
        )
    )

fig.update_layout(
    title=f"Bills Filed by Chamber - {default_row['ordinal']} ({default_row['year_range']}) · "
          f"{default_row['total_members']:g} members · "
          f"coverage screen: {default_row['comparison_eligible']}",
    yaxis_title="Bills filed",
    xaxis_title="Chamber",
    updatemenus=[
        dict(
            buttons=buttons,
            direction="down",
            showactive=True,
            x=1.02,
            xanchor="left",
            y=1.0,
            yanchor="top",
            active=len(buttons) - 1,  # start on the latest congress
        )
    ],
)
fig
```

## Bill Volume by Chamber

Raw volume is the baseline, but it can overstate productivity when membership size
or coverage differs across congresses. This chart keeps the raw House/Senate split
visible for every congress at once.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHART BLOCK ---
# Melt House/Senate totals into long form for a grouped bar chart.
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

fig = px.bar(
    activity,
    x="ordinal",
    y="count",
    color="bill_type",
    barmode="group",
    title="Bills Filed by Congress and Chamber",
    labels={"ordinal": "Congress", "count": "Bills filed", "bill_type": "Bill type"},
    hover_data=["year_range"],
)
fig.update_layout(legend_title_text="", xaxis_tickangle=-45)
fig
```

Use these bars to inspect recorded chamber volumes. A zero or low count can
reflect archive coverage; the chart alone does not confirm H2.

## Productivity Normalized by Membership

This view compares **recorded bills per recorded member, separately for each
chamber**, for ended terms passing a minimum coverage screen. A pooled ratio
(all bills over all members) mostly measures the House, which has roughly ten
times as many members, so it hides Senate variation. Ongoing terms and terms
missing either chamber's bills or members are excluded. Positive counts do not
guarantee completeness. The API counts membership by groups and may count a
person in multiple groups; this is not a verified seat count, member-year
exposure, or measure of effectiveness.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHAMBER-RATIO BLOCK ---
# One row per (congress, chamber) for eligible terms. Both the ranking chart and
# the flags below use this frame.
rates = congresses.loc[congresses["comparison_eligible"]].melt(
    id_vars=["congress_number", "ordinal", "year_range"],
    value_vars=["house_bills_per_recorded_member", "senate_bills_per_recorded_member"],
    var_name="chamber",
    value_name="chamber_ratio",
)
rates["chamber"] = rates["chamber"].map(
    {"house_bills_per_recorded_member": "House", "senate_bills_per_recorded_member": "Senate"}
)

fig = px.bar(
    rates.sort_values("congress_number"),
    x="chamber_ratio",
    y="ordinal",
    color="chamber",
    facet_col="chamber",
    orientation="h",
    title="Recorded Bills per Recorded Member, by Chamber",
    labels={"chamber_ratio": "Bills per member", "ordinal": "Congress", "chamber": "Chamber"},
    hover_data=["year_range"],
)
fig.update_xaxes(matches=None)  # chambers differ in scale; give each its own axis
fig.update_layout(showlegend=False)
fig
```

Compare the rankings descriptively. Membership normalization does not control
for coverage, tenure within a congress, filing rules, or bill outcomes; it cannot
measure effort or establish H1.

## Output, Committees, and Members

Does more committee infrastructure come with more bills? Each bubble is a
congress; bubble size is bills per member.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHART BLOCK ---
fig = px.scatter(
    congresses.dropna(subset=["bills_per_member"]),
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
fig.update_traces(marker={"line": {"width": 1, "color": "white"}})
fig
```

## Chamber Mix Over Time

The House usually files more bills in raw counts. The useful question is how much
the split moves from one congress to the next.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE CHART BLOCK ---
# Normalize House/Senate shares to a fraction so the area chart reads as a mix.
mix = congresses.loc[congresses["comparison_eligible"]].melt(
    id_vars=["ordinal", "congress_number", "year_range"],
    value_vars=["house_bill_share", "senate_bill_share"],
    var_name="bill_share",
    value_name="share",
)
mix["bill_share"] = mix["bill_share"].map(
    {"house_bill_share": "House Bill share", "senate_bill_share": "Senate Bill share"}
)

fig = px.area(
    mix,
    x="ordinal",
    y="share",
    color="bill_share",
    groupnorm="fraction",
    title="House and Senate Share of Bills Filed",
    labels={"ordinal": "Congress", "share": "Share of filed bills", "bill_share": ""},
    hover_data=["year_range"],
)
fig.update_layout(yaxis_tickformat=".0%", xaxis_tickangle=-45)
fig
```

## Productivity Flags

The z-score below describes each chamber's bills-per-member rate against that
chamber's own history, among ended terms passing the same minimum coverage screen. A one-standard-deviation threshold is a
descriptive flag, not a significance test or evidence of an exceptional congress. These are candidates for closer qualitative
review, not automatic judgments about performance.

```{code-cell} ipython3
:tags: [hide-input]

# --- COLLAPSIBLE OUTLIER-DETECTION BLOCK ---
# Standardize each chamber's ratio against that chamber's own mean and SD, then
# label anything beyond +/-1 SD. Fewer than two distinct values leaves it unscored.
by_chamber = rates.groupby("chamber")["chamber_ratio"]
flagged = rates.assign(
    productivity_z=(rates["chamber_ratio"] - by_chamber.transform("mean"))
    / by_chamber.transform("std").replace(0, np.nan)
)
flagged["flag"] = np.select(
    [flagged["productivity_z"] >= 1, flagged["productivity_z"] <= -1, flagged["productivity_z"].notna()],
    ["High recorded ratio", "Low recorded ratio", "Within one SD"],
    default="Unscored",
)

fig = px.scatter(
    flagged,
    x="congress_number",
    y="chamber_ratio",
    color="flag",
    facet_row="chamber",
    hover_name="ordinal",
    hover_data=["year_range", "productivity_z"],
    title="Per-Chamber Productivity Flags",
    labels={"congress_number": "Congress number", "chamber_ratio": "Bills per member", "flag": ""},
)
fig.update_yaxes(matches=None)
fig.update_xaxes(dtick=1)
fig
```

```{code-cell} ipython3
:tags: [hide-input]

# Top congresses by per-member productivity, formatted for reading.
summary = congresses.dropna(subset=["bills_per_member"]).sort_values("bills_per_member", ascending=False)[
    [
        "ordinal",
        "year_range",
        "total_bills",
        "total_members",
        "total_committees",
        "bills_per_member",
        "house_bills_per_recorded_member",
        "senate_bills_per_recorded_member",
        "bills_per_committee",
        "house_bill_share",
        "senate_bill_share",
    ]
].head(10)

summary.style.format(
    {
        "bills_per_member": "{:.1f}",
        "house_bills_per_recorded_member": "{:.1f}",
        "senate_bills_per_recorded_member": "{:.1f}",
        "bills_per_committee": "{:.1f}",
        "house_bill_share": "{:.0%}",
        "senate_bill_share": "{:.0%}",
    }
)
```

Flags identify records for further coverage review. They do not confirm H3
or establish differences in legislative performance.

## Questions to Investigate

- Did bill volume rise because there were more legislators, more committees, or
  higher output per member?
- Which congresses have unusually high Senate Bill or House Bill shares?
- Are committee counts a useful proxy for the complexity of the legislative agenda?
- Which high-output congresses remain high after normalizing by membership?
- Are low-output congresses associated with missing data, shorter coverage, or
  genuine differences in legislative filing behavior?
