"""Literature MCP server: citekey resolution and PDF reading."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from bib_resolver import (  # noqa: E402
    BibResolver,
    MultiBibResolver,
    resolve_citekey_multi,
)
from literature_mcp.pdf_reader import read_pdf  # noqa: E402
from literature_mcp.project_config import (  # noqa: E402
    discover_bib_paths,
    discover_cache_dir,
)

mcp = FastMCP(
    "Literature MCP",
    dependencies=["PyPDF2>=3.0.1", "bibtexparser>=1.4.2"],
)


def _bib_paths(bib_path: str | None = None) -> list[str]:
    return discover_bib_paths(bib_path)


def _cache_dir() -> Path:
    return discover_cache_dir()


def _pdf_base() -> str | None:
    return os.environ.get("ZOTERO_PDF_BASE") or None


def _cache_file(citekey: str, source_bib: str | None = None) -> Path:
    if source_bib:
        stem = Path(source_bib).stem
        return _cache_dir() / f"{citekey}__{stem}.json"
    return _cache_dir() / f"{citekey}.json"


def _resolve(citekey: str, bib_path: str | None = None) -> dict[str, Any]:
    return resolve_citekey_multi(citekey, _bib_paths(bib_path), pdf_base=_pdf_base())


@mcp.tool()
def resolve_citekey(citekey: str, bib_path: str | None = None) -> dict[str, Any]:
    """Resolve a citekey to metadata and a local PDF path."""
    result = _resolve(citekey, bib_path)
    if result.get("success"):
        result["bib_paths"] = _bib_paths(bib_path)
    return result


@mcp.tool()
def read_literature(
    citekey: str,
    pages: list[int] | None = None,
    bib_path: str | None = None,
) -> dict[str, Any]:
    """Read PDF content for a citekey."""
    resolved = _resolve(citekey, bib_path)
    if not resolved.get("success"):
        return resolved

    pdf_path = resolved.get("pdf_path")
    if not pdf_path:
        return {
            "success": False,
            "citekey": citekey,
            "error": "No PDF path found in bib entry",
            "source_bib": resolved.get("source_bib"),
        }
    if not os.path.isfile(pdf_path):
        return {
            "success": False,
            "citekey": citekey,
            "pdf_path": pdf_path,
            "source_bib": resolved.get("source_bib"),
            "error": f"PDF file not found: {pdf_path}",
        }

    pdf_result = read_pdf(pdf_path, pages=pages)
    return {
        "citekey": citekey,
        "pdf_path": pdf_path,
        "source_bib": resolved.get("source_bib"),
        "fields": resolved.get("fields", {}),
        **pdf_result,
    }


@mcp.tool()
def search_bib(
    query: str,
    limit: int = 20,
    bib_path: str | None = None,
) -> dict[str, Any]:
    """Search project bib entries by citekey, title, author, or keywords."""
    paths = _bib_paths(bib_path)
    if len(paths) == 1:
        resolver = BibResolver(paths[0])
        matches = resolver.search(query)[:limit]
        results = [
            {**entry.to_dict(), "source_bib": paths[0]} for entry in matches
        ]
    else:
        resolver = MultiBibResolver(paths)
        matches = resolver.search(query)[:limit]
        results = [
            {**match.entry.to_dict(), "source_bib": match.source_bib}
            for match in matches
        ]

    return {
        "success": True,
        "query": query,
        "count": len(results),
        "bib_paths": paths,
        "results": results,
    }


@mcp.tool()
def list_project_references(bib_path: str | None = None) -> dict[str, Any]:
    """List all citekeys in the project bib file(s)."""
    paths = _bib_paths(bib_path)
    if len(paths) == 1:
        resolver = BibResolver(paths[0])
        citekeys = [
            {"citekey": key, "source_bib": paths[0], "ambiguous": False}
            for key in resolver.list_citekeys()
        ]
    else:
        resolver = MultiBibResolver(paths)
        citekeys = resolver.list_citekeys()

    ambiguous = sum(1 for row in citekeys if row.get("ambiguous"))
    return {
        "success": True,
        "count": len(citekeys),
        "ambiguous_count": ambiguous,
        "bib_paths": paths,
        "citekeys": citekeys,
    }


@mcp.tool()
def extract_to_cache(citekey: str, bib_path: str | None = None) -> dict[str, Any]:
    """Extract full PDF text for a citekey and cache it locally."""
    result = read_literature(citekey, bib_path=bib_path)
    if not result.get("success"):
        return result

    source_bib = result.get("source_bib")
    cache_file = _cache_file(citekey, source_bib if isinstance(source_bib, str) else None)
    payload = {
        "citekey": citekey,
        "source_bib": source_bib,
        "pdf_path": result.get("pdf_path"),
        "fields": result.get("fields", {}),
        "metadata": result.get("metadata", {}),
        "total_pages": result.get("total_pages"),
        "content": result.get("content", {}),
    }
    cache_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {
        "success": True,
        "citekey": citekey,
        "source_bib": source_bib,
        "cache_path": str(cache_file),
        "total_pages": result.get("total_pages"),
    }


@mcp.tool()
def get_cached_content(citekey: str, source_bib: str | None = None) -> dict[str, Any]:
    """Read previously cached PDF content for a citekey."""
    cache_file = _cache_file(citekey, source_bib)
    if not cache_file.is_file() and source_bib is None:
        matches = sorted(_cache_dir().glob(f"{citekey}__*.json"))
        if len(matches) == 1:
            cache_file = matches[0]
        elif len(matches) > 1:
            return {
                "success": False,
                "citekey": citekey,
                "error": (
                    f"Multiple cache files found for citekey {citekey!r}; "
                    "pass source_bib to disambiguate"
                ),
                "cache_paths": [str(path) for path in matches],
            }

    if not cache_file.is_file():
        return {
            "success": False,
            "citekey": citekey,
            "error": f"No cache found for citekey: {citekey}",
        }

    payload = json.loads(cache_file.read_text(encoding="utf-8"))
    return {
        "success": True,
        "citekey": citekey,
        "cache_path": str(cache_file),
        **payload,
    }
