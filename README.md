# Literature LLM

Cursor IDE + Zotero（本地 PDF）+ Quarto project 文献知识工作流工具与文档。

## 仓库角色

1. **Quarto 文档站** — 工作流说明与 MCP 配置文档
2. **MCP 工具库** — `literature-mcp`：citekey → PDF 解析与读取
3. **项目模板** — `templates/quarto-academic-project/` 可复制到学术写作项目

## 快速开始

### MCP 配置

在 `~/.cursor/mcp.json` 添加：

```json
"literature": {
  "command": "uv",
  "args": [
    "--directory",
    "D:/github-follow/literature-llm",
    "run",
    "python",
    "-m",
    "literature_mcp"
  ],
  "env": {
    "LITERATURE_PROJECT_ROOT": "D:/github-follow/causality-guide",
    "LITERATURE_CACHE_DIR": "D:/github-follow/causality-guide/literature/cache",
    "ZOTERO_PDF_BASE": "D:/gdriver/zotero-local",
    "UV_CACHE_DIR": "D:/github-follow/literature-llm/.uv-cache"
  }
}
```

省略 `LITERATURE_BIB_PATH` 时，MCP 自动加载项目 `bib/` 下全部 `.bib` 并跨文件搜索 citekey。

### CLI 测试

```bash
cd D:/github-follow/literature-llm
uv run python bib_resolver.py resolve angrist2015 --bib D:/github-follow/causality-guide/causality-analysis.bib
uv run python -m unittest tests.test_bib_resolver tests.test_multi_bib -v
```

### R 包 littr

```r
Sys.setenv(LITERATURE_LLM_ROOT = "d:/github-follow/literature-llm")
install.packages("R/littr", repos = NULL, type = "source")
library(littr)
lit_resolve("angrist2015", bib = "d:/github-follow/causality-guide/causality-analysis.bib")
```

### Quarto 预览

```bash
quarto preview
```

## 目录结构

```
literature-llm/
├── bib_resolver.py          # Better BibTeX 解析器
├── literature_mcp/          # MCP server
├── tests/                   # 单元测试（含 test_multi_bib.py）
├── R/littr/                 # R 包
├── docs/                    # Quarto 文档
├── templates/               # 学术项目模板
├── AGENTS.md
└── _quarto.yml
```

## 许可证

CC-BY-NC 4.0（文档）；代码 MIT
