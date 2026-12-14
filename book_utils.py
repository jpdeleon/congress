"""Utilities for Open Congress analysis chapters."""

from __future__ import annotations

import os
from typing import Any

API_BASE_URL = os.getenv(
    "OPEN_CONGRESS_API_BASE_URL",
    "https://open-congress-api.bettergov.ph/api",
).rstrip("/")


def api_get(path: str, **params: Any) -> tuple[Any, dict[str, Any] | None]:
    """Call an Open Congress API path and return data plus pagination metadata."""
    import requests

    clean_params = {key: value for key, value in params.items() if value is not None}
    response = requests.get(
        f"{API_BASE_URL}/{path.lstrip('/')}",
        params=clean_params,
        timeout=30,
    )
    response.raise_for_status()
    payload = response.json()
    if not payload.get("success", False):
        raise RuntimeError(payload.get("error", payload))
    return payload.get("data"), payload.get("pagination")


def fetch_all(
    path: str,
    page_size: int = 100,
    max_pages: int = 200,
    allow_partial: bool = False,
    **params: Any,
) -> list[dict[str, Any]]:
    """Fetch all pages; bounded extracts require explicit allow_partial=True."""
    if not 1 <= page_size <= 100 or max_pages < 1:
        raise ValueError("page_size must be 1..100 and max_pages must be positive")
    records: list[dict[str, Any]] = []
    offset = 0
    for _ in range(max_pages):
        data, pagination = api_get(path, limit=page_size, offset=offset, **params)
        if not isinstance(data, list):
            raise RuntimeError(f"Expected a list from {path}")
        records.extend(data)
        if not pagination:
            raise RuntimeError(f"Missing pagination metadata for {path}")
        if not pagination.get("has_more"):
            if "total" in pagination and len(records) != int(pagination["total"]):
                raise RuntimeError(f"Record count disagrees with pagination total for {path}")
            break
        step = int(pagination.get("limit", page_size))
        if not data or step <= 0:
            raise RuntimeError(f"Pagination made no progress for {path}")
        offset += step
    else:
        if not allow_partial:
            raise RuntimeError(f"{path} still has more pages after {max_pages}; refusing truncated analysis")
    # SKIP/LIMIT over a non-unique sort (e.g. people by name) can repeat one record
    # and skip another while the count still matches; a repeat is the visible half.
    ids = [str(r["id"]) for r in records if isinstance(r, dict) and r.get("id") is not None]
    if len(ids) != len(set(ids)):
        raise RuntimeError(f"Repeated IDs across pages of {path}; pagination order is unstable")
    return records


TOPICS = {
    "Education": ["school", "education", "teacher", "student", "university", "learning"],
    "Health": ["health", "hospital", "medical", "patient", "disease", "medicine"],
    "Labor": ["labor", "worker", "employment", "wage", "job", "employee"],
    "Local Government": ["barangay", "municipality", "city", "cityhood", "province", "local government"],
    "Justice": ["court", "penal", "crime", "justice", "law enforcement", "correction"],
    "Economy": ["tax", "business", "trade", "industry", "investment", "enterprise", "finance"],
    "Environment": ["environment", "climate", "forest", "water", "waste", "renewable"],
    "Infrastructure": ["road", "bridge", "transport", "airport", "railway", "infrastructure", "highway"],
}
"""Shared, transparent keyword dictionary so every chapter measures the same topics."""


