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
from literature_mcp.mpx_auth import check_mpx_auth_status  # noqa: E402
from literature_mcp.mpx_extractor import convert_mmd_to_tex  # noqa: E402
from literature_mcp.pdf_extract import (  # noqa: E402
    cache_is_stale,
    extract_document,
    pdf_mtime,
)
from literature_mcp.project_config import (  # noqa: E402
    cache_stem,
    discover_bib_paths,
    discover_cache_dir,
)
from literature_mcp.delivery import (  # noqa: E402
    append_delivery_log,
    deliver_note as _deliver_note_impl,
    list_delivery_log as _list_delivery_log_impl,
    list_delivery_targets as _list_targets_impl,
    list_note_queue,
    lookup_target,
    resolve_delivery_target as _resolve_target_impl,
)
from literature_mcp.source_ingest import (  # noqa: E402
    draft_note_from_cache as _draft_note_impl,
    ingest_source as _ingest_source_impl,
)
from literature_mcp.zotero_bridge import (  # noqa: E402
    bridge_citekey_to_zotero as _bridge_citekey_impl,
    compare_with_project_bib,
    find_collection_local,
    list_zotero_collection_items_local,
    search_zotero_cloud,
    search_zotero_local,
)

mcp = FastMCP(
    "Literature MCP",
    dependencies=["PyPDF2>=3.0.1", "bibtexparser>=1.4.2"],
)


def _bib_paths(bib_path: str | None = None, target: str | None = None) -> list[str]:
    if target:
        found, error = lookup_target(target)
        if error or found is None:
            raise ValueError(error or f"Unknown delivery target: {target}")
        if bib_path:
            return discover_bib_paths(bib_path)
        paths = found.bib_paths()
        if not paths:
            raise ValueError(f"No bib files found for delivery target {found.id!r}")
        return paths
    return discover_bib_paths(bib_path)


def _cache_dir() -> Path:
    return discover_cache_dir()


def _pdf_base() -> str | None:
    return os.environ.get("ZOTERO_PDF_BASE") or None


def _cache_file(citekey: str, source_bib: str | None = None) -> Path:
    return _cache_dir() / f"{cache_stem(citekey, source_bib)}.json"


def _sidecar_mmd(citekey: str, source_bib: str | None = None) -> Path:
    return _cache_dir() / f"{cache_stem(citekey, source_bib)}.mmd"


def _sidecar_tex(citekey: str, source_bib: str | None = None) -> Path:
    return _cache_dir() / f"{cache_stem(citekey, source_bib)}.tex"


def _sidecar_html_md(citekey: str, source_bib: str | None = None) -> Path:
    return _cache_dir() / f"{cache_stem(citekey, source_bib)}.html.md"


def _sidecar_src_tex(citekey: str, source_bib: str | None = None) -> Path:
    return _cache_dir() / f"{cache_stem(citekey, source_bib)}.src.tex"


def _legacy_cache_file(citekey: str, source_bib: str | None = None) -> Path | None:
    cache_dir = _cache_dir()
    candidates: list[Path] = []
    if source_bib:
        candidates.append(cache_dir / f"{citekey}__{Path(source_bib).stem}.json")
    candidates.extend(sorted(cache_dir.glob(f"{citekey}__*.json")))
    candidates.append(cache_dir / f"{citekey}.json")
    for path in candidates:
        if path.is_file():
            return path
    return None


def _legacy_sidecar_mmd(citekey: str, source_bib: str | None, pdf_path: str | None) -> Path | None:
    cache_dir = _cache_dir()
    candidates: list[Path] = []
    if source_bib:
        candidates.append(cache_dir / f"{citekey}__{Path(source_bib).stem}.mmd")
    candidates.extend(sorted(cache_dir.glob(f"{citekey}__*.mmd")))
    if pdf_path:
        candidates.append(cache_dir / f"{Path(pdf_path).stem}.mmd")
    for path in candidates:
        if path.is_file():
            return path
    return None


def _legacy_sidecar_tex(citekey: str, source_bib: str | None, pdf_path: str | None) -> Path | None:
    cache_dir = _cache_dir()
    candidates: list[Path] = []
    if source_bib:
        candidates.append(cache_dir / f"{citekey}__{Path(source_bib).stem}.tex")
    candidates.extend(sorted(cache_dir.glob(f"{citekey}__*.tex")))
    if pdf_path:
        candidates.append(cache_dir / f"{Path(pdf_path).stem}.tex")
    for path in candidates:
        if path.is_file():
            return path
    return None


