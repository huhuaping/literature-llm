"""Tests for bib_resolver."""

from __future__ import annotations

import os
import tempfile
import unittest

from bib_resolver import (
    parse_file_field,
    resolve_citekey,
    resolve_pdf_path,
    unescape_bbt_path,
)


class TestUnescapeBbtPath(unittest.TestCase):
    def test_windows_drive_path(self):
        raw = r"D\:\\gdriver\\zotero-local\\paper.pdf"
        self.assertEqual(
            unescape_bbt_path(raw),
            r"D:\gdriver\zotero-local\paper.pdf",
        )

    def test_simple_pdf(self):
        self.assertEqual(unescape_bbt_path("paper.pdf"), "paper.pdf")


class TestParseFileField(unittest.TestCase):
    def test_prefers_pdf_over_html(self):
        value = (
            r"D\:\\zotero-store\\storage\\WSA64TZC\\QE590.html;"
            r"D\:\\gdriver\\zotero-local\\paper.pdf"
        )
        path = parse_file_field(value)
        self.assertTrue(path.endswith("paper.pdf"))

    def test_single_pdf(self):
        value = r"D\:\\gdriver\\zotero-local\\AUTH\\book.pdf"
        self.assertEqual(
            parse_file_field(value),
            r"D:\gdriver\zotero-local\AUTH\book.pdf",
        )

    def test_html_and_tex_classified(self):
        value = (
            r"D\:\\zotero-store\\paper.html;"
            r"D\:\\gdriver\\zotero-local\\paper.pdf;"
            r"D\:\\arxiv\\main.tex"
        )
        from bib_resolver import resolve_attachments

        attachments = resolve_attachments(value)
        self.assertTrue(attachments["pdf"].endswith("paper.pdf"))
        self.assertTrue(attachments["html"].endswith("paper.html"))
        self.assertTrue(attachments["tex"].endswith("main.tex"))


class TestResolveCitekeyIntegration(unittest.TestCase):
    def test_angrist2015_from_causality_guide(self):
        bib = r"d:\github-follow\causality-guide\causality-analysis.bib"
        if not os.path.isfile(bib):
            self.skipTest("causality-analysis.bib not available")

        result = resolve_citekey("angrist2015", bib)
        self.assertTrue(result["success"])
        self.assertEqual(result["citekey"], "angrist2015")
        self.assertIn("Mastering", result["fields"]["title"])
        self.assertTrue(result["pdf_exists"])
        self.assertTrue(result["pdf_path"].lower().endswith(".pdf"))


class TestResolvePdfPath(unittest.TestCase):
    def test_missing_file_returns_normpath(self):
        path = resolve_pdf_path(r"D\:\\missing\\nowhere.pdf")
        self.assertEqual(path, r"D:\missing\nowhere.pdf")


if __name__ == "__main__":
    unittest.main()
