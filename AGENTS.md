# Literature LLM — Project Memory

## Project Overview

A **Quarto Website** documenting the Cursor + Zotero + Quarto literature workflow, plus a Python **MCP server** for citekey → PDF resolution and reading.

**Repository**: literature-llm  
**Local path**: `d:/github-follow/literature-llm`  
**R Project file**: `literature-llm.Rproj`

## Site Structure

```
literature-llm/
├── _quarto.yml              # Main Quarto config
├── literature-llm.Rproj     # R Project file
├── index.qmd                # Home page
├── nav-workflow.qmd         # Workflow section landing page
├── nav-mcp.qmd              # MCP section landing page
├── nav-templates.qmd        # Templates section landing page
├── bib_resolver.py          # Better BibTeX .bib parser (CLI + library)
├── literature_mcp/          # FastMCP server package
│   ├── server.py
│   ├── project_config.py
│   ├── pdf_reader.py
│   ├── mpx_extractor.py
│   ├── mpx_auth.py
│   ├── pdf_extract.py
│   ├── zotero_bridge.py
│   ├── __init__.py
│   └── __main__.py
├── docs/
│   ├── workflow/            # Workflow documentation
│   └── mcp-setup/           # MCP configuration docs
├── templates/
│   └── quarto-academic-project/  # Copyable academic project scaffold
├── bib/                     # Placeholder for local bib exports
├── literature/
│   ├── notes/               # Agent-generated structured notes
│   └── cache/               # Cached PDF extractions
├── lua/
│   ├── newtablink.lua
│   └── linebreak.lua
├── scss/
│   ├── _variables.scss
│   └── styles.css
└── mycss/
    └── style.css
```

## Navigation Structure

| Navbar entry | Sidebar ID | Landing page | Sub-sections |
|---|---|---|---|
| 工作流\|Workflow | `workflow` | `nav-workflow.qmd` | 文档\|Docs → `docs/workflow/` |
| MCP 工具\|MCP | `mcp` | `nav-mcp.qmd` | 配置\|Setup → `docs/mcp-setup/` |
| 模板\|Templates | `templates` | `nav-templates.qmd` | — |

## MCP Server

**Package**: `literature_mcp`  
**Run**: `uv run python -m literature_mcp`

### Tools

| Tool | Purpose |
|---|---|
| `resolve_citekey` | citekey → metadata + local PDF path (+ `source_bib`) |
| `read_literature` | citekey → PDF text (optional page list) |
| `search_bib` | Search across all project bibs by title/author/keywords |
| `list_project_references` | List all citekeys with source bib; reports `ambiguous_count` |
| `extract_to_cache` | PDF→MMD (OCR) + MMD→flat `.tex` (local); PyPDF2 fallback |
| `convert_cached_to_tex` | Cached `.mmd` → flat `.tex` only (no extra OCR) |
| `check_mpx_auth` | Verify global Mathpix credentials in `~/.mpx/config` |
| `get_cached_content` | Read cached extraction (optional `source_bib` for disambiguation) |
| `bridge_citekey_to_zotero` | Map citekey → Zotero `itemKey` (local API first, Cloud fallback) |
| `compare_with_zotero_library` | Cross-reference Zotero search hits with project bib |

All tools accept optional `bib_path` to target a single bib file.

### Zoteus MCP (optional, separate server in `~/.cursor/mcp.json`)

Dual MCP for semantic search, Zotero highlights, and Cloud note writeback. See `docs/workflow/dual-mcp.qmd` and `docs/mcp-setup/zoteus.qmd`.

| Variable | Required | Description |
|---|---|---|
| `ZOTERO_API_KEY` | For zoteus write; **recommended on literature too** | Cloud API key for note writeback and bridge Cloud fallback; **not in git** |

### 环境变量