def _resolve(
    citekey: str,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    try:
        paths = _bib_paths(bib_path, target)
    except ValueError as exc:
        return {
            "success": False,
            "citekey": citekey,
            "target": target,
            "error": str(exc),
        }
    result = resolve_citekey_multi(citekey, paths, pdf_base=_pdf_base())
    if target:
        result["delivery_target"] = target
    return result


def _resolve_pdf(
    citekey: str,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    resolved = _resolve(citekey, bib_path, target)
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
    return resolved


def _locate_cache_file(citekey: str, source_bib: str | None = None) -> dict[str, Any]:
    cache_file = _cache_file(citekey, source_bib)
    if cache_file.is_file():
        return {"success": True, "cache_file": cache_file}

    legacy = _legacy_cache_file(citekey, source_bib)
    if legacy is not None:
        return {"success": True, "cache_file": legacy}

    if source_bib is not None:
        return {
            "success": False,
            "citekey": citekey,
            "error": f"No cache found for citekey: {citekey}",
        }

    matches = sorted(_cache_dir().glob(f"{citekey}__*.json"))
    if len(matches) == 1:
        return {"success": True, "cache_file": matches[0]}
    if len(matches) > 1:
        return {
            "success": False,
            "citekey": citekey,
            "error": (
                f"Multiple cache files found for citekey {citekey!r}; "
                "pass source_bib to disambiguate"
            ),
            "cache_paths": [str(path) for path in matches],
        }
    return {
        "success": False,
        "citekey": citekey,
        "error": f"No cache found for citekey: {citekey}",
    }


def _resolve_sidecar_mmd(payload: dict[str, Any]) -> Path | None:
    citekey = payload.get("citekey")
    source_bib = payload.get("source_bib") if isinstance(payload.get("source_bib"), str) else None
    pdf_path = payload.get("pdf_path") if isinstance(payload.get("pdf_path"), str) else None

    if isinstance(citekey, str):
        candidate = _sidecar_mmd(citekey, source_bib)
        if candidate.is_file():
            return candidate

    cached = payload.get("content_mmd_path")
    if isinstance(cached, str):
        path = Path(cached)
        if path.is_file():
            return path

    if isinstance(citekey, str):
        return _legacy_sidecar_mmd(citekey, source_bib, pdf_path)
    return None


def _resolve_sidecar_tex(payload: dict[str, Any]) -> Path | None:
    citekey = payload.get("citekey")
    source_bib = payload.get("source_bib") if isinstance(payload.get("source_bib"), str) else None
    pdf_path = payload.get("pdf_path") if isinstance(payload.get("pdf_path"), str) else None

    if isinstance(citekey, str):
        candidate = _sidecar_tex(citekey, source_bib)
        if candidate.is_file():
            return candidate

    cached = payload.get("content_tex_path")
    if isinstance(cached, str):
        path = Path(cached)
        if path.is_file():
            return path

    if isinstance(citekey, str):
        return _legacy_sidecar_tex(citekey, source_bib, pdf_path)
    return None


def _enrich_payload(payload: dict[str, Any]) -> dict[str, Any]:
    mmd_file = _resolve_sidecar_mmd(payload)
    if mmd_file is not None:
        payload["content_mmd_path"] = str(mmd_file)
        payload["content_mmd"] = mmd_file.read_text(encoding="utf-8")

    if not payload.get("content_tex_path"):
        tex_file = _resolve_sidecar_tex(payload)
        if tex_file is not None:
            payload["content_tex_path"] = str(tex_file)
    tex_path = payload.get("content_tex_path")
    if isinstance(tex_path, str) and Path(tex_path).is_file() and "content_tex" not in payload:
        payload["content_tex"] = Path(tex_path).read_text(encoding="utf-8", errors="replace")

    html_md = payload.get("content_html_md_path")
    if not isinstance(html_md, str) or not Path(html_md).is_file():
        citekey = payload.get("citekey")
        source_bib = payload.get("source_bib") if isinstance(payload.get("source_bib"), str) else None
        if isinstance(citekey, str):
            candidate = _sidecar_html_md(citekey, source_bib)
            if candidate.is_file():
                html_md = str(candidate)
    if isinstance(html_md, str) and Path(html_md).is_file() and "content_html_md" not in payload:
        payload["content_html_md_path"] = html_md
        payload["content_html_md"] = Path(html_md).read_text(encoding="utf-8", errors="replace")

    src_tex = payload.get("content_src_tex_path")
    if not isinstance(src_tex, str) or not Path(src_tex).is_file():
        citekey = payload.get("citekey")
        source_bib = payload.get("source_bib") if isinstance(payload.get("source_bib"), str) else None
        if isinstance(citekey, str):
            candidate = _sidecar_src_tex(citekey, source_bib)
            if candidate.is_file():
                src_tex = str(candidate)
    if isinstance(src_tex, str) and Path(src_tex).is_file() and "content_src_tex" not in payload:
        payload["content_src_tex_path"] = src_tex
        payload["content_src_tex"] = Path(src_tex).read_text(encoding="utf-8", errors="replace")
    return payload


def _write_cache_index(
    citekey: str,
    source_bib: str | None,
    pdf_path: str,
    fields: dict[str, Any],
    extract_result: dict[str, Any],
    *,
    existing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "citekey": citekey,
        "source_bib": source_bib,
        "pdf_path": pdf_path,
        "fields": fields,
        "pdf_mtime": extract_result.get("pdf_mtime", pdf_mtime(pdf_path)),
        "extraction_method": extract_result.get("extraction_method"),
        "extraction_backend": extract_result.get("extraction_backend"),
        "fallback_used": extract_result.get("fallback_used", False),
        "total_pages": extract_result.get("total_pages"),
        "metadata": extract_result.get("metadata", {}),
        "content": extract_result.get("content", {}),
        "content_mmd_path": extract_result.get("content_mmd_path"),
        "content_tex_path": extract_result.get("content_tex_path"),
        "tex_conversion": extract_result.get("tex_conversion"),
    }
    if existing:
        if not payload.get("content_tex_path"):
            payload["content_tex_path"] = existing.get("content_tex_path")
        if not payload.get("content_mmd_path"):
            payload["content_mmd_path"] = existing.get("content_mmd_path")
        if not payload.get("content") and existing.get("content"):
            payload["content"] = existing.get("content")
        if payload.get("total_pages") is None:
            payload["total_pages"] = existing.get("total_pages")
        if not payload.get("extraction_method"):
            payload["extraction_method"] = existing.get("extraction_method")
        if not payload.get("extraction_backend"):
            payload["extraction_backend"] = existing.get("extraction_backend")
    if extract_result.get("mpx_error"):
        payload["mpx_error"] = extract_result["mpx_error"]
    return payload


@mcp.tool()
def resolve_citekey(
    citekey: str,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Resolve a citekey to metadata and a local PDF/HTML/TeX path."""
    try:
        paths = _bib_paths(bib_path, target)
    except ValueError as exc:
        return {"success": False, "citekey": citekey, "target": target, "error": str(exc)}
    result = _resolve(citekey, bib_path, target)
    if result.get("success"):
        result["bib_paths"] = paths
    return result


@mcp.tool()
def read_literature(
    citekey: str,
    pages: list[int] | None = None,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Read PDF content for a citekey."""
    resolved = _resolve_pdf(citekey, bib_path, target)
    if not resolved.get("success"):
        return resolved

    pdf_path = str(resolved["pdf_path"])
    source_bib = resolved.get("source_bib")
    source_bib_str = source_bib if isinstance(source_bib, str) else None

    if pages:
        pdf_result = extract_document(
            pdf_path,
            pages=pages,
            stem=cache_stem(citekey, source_bib_str),
            work_dir=_cache_dir(),
        )
        return {
            "citekey": citekey,
            "pdf_path": pdf_path,
            "source_bib": source_bib,
            "fields": resolved.get("fields", {}),
            **pdf_result,
        }

    located = _locate_cache_file(citekey, source_bib_str)
    if located.get("success"):
        payload = json.loads(located["cache_file"].read_text(encoding="utf-8"))
        if not cache_is_stale(payload.get("pdf_mtime"), pdf_path):
            enriched = _enrich_payload(payload)
            if enriched.get("content_mmd") or enriched.get("content"):
                return {
                    "success": True,
                    "citekey": citekey,
                    "pdf_path": pdf_path,
                    "source_bib": source_bib,
                    "fields": resolved.get("fields", {}),
                    "from_cache": True,
                    "cache_path": str(located["cache_file"]),
                    **enriched,
                }

    pdf_result = extract_document(
        pdf_path,
        stem=cache_stem(citekey, source_bib_str),
        work_dir=_cache_dir(),
    )
    return {
        "citekey": citekey,
        "pdf_path": pdf_path,
        "source_bib": source_bib,
        "fields": resolved.get("fields", {}),
        **pdf_result,
    }


@mcp.tool()
def search_bib(
    query: str,
    limit: int = 20,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Search project bib entries by citekey, title, author, or keywords."""
    try:
        paths = _bib_paths(bib_path, target)
    except ValueError as exc:
        return {"success": False, "query": query, "target": target, "error": str(exc)}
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
def list_project_references(
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """List all citekeys in the project bib file(s)."""
    try:
        paths = _bib_paths(bib_path, target)
    except ValueError as exc:
        return {"success": False, "target": target, "error": str(exc)}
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


def _maybe_convert_mmd_to_tex(
    extract_result: dict[str, Any],
    stem: str,
    cache_dir: Path,
) -> dict[str, Any]:
    """MMD → flat .tex when mpx produced an MMD sidecar (local export; no OCR quota)."""
    if extract_result.get("extraction_method") != "mpx":
        return extract_result
    mmd_path = extract_result.get("content_mmd_path")
    if not isinstance(mmd_path, str) or not Path(mmd_path).is_file():
        return extract_result
    tex_result = convert_mmd_to_tex(mmd_path, cache_dir, stem)
    if tex_result.get("success"):
        extract_result["content_tex_path"] = tex_result.get("content_tex_path")
        extract_result["tex_conversion"] = tex_result.get("tex_conversion", "mmd_export")
    else:
        extract_result["tex_error"] = tex_result.get("error")
    return extract_result


@mcp.tool()
def check_mpx_auth() -> dict[str, Any]:
    """Check global Mathpix mpx-cli credentials (~/.mpx/config). One-time setup for all projects."""
    return check_mpx_auth_status()


@mcp.tool()
def extract_to_cache(
    citekey: str,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Extract PDF to cached .mmd (mpx OCR) and .tex (local mmd export); PyPDF2 fallback if mpx fails."""
    resolved = _resolve_pdf(citekey, bib_path, target)
    if not resolved.get("success"):
        return resolved

    pdf_path = str(resolved["pdf_path"])
    source_bib = resolved.get("source_bib")
    source_bib_str = source_bib if isinstance(source_bib, str) else None
    stem = cache_stem(citekey, source_bib_str)
    cache_dir = _cache_dir()

    extract_result = extract_document(
        pdf_path,
        stem=stem,
        work_dir=cache_dir,
    )
    if not extract_result.get("success"):
        auth = check_mpx_auth_status()
        if not auth.get("configured") and extract_result.get("mpx_error"):
            extract_result["mpx_auth"] = auth
        return {
            "citekey": citekey,
            "source_bib": source_bib,
            "pdf_path": pdf_path,
            **extract_result,
        }

    if extract_result.get("content_mmd") and not extract_result.get("content_mmd_path"):
        mmd_path = _sidecar_mmd(citekey, source_bib_str)
        mmd_path.write_text(extract_result["content_mmd"], encoding="utf-8")
        extract_result["content_mmd_path"] = str(mmd_path)

    extract_result = _maybe_convert_mmd_to_tex(extract_result, stem, cache_dir)

    cache_file = _cache_file(citekey, source_bib_str)
    payload = _write_cache_index(
        citekey,
        source_bib_str,
        pdf_path,
        resolved.get("fields", {}),
        extract_result,
    )
    cache_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    response: dict[str, Any] = {
        "success": True,
        "citekey": citekey,
        "source_bib": source_bib,
        "cache_path": str(cache_file),
        "extraction_method": payload.get("extraction_method"),
        "fallback_used": payload.get("fallback_used", False),
        "content_mmd_path": payload.get("content_mmd_path"),
        "content_tex_path": payload.get("content_tex_path"),
        "total_pages": payload.get("total_pages"),
    }
    if extract_result.get("tex_error"):
        response["tex_error"] = extract_result["tex_error"]
    return response


@mcp.tool()
def convert_cached_to_tex(
    citekey: str,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Convert cached .mmd to flat .tex via mpx export (no OCR quota; requires prior extract_to_cache)."""
    resolved = _resolve_pdf(citekey, bib_path, target)
    if not resolved.get("success"):
        return resolved

    pdf_path = str(resolved["pdf_path"])
    source_bib = resolved.get("source_bib")
    source_bib_str = source_bib if isinstance(source_bib, str) else None
    stem = cache_stem(citekey, source_bib_str)
    mmd_path = _sidecar_mmd(citekey, source_bib_str)

    if not mmd_path.is_file():
        located = _locate_cache_file(citekey, source_bib_str)
        if located.get("success"):
            payload = json.loads(located["cache_file"].read_text(encoding="utf-8"))
            cached_mmd = payload.get("content_mmd_path")
            if isinstance(cached_mmd, str) and Path(cached_mmd).is_file():
                mmd_path = Path(cached_mmd)
        if not mmd_path.is_file():
            return {
                "success": False,
                "citekey": citekey,
                "source_bib": source_bib,
                "error": (
                    f"No cached MMD for {citekey!r}. Run extract_to_cache first "
                    "(mpx PDF→MMD consumes Snip quota)."
                ),
            }

    tex_result = convert_mmd_to_tex(mmd_path, _cache_dir(), stem)
    if not tex_result.get("success"):
        return {
            "citekey": citekey,
            "source_bib": source_bib,
            **tex_result,
        }

    cache_file = _cache_file(citekey, source_bib_str)
    existing: dict[str, Any] | None = None
    if cache_file.is_file():
        existing = json.loads(cache_file.read_text(encoding="utf-8"))

    payload = _write_cache_index(
        citekey,
        source_bib_str,
        pdf_path,
        resolved.get("fields", {}),
        {
            "content_tex_path": tex_result.get("content_tex_path"),
            "tex_conversion": tex_result.get("tex_conversion", "mmd_export"),
        },
        existing=existing,
    )
    cache_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {
        "success": True,
        "citekey": citekey,
        "source_bib": source_bib,
        "cache_path": str(cache_file),
        "content_tex_path": tex_result.get("content_tex_path"),
        "tex_conversion": tex_result.get("tex_conversion", "mmd_export"),
    }


@mcp.tool()
def get_cached_content(citekey: str, source_bib: str | None = None) -> dict[str, Any]:
    """Read previously cached PDF content for a citekey."""
    located = _locate_cache_file(citekey, source_bib)
    if not located.get("success"):
        return located

    cache_file = located["cache_file"]
    payload = json.loads(cache_file.read_text(encoding="utf-8"))
    payload = _enrich_payload(payload)
    return {
        "success": True,
        "citekey": citekey,
        "cache_path": str(cache_file),
        **payload,
    }


@mcp.tool()
def bridge_citekey_to_zotero(
    citekey: str,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Map a project citekey to a Zotero itemKey (local API first, Cloud fallback)."""
    resolved = _resolve(citekey, bib_path, target)
    if not resolved.get("success"):
        return resolved
    fields = resolved.get("fields") or {}
    if not isinstance(fields, dict):
        fields = {}
    result = _bridge_citekey_impl(fields, citekey)
    result["source_bib"] = resolved.get("source_bib")
    return result


@mcp.tool()
def compare_with_zotero_library(
    query: str,
    bib_path: str | None = None,
    limit: int = 10,
    target: str | None = None,
) -> dict[str, Any]:
    """Search Zotero and cross-reference hits with project bib citekeys (by DOI/title)."""
    try:
        paths = _bib_paths(bib_path, target)
    except ValueError as exc:
        return {"success": False, "query": query, "target": target, "error": str(exc)}
    if len(paths) == 1:
        resolver = BibResolver(paths[0])
        project_rows = [
            {**entry.to_dict(), "source_bib": paths[0]}
            for entry in resolver.search(query)
        ]
    else:
        resolver = MultiBibResolver(paths)
        project_rows = [
            {**match.entry.to_dict(), "source_bib": match.source_bib}
            for match in resolver.search(query)
        ]

    zotero = search_zotero_local(query, limit=limit)
    if not zotero.get("success"):
        zotero = search_zotero_cloud(query, limit=limit)
    zotero_results = zotero.get("results") if zotero.get("success") else []

    comparison = compare_with_project_bib(query, project_rows, zotero_results)
    comparison["bib_paths"] = paths
    comparison["zotero_backend"] = zotero.get("backend") if zotero.get("success") else None
    if not zotero.get("success"):
        comparison["zotero_error"] = zotero.get("error")
    return comparison


@mcp.tool()
def list_delivery_targets() -> dict[str, Any]:
    """List configured research Quarto projects that receive literature notes."""
    return _list_targets_impl()


@mcp.tool()
def resolve_delivery_target(query: str) -> dict[str, Any]:
    """Resolve a topic, collection name, or project path to a delivery target."""
    return _resolve_target_impl(query)


@mcp.tool()
def deliver_note(
    citekey: str,
    target: str,
    source_path: str | None = None,
    overwrite: bool = False,
    zotero_item_key: str | None = None,
) -> dict[str, Any]:
    """Copy a note into a research project's literature/notes (canonical store)."""
    return _deliver_note_impl(
        citekey,
        target,
        source_path=source_path,
        overwrite=overwrite,
        zotero_item_key=zotero_item_key,
    )


@mcp.tool()
def list_delivery_log(
    target: str | None = None,
    citekey: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Read the factory delivery log (citekey, target, note path, timestamp)."""
    return _list_delivery_log_impl(target=target, citekey=citekey, limit=limit)


@mcp.tool()
def list_collection_queue(
    target: str,
    summarized_tag: str = "summarized",
) -> dict[str, Any]:
    """Compare a target project's bib/notes with optional Zotero collection tags."""
    found, error = lookup_target(target)
    if error or found is None:
        return {"success": False, "target": target, "error": error}
    zotero_rows: list[dict[str, Any]] | None = None
    zotero_meta: dict[str, Any] = {"available": False}
    if found.zotero_collection:
        matched = find_collection_local(found.zotero_collection)
        if matched.get("success"):
            collection = matched.get("collection") or {}
            items = list_zotero_collection_items_local(str(collection.get("key") or ""))
            if items.get("success"):
                zotero_rows = items.get("results") or []
                zotero_meta = {
                    "available": True,
                    "collection_key": collection.get("key"),
                    "collection_name": collection.get("name"),
                    "item_count": items.get("count"),
                }
            else:
                zotero_meta = {
                    "available": False,
                    "error": items.get("error"),
                    "collection_key": collection.get("key"),
                }
        else:
            zotero_meta = {"available": False, "error": matched.get("error")}
    queue = list_note_queue(
        target,
        zotero_rows=zotero_rows,
        summarized_tag=summarized_tag,
    )
    queue["zotero"] = zotero_meta
    return queue


@mcp.tool()
def ingest_source(
    citekey: str,
    bib_path: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """Ingest HTML snapshot or arXiv .tex if present; PDF OCR remains extract_to_cache."""
    resolved = _resolve(citekey, bib_path, target)
    if not resolved.get("success"):
        return resolved
    fields = resolved.get("fields") or {}
    if not isinstance(fields, dict):
        fields = {}
    source_bib = resolved.get("source_bib")
    source_bib_str = source_bib if isinstance(source_bib, str) else None
    result = _ingest_source_impl(
        citekey=citekey,
        fields=fields,
        source_bib=source_bib_str,
        pdf_base=_pdf_base(),
        cache_dir=_cache_dir(),
    )
    result["html_path"] = resolved.get("html_path")
    result["tex_path"] = resolved.get("tex_path")
    result["pdf_path"] = resolved.get("pdf_path")
    return result


@mcp.tool()
def draft_note_from_cache(
    citekey: str,
    target: str,
    overwrite: bool = False,
    bib_path: str | None = None,
    zotero_item_key: str | None = None,
) -> dict[str, Any]:
    """Write a structured .qmd skeleton into the target project's notes directory."""
    found, error = lookup_target(target)
    if error or found is None:
        return {"success": False, "citekey": citekey, "target": target, "error": error}
    resolved = _resolve(citekey, bib_path, target)
    if not resolved.get("success"):
        return resolved
    fields = resolved.get("fields") or {}
    if not isinstance(fields, dict):
        fields = {}
    source_bib = resolved.get("source_bib")
    source_bib_str = source_bib if isinstance(source_bib, str) else None
    cache_payload: dict[str, Any] | None = None
    located = _locate_cache_file(citekey, source_bib_str)
    if located.get("success"):
        cache_payload = json.loads(located["cache_file"].read_text(encoding="utf-8"))
        cache_payload = _enrich_payload(cache_payload)
    dest = found.note_path(citekey)
    drafted = _draft_note_impl(
        citekey=citekey,
        dest=dest,
        fields=fields,
        target_id=found.id,
        source_bib=source_bib_str,
        zotero_item_key=zotero_item_key,
        cache_payload=cache_payload,
        overwrite=overwrite,
    )
    if drafted.get("success") and not drafted.get("already_present"):
        append_delivery_log(
            {
                "citekey": citekey,
                "target": found.id,
                "note_path": str(dest),
                "zotero_item_key": zotero_item_key,
                "status": "draft",
                "source_path": "draft_note_from_cache",
            }
        )
    drafted["target"] = found.id
    drafted["zotero_hint"] = (
        "Fill the .qmd, then use zoteus zotero_create_items (short note + path) "
        f"and tags {found.tags or ['summarized', 'agent-reviewed']}."
    )
    return drafted
