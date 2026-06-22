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
| `extract_to_cache` | Extract full PDF to cache JSON |
| `get_cached_content` | Read cached extraction (optional `source_bib` for disambiguation) |

All tools accept optional `bib_path` to target a single bib file.

### 环境变量

| Variable | Required | Description |
|---|---|---|
| `LITERATURE_PROJECT_ROOT` | **Recommended** | Quarto project root; auto-loads all `bib/*.bib` |
| `LITERATURE_CACHE_DIR` | No | Cache dir (defaults to `{project}/literature/cache`) |
| `LITERATURE_BIB_PATH` | No | Lock to a single `.bib` (backward compatible) |
| `LITERATURE_BIB_PATHS` | No | Explicit list of bibs (comma/semicolon-separated) |
| `ZOTERO_PDF_BASE` | No | Optional path prefix for linked-attachment PDF remapping |

When `LITERATURE_PROJECT_ROOT` is set and `LITERATURE_BIB_PATH` is omitted, MCP searches all `bib/*.bib` files. Tool responses include `source_bib` when multiple bibs are active. Duplicate citekeys return `ambiguous: true`.

## Common Commands

```bash
# Install / sync dependencies
uv sync

# Run MCP server (for Cursor mcp.json)
uv run python -m literature_mcp

# CLI: resolve a citekey
uv run python bib_resolver.py resolve angrist2015 --bib D:/path/to/project.bib

# CLI: list citekeys
uv run python bib_resolver.py list --bib D:/path/to/project.bib

# Run tests (includes multi-bib)
uv run python -m unittest tests.test_bib_resolver tests.test_multi_bib -v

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
lit_resolve("angrist2015", bib = "d:/github-follow/causality-guide/causality-analysis.bib")
```

## Language & Style

- Bilingual (Chinese/English) labels in navigation
- Workflow docs in Chinese; code and tool names in English
- Theme: Bootswatch Sandstone + custom SCSS
