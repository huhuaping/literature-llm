"""Tests for project_config helpers."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from literature_mcp.project_config import cache_paths, cache_stem


class TestCacheNaming(unittest.TestCase):
    def test_cache_stem_format(self):
        self.assertEqual(cache_stem("mogstad2021a"), "mogstad2021a-literature")
        self.assertEqual(
            cache_stem("mogstad2021a", "/proj/bib/literature-test.bib"),
            "mogstad2021a-literature",
        )

    def test_cache_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = cache_paths(root, "card1993")
            self.assertEqual(paths["json"].name, "card1993-literature.json")
            self.assertEqual(paths["mmd"].name, "card1993-literature.mmd")
            self.assertEqual(paths["tex"].name, "card1993-literature.tex")
            self.assertEqual(paths["html_md"].name, "card1993-literature.html.md")
            self.assertEqual(paths["src_tex"].name, "card1993-literature.src.tex")
