"""Bridge project citekeys to Zotero item keys via local or Cloud API."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_LOCAL_PORT = 23119
DEFAULT_LIBRARY = "users/0"


def _local_base(port: int | None = None) -> str:
    port = port or int(os.environ.get("ZOTERO_LOCAL_PORT", DEFAULT_LOCAL_PORT))
    return f"http://127.0.0.1:{port}/api"


def _cloud_headers(api_key: str) -> dict[str, str]:
    return {
        "Zotero-API-Key": api_key,
        "Zotero-API-Version": "3",
    }


def _local_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {
        "Host": "127.0.0.1",
        "Zotero-API-Version": "3",
    }
    if extra:
        headers.update(extra)
    return headers


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 10.0) -> Any:
    merged = dict(headers or {})
    if "127.0.0.1" in url or "localhost" in url:
        for key, value in _local_headers().items():
            merged.setdefault(key, value)
    req = urllib.request.Request(url, headers=merged)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def local_api_available(port: int | None = None) -> bool:
    try:
        _http_get_json(f"{_local_base(port)}/{DEFAULT_LIBRARY}/items?limit=1")
        return True
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError, ValueError):
        return False


def search_zotero_local(
    query: str,
    limit: int = 10,
    port: int | None = None,
) -> dict[str, Any]:
    """Search the desktop Zotero library via local API (read-only, no API key)."""
    if not query.strip():
        return {"success": False, "error": "Empty search query"}

    params = urllib.parse.urlencode({"q": query, "limit": str(limit)})
    url = f"{_local_base(port)}/{DEFAULT_LIBRARY}/items?{params}"
    try:
        items = _http_get_json(url)
    except urllib.error.URLError as exc:
        return {
            "success": False,
            "error": f"Zotero local API unavailable: {exc.reason}",
            "hint": (
                "Start Zotero desktop and enable "
                "Settings → Advanced → Allow other applications to communicate with Zotero."
            ),
        }
    except (TimeoutError, json.JSONDecodeError) as exc:
        return {"success": False, "error": str(exc)}

    results = [_normalize_item(item) for item in items if isinstance(item, dict)]
    return {
        "success": True,
        "backend": "local",
        "query": query,
        "count": len(results),
        "results": results,
    }


def search_zotero_cloud(
    query: str,
    limit: int = 10,
    api_key: str | None = None,
    library_id: str | None = None,
    library_type: str | None = None,
) -> dict[str, Any]:
    """Search Zotero via Cloud Web API v3."""
    key = api_key or os.environ.get("ZOTERO_API_KEY")
    if not key:
        return {
            "success": False,
            "error": "ZOTERO_API_KEY not configured",
        }

    lib_type = library_type or os.environ.get("ZOTERO_LIBRARY_TYPE", "user")
    lib_id = library_id or os.environ.get("ZOTERO_LIBRARY_ID")
    if not lib_id:
        try:
            keys = _http_get_json(
                "https://api.zotero.org/keys/" + key,
                headers=_cloud_headers(key),
            )
            lib_id = str(keys.get("userID", ""))
        except urllib.error.URLError as exc:
            return {"success": False, "error": f"Cloud API key lookup failed: {exc.reason}"}

    params = urllib.parse.urlencode({"q": query, "limit": str(limit)})
    url = f"https://api.zotero.org/{lib_type}s/{lib_id}/items?{params}"
    try:
        items = _http_get_json(url, headers=_cloud_headers(key))
    except urllib.error.URLError as exc:
        return {"success": False, "error": f"Cloud search failed: {exc.reason}"}

    results = [_normalize_item(item) for item in items if isinstance(item, dict)]
    return {
        "success": True,
        "backend": "cloud",
        "library_type": lib_type,
        "library_id": lib_id,
        "query": query,
        "count": len(results),
        "results": results,
    }


def _normalize_item(item: dict[str, Any]) -> dict[str, Any]:
    data = item.get("data", item)
    return {
        "item_key": data.get("key") or item.get("key"),
        "item_type": data.get("itemType"),
        "title": data.get("title"),
        "doi": _field_value(data, "DOI"),
        "date": data.get("date"),
        "creators": data.get("creators", []),
        "tags": [t.get("tag") for t in data.get("tags", []) if isinstance(t, dict)],
        "extra": data.get("extra"),
        "citation_key": data.get("citationKey") or data.get("citation_key"),
        "collections": data.get("collections") or [],
    }


def _field_value(data: dict[str, Any], name: str) -> str | None:
    value = data.get(name)
    return value if isinstance(value, str) and value.strip() else None


def _search_queries_from_fields(fields: dict[str, Any], citekey: str) -> list[str]:
    queries: list[str] = []
    doi = fields.get("doi")
    if isinstance(doi, str) and doi.strip():
        queries.append(f"doi:{doi.strip()}")
    title = fields.get("title")
    if isinstance(title, str) and title.strip():
        clean = title.replace("{", "").replace("}", "")
        queries.append(clean[:120])
    queries.append(citekey)
    return queries


def bridge_citekey_to_zotero(
    fields: dict[str, Any],
    citekey: str,
    *,
    prefer_local: bool = True,
) -> dict[str, Any]:
    """Resolve bib fields to a Zotero itemKey using local API first, then Cloud."""
    queries = _search_queries_from_fields(fields, citekey)
    errors: list[str] = []

    if prefer_local and local_api_available():
        for query in queries:
            result = search_zotero_local(query, limit=5)
            if result.get("success") and result.get("results"):
                best = _pick_best_match(result["results"], fields, citekey)
                if best:
                    return {
                        "success": True,
                        "citekey": citekey,
                        "backend": "local",
                        "query_used": query,
                        "item_key": best["item_key"],
                        "title": best.get("title"),
                        "doi": best.get("doi"),
                    }
            if not result.get("success"):
                errors.append(str(result.get("error", "local search failed")))
                break

    for query in queries:
        result = search_zotero_cloud(query, limit=5)
        if result.get("success") and result.get("results"):
            best = _pick_best_match(result["results"], fields, citekey)
            if best:
                return {
                    "success": True,
                    "citekey": citekey,
                    "backend": "cloud",
                    "query_used": query,
                    "item_key": best["item_key"],
                    "title": best.get("title"),
                    "doi": best.get("doi"),
                }
        if not result.get("success"):
            errors.append(str(result.get("error", "cloud search failed")))
            break

    return {
        "success": False,
        "citekey": citekey,
        "error": "No matching Zotero item found",
        "queries_tried": queries,
        "details": errors,
    }


def _pick_best_match(
    results: list[dict[str, Any]],
    fields: dict[str, Any],
    citekey: str,
) -> dict[str, Any] | None:
    target_doi = fields.get("doi")
    if isinstance(target_doi, str):
        target_doi = target_doi.strip().lower()
    for row in results:
        doi = row.get("doi")
        if target_doi and isinstance(doi, str) and doi.strip().lower() == target_doi:
            return row
        native = row.get("citation_key")
        if isinstance(native, str) and native.strip().lower() == citekey.lower():
            return row
        extra = row.get("extra") or ""
        if citekey in extra:
            return row
    return results[0] if results else None


def compare_with_project_bib(
    query: str,
    project_citekeys: list[dict[str, Any]],
    zotero_results: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Cross-reference Zotero hits with project bib citekeys by DOI/title."""
    bib_index = _build_bib_index(project_citekeys)
    if zotero_results is None:
        return {
            "success": True,
            "query": query,
            "project_only": list(bib_index.values()),
            "zotero_hits": [],
            "in_bib": [],
            "not_in_bib": [],
        }

    in_bib: list[dict[str, Any]] = []
    not_in_bib: list[dict[str, Any]] = []
    for hit in zotero_results:
        match = _match_hit_to_bib(hit, bib_index)
        row = {**hit, "project_match": match}
        if match:
            in_bib.append(row)
        else:
            not_in_bib.append(row)

    return {
        "success": True,
        "query": query,
        "in_bib": in_bib,
        "not_in_bib": not_in_bib,
        "project_citekey_count": len(bib_index),
    }


