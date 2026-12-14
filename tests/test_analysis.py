"""Offline regression checks for data contracts and executable chapter calculations."""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import book_utils


class HelpersTest(unittest.TestCase):
    def test_pagination_rejects_truncation_and_stalls(self):
        page = ([{"id": 1}], {"has_more": True, "limit": 1})
        with patch.object(book_utils, "api_get", return_value=page):
            with self.assertRaisesRegex(RuntimeError, "truncated"):
                book_utils.fetch_all("documents", max_pages=1)
            self.assertEqual(len(book_utils.fetch_all("documents", max_pages=1, allow_partial=True)), 1)
        with patch.object(book_utils, "api_get", return_value=([], {"has_more": True})):
            with self.assertRaisesRegex(RuntimeError, "no progress"):
                book_utils.fetch_all("documents")

    def test_pagination_requires_metadata_and_consistent_totals(self):
        for response in [([], None), ([{"id": 1}], {"has_more": False, "total": 2})]:
            with self.subTest(response=response), patch.object(book_utils, "api_get", return_value=response):
                with self.assertRaises(RuntimeError):
                    book_utils.fetch_all("documents")

    def test_pagination_follows_server_page_size(self):
        pages = [([{"id": 1}], {"limit": 1, "has_more": True}),
                 ([{"id": 2}], {"limit": 1, "has_more": False})]
        with patch.object(book_utils, "api_get", side_effect=pages) as get:
            self.assertEqual(len(book_utils.fetch_all("documents")), 2)
            self.assertEqual(get.call_args_list[1].kwargs["offset"], 1)

    def test_presence_identity_and_keywords(self):
        for value in [None, pd.NA, float("nan"), "  ", [], {}]:
            self.assertFalse(book_utils.field_present(value))
        self.assertTrue(book_utils.field_present("Title"))
        self.assertEqual(len(book_utils.unique_authors([{"id": 1}, {"id": "1"}, {}, None])), 1)
        mask = book_utils.keyword_mask(pd.Series(["electricity syntax", "cities", "city tax", None]), ["city", "tax"])
        self.assertEqual(mask.tolist(), [False, True, True, False])

    def test_months_include_zero_and_cumulative_plateau(self):
        frame = pd.DataFrame({"date_filed": pd.to_datetime(["2020-01-01", "2020-03-01", None]),
                              "subtype": ["HB", "SB", "HB"]})
        monthly = book_utils.monthly_counts(frame)
        self.assertEqual(len(monthly), 6)
        self.assertEqual(monthly.groupby("month")["bills"].sum().tolist(), [1, 0, 1])

    def test_pagination_rejects_ids_repeated_across_pages(self):
        pages = [([{"id": 1}, {"id": 2}], {"limit": 2, "has_more": True}),
                 ([{"id": 2}, {"id": 3}], {"limit": 2, "has_more": False, "total": 4})]
        with patch.object(book_utils, "api_get", side_effect=pages):
            with self.assertRaisesRegex(RuntimeError, "unstable"):
                book_utils.fetch_all("people")

    def test_sample_documents_draws_distinct_pages_under_stable_order(self):
        calls = []

        def api(path, **params):
            calls.append(params)
            start = params["offset"]
            return [{"id": i} for i in range(start, min(start + params["limit"], 1050))], {"total": 1050}
        with patch.object(book_utils, "api_get", side_effect=api):
            rows, total = book_utils.sample_documents(20, pages=3)
        self.assertEqual(total, 1050)
        pages = {r["sample_page"] for r in rows}
        self.assertEqual(len(pages), 3)
        self.assertTrue(pages <= set(range(11)))
        self.assertTrue(all(c["sort"] == "bill_number" and c["dir"] == "asc" for c in calls))
        with patch.object(book_utils, "api_get", side_effect=api):
            self.assertEqual(book_utils.sample_documents(20, pages=3)[0], rows)  # seeded

    def test_cluster_share(self):
        share, se = book_utils.cluster_share([1, 0, 1, 1], [0, 0, 1, 1], population_clusters=10)
        self.assertAlmostEqual(share, 0.75)
        self.assertGreater(se, 0)
        self.assertEqual(book_utils.cluster_share([1, 0], [0, 1], population_clusters=2)[1], 0.0)

    def test_load_rejects_duplicate_ids(self):
        with patch.object(book_utils, "fetch_all", return_value=[{"id": "a"}, {"id": "a"}]):
            with self.assertRaisesRegex(RuntimeError, "document IDs"):
                book_utils.load_documents(20)


AUTHOR_A = {"id": "a", "first_name": "Alex", "last_name": "Example"}
AUTHOR_B = {"id": "b", "first_name": "Sam", "last_name": "Example"}


