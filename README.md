# Literature LLM

Cursor IDE + Zotero（本地 PDF）+ Quarto 文献工作流：**literature MCP**（citekey → PDF/cache）+ 可选 **Zoteus MCP**（语义搜索、Zotero 双写）。

## 仓库角色

1. **Quarto 文档站** — 工作流、MCP 配置、风险与运维
2. **literature MCP** — 10 个工具：bib 解析、PDF/cache、Zotero 桥接
3. **项目模板** — `templates/quarto-academic-project/`

## 快速开始

### MCP 配置（`~/.cursor/mcp.json`）

**本仓库试点**（literature + zoteus）：

```json
"literature": {
  "command": "uv",
  "args": ["--directory", "D:/github-follow/literature-llm", "run", "python", "-m", "literature_mcp"],
  "env": {
    "LITERATURE_PROJECT_ROOT": "D:/github-follow/literature-llm",
    "LITERATURE_CACHE_DIR": "D:/github-follow/literature-llm/literature/cache",
    "UV_CACHE_DIR": "D:/github-follow/literature-llm/.uv-cache",
    "ZOTERO_API_KEY": "<optional; for bridge_citekey_to_zotero Cloud fallback>"
  }
},
"zoteus": {
  "command": "npx",
  "args": ["-y", "@oscardvs/zoteus"],
  "env": {
    "ZOTEUS_LOCAL": "auto",
    "ZOTEUS_EMBEDDINGS": "local",
    "ZOTERO_API_KEY": "<your key; not in git>",
    "ZOTEUS_READ_ONLY": "false"
  }
}
```

省略 `LITERATURE_BIB_PATH` 时自动加载 `bib/*.bib`。详见 [MCP 配置](docs/mcp-setup/configuration.qmd) 与 [双 MCP 工作流](docs/workflow/dual-mcp.qmd)。

### literature MCP 工具（10）

| 工具 | 说明 |
|------|------|
| `resolve_citekey` | citekey → 元数据 + PDF 路径 |
| `read_literature` / `get_cached_content` | PDF 正文（cache 优先） |
| `extract_to_cache` / `convert_cached_to_tex` | mpx OCR + TeX 侧车 |
| `search_bib` / `list_project_references` | 项目 bib 搜索 |
| `check_mpx_auth` | Mathpix 全局凭证 |
| `bridge_citekey_to_zotero` | citekey → Zotero itemKey |
| `compare_with_zotero_library` | Zotero 命中 ↔ 项目 bib |

### 测试与 CLI

```bash
cd D:/github-follow/literature-llm
# 全量单元测试（Windows）
powershell -File scripts/run-tests.ps1

# 解析 test bib 中的 citekey
uv run python bib_resolver.py resolve mogstad2021a --bib bib/literature-test.bib

# 或使用 pyproject 注册的 CLI
uv run literature-resolve resolve mogstad2021a --bib bib/literature-test.bib
```

测试夹具：`bib/literature-test.bib`（`card1993`, `mogstad2021a`, `wanghaiyan2020`）。

### R 包 littr

```r
Sys.setenv(LITERATURE_LLM_ROOT = "d:/github-follow/literature-llm")
install.packages("R/littr", repos = NULL, type = "source")
library(littr)
lit_resolve("mogstad2021a", bib = "bib/literature-test.bib")
```

### Quarto 预览

```bash
quarto preview
```

## 目录结构

```
literature-llm/
├── bib_resolver.py
├── literature_mcp/          # MCP server（含 zotero_bridge.py）
├── tests/                   # 7 个测试模块
├── scripts/run-tests.ps1    # 一键测试
├── R/littr/
├── docs/                    # Quarto 文档（含 risks-and-ops.qmd）
├── literature/
│   ├── cache/               # gitignore
│   └── notes/               # Agent 笔记
├── templates/
├── AGENTS.md
└── _quarto.yml
```

## 风险与运维

见 [docs/workflow/risks-and-ops.qmd](docs/workflow/risks-and-ops.qmd)（凭证、双 MCP、Zotero PDF 索引、Windows 路径等）。

## 许可证

文档 CC-BY-NC 4.0；代码 MIT
