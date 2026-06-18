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


def _search_bib_in_dir(root: Path) -> str | None:
    for relative in _BIB_CANDIDATES:
        candidate = root / relative
        if candidate.is_file():
            return str(candidate.resolve())

    bib_dir = root / "bib"
    if bib_dir.is_dir():
        for path in sorted(bib_dir.glob("*.bib")):
            return str(path.resolve())

    for path in sorted(root.glob("*.bib")):
        return str(path.resolve())

    return None


def discover_bib_path(explicit: str | None = None) -> str:
    if explicit:
        return explicit

    env_path = os.environ.get("LITERATURE_BIB_PATH", "").strip()
    if env_path:
        return env_path

    project_root = os.environ.get("LITERATURE_PROJECT_ROOT", "").strip()
    if project_root:
        found = _search_bib_in_dir(Path(project_root))
        if found:
            return found

    cwd = Path.cwd()
    for directory in (cwd, *cwd.parents):
        found = _search_bib_in_dir(directory)
        if found:
            return found
        if directory.name.lower() in {"github-follow", "projects", "workspace"}:
            break

    raise ValueError(
        "No bib path found. Set LITERATURE_BIB_PATH, pass bib_path, "
        "or set LITERATURE_PROJECT_ROOT to your Quarto project root."
    )


def discover_cache_dir(explicit: str | None = None) -> Path:
    if explicit:
        path = Path(explicit)
    else:
        env_cache = os.environ.get("LITERATURE_CACHE_DIR", "").strip()
        if env_cache:
            path = Path(env_cache)
        else:
            bib = Path(discover_bib_path())
            path = bib.parent / "literature" / "cache"

    path.mkdir(parents=True, exist_ok=True)
    return path
