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


_HTML_SUFFIXES = (".html", ".htm")
_TEX_SUFFIXES = (".tex",)


def _strip_mime_suffix(path: str) -> str:
    if re.search(r":application/", path, re.IGNORECASE):
        return path.rsplit(":", 1)[0]
    return path


def parse_attachment_paths(file_value: str) -> list[str]:
    """Split a BBT ``file`` field into unescaped local attachment paths."""
    if not file_value:
        return []
    paths: list[str] = []
    for part in file_value.split(";"):
        raw = part.strip()
        if not raw:
            continue
        path = _strip_mime_suffix(unescape_bbt_path(raw))
        if path:
            paths.append(path)
    return paths


def classify_attachment(path: str) -> str:
    lowered = path.lower()
    if lowered.endswith(".pdf"):
        return "pdf"
    if lowered.endswith(_HTML_SUFFIXES):
        return "html"
    if lowered.endswith(_TEX_SUFFIXES):
        return "tex"
    return "other"


def parse_file_field(file_value: str) -> str | None:
    """Split BBT ``file`` field by semicolon and prefer a ``.pdf`` attachment."""
    candidates = parse_attachment_paths(file_value)
    if not candidates:
        return None
    pdf_candidates = [c for c in candidates if classify_attachment(c) == "pdf"]
    return pdf_candidates[0] if pdf_candidates else candidates[0]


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


def _resolve_existing_path(path: str, base_prefix: str | None = None) -> str:
    candidates = [path]
    if base_prefix:
        candidates.append(os.path.join(base_prefix, os.path.basename(path)))
        candidates.append(os.path.join(base_prefix, path))
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.normpath(candidate)
    return os.path.normpath(path)


def resolve_attachments(
    file_value: str | None,
    *,
    base_prefix: str | None = None,
) -> dict[str, Any]:
    """Classify BBT attachments into pdf / html / tex paths."""
    result: dict[str, Any] = {
        "pdf": None,
        "html": None,
        "tex": None,
        "other": [],
    }
    if not file_value:
        return result
    for raw in parse_attachment_paths(file_value):
        path = _resolve_existing_path(raw, base_prefix)
        kind = classify_attachment(path)
        if kind in {"pdf", "html", "tex"} and result[kind] is None:
            result[kind] = path
        elif kind == "other":
            result["other"].append(path)
    return result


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


def _entry_to_resolve_result(
    citekey: str,
    entry: BibEntry,
    *,
    source_bib: str,
    pdf_base: str | None = None,
) -> dict[str, Any]:
    attachments = resolve_attachments(entry.fields.get("file"), base_prefix=pdf_base)
    pdf_path = attachments.get("pdf")
    html_path = attachments.get("html")
    tex_path = attachments.get("tex")
    return {
        "success": True,
        "citekey": citekey,
        "entry_type": entry.entry_type,
        "fields": entry.fields,
        "pdf_path": pdf_path,
        "pdf_exists": bool(pdf_path and os.path.isfile(pdf_path)),
        "html_path": html_path,
        "html_exists": bool(html_path and os.path.isfile(html_path)),
        "tex_path": tex_path,
        "tex_exists": bool(tex_path and os.path.isfile(tex_path)),
        "source_bib": source_bib,
    }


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

    return _entry_to_resolve_result(
        citekey,
        entry,
        source_bib=str(Path(bib_path).resolve()),
        pdf_base=pdf_base,
    )


@dataclass
class BibMatch:
    entry: BibEntry
    source_bib: str


class MultiBibResolver:
    """Resolve citekeys across multiple Better BibTeX export files."""

    def __init__(self, bib_paths: list[str | Path]):
        if not bib_paths:
            raise ValueError("At least one bib path is required")

        self.bib_paths = [str(Path(path).resolve()) for path in bib_paths]
        self._matches: dict[str, list[BibMatch]] = {}
        self._resolvers: dict[str, BibResolver] = {}

        for bib_path in self.bib_paths:
            resolver = BibResolver(bib_path)
            self._resolvers[bib_path] = resolver
            for entry in resolver._entries.values():
                self._matches.setdefault(entry.citekey, []).append(
                    BibMatch(entry=entry, source_bib=bib_path)
                )

    def resolve(self, citekey: str) -> list[BibMatch]:
        return self._matches.get(citekey, [])

    def list_citekeys(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for citekey in sorted(self._matches):
            matches = self._matches[citekey]
            rows.append(
                {
                    "citekey": citekey,
                    "source_bib": matches[0].source_bib,
                    "ambiguous": len(matches) > 1,
                    "sources": [match.source_bib for match in matches],
                }
            )
        return rows

    def search(self, query: str) -> list[BibMatch]:
        needle = query.casefold()
        results: list[BibMatch] = []
        seen: set[tuple[str, str]] = set()

        for bib_path, resolver in self._resolvers.items():
            for entry in resolver.search(query):
                key = (entry.citekey, bib_path)
                if key in seen:
                    continue
                seen.add(key)
                results.append(BibMatch(entry=entry, source_bib=bib_path))

        return results


def resolve_citekey_multi(
    citekey: str,
    bib_paths: list[str | Path],
    *,
    pdf_base: str | None = None,
) -> dict[str, Any]:
    """Resolve a citekey across one or more bib files."""
    if len(bib_paths) == 1:
        return resolve_citekey(citekey, bib_paths[0], pdf_base=pdf_base)

    resolver = MultiBibResolver(bib_paths)
    matches = resolver.resolve(citekey)
    if not matches:
        return {
            "success": False,
            "citekey": citekey,
            "error": f"Citekey not found: {citekey}",
            "bib_paths": resolver.bib_paths,
        }

    if len(matches) > 1:
        return {
            "success": False,
            "citekey": citekey,
            "ambiguous": True,
            "error": f"Citekey {citekey!r} appears in multiple bib files",
            "alternatives": [
                {
                    "source_bib": match.source_bib,
                    "title": match.entry.fields.get("title", ""),
                }
                for match in matches
            ],
        }

    match = matches[0]
    return _entry_to_resolve_result(
        citekey,
        match.entry,
        source_bib=match.source_bib,
        pdf_base=pdf_base,
    )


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
