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
    **params: Any,
) -> list[dict[str, Any]]:
    """Fetch all pages from a paginated Open Congress endpoint."""
    records: list[dict[str, Any]] = []
    offset = 0
    for _ in range(max_pages):
        data, pagination = api_get(path, limit=page_size, offset=offset, **params)
        records.extend(data or [])
        if not pagination or not pagination.get("has_more"):
            break
        offset += int(pagination.get("limit", page_size))
    return records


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
    return int(max(row["congress"] for row in stats["bills_by_congress"]))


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
