# {{PROJECT_NAME}} — Project Memory

## Literature Workflow

This project uses **Literature MCP** (citekey → PDF) and optionally **Zoteus MCP** (semantic search, Zotero highlights, Cloud note writeback).

### Paths (fill in after copying template)

| Setting | Value |
|---|---|
| Project root | Quarto project directory (for MCP auto-discovery) |
| Bib files | `bib/*.bib` — one or more Zotero BBT exports (do not hand-edit) |
| Cache dir | `literature/cache/` |
| Notes dir | `literature/notes/` |

### MCP env (in `~/.cursor/mcp.json`)

**Literature:**

```json
"LITERATURE_PROJECT_ROOT": "{{PROJECT_ROOT}}",
"LITERATURE_CACHE_DIR": "{{LITERATURE_CACHE_DIR}}",
"ZOTERO_PDF_BASE": "{{ZOTERO_PDF_BASE}}"
```

**Zoteus (optional, for dual-write):**

```json
"zoteus": {
  "command": "npx",
  "args": ["-y", "@oscardvs/zoteus"],
  "env": {
    "ZOTEUS_LOCAL": "auto",
    "ZOTEUS_EMBEDDINGS": "local",
    "ZOTERO_API_KEY": "<paste key; not in git>",
    "ZOTEUS_READ_ONLY": "false"
  }
}
```

Omit `LITERATURE_BIB_PATH` to search all `bib/*.bib` files automatically.

## Agent Rules

### Literature MCP

- When the user references `@citekey` or asks about a paper, use **Literature MCP** (`resolve_citekey`, `get_cached_content`, `search_bib`).
- PDF always via local bib path or cache — not Zotero Cloud.
- **Do not edit** files in `bib/`.
- Write structured reading notes to `literature/notes/{citekey}.qmd`.

### Zoteus MCP (when configured)

- Semantic search: `zotero_semantic_search`; first run `zotero_index action:"build"`.
- Highlights: `zotero_get_fulltext` after citekey → `itemKey` bridge.
- Dual-write: Quarto note + `zotero_create_items` child note + `zotero_manage_tags`.
- **Never** `zotero_delete_items`.

### Citekey bridge

1. `resolve_citekey` → DOI/title
2. `zotero_search_items` or `bridge_citekey_to_zotero`

## Quarto Bibliography

Single bib in `_quarto.yml`:

```yaml
bibliography: bib/main.bib
```

Multiple bibs:

```yaml
bibliography:
  - bib/main.bib
  - bib/methods.bib
```

In `.qmd` files, cite with `@citekey`.
