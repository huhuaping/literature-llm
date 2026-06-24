# littr

R interface to the literature-llm `bib_resolver.py` CLI and PDF reader for Quarto/Zotero workflows.

## Installation

From the `literature-llm` repository root:

```r
Sys.setenv(LITERATURE_LLM_ROOT = "d:/github-follow/literature-llm")  # optional hint
install.packages("R/littr", repos = NULL, type = "source")
```

Ensure `uv` is on PATH and run `uv sync` in the repo root first.

## Usage

`littr` wraps the single-bib CLI. For multi-bib projects, prefer **Literature MCP** (auto-loads all `bib/*.bib` via `LITERATURE_PROJECT_ROOT`).

```r
library(littr)

lit_resolve("mogstad2021a", bib = "bib/literature-test.bib")
lit_bib_search("2SLS monotonicity", bib = "bib/literature-test.bib")
lit_list_citekeys(bib = "bib/literature-test.bib")
lit_read_pdf("mogstad2021a", bib = "bib/literature-test.bib", pages = c(1, 2, 3))
```

## Mathpix token sync (optional)

Repo root `R/mpx_auth.R` provides `mpx_sync_token()` to copy credentials from `.Renviron` into `~/.mpx/config` (same as `uv run python -m literature_mcp.mpx_auth sync`).
