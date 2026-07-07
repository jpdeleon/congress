"""Ingest bill metadata, PDFs, and extracted text from the Open Congress API.

The pipeline is resumable by default. It writes raw API metadata, downloaded
documents, extracted text, and analysis-ready tables under `data/ingested/`.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable


DEFAULT_OUTPUT_DIR = Path("data/ingested")
USER_AGENT = "bettergovph-congress-book-ingest/1.0"


@dataclass
class DownloadResult:
    bill_id: str
    bill_name: str | None
    congress: int | None
    subtype: str | None
    source_index: int
    url: str
    status: str
    http_status: int | None = None
    content_type: str | None = None
    bytes: int = 0
    sha256: str | None = None
    path: str | None = None
    error: str | None = None


@dataclass
class TextResult:
    bill_id: str
    source_index: int
    status: str
    extractor: str = "pypdf"
    page_count: int = 0
    char_count: int = 0
    path: str | None = None
    error: str | None = None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch bill metadata, download PDFs, and extract full text for analysis.",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--congress", type=int, help="Filter to one congress number.")
    parser.add_argument("--type", choices=["HB", "SB", "hb", "sb"], help="Filter to one bill subtype.")
    parser.add_argument("--limit", type=int, help="Maximum number of bills to fetch from the API.")
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--request-delay", type=float, default=0.25, help="Seconds to wait between PDF downloads.")
    parser.add_argument("--timeout", type=float, default=60.0, help="HTTP timeout in seconds.")
    parser.add_argument("--force", action="store_true", help="Re-download and re-extract existing files.")
    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Only fetch metadata and write metadata tables.",
    )
    return parser.parse_args()


def make_session() -> requests.Session:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    retry = Retry(
        total=5,
        connect=5,
        read=5,
        status=5,
        backoff_factor=1.0,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET", "HEAD"],
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=8, pool_maxsize=8)
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def api_base_url() -> str:
    return os.getenv(
        "OPEN_CONGRESS_API_BASE_URL",
        "https://open-congress-api.bettergov.ph/api",
    ).rstrip("/")


def api_get(path: str, **params: Any) -> tuple[Any, dict[str, Any] | None]:
    import requests

    clean_params = {key: value for key, value in params.items() if value is not None}
    response = requests.get(
        f"{api_base_url()}/{path.lstrip('/')}",
        params=clean_params,
        timeout=30,
        headers={"User-Agent": USER_AGENT},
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
    records: list[dict[str, Any]] = []
    offset = 0
    for _ in range(max_pages):
        data, pagination = api_get(path, limit=page_size, offset=offset, **params)
        records.extend(data or [])
        if not pagination or not pagination.get("has_more"):
            break
        offset += int(pagination.get("limit", page_size))
    return records


def ensure_dirs(output_dir: Path) -> dict[str, Path]:
    dirs = {
        "root": output_dir,
        "api": output_dir / "raw" / "api",
        "pdf": output_dir / "raw" / "pdf",
        "text": output_dir / "processed" / "text",
        "tables": output_dir / "processed" / "tables",
        "manifest": output_dir / "manifests",
    }
    for directory in dirs.values():
        directory.mkdir(parents=True, exist_ok=True)
    return dirs


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    tmp.replace(path)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    fieldnames = sorted({key for row in rows for key in row.keys()})
    with tmp.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def safe_part(value: Any, fallback: str = "unknown") -> str:
    text = str(value or fallback).strip().lower()
    text = re.sub(r"[^a-z0-9._-]+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-")
    return text or fallback


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def metadata_text(bill: dict[str, Any]) -> str:
    parts: list[str] = []
    for key in ["title", "long_title", "congress_website_title", "congress_website_abstract", "authors_raw"]:
        value = bill.get(key)
        if value:
            parts.append(str(value))
    subjects = bill.get("subjects")
    if isinstance(subjects, list):
        parts.extend(str(subject) for subject in subjects if subject)
    return "\n\n".join(parts)


def flatten_bill(bill: dict[str, Any]) -> dict[str, Any]:
    authors = bill.get("authors") or []
    author_ids = [author.get("id") for author in authors if author.get("id")]
    author_names = []
    for author in authors:
        name = author.get("full_name") or " ".join(
            str(part)
            for part in [
                author.get("first_name"),
                author.get("middle_name"),
                author.get("last_name"),
                author.get("name_suffix"),
            ]
            if part
        )
        if name:
            author_names.append(name)

    return {
        "id": bill.get("id"),
        "name": bill.get("name"),
        "bill_number": bill.get("bill_number"),
        "congress": bill.get("congress"),
        "subtype": bill.get("subtype"),
        "date_filed": bill.get("date_filed"),
        "scope": bill.get("scope"),
        "title": bill.get("title"),
        "long_title": bill.get("long_title"),
        "congress_website_title": bill.get("congress_website_title"),
        "congress_website_abstract": bill.get("congress_website_abstract"),
        "subjects": "|".join(str(subject) for subject in bill.get("subjects") or []),
        "authors_raw": bill.get("authors_raw"),
        "author_ids": "|".join(author_ids),
        "author_names": "|".join(author_names),
        "senate_website_permalink": bill.get("senate_website_permalink"),
        "download_url_count": len(bill.get("download_url_sources") or []),
    }


def fetch_metadata(args: argparse.Namespace) -> list[dict[str, Any]]:
    params: dict[str, Any] = {}
    if args.congress:
        params["congress"] = args.congress
    if args.type:
        params["type"] = args.type.upper()

    max_pages = 1 if args.limit and args.limit <= args.page_size else 10_000
    rows = fetch_all("documents", page_size=args.page_size, max_pages=max_pages, **params)
    if args.limit:
        rows = rows[: args.limit]
    return rows


def download_one(
    session: requests.Session,
    bill: dict[str, Any],
    source_index: int,
    url: str,
    pdf_dir: Path,
    timeout: float,
    force: bool,
) -> DownloadResult:
    bill_id = str(bill.get("id") or "")
    bill_name = bill.get("name")
    congress = bill.get("congress")
    subtype = bill.get("subtype")
    filename = "__".join(
        [
            safe_part(congress),
            safe_part(subtype),
            safe_part(bill_name or bill_id),
            str(source_index),
        ],
    ) + ".pdf"
    path = pdf_dir / filename

    if path.exists() and not force:
        return DownloadResult(
            bill_id=bill_id,
            bill_name=bill_name,
            congress=congress,
            subtype=subtype,
            source_index=source_index,
            url=url,
            status="cached",
            bytes=path.stat().st_size,
            sha256=sha256_file(path),
            path=str(path),
        )

    tmp = path.with_suffix(".pdf.tmp")
    try:
        with session.get(url, stream=True, timeout=timeout) as response:
            content_type = response.headers.get("content-type")
            status_code = response.status_code
            response.raise_for_status()
            with tmp.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        handle.write(chunk)
        tmp.replace(path)
        return DownloadResult(
            bill_id=bill_id,
            bill_name=bill_name,
            congress=congress,
            subtype=subtype,
            source_index=source_index,
            url=url,
            status="downloaded",
            http_status=status_code,
            content_type=content_type,
            bytes=path.stat().st_size,
            sha256=sha256_file(path),
            path=str(path),
        )
    except Exception as exc:  # noqa: BLE001 - manifest must capture all failures.
        if tmp.exists():
            tmp.unlink()
        return DownloadResult(
            bill_id=bill_id,
            bill_name=bill_name,
            congress=congress,
            subtype=subtype,
            source_index=source_index,
            url=url,
            status="error",
            path=str(path),
            error=str(exc),
        )


def extract_pdf_text(pdf_path: Path) -> tuple[str, int]:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"encrypted PDF could not be decrypted: {exc}") from exc

    pages: list[str] = []
    for page in reader.pages:
        pages.append(page.extract_text() or "")
    return "\n\n".join(pages).strip(), len(reader.pages)


def extract_one(download: DownloadResult, text_dir: Path, force: bool) -> TextResult:
    if not download.path or download.status == "error":
        return TextResult(
            bill_id=download.bill_id,
            source_index=download.source_index,
            status="skipped",
            error=download.error or "download failed",
        )

    pdf_path = Path(download.path)
    text_path = text_dir / f"{pdf_path.stem}.txt"
    if text_path.exists() and not force:
        text = text_path.read_text(encoding="utf-8", errors="replace")
        return TextResult(
            bill_id=download.bill_id,
            source_index=download.source_index,
            status="cached",
            char_count=len(text),
            path=str(text_path),
        )

    try:
        text, page_count = extract_pdf_text(pdf_path)
        tmp = text_path.with_suffix(".txt.tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(text_path)
        return TextResult(
            bill_id=download.bill_id,
            source_index=download.source_index,
            status="extracted",
            page_count=page_count,
            char_count=len(text),
            path=str(text_path),
        )
    except Exception as exc:  # noqa: BLE001 - manifest must capture all failures.
        return TextResult(
            bill_id=download.bill_id,
            source_index=download.source_index,
            status="error",
            path=str(text_path),
            error=str(exc),
        )


def build_analysis_table(
    bills: list[dict[str, Any]],
    text_results: list[TextResult],
) -> Any:
    import pandas as pd

    text_by_bill: dict[str, list[str]] = {}
    text_paths_by_bill: dict[str, list[str]] = {}
    for result in text_results:
        if result.path and result.status in {"extracted", "cached"}:
            text_path = Path(result.path)
            if text_path.exists():
                text_by_bill.setdefault(result.bill_id, []).append(
                    text_path.read_text(encoding="utf-8", errors="replace"),
                )
                text_paths_by_bill.setdefault(result.bill_id, []).append(str(text_path))

    rows = []
    for bill in bills:
        bill_id = str(bill.get("id") or "")
        full_text = "\n\n".join(text_by_bill.get(bill_id, [])).strip()
        meta_text = metadata_text(bill)
        row = flatten_bill(bill)
        row.update(
            {
                "metadata_text": meta_text,
                "full_text": full_text,
                "analysis_text": full_text or meta_text,
                "has_full_text": bool(full_text),
                "full_text_char_count": len(full_text),
                "text_source_count": len(text_by_bill.get(bill_id, [])),
                "text_paths": "|".join(text_paths_by_bill.get(bill_id, [])),
            },
        )
        rows.append(row)
    return pd.DataFrame(rows)


def write_table_outputs(df: pd.DataFrame, tables_dir: Path) -> None:
    csv_path = tables_dir / "bill_texts.csv"
    jsonl_path = tables_dir / "bill_texts.jsonl"
    parquet_path = tables_dir / "bill_texts.parquet"

    df.to_csv(csv_path, index=False)
    df.to_json(jsonl_path, orient="records", lines=True, force_ascii=False)
    try:
        df.to_parquet(parquet_path, index=False)
    except Exception as exc:  # noqa: BLE001
        print(f"Warning: could not write parquet output: {exc}", file=sys.stderr)


def main() -> int:
    args = parse_args()

    try:
        from tqdm import tqdm
    except ImportError:
        tqdm = lambda iterable, **_: iterable  # type: ignore[assignment]

    dirs = ensure_dirs(args.output_dir)

    print(f"API base URL: {api_base_url()}")
    print("Fetching bill metadata...")
    bills = fetch_metadata(args)
    print(f"Fetched {len(bills):,} bills")

    metadata_rows = [flatten_bill(bill) for bill in bills]
    write_jsonl(dirs["api"] / "documents.jsonl", bills)
    write_csv(dirs["tables"] / "bill_metadata.csv", metadata_rows)

    if args.metadata_only:
        df = build_analysis_table(bills, [])
        write_table_outputs(df, dirs["tables"])
        print(f"Wrote metadata-only outputs under {args.output_dir}")
        return 0

    session = make_session()
    download_results: list[DownloadResult] = []
    download_jobs = [
        (bill, index, url)
        for bill in bills
        for index, url in enumerate(bill.get("download_url_sources") or [], start=1)
        if url
    ]

    print(f"Downloading {len(download_jobs):,} linked source files...")
    for bill, index, url in tqdm(download_jobs, unit="file"):
        result = download_one(
            session=session,
            bill=bill,
            source_index=index,
            url=url,
            pdf_dir=dirs["pdf"],
            timeout=args.timeout,
            force=args.force,
        )
        download_results.append(result)
        if args.request_delay > 0:
            time.sleep(args.request_delay)

    download_rows = [asdict(result) for result in download_results]
    write_csv(dirs["manifest"] / "downloads.csv", download_rows)
    write_jsonl(dirs["manifest"] / "downloads.jsonl", download_rows)

    print("Extracting PDF text...")
    text_results = [
        extract_one(result, dirs["text"], args.force)
        for result in tqdm(download_results, unit="file")
    ]
    text_rows = [asdict(result) for result in text_results]
    write_csv(dirs["manifest"] / "text_extraction.csv", text_rows)
    write_jsonl(dirs["manifest"] / "text_extraction.jsonl", text_rows)

    df = build_analysis_table(bills, text_results)
    write_table_outputs(df, dirs["tables"])

    summary = {
        "api_base_url": api_base_url(),
        "bills": len(bills),
        "download_jobs": len(download_jobs),
        "downloaded_or_cached": sum(result.status in {"downloaded", "cached"} for result in download_results),
        "download_errors": sum(result.status == "error" for result in download_results),
        "text_extracted_or_cached": sum(result.status in {"extracted", "cached"} for result in text_results),
        "text_errors": sum(result.status == "error" for result in text_results),
        "bills_with_full_text": int(df["has_full_text"].sum()) if not df.empty else 0,
    }
    (dirs["manifest"] / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