| Variable | Required | Description |
|---|---|---|
| `LITERATURE_PROJECT_ROOT` | **Recommended** | Quarto project root; auto-loads all `bib/*.bib` |
| `LITERATURE_CACHE_DIR` | No | Cache dir (defaults to `{project}/literature/cache`) |
| `LITERATURE_BIB_PATH` | No | Lock to a single `.bib` (backward compatible) |
| `LITERATURE_BIB_PATHS` | No | Explicit list of bibs (comma/semicolon-separated) |
| `ZOTERO_PDF_BASE` | No | Optional path prefix for linked-attachment PDF remapping |
| `LITERATURE_PDF_BACKEND` | No | `auto` / `mpx` / `pypdf2` (default `auto`) |
| `LITERATURE_MPX_COMMAND` | No | Path to `mpx` CLI (default `mpx`) |
| `LITERATURE_MPX_TIMEOUT` | No | mpx subprocess timeout seconds (default `600`) |
| `ZOTERO_API_KEY` | No | Optional on **literature** server: enables `bridge_citekey_to_zotero` / `compare_with_zotero_library` Cloud fallback when desktop API is off |

When `LITERATURE_PROJECT_ROOT` is set and `LITERATURE_BIB_PATH` is omitted, MCP searches all `bib/*.bib` files. Tool responses include `source_bib` when multiple bibs are active. Duplicate citekeys return `ambiguous: true`.

**Zoteus-only env** (separate `zoteus` server block): `ZOTEUS_LOCAL`, `ZOTEUS_EMBEDDINGS`, `ZOTEUS_READ_ONLY` — see `docs/mcp-setup/zoteus.qmd`.

### PDF full-text extraction

- **Primary**: Mathpix `mpx convert pdf→mmd` (consumes Snip OCR quota)
- **TeX**: `mpx convert mmd→tex` locally, unzip to flat `.tex` (no OCR quota)
- **Fallback**: PyPDF2 page text (`literature_mcp/pdf_reader.py`)
- **Auth**: one-time `mpx login` or `mpx_auth sync` → `~/.mpx/config` (shared across projects); `check_mpx_auth`
- **Workflow**: `extract_to_cache` → `get_cached_content`; partial pages → `read_literature(pages=[...])` (PyPDF2)
- **Cache**: `{project}/literature/cache/` — `{citekey}-literature.{json,mmd,tex}`
- **Test bib**: `bib/literature-test.bib` (`card1993`, `mogstad2021a`, `wanghaiyan2020`)
- **Docs**: `docs/mcp-setup/pdf-extraction.qmd`
- **Ops**: `docs/workflow/risks-and-ops.qmd`

## Common Commands

```bash
# Install / sync dependencies
uv sync

# Run MCP server (for Cursor mcp.json)
uv run python -m literature_mcp

# CLI: resolve a citekey (test bib)
uv run python bib_resolver.py resolve mogstad2021a --bib bib/literature-test.bib

# Run all unit tests (7 modules)
powershell -File scripts/run-tests.ps1
# or: uv run python -m unittest discover -s tests -v

# Sync Mathpix token from .Renviron (one-time)
uv run python -m literature_mcp.mpx_auth sync

# Check global Mathpix auth
uv run python -m literature_mcp.mpx_auth status

# Quarto preview
quarto preview
```

## Adding Documentation

Drop `.qmd` files into `docs/workflow/` or `docs/mcp-setup/` — they appear automatically in the sidebar via `_quarto.yml` `auto` listing.

## R 包 littr

`R/littr/` 提供 R 侧接口，封装 `bib_resolver.py`：

```r
Sys.setenv(LITERATURE_LLM_ROOT = "d:/github-follow/literature-llm")
install.packages("R/littr", repos = NULL, type = "source")
library(littr)
lit_resolve("mogstad2021a", bib = "bib/literature-test.bib")
```

## Language & Style

- Bilingual (Chinese/English) labels in navigation
- Workflow docs in Chinese; code and tool names in English
- Theme: Bootswatch Sandstone + custom SCSS