def _build_bib_index(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for row in rows:
        citekey = row.get("citekey")
        if isinstance(citekey, str):
            index[citekey] = row
    return index


def _match_hit_to_bib(
    hit: dict[str, Any],
    bib_index: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    hit_doi = hit.get("doi")
    if isinstance(hit_doi, str):
        hit_doi = hit_doi.strip().lower()
    for citekey, row in bib_index.items():
        fields = row.get("fields") or {}
        doi = fields.get("doi")
        if hit_doi and isinstance(doi, str) and doi.strip().lower() == hit_doi:
            return {"citekey": citekey, "source_bib": row.get("source_bib")}
        extra = hit.get("extra") or ""
        if citekey in extra:
            return {"citekey": citekey, "source_bib": row.get("source_bib")}
        native = hit.get("citation_key")
        if isinstance(native, str) and native.strip().lower() == citekey.lower():
            return {"citekey": citekey, "source_bib": row.get("source_bib")}
    return None


def list_zotero_collections_local(port: int | None = None) -> dict[str, Any]:
    url = f"{_local_base(port)}/{DEFAULT_LIBRARY}/collections?limit=100"
    try:
        items = _http_get_json(url)
    except urllib.error.URLError as exc:
        return {
            "success": False,
            "error": f"Zotero local API unavailable: {exc.reason}",
        }
    except (TimeoutError, json.JSONDecodeError) as exc:
        return {"success": False, "error": str(exc)}

    collections: list[dict[str, Any]] = []
    for item in items if isinstance(items, list) else []:
        data = item.get("data", item) if isinstance(item, dict) else {}
        collections.append(
            {
                "key": data.get("key"),
                "name": data.get("name"),
                "parent": data.get("parentCollection"),
            }
        )
    return {"success": True, "backend": "local", "count": len(collections), "collections": collections}


def find_collection_local(name: str, port: int | None = None) -> dict[str, Any]:
    listed = list_zotero_collections_local(port=port)
    if not listed.get("success"):
        return listed
    needle = name.strip().casefold()
    for row in listed.get("collections") or []:
        if str(row.get("name") or "").casefold() == needle:
            return {"success": True, "collection": row}
    for row in listed.get("collections") or []:
        if needle in str(row.get("name") or "").casefold():
            return {"success": True, "collection": row}
    return {
        "success": False,
        "error": f"Zotero collection not found: {name}",
        "collections": listed.get("collections"),
    }


def list_zotero_collection_items_local(
    collection_key: str,
    *,
    limit: int = 100,
    port: int | None = None,
) -> dict[str, Any]:
    params = urllib.parse.urlencode({"limit": str(limit)})
    url = (
        f"{_local_base(port)}/{DEFAULT_LIBRARY}/collections/"
        f"{urllib.parse.quote(collection_key)}/items?{params}"
    )
    try:
        items = _http_get_json(url)
    except urllib.error.URLError as extra:
        return {"success": False, "error": f"Zotero local API unavailable: {extra.reason}"}
    except (TimeoutError, json.JSONDecodeError) as extra:
        return {"success": False, "error": str(extra)}

    skip = {"attachment", "note", "annotation"}
    results = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        row = _normalize_item(item)
        if row.get("item_type") in skip:
            continue
        results.append(row)
    return {
        "success": True,
        "backend": "local",
        "collection_key": collection_key,
        "count": len(results),
        "results": results,
    }
