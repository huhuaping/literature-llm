# {{PROJECT_NAME}} — Project Memory

## Literature Workflow

This Quarto project is a **delivery target** of the literature-llm factory (MCP + OCR cache + routing). Structured reading notes are stored **here**, not in the factory repo.

This project uses **Literature MCP** (citekey → PDF/HTML/TeX) and optionally **Zoteus MCP** (semantic search, Zotero highlights, note writeback).

### Paths (fill in after copying template)

| Setting | Value |
|---|---|
| Project root | Quarto project directory (this folder) |
| Factory | literature-llm repo that runs the MCP server |
| Bib files | `bib/*.bib` — Zotero BBT exports for this project's collection (do not hand-edit) |
| Cache dir | Shared factory cache unless `cache_policy: project` |
| Notes dir | `literature/notes/` (**canonical** `.qmd` notes) |

### MCP env (in `~/.cursor/mcp.json`)

Keep `LITERATURE_PROJECT_ROOT` pointing at the **factory** (literature-llm). Register this project in the factory `literature/targets.yml`:

```yaml
targets:
  {{PROJECT_NAME}}:
    project_root: "{{PROJECT_ROOT}}"
    bib: bib/main.bib
    zotero_collection: "{{COLLECTION_NAME}}"
    tags: ["agent-reviewed"]
```

**Literature (factory):**

```json
"LITERATURE_PROJECT_ROOT": "{{FACTORY_ROOT}}",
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

## Agent Rules

### Literature MCP

- When the user references `@citekey` or a topic mapped to this project, `resolve_delivery_target` then `resolve_citekey(..., target=...)`.
- PDF always via local bib path or factory cache — not Zotero Cloud.
- Prefer `ingest_source` (TeX/HTML) before `extract_to_cache` (PDF OCR).
- **Do not edit** files in `bib/`.
- Write structured reading notes to **this project's** `literature/notes/{citekey}.qmd`.
- Optional: `draft_note_from_cache` to create the skeleton; do not dump OCR fulltext into the note.

### Zoteus MCP (when configured)

- Semantic search: `zotero_semantic_search`; first run `zotero_index action:"build"`.
- Highlights: `zotero_get_fulltext` after citekey → `itemKey` bridge.
- Dual-write: Quarto note **here** + `zotero_create_items` child note (include this `.qmd` path) + `zotero_manage_tags`.
- Zotero 10+: local API can write personal-library notes after desktop authorization; keep Cloud Key for fallback.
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
