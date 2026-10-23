"""Delivery targets: route notes from the factory to research Quarto projects."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from literature_mcp.project_config import (
    _collect_bibs_in_dir,
    discover_cache_dir,
    discover_project_root,
)

DEFAULT_NOTES_SUBDIR = "literature/notes"
DEFAULT_CACHE_POLICY = "factory_shared"
LOG_NAME = "delivery-log.json"
CONFIG_NAME = "targets.yml"
EXAMPLE_NAME = "targets.example.yml"


@dataclass
class DeliveryTarget:
    id: str
    project_root: Path
    bib: str | None = None
    zotero_collection: str | None = None
    notes_subdir: str = DEFAULT_NOTES_SUBDIR
    tags: list[str] = field(default_factory=list)
    cache_policy: str = DEFAULT_CACHE_POLICY

    def bib_paths(self) -> list[str]:
        if self.bib:
            path = Path(self.bib)
            if not path.is_absolute():
                path = self.project_root / self.bib
            return [str(path.resolve())]
        return _collect_bibs_in_dir(self.project_root)

    def notes_dir(self) -> Path:
        return self.project_root / self.notes_subdir

    def note_path(self, citekey: str) -> Path:
        return self.notes_dir() / f"{citekey}.qmd"

    def cache_dir(self) -> Path:
        if self.cache_policy == "project":
            path = self.project_root / "literature" / "cache"
            path.mkdir(parents=True, exist_ok=True)
            return path
        return discover_cache_dir()

    def to_dict(self) -> dict[str, Any]:
        bibs = self.bib_paths()
        return {
            "id": self.id,
            "project_root": str(self.project_root),
            "project_root_exists": self.project_root.is_dir(),
            "bib": self.bib,
            "bib_paths": bibs,
            "zotero_collection": self.zotero_collection,
            "notes_subdir": self.notes_subdir,
            "notes_dir": str(self.notes_dir()),
            "tags": list(self.tags),
            "cache_policy": self.cache_policy,
        }


@dataclass
class DeliveryConfig:
    path: Path | None
    defaults: dict[str, Any]
    targets: dict[str, DeliveryTarget]

    def get(self, target_id: str) -> DeliveryTarget | None:
        return self.targets.get(target_id)


def factory_root() -> Path:
    root = discover_project_root()
    if root is not None:
        return root
    return Path(__file__).resolve().parent.parent


def default_targets_path() -> Path:
    env = os.environ.get("LITERATURE_TARGETS_PATH", "").strip()
    if env:
        return Path(env)
    return factory_root() / "literature" / CONFIG_NAME


def default_log_path() -> Path:
    env = os.environ.get("LITERATURE_DELIVERY_LOG", "").strip()
    if env:
        return Path(env)
    return factory_root() / "literature" / LOG_NAME


def _coerce_tags(raw: Any) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [str(item) for item in raw]
    return []


def _target_from_mapping(
    target_id: str,
    raw: dict[str, Any],
    defaults: dict[str, Any],
) -> DeliveryTarget:
    project_root = raw.get("project_root")
    if not isinstance(project_root, str) or not project_root.strip():
        raise ValueError(f"Target {target_id!r} is missing project_root")
    notes_subdir = (
        raw.get("notes_subdir")
        or defaults.get("notes_subdir")
        or DEFAULT_NOTES_SUBDIR
    )
    cache_policy = (
        raw.get("cache_policy")
        or defaults.get("cache_policy")
        or DEFAULT_CACHE_POLICY
    )
    bib = raw.get("bib")
    collection = raw.get("zotero_collection")
    return DeliveryTarget(
        id=target_id,
        project_root=Path(project_root),
        bib=str(bib) if isinstance(bib, str) and bib.strip() else None,
        zotero_collection=(
            str(collection) if isinstance(collection, str) and collection.strip() else None
        ),
        notes_subdir=str(notes_subdir),
        tags=_coerce_tags(raw.get("tags") or defaults.get("tags")),
        cache_policy=str(cache_policy),
    )


def _parse_scalar(raw: str) -> Any:
    text = raw.strip()
    if not text or text in {"null", "~", "NULL"}:
        return None
    if text in {"true", "True", "TRUE"}:
        return True
    if text in {"false", "False", "FALSE"}:
        return False
    if (text.startswith('"') and text.endswith('"')) or (
        text.startswith("'") and text.endswith("'")
    ):
        return text[1:-1]
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(part) for part in inner.split(",")]
    return text


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parse the small YAML subset used by literature/targets.yml."""
    raw_lines = text.splitlines()
    lines: list[tuple[int, str]] = []
    for original in raw_lines:
        if not original.strip() or original.lstrip().startswith("#"):
            continue
        indent = len(original) - len(original.lstrip(" "))
        lines.append((indent, original.strip()))

    root: dict[str, Any] = {}
    stack: list[tuple[int, Any]] = [(-1, root)]

    for index, (indent, stripped) in enumerate(lines):
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]

        if stripped.startswith("- "):
            value = _parse_scalar(stripped[2:])
            if isinstance(parent, list):
                parent.append(value)
            continue

        if ":" not in stripped:
            continue
        key, rest = stripped.split(":", 1)
        key = key.strip()
        rest = rest.strip()
        if not isinstance(parent, dict):
            continue
        if rest:
            parent[key] = _parse_scalar(rest)
            continue

        nxt = lines[index + 1] if index + 1 < len(lines) else None
        if nxt is not None and nxt[0] > indent and nxt[1].startswith("- "):
            child_list: list[Any] = []
            parent[key] = child_list
            stack.append((indent, child_list))
        else:
            child_map: dict[str, Any] = {}
            parent[key] = child_map
            stack.append((indent, child_map))
    return root


