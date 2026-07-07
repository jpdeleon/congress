"""Utilities for Open Congress analysis chapters."""

from __future__ import annotations

import os
from typing import Any

import pandas as pd
import requests

API_BASE_URL = os.getenv(
    "OPEN_CONGRESS_API_BASE_URL",
    "https://open-congress-api.bettergov.ph/api",
).rstrip("/")


def api_get(path: str, **params: Any) -> tuple[Any, dict[str, Any] | None]:
    """Call an Open Congress API path and return data plus pagination metadata."""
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


def dataframe(path: str, **params: Any) -> pd.DataFrame:
    """Fetch a paginated endpoint and return a pandas DataFrame."""
    return pd.DataFrame(fetch_all(path, **params))
