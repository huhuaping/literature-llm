"""Mathpix Snip authentication — global ~/.mpx/config shared across projects."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MPX_CONFIG_DIR = Path.home() / ".mpx"
MPX_CONFIG_FILE = MPX_CONFIG_DIR / "config"
LOGIN_URL = "https://api.mathpix.com/v1/user/login"


def parse_dotenv(text: str) -> dict[str, str]:
    """Parse KEY=VALUE lines (minimal dotenv, no variable expansion)."""
    env: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        value = value.replace("\\n", "\n")
        env[key] = value
    return env


def load_dotenv_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    return parse_dotenv(path.read_text(encoding="utf-8"))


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


def literature_llm_root() -> Path | None:
    """Return the literature-llm tool repo root (for one-time .Renviron sync)."""
    env_root = os.environ.get("LITERATURE_LLM_ROOT", "").strip()
    if env_root:
        path = Path(env_root)
        if path.is_dir():
            return path
    module_root = Path(__file__).resolve().parent.parent
    if (module_root / "literature_mcp").is_dir():
        return module_root
    return None


def load_mpx_env() -> dict[str, str]:
    """Merge os.environ, optional project .Renviron, then global ~/.mpx/config (wins)."""
    merged = dict(os.environ)
    project_root = discover_project_root()
    if project_root is not None:
        merged.update(load_dotenv_file(project_root / ".Renviron"))
    merged.update(load_dotenv_file(MPX_CONFIG_FILE))
    return merged


def _write_mpx_config(values: dict[str, str]) -> None:
    MPX_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    lines = []
    for key, value in values.items():
        escaped = value.replace("\n", "\\n")
        lines.append(f"{key}={escaped}")
    MPX_CONFIG_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def snip_login(email: str, password: str) -> str:
    """POST to Mathpix Snip login; return auth token."""
    payload = json.dumps({"email": email, "password": password}).encode("utf-8")
    request = urllib.request.Request(
        LOGIN_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "literature-llm mpx_auth",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            errors = json.loads(detail).get("errors", [])
            if errors:
                message = errors[0].get("message") or str(errors[0])
            else:
                message = detail
        except json.JSONDecodeError:
            message = detail or str(exc)
        raise RuntimeError(f"Mathpix login failed: {message}") from exc

    token = body.get("token")
    if not token:
        raise RuntimeError("Mathpix login response missing token")
    return str(token)


def sync_token_from_renviron(project_root: Path | None = None) -> dict[str, Any]:
    """Login with .Renviron credentials and write global ~/.mpx/config."""
    root = project_root or literature_llm_root() or discover_project_root()
    env = dict(os.environ)
    if root is not None:
        env.update(load_dotenv_file(root / ".Renviron"))

    email = env.get("MATHPIX_SNIP_EMAIL", "").strip()
    password = env.get("MATHPIX_SNIP_PASSWORD", "").strip()
    if not email or not password:
        return {
            "success": False,
            "error": (
                "Set MATHPIX_SNIP_EMAIL and MATHPIX_SNIP_PASSWORD in "
                f"{root / '.Renviron' if root else 'literature-llm/.Renviron'} "
                "(one-time setup), or run `mpx login`."
            ),
        }

    token = snip_login(email, password)
    config_values = {
        "MATHPIX_SNIP_AUTH_TOKEN": token,
        "MATHPIX_SNIP_PRICING_AGREE": "true",
    }
    api_key = env.get("MATHPIX_OCR_API_KEY", "").strip()
    if api_key:
        config_values["MATHPIX_OCR_API_KEY"] = api_key
        agree = env.get("MATHPIX_OCR_API_PRICING_AGREE", "").strip()
        if agree:
            config_values["MATHPIX_OCR_API_PRICING_AGREE"] = agree

    existing = load_dotenv_file(MPX_CONFIG_FILE)
    existing.update(config_values)
    _write_mpx_config(existing)

    return {
        "success": True,
        "config_path": str(MPX_CONFIG_FILE),
    }


def has_mpx_auth(env: dict[str, str] | None = None) -> bool:
    merged = load_mpx_env() if env is None else env
    if merged.get("MATHPIX_OCR_API_KEY", "").strip():
        return True
    if merged.get("MATHPIX_SNIP_AUTH_TOKEN", "").strip():
        return True
    return False


def check_mpx_auth_status() -> dict[str, Any]:
    """Report Mathpix auth for MCP diagnostics (global token, not per-project)."""
    global_config = load_dotenv_file(MPX_CONFIG_FILE)
    configured = has_mpx_auth({**os.environ, **global_config})
    llm_root = literature_llm_root()
    return {
        "success": configured,
        "configured": configured,
        "config_path": str(MPX_CONFIG_FILE),
        "config_exists": MPX_CONFIG_FILE.is_file(),
        "has_snip_token": bool(global_config.get("MATHPIX_SNIP_AUTH_TOKEN")),
        "has_ocr_api_key": bool(global_config.get("MATHPIX_OCR_API_KEY")),
        "literature_llm_root": str(llm_root) if llm_root else None,
        "mpx_cli_hint": (
            "One-time setup: `mpx login` OR "
            "`uv run python -m literature_mcp.mpx_auth sync` from literature-llm. "
            "Token in ~/.mpx/config is shared by all Quarto projects."
        ),
        "error": None if configured else (
            f"No Mathpix credentials in {MPX_CONFIG_FILE}. "
            "Run one-time setup (mpx login or mpx_auth sync)."
        ),
    }


def ensure_mpx_auth(project_root: Path | None = None) -> dict[str, str]:
    """Return env for mpx subprocess using global ~/.mpx/config."""
    global_config = load_dotenv_file(MPX_CONFIG_FILE)
    if has_mpx_auth({**os.environ, **global_config}):
        env = load_mpx_env()
        if env.get("MATHPIX_SNIP_AUTH_TOKEN") and not env.get("MATHPIX_SNIP_PRICING_AGREE"):
            env["MATHPIX_SNIP_PRICING_AGREE"] = global_config.get(
                "MATHPIX_SNIP_PRICING_AGREE", "true"
            )
        return env

    sync_root = project_root or literature_llm_root()
    if sync_root is not None:
        renviron = sync_root / ".Renviron"
        if renviron.is_file():
            result = sync_token_from_renviron(sync_root)
            if result.get("success"):
                return load_mpx_env()

    status = check_mpx_auth_status()
    raise RuntimeError(status.get("error") or "Mathpix authentication failed")


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if not args or args[0] in {"sync", "login"}:
        result = sync_token_from_renviron()
        if result.get("success"):
            print(f"Saved Mathpix token to: {result['config_path']}")
            return 0
        print(result.get("error", "Unknown error"), file=sys.stderr)
        return 1
    if args[0] == "status":
        print(json.dumps(check_mpx_auth_status(), indent=2, ensure_ascii=False))
        return 0
    print("Usage: python -m literature_mcp.mpx_auth [sync|status]", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