def load_delivery_config(path: str | Path | None = None) -> DeliveryConfig:
    config_path = Path(path) if path else default_targets_path()
    if not config_path.is_file():
        return DeliveryConfig(path=config_path, defaults={}, targets={})

    payload = _parse_simple_yaml(config_path.read_text(encoding="utf-8")) or {}
    if not isinstance(payload, dict):
        raise ValueError(f"Invalid targets file (expected mapping): {config_path}")
    defaults = payload.get("defaults") or {}
    if not isinstance(defaults, dict):
        defaults = {}
    raw_targets = payload.get("targets") or {}
    if not isinstance(raw_targets, dict):
        raise ValueError(f"Invalid targets mapping in {config_path}")
    targets: dict[str, DeliveryTarget] = {}
    for key, value in raw_targets.items():
        if not isinstance(value, dict):
            raise ValueError(f"Target {key!r} must be a mapping")
        targets[str(key)] = _target_from_mapping(str(key), value, defaults)
    return DeliveryConfig(path=config_path, defaults=defaults, targets=targets)


def load_delivery_config_or_empty(path: str | Path | None = None) -> DeliveryConfig:
    config_path = Path(path) if path else default_targets_path()
    if not config_path.is_file():
        return DeliveryConfig(path=config_path, defaults={}, targets={})
    return load_delivery_config(config_path)


def list_delivery_targets(path: str | Path | None = None) -> dict[str, Any]:
    config = load_delivery_config_or_empty(path)
    missing = not config.path or not config.path.is_file()
    example = (config.path or default_targets_path()).with_name(EXAMPLE_NAME)
    rows = [target.to_dict() for target in config.targets.values()]
    result: dict[str, Any] = {
        "success": True,
        "config_path": str(config.path) if config.path else None,
        "config_exists": bool(config.path and config.path.is_file()),
        "count": len(rows),
        "targets": rows,
    }
    if missing:
        result["hint"] = (
            f"Copy {example} to {(config.path or default_targets_path())} "
            "and set each target's project_root."
        )
    return result


def lookup_target(
    query: str,
    path: str | Path | None = None,
) -> tuple[DeliveryTarget | None, str | None]:
    needle = query.strip()
    if not needle:
        return None, "Empty delivery target query"
    config = load_delivery_config_or_empty(path)
    if not config.targets:
        config_path = config.path or default_targets_path()
        return None, (
            f"No delivery targets configured at {config_path}. "
            f"Copy {EXAMPLE_NAME} to {CONFIG_NAME}."
        )
    if needle in config.targets:
        return config.targets[needle], None
    lowered = needle.casefold()
    for target in config.targets.values():
        if target.id.casefold() == lowered:
            return target, None
    for target in config.targets.values():
        if target.zotero_collection and target.zotero_collection.casefold() == lowered:
            return target, None
    try:
        query_path = Path(needle).resolve()
    except OSError:
        query_path = None
    if query_path is not None:
        for target in config.targets.values():
            try:
                if target.project_root.resolve() == query_path:
                    return target, None
            except OSError:
                continue
    for target in config.targets.values():
        if lowered in target.id.casefold():
            return target, None
        if target.zotero_collection and lowered in target.zotero_collection.casefold():
            return target, None
    known = ", ".join(sorted(config.targets))
    return None, f"Unknown delivery target {query!r}. Known: {known}"


