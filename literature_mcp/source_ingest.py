"""Ingest HTML / arXiv TeX attachments and draft Quarto notes from cache."""

from __future__ import annotations

import json
import re
from datetime import date
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from bib_resolver import resolve_attachments
from literature_mcp.project_config import cache_paths, discover_cache_dir


class _HTMLTextParser(HTMLParser):
    _SKIP = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._SKIP:
            self._skip += 1
            return
        if tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "blockquote"}:
            self.parts.append("\n")
        if tag in {"h1", "h2", "h3", "h4"}:
            self.parts.append("#" * int(tag[1]) + " ")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._SKIP and self._skip:
            self._skip -= 1
            return
        if tag in {"p", "div", "li", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        text = unescape(data)
        if text.strip():
            self.parts.append(text)


def html_to_markdown(html: str) -> str:
    parser = _HTMLTextParser()
    parser.feed(html)
    text = "".join(parser.parts)
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip() + "\n"


def _yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def draft_note_markdown(
    *,
    citekey: str,
    fields: dict[str, Any],
    target_id: str | None = None,
    source_bib: str | None = None,
    zotero_item_key: str | None = None,
    status: str = "draft",
    extraction_method: str | None = None,
) -> str:
    title = str(fields.get("title") or citekey).replace("{", "").replace("}", "")
    doi = fields.get("doi")
    keywords = fields.get("keywords")
    description = fields.get("abstract") or fields.get("annote") or title
    if isinstance(description, str):
        description = re.sub(r"\s+", " ", description).strip()[:180]
    lines = [
        "---",
        f"title: {_yaml_quote(title)}",
        f'date: "{date.today().isoformat()}"',
        f"description: {_yaml_quote(str(description or title))}",
        f"citekey: {citekey}",
    ]
    if isinstance(doi, str) and doi.strip():
        lines.append(f'doi: "{doi.strip()}"')
    if source_bib:
        lines.append(f"source_bib: {_yaml_quote(str(source_bib))}")
    if zotero_item_key:
        lines.append(f"zotero_item_key: {zotero_item_key}")
    if target_id:
        lines.append(f"delivery_target: {target_id}")
    if isinstance(keywords, str) and keywords.strip():
        lines.append(f"keywords: {_yaml_quote(keywords.strip())}")
    lines.append(f"status: {status}")
    if extraction_method:
        lines.append(f"extraction_method: {extraction_method}")
    lines.extend(
        [
            "---",
            "",
            "## 核心问题",
            "",
            "（待填）",
            "",
            "## 主要贡献",
            "",
            "（待填）",
            "",
            "## 方法要点",
            "",
            "（待填）",
            "",
            "## 数据来源",
            "",
            "| 来源 | 路径 / 工具 |",
            "|------|-------------|",
            f"| citekey | `{citekey}` |",
        ]
    )
    if source_bib:
        lines.append(f"| 项目 bib | `{source_bib}` |")
    if target_id:
        lines.append(f"| 递送目标 | `{target_id}` |")
    lines.extend(
        [
            "",
            "## 阅读笔记",
            "",
            "Agent：在 cache / 附件全文基础上填写本节；不要把 OCR 全文整篇粘贴进笔记。",
            "",
        ]
    )
    return "\n".join(lines)


def ingest_source(
    *,
    citekey: str,
    fields: dict[str, Any],
    source_bib: str | None = None,
    pdf_base: str | None = None,
    cache_dir: Path | None = None,
) -> dict[str, Any]:
    """Prefer arXiv/source .tex, then HTML snapshot; PDF OCR is a separate step."""
    attachments = resolve_attachments(fields.get("file"), base_prefix=pdf_base)
    work_dir = cache_dir or discover_cache_dir()
    work_dir.mkdir(parents=True, exist_ok=True)
    paths = cache_paths(work_dir, citekey, source_bib)
    result: dict[str, Any] = {
        "success": False,
        "citekey": citekey,
        "source_bib": source_bib,
        "attachments": attachments,
        "preferred": None,
        "extraction_method": None,
    }

    tex_path = attachments.get("tex")
    if tex_path and Path(tex_path).is_file():
        text = Path(tex_path).read_text(encoding="utf-8", errors="replace")
        paths["src_tex"].write_text(text, encoding="utf-8")
        result.update(
            {
                "success": True,
                "preferred": "tex",
                "extraction_method": "tex_source",
                "source_path": tex_path,
                "content_src_tex_path": str(paths["src_tex"]),
                "content_src_tex": text,
            }
        )
        _merge_cache_index(paths["json"], citekey, source_bib, fields, result)
        return result

    html_path = attachments.get("html")
    if html_path and Path(html_path).is_file():
        raw = Path(html_path).read_text(encoding="utf-8", errors="replace")
        markdown = html_to_markdown(raw)
        paths["html_md"].write_text(markdown, encoding="utf-8")
        result.update(
            {
                "success": True,
                "preferred": "html",
                "extraction_method": "html",
                "source_path": html_path,
                "content_html_md_path": str(paths["html_md"]),
                "content_html_md": markdown,
            }
        )
        _merge_cache_index(paths["json"], citekey, source_bib, fields, result)
        return result

    pdf_path = attachments.get("pdf")
    result.update(
        {
            "error": (
                "No local .tex or .html attachment found. "
                "Run extract_to_cache for the PDF."
            ),
            "preferred": "pdf" if pdf_path else None,
            "next_step": "extract_to_cache" if pdf_path else None,
            "pdf_path": pdf_path,
            "pdf_exists": bool(pdf_path and Path(pdf_path).is_file()),
        }
    )
    return result


def _merge_cache_index(
    cache_file: Path,
    citekey: str,
    source_bib: str | None,
    fields: dict[str, Any],
    ingest_result: dict[str, Any],
) -> None:
    existing: dict[str, Any] = {}
    if cache_file.is_file():
        existing = json.loads(cache_file.read_text(encoding="utf-8"))
    payload = {
        **existing,
        "citekey": citekey,
        "source_bib": source_bib,
        "fields": fields or existing.get("fields") or {},
        "extraction_method": ingest_result.get("extraction_method")
        or existing.get("extraction_method"),
        "content_src_tex_path": ingest_result.get("content_src_tex_path")
        or existing.get("content_src_tex_path"),
        "content_html_md_path": ingest_result.get("content_html_md_path")
        or existing.get("content_html_md_path"),
        "ingest_preferred": ingest_result.get("preferred"),
    }
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    ingest_result["cache_path"] = str(cache_file)


def draft_note_from_cache(
    *,
    citekey: str,
    dest: Path,
    fields: dict[str, Any],
    target_id: str | None = None,
    source_bib: str | None = None,
    zotero_item_key: str | None = None,
    cache_payload: dict[str, Any] | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    if dest.is_file() and not overwrite:
        return {
            "success": True,
            "citekey": citekey,
            "note_path": str(dest),
            "already_present": True,
            "hint": "Pass overwrite=true to regenerate the draft skeleton.",
        }
    method = None
    if cache_payload:
        method = cache_payload.get("extraction_method") or cache_payload.get(
            "ingest_preferred"
        )
    markdown = draft_note_markdown(
        citekey=citekey,
        fields=fields,
        target_id=target_id,
        source_bib=source_bib,
        zotero_item_key=zotero_item_key,
        extraction_method=str(method) if method else None,
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(markdown, encoding="utf-8")
    return {
        "success": True,
        "citekey": citekey,
        "note_path": str(dest),
        "already_present": False,
        "status": "draft",
        "target": target_id,
        "extraction_method": method,
    }
