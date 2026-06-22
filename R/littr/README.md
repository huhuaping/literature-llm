# littr

R interface to the literature-llm `bib_resolver.py` CLI for Quarto/Zotero workflows.

## Installation

From the `literature-llm` repository root:

```r
install.packages("R/littr", repos = NULL, type = "source")
```

Ensure `uv` is on PATH and run `uv sync` in the repo root first.

## Usage

`littr` wraps the single-bib CLI. For multi-bib projects, prefer **Literature MCP** (auto-loads all `bib/*.bib` via `LITERATURE_PROJECT_ROOT`).

```r
library(littr)

lit_resolve("angrist2015", bib = "bib/main.bib")
lit_bib_search("regression discontinuity", bib = "bib/main.bib")
lit_list_citekeys(bib = "bib/main.bib")
```
