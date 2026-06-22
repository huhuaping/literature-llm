"""Unified PDF extraction: Mathpix mpx-cli (primary) and PyPDF2 (fallback)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from literature_mcp.mpx_extractor import extract_via_mpx
from literature_mcp.pdf_reader import read_pdf
from literature_mcp.project_config import discover_pdf_backend


def pdf_mtime(pdf_path: str | Path) -> float | None:
    path = Path(pdf_path)
    if not path.is_file():
        return None
    return path.stat().st_mtime


def cache_is_stale(cached_mtime: float | None, pdf_path: str | Path) -> bool:
    if cached_mtime is None:
        return True
    current = pdf_mtime(pdf_path)
    if current is None:
        return True
    return abs(current - cached_mtime) > 0.001


def extract_document(
    pdf_path: str | Path,
    *,
    pages: list[int] | None = None,
    work_dir: Path | None = None,
    stem: str = "document",
) -> dict[str, Any]:
    """Extract PDF content with backend selection rules from the integration plan."""
    pdf = Path(pdf_path)
    if not pdf.is_file():
        return {"success": False, "error": f"File not found: {pdf}"}

    if pages:
        result = read_pdf(str(pdf), pages=pages)
        if result.get("success"):
            result["extraction_method"] = "pypdf2"
            result["extraction_backend"] = "PyPDF2"
            result["fallback_used"] = False
        return result

    backend = discover_pdf_backend()
    mpx_error: str | None = None

    if backend in {"mpx", "auto"}:
        target_dir = work_dir or pdf.parent
        mpx_result = extract_via_mpx(pdf, target_dir, stem)
        if mpx_result.get("success"):
            mpx_result["fallback_used"] = False
            mpx_result["pdf_mtime"] = pdf_mtime(pdf)
            page_count = _count_pdf_pages(str(pdf))
            if page_count is not None:
                mpx_result["total_pages"] = page_count
            return mpx_result
        mpx_error = mpx_result.get("error")
        if backend == "mpx":
            return mpx_result

    pypdf_result = read_pdf(str(pdf))
    if not pypdf_result.get("success"):
        return pypdf_result

    pypdf_result["extraction_method"] = "pypdf2"
    pypdf_result["extraction_backend"] = "PyPDF2"
    pypdf_result["fallback_used"] = backend == "auto"
    pypdf_result["pdf_mtime"] = pdf_mtime(pdf)
    if mpx_error:
        pypdf_result["mpx_error"] = mpx_error
    return pypdf_result


def _count_pdf_pages(pdf_path: str) -> int | None:
    try:
        import PyPDF2

        with open(pdf_path, "rb") as handle:
            reader = PyPDF2.PdfReader(handle)
            return len(reader.pages)
    except Exception:
        return None


def load_sidecar_mmd(mmd_path: str | Path) -> str | None:
    path = Path(mmd_path)
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")
