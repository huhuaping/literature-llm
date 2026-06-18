"""Parse Better BibTeX .bib files and resolve citekeys to PDF paths."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import bibtexparser
from bibtexparser.bparser import BibTexParser


@dataclass
class BibEntry:
    citekey: str
    entry_type: str
    fields: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "citekey": self.citekey,
            "entry_type": self.entry_type,
            "fields": self.fields,
        }


def unescape_bbt_path(raw: str) -> str:
    """Unescape Better BibTeX Windows paths like ``D\\:\\\\folder\\\\file.pdf``."""
    path = raw.strip()
    # BBT escapes backslashes and colons in drive letters.
    path = path.replace("\\\\", "\\")
    path = path.replace("\\:", ":")
    return path


def parse_file_field(file_value: str) -> str | None:
    """Split BBT ``file`` field by semicolon and prefer a ``.pdf`` attachment."""
    if not file_value:
        return None

    candidates = [part.strip() for part in file_value.split(";") if part.strip()]
    if not candidates:
        return None

    pdf_candidates = [c for c in candidates if c.lower().endswith(".pdf")]
    chosen = pdf_candidates[0] if pdf_candidates else candidates[0]
    chosen = unescape_bbt_path(chosen)

    if re.search(r":application/", chosen, re.IGNORECASE):
        chosen = chosen.rsplit(":", 1)[0]

    return chosen


def resolve_pdf_path(
    file_value: str | None,
    *,
    base_prefix: str | None = None,
) -> str | None:
    """Resolve a BBT file field to an existing local path when possible."""
    if not file_value:
        return None

    path = parse_file_field(file_value)
    if not path:
        return None

    candidates = [path]
    if base_prefix:
        candidates.append(os.path.join(base_prefix, os.path.basename(path)))
        candidates.append(os.path.join(base_prefix, path))

    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.normpath(candidate)

    return os.path.normpath(path)


class BibResolver:
    def __init__(self, bib_path: str | Path):
        self.bib_path = Path(bib_path)
        self._entries: dict[str, BibEntry] = {}
        self._load()

    def _load(self) -> None:
        if not self.bib_path.is_file():
            raise FileNotFoundError(f"Bib file not found: {self.bib_path}")

        parser = BibTexParser()
        parser.ignore_nonstandard_types = False
        parser.homogenise_fields = False

        with self.bib_path.open(encoding="utf-8") as handle:
            library = bibtexparser.load(handle, parser=parser)

        self._entries = {}
        for entry in library.entries:
            citekey = entry.get("ID") or entry.get("id")
            if not citekey:
                continue
            fields = {
                key: str(value)
                for key, value in entry.items()
                if key not in {"ID", "ENTRYTYPE", "id", "entrytype"}
            }
            self._entries[citekey] = BibEntry(
                citekey=citekey,
                entry_type=entry.get("ENTRYTYPE", ""),
                fields=fields,
            )

    def resolve(self, citekey: str) -> BibEntry | None:
        return self._entries.get(citekey)

    def list_citekeys(self) -> list[str]:
        return sorted(self._entries.keys())

    def search(self, query: str) -> list[BibEntry]:
        needle = query.casefold()
        results: list[BibEntry] = []
        for entry in self._entries.values():
            haystack = " ".join(
                [
                    entry.citekey,
                    entry.fields.get("title", ""),
                    entry.fields.get("author", ""),
                    entry.fields.get("keywords", ""),
                ]
            ).casefold()
            if needle in haystack:
                results.append(entry)
        return results


def resolve_citekey(
    citekey: str,
    bib_path: str | Path,
    *,
    pdf_base: str | None = None,
) -> dict[str, Any]:
    """Resolve a citekey to metadata and a local PDF path."""
    resolver = BibResolver(bib_path)
    entry = resolver.resolve(citekey)
    if entry is None:
        return {
            "success": False,
            "citekey": citekey,
            "error": f"Citekey not found: {citekey}",
        }

    pdf_path = resolve_pdf_path(entry.fields.get("file"), base_prefix=pdf_base)
    return {
        "success": True,
        "citekey": citekey,
        "entry_type": entry.entry_type,
        "fields": entry.fields,
        "pdf_path": pdf_path,
        "pdf_exists": bool(pdf_path and os.path.isfile(pdf_path)),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Resolve Better BibTeX citekeys")
    subparsers = parser.add_subparsers(dest="command", required=True)

    resolve_parser = subparsers.add_parser("resolve", help="Resolve one citekey")
    resolve_parser.add_argument("citekey")
    resolve_parser.add_argument("--bib", required=True, help="Path to .bib file")

    list_parser = subparsers.add_parser("list", help="List all citekeys")
    list_parser.add_argument("--bib", required=True, help="Path to .bib file")

    search_parser = subparsers.add_parser("search", help="Search bib entries")
    search_parser.add_argument("query")
    search_parser.add_argument("--bib", required=True, help="Path to .bib file")

    return parser


def cli_main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    resolver = BibResolver(args.bib)

    if args.command == "resolve":
        result = resolve_citekey(args.citekey, args.bib)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("success") else 1

    if args.command == "list":
        for citekey in resolver.list_citekeys():
            print(citekey)
        return 0

    if args.command == "search":
        matches = resolver.search(args.query)
        for entry in matches:
            title = entry.fields.get("title", "")
            print(f"{entry.citekey}\t{title}")
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    sys.exit(cli_main())
