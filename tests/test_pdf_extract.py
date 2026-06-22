"""Tests for pdf_extract orchestration."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from literature_mcp.pdf_extract import cache_is_stale, extract_document, pdf_mtime


class TestCacheIsStale(unittest.TestCase):
    def test_stale_when_missing_cached(self):
        self.assertTrue(cache_is_stale(None, __file__))

    def test_fresh_when_same_mtime(self):
        mtime = pdf_mtime(__file__)
        self.assertFalse(cache_is_stale(mtime, __file__))


class TestExtractDocument(unittest.TestCase):
    def test_missing_file(self):
        result = extract_document("/nonexistent/path.pdf")
        self.assertFalse(result["success"])

    @patch("literature_mcp.pdf_extract.read_pdf")
    def test_pages_use_pypdf2(self, mock_read):
        mock_read.return_value = {"success": True, "content": {1: "page"}}
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"%PDF-1.4")
            path = tmp.name
        try:
            result = extract_document(path, pages=[1])
        finally:
            os.unlink(path)
        self.assertTrue(result["success"])
        self.assertEqual(result["extraction_method"], "pypdf2")
        mock_read.assert_called_once()

    @patch("literature_mcp.pdf_extract.extract_via_mpx")
    @patch("literature_mcp.pdf_extract.discover_pdf_backend", return_value="auto")
    def test_mpx_success(self, _backend, mock_mpx):
        mock_mpx.return_value = {
            "success": True,
            "content_mmd": "# title",
            "content_mmd_path": "/tmp/x.mmd",
            "extraction_method": "mpx",
        }
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"%PDF-1.4")
            path = tmp.name
        try:
            result = extract_document(path, work_dir=Path(tempfile.gettempdir()), stem="x")
        finally:
            os.unlink(path)
        self.assertTrue(result["success"])
        self.assertEqual(result["extraction_method"], "mpx")

    @patch("literature_mcp.pdf_extract.read_pdf")
    @patch("literature_mcp.pdf_extract.extract_via_mpx")
    @patch("literature_mcp.pdf_extract.discover_pdf_backend", return_value="auto")
    def test_fallback_to_pypdf2(self, _backend, mock_mpx, mock_read):
        mock_mpx.return_value = {"success": False, "error": "mpx failed"}
        mock_read.return_value = {
            "success": True,
            "content": {1: "text"},
            "total_pages": 1,
        }
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"%PDF-1.4")
            path = tmp.name
        try:
            result = extract_document(path, work_dir=Path(tempfile.gettempdir()), stem="x")
        finally:
            os.unlink(path)
        self.assertTrue(result["success"])
        self.assertEqual(result["extraction_method"], "pypdf2")
        self.assertTrue(result["fallback_used"])
        self.assertEqual(result["mpx_error"], "mpx failed")


class TestLiteratureTestBib(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bib = Path(__file__).resolve().parent.parent / "bib" / "literature-test.bib"

    @unittest.skipUnless(
        Path(__file__).resolve().parent.parent.joinpath("bib", "literature-test.bib").is_file(),
        "literature-test.bib missing",
    )
    def test_resolve_card1993(self):
        from bib_resolver import resolve_citekey

        result = resolve_citekey("card1993", self.bib)
        self.assertTrue(result["success"], result)
        self.assertTrue(result["pdf_path"].lower().endswith(".pdf"))