def sample_documents(congress: int, pages: int = 5, seed: int = 2026, page_size: int = 100) -> tuple[list[dict[str, Any]], int]:
    """Equal-probability sample of whole pages under a fixed bill-number order.

    The API default (date_filed DESC) puts undated bills first, so a "first N"
    extract is biased. Choosing pages uniformly at random under a stable total
    order (bill_number, then name) gives every bill the same inclusion chance.
    Rows carry `sample_page` for cluster-aware standard errors. Returns
    (rows, congress_total); all pages are taken when `pages` covers them.
    """
    import math
    import random

    order = {"congress": congress, "sort": "bill_number", "dir": "asc"}
    _, meta = api_get("documents", limit=1, offset=0, **order)
    if not meta or "total" not in meta:
        raise RuntimeError("documents pagination lacks a total; cannot draw a sample")
    total = int(meta["total"])
    n_pages = math.ceil(total / page_size)
    chosen = sorted(random.Random(f"{seed}-{congress}").sample(range(n_pages), min(pages, n_pages)))
    rows: list[dict[str, Any]] = []
    for page in chosen:
        data, _ = api_get("documents", limit=page_size, offset=page * page_size, **order)
        rows.extend(dict(row, sample_page=page) for row in data)
    ids = [row.get("id") for row in rows]
    if len(ids) != len(set(map(str, ids))):
        raise RuntimeError("Repeated document IDs across sampled pages")
    return rows, total


def cluster_share(mask: Any, cluster: Any, population_clusters: int) -> tuple[float, float]:
    """Share and standard error for a page-cluster sample (ratio estimator, with fpc)."""
    import numpy as np
    import pandas as pd

    frame = pd.DataFrame({"y": np.asarray(mask, dtype=float), "c": np.asarray(cluster)})
    if frame.empty:
        return float("nan"), float("nan")
    per = frame.groupby("c")["y"].agg(["sum", "size"])
    n, share = len(per), per["sum"].sum() / per["size"].sum()
    fpc = 1 - n / population_clusters if population_clusters else 1.0
    if fpc <= 0:
        return float(share), 0.0  # every page observed: a census, no sampling error
    if n < 2:
        return float(share), float("nan")
    resid = per["sum"] - share * per["size"]
    var = fpc * n / (n - 1) * (resid**2).sum() / per["size"].sum() ** 2
    return float(share), float(np.sqrt(var))


def full_name(person: dict[str, Any]) -> str:
    """Build a readable person name from the API's optional name fields."""
    if person.get("full_name"):
        return str(person["full_name"])
    parts = [
        person.get("first_name"),
        person.get("middle_name"),
        person.get("last_name"),
        person.get("name_suffix"),
    ]
    return " ".join(str(part) for part in parts if part)


def latest_congress_number() -> int:
    """Return the highest congress number present in `/stats`."""
    stats, _ = api_get("stats")
    return max(int(row["congress"]) for row in stats["bills_by_congress"])


def congress_range() -> list[int]:
    """Return every congress number present in `/stats`, ascending (e.g. 8..20).

    Used to drive the interactive congress selectors so the range always matches
    whatever the API actually serves instead of being hard-coded.
    """
    stats, _ = api_get("stats")
    return sorted(int(row["congress"]) for row in stats["bills_by_congress"])


def wrap_label(text: Any, width: int = 26, max_lines: int = 2) -> str:
    """Wrap a long name onto multiple lines for Plotly axis labels.

    Philippine legislator names are frequently long (compound surnames, nicknames
    in quotes, honorifics, and suffixes such as ``Jr.``/``III``). Left unhandled
    they overflow horizontal-bar axes and get clipped. This inserts ``<br>`` breaks
    so the name renders on up to ``max_lines`` lines and truncates the remainder
    with an ellipsis; the untruncated value should still be shown on hover.
    """
    import textwrap

    cleaned = " ".join(str(text).split())
    if not cleaned:
        return cleaned
    lines = textwrap.wrap(cleaned, width=width) or [cleaned]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".") + "…"
    return "<br>".join(lines)


def searchable_table(df: Any, caption: str | None = None, page_length: int = 10, **kwargs: Any) -> None:
    """Render a DataFrame as a client-side searchable, sortable, paginated table.

    Uses itables (DataTables.js loaded from a CDN via ``connected=True``) so the
    reader can search by legislator name, sort any column, and page through results
    directly in the static HTML build - no live kernel required.
    """
    from itables import show

    show(
        df,
        caption=caption,
        connected=True,
        paging=True,
        pageLength=page_length,
        classes="display nowrap compact",
        column_filters=False,
        **kwargs,
    )