def api_fixture(path, **params):
    congresses = [
        dict(congress_number=n, ordinal=f"{n}th", year_range=f"{year}-{year+3}",
             start_date=f"{year}-06-30", end_date=f"{year+3}-06-30", total_senators=2,
             total_representatives=3, total_committees=2, total_bills=6,
             total_house_bills=3, total_senate_bills=3)
        for n, year in [(18, 2019), (19, 2022), (20, 2025)]
    ]
    volumes = [dict(congress=c["congress_number"], total=6, house_bills=3, senate_bills=3) for c in congresses]
    if path == "stats":
        return {"total_bills": 18, "bills_by_congress": volumes}, None
    if path == "congresses":
        return congresses, {"has_more": False}
    if path == "people":
        return [dict(a, full_name=book_utils.full_name(a)) for a in [AUTHOR_A, AUTHOR_B]], {"has_more": False}
    if path.startswith("people/"):
        return dict(AUTHOR_A if path.endswith("a") else AUTHOR_B,
                    congresses_served=[dict(congress_number=19, congress_ordinal="19th", position="Representative")]), None
    if path == "documents":
        year = {18: 2019, 19: 2022, 20: 2025}[int(params.get("congress", 20))]
        start = pd.Timestamp(f"{year}-06-30")
        rows = []
        for i, (day, title, scope) in enumerate([
            (0, "AN ACT establishing schools", "LOCAL"),
            (99, "AN ACT amending health law", "NATIONAL"),
            (100, "AN ACT establishing schools!", "BOTH"),
            (160, "Electricity and syntax", None),
            (220, "Typhoon disaster relief", "LOCAL"),
            (None, None, "UNKNOWN"),
        ]):
            rows.append(dict(id=f"{year}-{i}", name=f"HB{i}", subtype="HB" if i % 2 == 0 else "SB",
                             title=title, date_filed=str((start + pd.Timedelta(days=day)).date()) if day is not None else None,
                             scope=scope, authors=[AUTHOR_A, AUTHOR_A, AUTHOR_B] if i < 3 else [],
                             subjects=["Health", "Health"] if i == 1 else [], download_url_sources=[],
                             long_title=None, congress_website_title=None, congress_website_abstract=None))
        return rows, {"has_more": False, "total": len(rows)}
    raise AssertionError(path)


class ChaptersTest(unittest.TestCase):
    def execute(self, path, api=api_fixture):
        state = {"__name__": "__main__"}
        with patch.object(book_utils, "api_get", side_effect=api), \
             patch.object(book_utils, "searchable_table"), \
             patch("plotly.basedatatypes.BaseFigure.show"):
            for number, code in enumerate(re.findall(r"```\{code-cell\} ipython3\n(.*?)\n```", path.read_text(), re.S)):
                code = "\n".join(line for line in code.splitlines() if not line.startswith(":"))
                exec(compile(code, f"{path}:cell{number}", "exec"), state)
        return state

    def test_every_chapter_executes_and_critical_results(self):
        for path in sorted(Path("chapters").glob("[0-9]*.md")):
            with self.subTest(chapter=path.name):
                state = self.execute(path)
                if path.name.startswith("05"):
                    self.assertEqual(len(state["both"]), 2)  # fixture people hold both positions
                    self.assertTrue(state["tenure"]["censored"].all())
                if path.name.startswith("01"):
                    self.assertEqual(set(state["rates"]["congress_number"]), {18, 19})
                    self.assertFalse(state["congresses"].iloc[-1]["comparison_eligible"])
                    self.assertTrue(state["congresses"].iloc[-1]["bills_per_member"] != state["congresses"].iloc[-1]["bills_per_member"])
                    self.assertEqual(set(state["flagged"]["flag"]), {"Unscored"})
                if path.name.startswith("06"):
                    self.assertEqual(state["documents"]["action_word"].tolist()[:3], ["establishing", "amending", "establishing"])
                    self.assertEqual(state["documents"]["wording"].iloc[-1], "Missing title")
                if path.name.startswith("04"):
                    self.assertEqual(state["top_authors"]["authored_bills"].tolist(), [3, 3])
                if path.name.startswith("07"):
                    self.assertEqual(state["pairs_df"]["Shared bills"].tolist(), [3])
                    self.assertEqual(state["scope"]["Other/unknown"].tolist(), [1, 1])
                if path.name.startswith("08"):
                    self.assertEqual(len(state["early"]), 2)
                    self.assertEqual(len(state["later"]), 3)
                    self.assertEqual(state["repeated"]["Filings"].tolist(), [2])

    def test_empty_documents_and_missing_histories(self):
        def empty(path, **params):
            data, meta = api_fixture(path, **params)
            if path == "documents":
                return [], {"has_more": False, "total": 0}
            if path.startswith("people/"):
                data["congresses_served"] = []
            return data, meta
        for path in sorted(Path("chapters").glob("[0-9]*.md")):
            with self.subTest(chapter=path.name):
                self.execute(path, empty)

    def test_no_author_links(self):
        def unlinked(path, **params):
            data, meta = api_fixture(path, **params)
            if path == "documents":
                data = [dict(row, authors=[]) for row in data]
            return data, meta
        for prefix in ["04", "07"]:
            path = next(Path("chapters").glob(prefix + "*.md"))
            with self.subTest(chapter=path.name):
                self.execute(path, unlinked)


if __name__ == "__main__":
    unittest.main()
