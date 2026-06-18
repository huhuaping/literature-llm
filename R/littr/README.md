# littr

R interface to the literature-llm `bib_resolver.py` CLI for Quarto/Zotero workflows.

## Installation

From the `literature-llm` repository root:

```r
install.packages("R/littr", repos = NULL, type = "source")
```

Ensure `uv` is on PATH and run `uv sync` in the repo root first.

## Usage

```r
library(littr)

lit_resolve("angrist2015", bib = "causality-analysis.bib")
lit_bib_search("regression discontinuity", bib = "causality-analysis.bib")
lit_list_citekeys(bib = "causality-analysis.bib")
```