def dataframe(path: str, **params: Any) -> Any:
    """Fetch a paginated endpoint and return a pandas DataFrame."""
    import pandas as pd

    return pd.DataFrame(fetch_all(path, **params))


def field_present(value: Any) -> bool:
    """Presence is not validity: blank text and empty containers are absent."""
    import pandas as pd

    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict)):
        return bool(value)
    return False if value is None else bool(pd.notna(value))


def unique_authors(value: Any) -> list[dict[str, Any]]:
    """One author per stable ID per bill; ignore malformed or unlinked entries."""
    authors = {}
    for author in value if isinstance(value, list) else []:
        if isinstance(author, dict) and author.get("id") is not None:
            authors.setdefault(str(author["id"]), author)
    return list(authors.values())


def keyword_mask(text: Any, keywords: list[str]) -> Any:
    """Match whole words/phrases, allowing regular English plural suffixes.

    This avoids substring matches such as 'city' in 'electricity' and 'tax' in
    'syntax'. It remains a heuristic, not a validated topic classifier.
    """
    import re

    forms = []
    for keyword in keywords:
        forms.append(re.escape(keyword) + r"(?:s|es)?")
        if keyword.endswith("y"):
            forms.append(re.escape(keyword[:-1] + "ies"))
    pattern = r"(?<!\w)(?:" + "|".join(forms) + r")(?!\w)"
    return text.fillna("").astype(str).str.contains(pattern, case=False, regex=True)


def monthly_counts(frame: Any, group: str = "subtype") -> Any:
    """Fill zero-filing months for each observed group within dated coverage."""
    import pandas as pd

    dated = frame.dropna(subset=["date_filed"]).copy()
    if dated.empty:
        return pd.DataFrame({"month": pd.Series(dtype="datetime64[ns]"),
                             group: pd.Series(dtype=str), "bills": pd.Series(dtype="int64")})
    dated["month"] = dated["date_filed"].dt.to_period("M").dt.to_timestamp()
    dated[group] = dated[group].fillna("Unknown")
    index = pd.MultiIndex.from_product([
        pd.date_range(dated["month"].min(), dated["month"].max(), freq="MS"),
        sorted(dated[group].unique()),
    ], names=["month", group])
    return dated.groupby(["month", group]).size().reindex(index, fill_value=0).rename("bills").reset_index()


def load_documents(congress: int) -> Any:
    """Load the complete API result and print its observation and quality limits."""
    import pandas as pd
    from datetime import datetime, timezone

    records = fetch_all("documents", congress=congress, sort="bill_number", dir="asc")
    columns = ["id", "name", "subtype", "title", "long_title", "congress_website_title",
               "congress_website_abstract", "date_filed", "scope", "subjects", "authors",
               "download_url_sources"]
    frame = pd.DataFrame(records).reindex(columns=columns)
    if frame["id"].isna().any() or frame["id"].duplicated().any():
        raise RuntimeError("Missing/repeated document IDs; API pagination needs investigation")
    frame["date_filed"] = pd.to_datetime(frame["date_filed"], errors="coerce", utc=True, format="mixed").dt.tz_convert(None)
    frame["scope"] = frame["scope"].map(lambda v: str(v).strip().title() if field_present(v) else "Unknown")
    frame["authors"] = frame["authors"].map(unique_authors)
    print(f"Congress {congress}: {len(frame):,} API bills; retrieved {datetime.now(timezone.utc).isoformat()}")
    print(f"Dated: {frame['date_filed'].notna().sum():,}; linked authors: {frame['authors'].map(bool).sum():,}")
    print("Complete API result, not a guarantee of complete legislative coverage. Ongoing terms are partial.")
    return frame
