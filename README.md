# Literature LLM

Cursor IDE + Zotero（本地 PDF）+ Quarto 文献**工厂**：citekey → PDF/cache/HTML/TeX，按主题把 `.qmd` 笔记递送到科研项目，并用 Zoteus 回写短评。

## 仓库角色

1. **Quarto 文档站** — 工作流、MCP 配置、风险与运维
2. **literature MCP** — bib 解析、PDF/cache、HTML/TeX ingest、递送路由、Zotero 桥接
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

省略 `LITERATURE_BIB_PATH` 时自动加载工厂 `bib/*.bib`。科研项目登记在 `literature/targets.yml`。详见 [MCP 配置](docs/mcp-setup/configuration.qmd)、[工厂递送](docs/workflow/factory-delivery.qmd) 与 [双 MCP 工作流](docs/workflow/dual-mcp.qmd)。

### literature MCP 工具

| 工具 | 说明 |
|------|------|
| `resolve_citekey` | citekey → 元数据 + PDF/HTML/TeX 路径（可选 `target`） |
| `read_literature` / `get_cached_content` | PDF 正文（cache 优先） |
| `extract_to_cache` / `convert_cached_to_tex` | mpx OCR + TeX 侧车 |
| `ingest_source` / `draft_note_from_cache` | HTML/TeX ingest；目标项目 `.qmd` 骨架 |
| `search_bib` / `list_project_references` | 项目 bib 搜索 |
| `list_delivery_targets` / `deliver_note` / `list_collection_queue` | 工厂路由与未读队列 |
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
├── tests/                   # 单元测试
├── scripts/run-tests.ps1
├── R/littr/
├── docs/                    # 含 factory-delivery.qmd、zotero-10.qmd
├── literature/
│   ├── cache/               # gitignore
│   ├── notes/               # 工厂验收夹具（科研笔记在目标项目）
│   └── targets.example.yml  # 复制为 targets.yml
├── templates/
├── AGENTS.md
└── _quarto.yml
```

## 风险与运维

见 [docs/workflow/risks-and-ops.qmd](docs/workflow/risks-and-ops.qmd)（凭证、双 MCP、Zotero PDF 索引、Windows 路径等）。

## 许可证

文档 CC-BY-NC 4.0；代码 MIT
