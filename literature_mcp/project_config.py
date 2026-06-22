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
