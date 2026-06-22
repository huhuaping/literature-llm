"""Tests for multi-bib discovery and resolution."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bib_resolver import MultiBibResolver, resolve_citekey_multi
from literature_mcp.project_config import discover_bib_path, discover_bib_paths


def _write_bib(path: Path, citekey: str, title: str) -> None:
    path.write_text(
        "\n".join(
            [
                "@book{" + citekey + ",",
                f"  title = {{{title}}},",
                "  author = {Author, A.},",
                "  year = {2020}",
                "}",
                "",
            ]
        ),
        encoding="utf-8",
    )


class TestDiscoverBibPaths(unittest.TestCase):
    def test_collects_all_bibs_in_bib_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bib_dir = root / "bib"
            bib_dir.mkdir()
            first = bib_dir / "alpha.bib"
            second = bib_dir / "beta.bib"
            _write_bib(first, "alpha2020", "Alpha Paper")
            _write_bib(second, "beta2020", "Beta Paper")

            with mock.patch.dict(
                os.environ,
                {
                    "LITERATURE_BIB_PATH": "",
                    "LITERATURE_BIB_PATHS": "",
                    "LITERATURE_PROJECT_ROOT": str(root),
                },
                clear=False,
            ):
                paths = discover_bib_paths()
                primary = discover_bib_path()

            self.assertEqual(paths, [str(first.resolve()), str(second.resolve())])
            self.assertEqual(primary, str(first.resolve()))

    def test_literature_bib_paths_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "one.bib"
            second = root / "two.bib"
            _write_bib(first, "one2020", "One")
            _write_bib(second, "two2020", "Two")

            with mock.patch.dict(
                os.environ,
                {
                    "LITERATURE_BIB_PATH": "",
                    "LITERATURE_BIB_PATHS": f"{first};{second}",
                    "LITERATURE_PROJECT_ROOT": "",
                },
                clear=False,
            ):
                paths = discover_bib_paths()

            self.assertEqual(paths, [str(first.resolve()), str(second.resolve())])


class TestMultiBibResolver(unittest.TestCase):
    def test_resolve_unique_citekey(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "alpha.bib"
            second = root / "beta.bib"
            _write_bib(first, "alpha2020", "Alpha Paper")
            _write_bib(second, "beta2020", "Beta Paper")

            result = resolve_citekey_multi(
                "beta2020",
                [str(first), str(second)],
            )
            self.assertTrue(result["success"])
            self.assertEqual(result["source_bib"], str(second.resolve()))

    def test_ambiguous_citekey(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "alpha.bib"
            second = root / "beta.bib"
            _write_bib(first, "dup2020", "First Title")
            _write_bib(second, "dup2020", "Second Title")

            result = resolve_citekey_multi(
                "dup2020",
                [str(first), str(second)],
            )
            self.assertFalse(result["success"])
            self.assertTrue(result["ambiguous"])
            self.assertEqual(len(result["alternatives"]), 2)

    def test_search_and_list_include_source_bib(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = root / "alpha.bib"
            second = root / "beta.bib"
            _write_bib(first, "alpha2020", "Alpha Paper")
            _write_bib(second, "beta2020", "Beta Paper")

            resolver = MultiBibResolver([str(first), str(second)])
            matches = resolver.search("Beta")
            self.assertEqual(len(matches), 1)
            self.assertEqual(matches[0].source_bib, str(second.resolve()))

            rows = resolver.list_citekeys()
            self.assertEqual(len(rows), 2)
            self.assertFalse(any(row["ambiguous"] for row in rows))


if __name__ == "__main__":
    unittest.main()