def resolve_delivery_target(
    query: str,
    path: str | Path | None = None,
) -> dict[str, Any]:
    target, error = lookup_target(query, path)
    if error or target is None:
        return {"success": False, "query": query, "error": error or "Unknown target"}
    payload = target.to_dict()
    payload["success"] = True
    payload["query"] = query
    payload["target_id"] = target.id
    payload["note_path_template"] = str(target.note_path("{citekey}"))
    return payload


def _read_log(log_path: Path) -> list[dict[str, Any]]:
    if not log_path.is_file():
        return []
    payload = json.loads(log_path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        entries = payload.get("entries")
        if isinstance(entries, list):
            return [row for row in entries if isinstance(row, dict)]
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    return []


def _write_log(log_path: Path, entries: list[dict[str, Any]]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        json.dumps({"entries": entries}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def append_delivery_log(
    entry: dict[str, Any],
    log_path: str | Path | None = None,
) -> dict[str, Any]:
    path = Path(log_path) if log_path else default_log_path()
    records = _read_log(path)
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **entry,
    }
    records.append(row)
    _write_log(path, records)
    return {"success": True, "log_path": str(path), "entry": row}


def list_delivery_log(
    target: str | None = None,
    citekey: str | None = None,
    log_path: str | Path | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    path = Path(log_path) if log_path else default_log_path()
    entries = _read_log(path)
    if target:
        found, error = lookup_target(target)
        target_id = found.id if found else target
        if error and not found:
            entries = [row for row in entries if row.get("target") == target]
        else:
            entries = [row for row in entries if row.get("target") == target_id]
    if citekey:
        entries = [row for row in entries if row.get("citekey") == citekey]
    entries = list(reversed(entries))[: max(0, limit)]
    return {
        "success": True,
        "log_path": str(path),
        "log_exists": path.is_file(),
        "count": len(entries),
        "entries": entries,
    }


def deliver_note(
    citekey: str,
    target: str,
    *,
    source_path: str | None = None,
    content: str | None = None,
    overwrite: bool = False,
    zotero_item_key: str | None = None,
    config_path: str | Path | None = None,
    log_path: str | Path | None = None,
) -> dict[str, Any]:
    found, error = lookup_target(target, config_path)
    if error or found is None:
        return {"success": False, "citekey": citekey, "target": target, "error": error}

    dest = found.note_path(citekey)
    dest.parent.mkdir(parents=True, exist_ok=True)

    factory_note = factory_root() / DEFAULT_NOTES_SUBDIR / f"{citekey}.qmd"
    src: Path | None = Path(source_path) if source_path else None
    if src is None and content is None and factory_note.is_file():
        src = factory_note

    if dest.is_file() and not overwrite:
        logged = append_delivery_log(
            {
                "citekey": citekey,
                "target": found.id,
                "note_path": str(dest),
                "zotero_item_key": zotero_item_key,
                "status": "already_present",
                "source_path": str(src) if src else None,
            },
            log_path=log_path,
        )
        return {
            "success": True,
            "citekey": citekey,
            "target": found.id,
            "note_path": str(dest),
            "already_present": True,
            "hint": "Pass overwrite=true to replace the existing note.",
            "log": logged.get("entry"),
        }

    if content is not None:
        dest.write_text(content, encoding="utf-8")
        source_used = "content"
    elif src is not None and src.is_file():
        dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        source_used = str(src)
    else:
        return {
            "success": False,
            "citekey": citekey,
            "target": found.id,
            "note_path": str(dest),
            "error": (
                f"No source note for {citekey!r}. Write the .qmd to {dest} directly, "
                f"pass source_path, or keep a factory copy at {factory_note}."
            ),
        }

    logged = append_delivery_log(
        {
            "citekey": citekey,
            "target": found.id,
            "note_path": str(dest),
            "zotero_item_key": zotero_item_key,
            "status": "delivered",
            "source_path": source_used,
        },
        log_path=log_path,
    )
    return {
        "success": True,
        "citekey": citekey,
        "target": found.id,
        "note_path": str(dest),
        "source_path": source_used,
        "zotero_item_key": zotero_item_key,
        "already_present": False,
        "log": logged.get("entry"),
        "zotero_hint": (
            "After writing the Quarto note, use zoteus zotero_create_items "
            f"(1–3 sentences + path {dest}) and zotero_manage_tags "
            f"{found.tags or ['summarized', 'agent-reviewed']}."
        ),
    }


def list_note_queue(
    target: str,
    *,
    config_path: str | Path | None = None,
    zotero_rows: list[dict[str, Any]] | None = None,
    summarized_tag: str = "summarized",
) -> dict[str, Any]:
    found, error = lookup_target(target, config_path)
    if error or found is None:
        return {"success": False, "target": target, "error": error}

    from bib_resolver import BibResolver, MultiBibResolver

    bibs = found.bib_paths()
    cite_rows: list[dict[str, Any]] = []
    if not bibs:
        return {
            "success": False,
            "target": found.id,
            "error": f"No bib files found for target {found.id!r}",
            "project_root": str(found.project_root),
        }
    if len(bibs) == 1 and Path(bibs[0]).is_file():
        resolver = BibResolver(bibs[0])
        for key in resolver.list_citekeys():
            entry = resolver.resolve(key)
            cite_rows.append(
                {
                    "citekey": key,
                    "source_bib": bibs[0],
                    "title": (entry.fields.get("title") if entry else "") or "",
                    "doi": (entry.fields.get("doi") if entry else None),
                }
            )
    elif all(Path(path).is_file() for path in bibs):
        resolver = MultiBibResolver(bibs)
        for row in resolver.list_citekeys():
            matches = resolver.resolve(row["citekey"])
            title = matches[0].entry.fields.get("title", "") if matches else ""
            doi = matches[0].entry.fields.get("doi") if matches else None
            cite_rows.append(
                {
                    "citekey": row["citekey"],
                    "source_bib": row.get("source_bib"),
                    "title": title,
                    "doi": doi,
                    "ambiguous": row.get("ambiguous", False),
                }
            )
    else:
        missing = [path for path in bibs if not Path(path).is_file()]
        return {
            "success": False,
            "target": found.id,
            "error": f"Bib file(s) not found: {missing}",
        }

    zotero_by_citekey: dict[str, dict[str, Any]] = {}
    if zotero_rows:
        for hit in zotero_rows:
            keys: list[str] = []
            native = hit.get("citation_key")
            if isinstance(native, str) and native.strip():
                keys.append(native.strip())
            extra = hit.get("extra") or ""
            for row in cite_rows:
                citekey = row["citekey"]
                if citekey in keys or citekey in extra:
                    zotero_by_citekey[citekey] = hit
                    continue
                doi = row.get("doi")
                hit_doi = hit.get("doi")
                if (
                    isinstance(doi, str)
                    and isinstance(hit_doi, str)
                    and doi.strip().lower() == hit_doi.strip().lower()
                ):
                    zotero_by_citekey[citekey] = hit

    unread: list[dict[str, Any]] = []
    delivered: list[dict[str, Any]] = []
    for row in cite_rows:
        citekey = row["citekey"]
        note = found.note_path(citekey)
        zotero = zotero_by_citekey.get(citekey)
        tags = zotero.get("tags") if isinstance(zotero, dict) else []
        item: dict[str, Any] = {
            **row,
            "note_path": str(note),
            "has_note": note.is_file(),
            "zotero_item_key": zotero.get("item_key") if zotero else None,
            "zotero_tags": tags or [],
            "zotero_summarized": bool(
                tags and summarized_tag in tags
            ),
        }
        if item["has_note"]:
            delivered.append(item)
        else:
            unread.append(item)

    return {
        "success": True,
        "target": found.id,
        "zotero_collection": found.zotero_collection,
        "bib_paths": bibs,
        "notes_dir": str(found.notes_dir()),
        "count": len(cite_rows),
        "unread_count": len(unread),
        "delivered_count": len(delivered),
        "unread": unread,
        "delivered": delivered,
        "zotero_matched": len(zotero_by_citekey),
    }
