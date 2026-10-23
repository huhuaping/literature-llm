"""Tests for Zotero bridge helpers."""

from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from literature_mcp.zotero_bridge import (
    _pick_best_match,
    _search_queries_from_fields,
    bridge_citekey_to_zotero,
    compare_with_project_bib,
    local_api_available,
)


class TestSearchQueries(unittest.TestCase):
    def test_prefers_doi_then_title_then_citekey(self):
        fields = {
            "doi": "10.1257/aer.20190221",
            "title": "The Causal Interpretation of 2SLS",
        }
        queries = _search_queries_from_fields(fields, "mogstad2021a")
        self.assertEqual(queries[0], "doi:10.1257/aer.20190221")
        self.assertIn("mogstad2021a", queries)


class TestPickBestMatch(unittest.TestCase):
    def test_matches_by_doi(self):
        results = [
            {"item_key": "AAAA", "doi": "10.3386/w4483"},
            {"item_key": "BBBB", "doi": "10.1257/aer.20190221"},
        ]
        fields = {"doi": "10.1257/aer.20190221"}
        best = _pick_best_match(results, fields, "mogstad2021a")
        self.assertEqual(best["item_key"], "BBBB")

    def test_matches_by_native_citation_key(self):
        results = [{"item_key": "DDDD", "citation_key": "wanghaiyan2020"}]
        best = _pick_best_match(results, {}, "wanghaiyan2020")
        self.assertEqual(best["item_key"], "DDDD")


class TestCompareWithProjectBib(unittest.TestCase):
    def test_in_bib_and_not_in_bib(self):
        project = [
            {
                "citekey": "mogstad2021a",
                "source_bib": "bib/literature-test.bib",
                "fields": {"doi": "10.1257/aer.20190221"},
            }
        ]
        zotero = [
            {"item_key": "HIT1", "doi": "10.1257/aer.20190221", "title": "2SLS"},
            {"item_key": "HIT2", "doi": "10.9999/unknown", "title": "Other"},
        ]
        out = compare_with_project_bib("2SLS", project, zotero)
        self.assertEqual(len(out["in_bib"]), 1)
        self.assertEqual(len(out["not_in_bib"]), 1)
        self.assertEqual(out["in_bib"][0]["project_match"]["citekey"], "mogstad2021a")


class TestBridgeCitekey(unittest.TestCase):
    @patch("literature_mcp.zotero_bridge.local_api_available", return_value=True)
    @patch("literature_mcp.zotero_bridge.search_zotero_local")
    def test_bridge_uses_local_first(self, mock_local, _mock_avail):
        mock_local.return_value = {
            "success": True,
            "results": [
                {
                    "item_key": "XYZ123",
                    "doi": "10.1257/aer.20190221",
                    "title": "2SLS paper",
                }
            ],
        }
        fields = {"doi": "10.1257/aer.20190221", "title": "2SLS"}
        out = bridge_citekey_to_zotero(fields, "mogstad2021a")
        self.assertTrue(out["success"])
        self.assertEqual(out["item_key"], "XYZ123")
        self.assertEqual(out["backend"], "local")

    @patch("literature_mcp.zotero_bridge.local_api_available", return_value=False)
    @patch("literature_mcp.zotero_bridge.search_zotero_cloud")
    def test_bridge_falls_back_to_cloud(self, mock_cloud, _mock_avail):
        mock_cloud.return_value = {
            "success": True,
            "results": [{"item_key": "CLOUD1", "doi": "10.3386/w4483"}],
        }
        fields = {"doi": "10.3386/w4483"}
        out = bridge_citekey_to_zotero(fields, "card1993")
        self.assertTrue(out["success"])
        self.assertEqual(out["backend"], "cloud")


class TestLocalApiAvailable(unittest.TestCase):
    @patch("literature_mcp.zotero_bridge._http_get_json")
    def test_true_when_http_succeeds(self, mock_get):
        mock_get.return_value = []
        self.assertTrue(local_api_available())

    @patch("literature_mcp.zotero_bridge._http_get_json", side_effect=OSError("refused"))
    def test_false_when_unreachable(self, _mock_get):
        self.assertFalse(local_api_available())


if __name__ == "__main__":
    unittest.main()
