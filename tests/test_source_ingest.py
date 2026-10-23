"""Tests for HTML/TeX ingest and note drafting."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from bib_resolver import classify_attachment, resolve_attachments
from literature_mcp.source_ingest import (
    draft_note_from_cache,
    html_to_markdown,
    ingest_source,
)


class TestAttachmentClassification(unittest.TestCase):
    def test_prefers_typed_paths(self):
        value = (
            r"D\:\\zotero-store\\paper.html;"
            r"D\:\\zotero-store\\paper.pdf;"
            r"D\:\\zotero-store\\main.tex"
        )
        attachments = resolve_attachments(value)
        self.assertTrue(attachments["pdf"].endswith("paper.pdf"))
        self.assertTrue(attachments["html"].endswith("paper.html"))
        self.assertTrue(attachments["tex"].endswith("main.tex"))
        self.assertEqual(classify_attachment("notes.htm"), "html")


class TestHtmlToMarkdown(unittest.TestCase):
    def test_strips_script_and_keeps_headings(self):
        html = "<html><head><script>alert(1)</script></head><body><h1>Title</h1><p>Hello</p></body></html>"
        text = html_to_markdown(html)
        self.assertIn("# Title", text)
        self.assertIn("Hello", text)
        self.assertNotIn("alert", text)


class TestIngestAndDraft(unittest.TestCase):
    def test_tex_preferred_over_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tex = root / "paper.tex"
            html = root / "paper.html"
            tex.write_text("\\section{Intro}\n", encoding="utf-8")
            html.write_text("<p>HTML</p>", encoding="utf-8")
            fields = {"file": f"{html};{tex}", "title": "A paper"}
            result = ingest_source(
                citekey="demo2020",
                fields=fields,
                cache_dir=root / "cache",
            )
            self.assertTrue(result["success"])
            self.assertEqual(result["preferred"], "tex")
            self.assertTrue(Path(result["content_src_tex_path"]).is_file())

    def test_html_when_no_tex(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html = root / "snapshot.html"
            html.write_text("<h2>Abs</h2><p>Body</p>", encoding="utf-8")
            result = ingest_source(
                citekey="web2020",
                fields={"file": str(html), "title": "Web"},
                cache_dir=root / "cache",
            )
            self.assertTrue(result["success"])
            self.assertEqual(result["preferred"], "html")
            self.assertIn("Abs", result["content_html_md"])

    def test_draft_note_skeleton(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "notes" / "card1993.qmd"
            out = draft_note_from_cache(
                citekey="card1993",
                dest=dest,
                fields={"title": "Returns to Schooling", "doi": "10.3386/w4483"},
                target_id="endogeneity",
            )
            self.assertTrue(out["success"])
            text = dest.read_text(encoding="utf-8")
            self.assertIn("citekey: card1993", text)
            self.assertIn("delivery_target: endogeneity", text)
            self.assertIn("## 核心问题", text)


if __name__ == "__main__":
    unittest.main()
