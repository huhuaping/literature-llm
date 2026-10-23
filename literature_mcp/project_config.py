"""Discover bibliography and cache paths from environment or workspace."""

from __future__ import annotations

import os
from pathlib import Path

_BIB_CANDIDATES = (
    "bib/my-zotero.bib",
    "bib/references.bib",
    "references.bib",
    "causality-analysis.bib",
    "bibliography.bib",
)


def _split_path_list(raw: str) -> list[str]:
    parts: list[str] = []
    for chunk in raw.replace(";", ",").split(","):
        chunk = chunk.strip()
        if chunk:
            parts.append(str(Path(chunk).resolve()))
    return parts


def _collect_bibs_in_dir(root: Path) -> list[str]:
    found: list[str] = []

    for relative in _BIB_CANDIDATES:
        candidate = root / relative
        if candidate.is_file():
            resolved = str(candidate.resolve())
            if resolved not in found:
                found.append(resolved)

    bib_dir = root / "bib"
    if bib_dir.is_dir():
        for path in sorted(bib_dir.glob("*.bib")):
            resolved = str(path.resolve())
            if resolved not in found:
                found.append(resolved)

    for path in sorted(root.glob("*.bib")):
        resolved = str(path.resolve())
        if resolved not in found:
            found.append(resolved)

    return found


def discover_bib_paths(explicit: str | None = None) -> list[str]:
    """Return all bibliography paths for the active project."""
    if explicit:
        return [str(Path(explicit).resolve())]

    env_path = os.environ.get("LITERATURE_BIB_PATH", "").strip()
    if env_path:
        return [str(Path(env_path).resolve())]

    env_paths = os.environ.get("LITERATURE_BIB_PATHS", "").strip()
    if env_paths:
        paths = _split_path_list(env_paths)
        if paths:
            return paths

    project_root = os.environ.get("LITERATURE_PROJECT_ROOT", "").strip()
    if project_root:
        found = _collect_bibs_in_dir(Path(project_root))
        if found:
            return found

    cwd = Path.cwd()
    for directory in (cwd, *cwd.parents):
        found = _collect_bibs_in_dir(directory)
        if found:
            return found
        if directory.name.lower() in {"github-follow", "projects", "workspace"}:
            break

    raise ValueError(
        "No bib path found. Set LITERATURE_BIB_PATH(S), pass bib_path, "
        "or set LITERATURE_PROJECT_ROOT to your Quarto project root."
    )


def discover_bib_path(explicit: str | None = None) -> str:
    """Return the primary bibliography path (first discovered)."""
    return discover_bib_paths(explicit)[0]


def discover_cache_dir(explicit: str | None = None) -> Path:
    if explicit:
        path = Path(explicit)
    else:
        env_cache = os.environ.get("LITERATURE_CACHE_DIR", "").strip()
        if env_cache:
            path = Path(env_cache)
        else:
            project_root = os.environ.get("LITERATURE_PROJECT_ROOT", "").strip()
            if project_root:
                path = Path(project_root) / "literature" / "cache"
            else:
                bib = Path(discover_bib_path())
                path = bib.parent / "literature" / "cache"

    path.mkdir(parents=True, exist_ok=True)
    return path


def discover_project_root() -> Path | None:
    explicit = os.environ.get("LITERATURE_PROJECT_ROOT", "").strip()
    if explicit:
        return Path(explicit)
    explicit = os.environ.get("LITERATURE_LLM_ROOT", "").strip()
    if explicit:
        return Path(explicit)
    cwd = Path.cwd()
    for directory in (cwd, *cwd.parents):
        if (directory / "bib").is_dir() or (directory / "literature-llm.Rproj").is_file():
            return directory
        if directory.name.lower() in {"github-follow", "projects", "workspace"}:
            break
    return None


def discover_mpx_command() -> str:
    return os.environ.get("LITERATURE_MPX_COMMAND", "mpx").strip() or "mpx"


def discover_pdf_backend() -> str:
    backend = os.environ.get("LITERATURE_PDF_BACKEND", "auto").strip().lower()
    if backend not in {"auto", "mpx", "pypdf2"}:
        return "auto"
    return backend


def discover_mpx_timeout() -> int:
    raw = os.environ.get("LITERATURE_MPX_TIMEOUT", "600").strip()
    try:
        return max(30, int(raw))
    except ValueError:
        return 600


def cache_stem(citekey: str, source_bib: str | None = None) -> str:
    """Unified cache basename for .json / .mmd / .tex sidecars: {citekey}-literature."""
    _ = source_bib  # same stem per citekey within a project cache directory
    return f"{citekey}-literature"


def cache_paths(cache_dir: Path, citekey: str, source_bib: str | None = None) -> dict[str, Path]:
    """Return canonical cache file paths for a citekey."""
    stem = cache_stem(citekey, source_bib)
    return {
        "json": cache_dir / f"{stem}.json",
        "mmd": cache_dir / f"{stem}.mmd",
        "tex": cache_dir / f"{stem}.tex",
        "html_md": cache_dir / f"{stem}.html.md",
        "src_tex": cache_dir / f"{stem}.src.tex",
    }
