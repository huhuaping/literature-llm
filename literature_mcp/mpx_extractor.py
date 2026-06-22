"""Mathpix mpx-cli subprocess wrappers for PDF/MMD conversion."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

from literature_mcp.mpx_auth import ensure_mpx_auth
from literature_mcp.project_config import discover_mpx_command, discover_mpx_timeout


def resolve_mpx_argv(command: str | None = None) -> list[str] | None:
    """Build argv for mpx on Windows (npm .cmd / node cli.js) and Unix."""
    name = (command or discover_mpx_command()).strip()
    candidates = [name]
    if sys.platform == "win32":
        if not name.lower().endswith(".cmd"):
            candidates.insert(0, f"{name}.cmd")

    for candidate in candidates:
        resolved = shutil.which(candidate)
        if not resolved:
            continue
        path = Path(resolved)
        if path.suffix.lower() == ".cmd":
            return [str(path)]
        if path.suffix.lower() in {".exe", ""} or not path.suffix:
            return [str(path)]
        if path.suffix.lower() == ".ps1":
            node = shutil.which("node")
            cli = path.parent / "node_modules" / "@mathpix" / "mpx-cli" / "bin" / "cli.js"
            if node and cli.is_file():
                return [node, str(cli)]
            return [
                "powershell",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(path),
            ]
    return None


def _mpx_available(command: str) -> bool:
    return resolve_mpx_argv(command) is not None


def _resolve_tex_zip_path(destination: Path) -> Path:
    if destination.suffix == ".zip":
        return destination
    if destination.suffix == ".tex":
        return destination.with_name(destination.name + ".zip")
    return destination.with_suffix(destination.suffix + ".zip")


def run_mpx_convert(
    source: Path,
    destination: Path,
    *,
    timeout: int | None = None,
) -> dict[str, Any]:
    """Run `mpx convert source destination` and return structured result."""
    command = discover_mpx_command()
    argv_base = resolve_mpx_argv(command)
    if not argv_base:
        return {
            "success": False,
            "error": (
                f"mpx command not found: {command!r}. "
                "Install @mathpix/mpx-cli or set LITERATURE_MPX_COMMAND."
            ),
        }

    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        env = ensure_mpx_auth()
    except RuntimeError as exc:
        return {"success": False, "error": str(exc)}

    if env.get("MATHPIX_OCR_API_KEY") and not env.get("MATHPIX_OCR_API_PRICING_AGREE"):
        env["MATHPIX_OCR_API_PRICING_AGREE"] = "true"
    if env.get("MATHPIX_SNIP_AUTH_TOKEN") and not env.get("MATHPIX_SNIP_PRICING_AGREE"):
        env["MATHPIX_SNIP_PRICING_AGREE"] = "true"

    proc_env = os.environ.copy()
    proc_env.update(env)

    cmd = [*argv_base, "convert", str(source), str(destination)]
    timeout_secs = timeout or discover_mpx_timeout()
    expected_output = destination
    if destination.suffix == ".tex":
        expected_output = _resolve_tex_zip_path(destination)

    try:
        if sys.platform == "win32":
            completed = subprocess.run(
                cmd,
                timeout=timeout_secs,
                env=proc_env,
                creationflags=subprocess.CREATE_NEW_CONSOLE,
                check=False,
            )
            if completed.returncode != 0:
                return {
                    "success": False,
                    "error": (
                        f"mpx convert exited with code {completed.returncode}. "
                        "Check Mathpix quota or run mpx convert manually for details."
                    ),
                    "returncode": completed.returncode,
                }
        else:
            completed = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout_secs,
                env=proc_env,
                check=False,
            )
            if completed.returncode != 0:
                parts = [
                    part.strip()
                    for part in (completed.stdout, completed.stderr)
                    if part and part.strip()
                ]
                detail = "\n".join(parts)
                return {
                    "success": False,
                    "error": detail or f"mpx convert exited with code {completed.returncode}",
                    "returncode": completed.returncode,
                }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error": (
                f"mpx convert timed out after {timeout_secs}s. "
                "Increase LITERATURE_MPX_TIMEOUT for large PDFs."
            ),
        }
    except OSError as exc:
        return {"success": False, "error": f"Failed to run mpx: {exc}"}

    if not expected_output.is_file():
        return {
            "success": False,
            "error": f"mpx finished but output not found: {expected_output}",
        }

    if expected_output.suffix == ".zip" and not zipfile.is_zipfile(expected_output):
        raw = expected_output.read_bytes()[:200]
        return {
            "success": False,
            "error": f"mpx output is not a valid zip file: {expected_output} ({raw!r})",
        }

    return {"success": True, "command": cmd, "output_path": str(expected_output.resolve())}


def extract_mmd(pdf_path: str | Path, work_dir: Path, stem: str) -> dict[str, Any]:
    """Convert PDF to Mathpix Markdown via mpx (consumes Snip OCR quota)."""
    pdf = Path(pdf_path)
    mmd_path = work_dir / f"{stem}.mmd"
    result = run_mpx_convert(pdf, mmd_path)
    if not result.get("success"):
        return result

    if not mmd_path.is_file() or mmd_path.stat().st_size == 0:
        return {
            "success": False,
            "error": f"mpx finished but MMD output missing or empty: {mmd_path}",
        }

    mmd_text = mmd_path.read_text(encoding="utf-8")
    return {
        "success": True,
        "extraction_method": "mpx",
        "extraction_backend": "mathpix-mpx-cli",
        "content_mmd_path": str(mmd_path.resolve()),
        "content_mmd": mmd_text,
    }


def unpack_tex_zip(tex_zip: Path, tex_out: Path) -> dict[str, Any]:
    """Extract the main .tex from mpx tex.zip; remove the zip afterward."""
    if not zipfile.is_zipfile(tex_zip):
        return {
            "success": False,
            "error": f"Not a valid zip archive: {tex_zip}",
        }

    with zipfile.ZipFile(tex_zip) as archive:
        tex_members = [
            name
            for name in archive.namelist()
            if name.endswith(".tex") and not name.endswith("/")
        ]
        if not tex_members:
            return {"success": False, "error": f"No .tex file inside {tex_zip}"}
        main_member = max(tex_members, key=lambda name: archive.getinfo(name).file_size)
        tex_bytes = archive.read(main_member)

    tex_out.parent.mkdir(parents=True, exist_ok=True)
    tex_out.write_bytes(tex_bytes)
    tex_zip.unlink(missing_ok=True)
    return {
        "success": True,
        "content_tex_path": str(tex_out.resolve()),
        "tex_bytes": len(tex_bytes),
    }


def _cleanup_tex_artifacts(work_dir: Path, stem: str) -> None:
    """Remove transient mpx tex zip and nested extract folders."""
    zip_path = work_dir / f"{stem}.tex.zip"
    zip_path.unlink(missing_ok=True)
    nested = work_dir / f"{stem}.tex"
    if nested.is_dir():
        shutil.rmtree(nested, ignore_errors=True)
    chunk_mmd = work_dir / f"{stem}.mmd"
    chunk_mmd.unlink(missing_ok=True)


def sanitize_mmd_for_tex_export(text: str) -> str:
    """Fix common Mathpix MMD artifacts that break mpx mmd→tex export."""
    replacements = (
        (r"\right]\right.", r"\right)\right]"),
        (
            r"\operatorname{Pr}\left[D_{i}\right. & \left.=1 \mid Z_{i, 2}=1\right]",
            r"\operatorname{Pr}\left[D_{i}=1 \mid Z_{i, 2}=1\right]",
        ),
        (r"\mid Z_{i, 2}=\right. & 1]", r"\mid Z_{i, 2}=1\right]"),
    )
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def _extract_tex_body(tex: str) -> str:
    begin = "\\begin{document}"
    end = "\\end{document}"
    start = tex.find(begin)
    if start < 0:
        return tex.strip()
    content_start = tex.find("\n", start)
    content_start = content_start + 1 if content_start >= 0 else start + len(begin)
    stop = tex.find(end, content_start)
    if stop < 0:
        return tex[content_start:].strip()
    return tex[content_start:stop].strip()


def _extract_tex_preamble(tex: str) -> str:
    begin = "\\begin{document}"
    start = tex.find(begin)
    if start < 0:
        return ""
    return tex[:start].rstrip() + "\n"


def _merge_tex_fragments(fragments: list[str]) -> str:
    if not fragments:
        return ""
    if len(fragments) == 1:
        return fragments[0]
    preamble = _extract_tex_preamble(fragments[0])
    bodies = [_extract_tex_body(fragment) for fragment in fragments]
    body = "\n\n".join(part for part in bodies if part)
    return f"{preamble}\\begin{{document}}\n{body}\n\\end{{document}}\n"


def _convert_mmd_text_to_tex(
    text: str,
    work_dir: Path,
    tag: str,
) -> dict[str, Any]:
    """Convert one MMD text blob to LaTeX source via mpx."""
    chunk_mmd = work_dir / f"{tag}.mmd"
    chunk_mmd.write_text(text, encoding="utf-8")
    tex_base = work_dir / f"{tag}_export.tex"
    _cleanup_tex_artifacts(work_dir, f"{tag}_export")

    result = run_mpx_convert(chunk_mmd, tex_base)
    if not result.get("success"):
        _cleanup_tex_artifacts(work_dir, f"{tag}_export")
        chunk_mmd.unlink(missing_ok=True)
        return result

    tex_zip = _resolve_tex_zip_path(tex_base)
    tex_out = work_dir / f"{tag}.tex"
    unpack_result = unpack_tex_zip(tex_zip, tex_out)
    _cleanup_tex_artifacts(work_dir, f"{tag}_export")
    chunk_mmd.unlink(missing_ok=True)
    if not unpack_result.get("success"):
        tex_out.unlink(missing_ok=True)
        return unpack_result

    tex_text = tex_out.read_text(encoding="utf-8", errors="replace")
    tex_out.unlink(missing_ok=True)
    return {"success": True, "tex": tex_text, "tex_bytes": len(tex_text.encode("utf-8"))}


def _convert_mmd_lines_recursive(
    lines: list[str],
    work_dir: Path,
    tag: str,
) -> dict[str, Any]:
    """Convert MMD lines to TeX, splitting recursively when mpx fails on large inputs."""
    if not lines:
        return {"success": True, "fragments": []}

    text = "\n".join(lines)
    direct = _convert_mmd_text_to_tex(text, work_dir, tag)
    if direct.get("success"):
        return {"success": True, "fragments": [direct["tex"]]}

    if len(lines) <= 1:
        return {
            "success": False,
            "error": direct.get("error") or "mpx failed to convert a single-line MMD chunk",
        }

    mid = len(lines) // 2
    left = _convert_mmd_lines_recursive(lines[:mid], work_dir, f"{tag}a")
    if not left.get("success"):
        return left
    right = _convert_mmd_lines_recursive(lines[mid:], work_dir, f"{tag}b")
    if not right.get("success"):
        return right
    return {
        "success": True,
        "fragments": left["fragments"] + right["fragments"],
    }


def convert_mmd_to_tex(mmd_path: str | Path, work_dir: Path, stem: str) -> dict[str, Any]:
    """Convert cached MMD to a flat .tex file (local export; no OCR quota)."""
    mmd = Path(mmd_path)
    if not mmd.is_file():
        return {"success": False, "error": f"MMD file not found: {mmd}"}

    tex_out = work_dir / f"{stem}.tex"
    sanitized = sanitize_mmd_for_tex_export(mmd.read_text(encoding="utf-8"))
    export_tag = hashlib.sha1(stem.encode("utf-8")).hexdigest()[:12]

    direct = _convert_mmd_text_to_tex(sanitized, work_dir, export_tag)
    if direct.get("success"):
        merged = direct["tex"]
        tex_conversion = "mmd_export"
    else:
        lines = sanitized.splitlines()
        chunked = _convert_mmd_lines_recursive(lines, work_dir, f"{export_tag}_chunk")
        if not chunked.get("success"):
            return {
                "success": False,
                "error": chunked.get("error") or direct.get("error"),
            }
        merged = _merge_tex_fragments(chunked["fragments"])
        tex_conversion = "mmd_export_chunked"

    tex_out.parent.mkdir(parents=True, exist_ok=True)
    tex_out.write_text(merged, encoding="utf-8")
    return {
        "success": True,
        "tex_conversion": tex_conversion,
        "content_tex_path": str(tex_out.resolve()),
        "tex_bytes": len(merged.encode("utf-8")),
    }


def extract_via_mpx(pdf_path: str | Path, work_dir: Path, stem: str) -> dict[str, Any]:
    """PDF → MMD only (tex is produced via convert_mmd_to_tex)."""
    return extract_mmd(pdf_path, work_dir, stem)
