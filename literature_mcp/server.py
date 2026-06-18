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

from bib_resolver import BibResolver, resolve_citekey as bib_resolve_citekey  # noqa: E402
from literature_mcp.pdf_reader import read_pdf  # noqa: E402
from literature_mcp.project_config import discover_bib_path, discover_cache_dir  # noqa: E402

mcp = FastMCP(
    "Literature MCP",
    dependencies=["PyPDF2>=3.0.1", "bibtexparser>=1.4.2"],
)


def _bib_path(bib_path: str | None = None) -> str:
    return discover_bib_path(bib_path)


def _cache_dir() -> Path:
    return discover_cache_dir()


def _pdf_base() -> str | None:
    return os.environ.get("ZOTERO_PDF_BASE") or None


def _cache_file(citekey: str) -> Path:
    return _cache_dir() / f"{citekey}.json"


@mcp.tool()
def resolve_citekey(citekey: str, bib_path: str | None = None) -> dict[str, Any]:
    """Resolve a citekey to metadata and a local PDF path."""
    return bib_resolve_citekey(citekey, _bib_path(bib_path), pdf_base=_pdf_base())


@mcp.tool()
def read_literature(
    citekey: str,
    pages: list[int] | None = None,
    bib_path: str | None = None,
) -> dict[str, Any]:
    """Read PDF content for a citekey."""
    resolved = bib_resolve_citekey(citekey, _bib_path(bib_path), pdf_base=_pdf_base())
    if not resolved.get("success"):
        return resolved

    pdf_path = resolved.get("pdf_path")
    if not pdf_path:
        return {
            "success": False,
            "citekey": citekey,
            "error": "No PDF path found in bib entry",
        }
    if not os.path.isfile(pdf_path):
        return {
            "success": False,
            "citekey": citekey,
            "pdf_path": pdf_path,
            "error": f"PDF file not found: {pdf_path}",
        }

    pdf_result = read_pdf(pdf_path, pages=pages)
    return {
        "citekey": citekey,
        "pdf_path": pdf_path,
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
    resolver = BibResolver(_bib_path(bib_path))
    matches = resolver.search(query)[:limit]
    return {
        "success": True,
        "query": query,
        "count": len(matches),
        "results": [entry.to_dict() for entry in matches],
    }


@mcp.tool()
def list_project_references(bib_path: str | None = None) -> dict[str, Any]:
    """List all citekeys in the project bib file."""
    resolver = BibResolver(_bib_path(bib_path))
    citekeys = resolver.list_citekeys()
    return {
        "success": True,
        "count": len(citekeys),
        "citekeys": citekeys,
    }


@mcp.tool()
def extract_to_cache(citekey: str, bib_path: str | None = None) -> dict[str, Any]:
    """Extract full PDF text for a citekey and cache it locally."""
    result = read_literature(citekey, bib_path=bib_path)
    if not result.get("success"):
        return result

    cache_file = _cache_file(citekey)
    payload = {
        "citekey": citekey,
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
        "cache_path": str(cache_file),
        "total_pages": result.get("total_pages"),
    }


@mcp.tool()
def get_cached_content(citekey: str) -> dict[str, Any]:
    """Read previously cached PDF content for a citekey."""
    cache_file = _cache_file(citekey)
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

