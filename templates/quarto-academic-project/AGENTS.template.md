# {{PROJECT_NAME}} — Project Memory

## Literature Workflow

This project uses the **Literature MCP** server for citekey → PDF resolution.

### Paths (fill in after copying template)

| Setting | Value |
|---|---|
| Project root | Quarto project directory (for MCP auto-discovery) |
| Bib files | `bib/*.bib` — one or more Zotero BBT exports (do not hand-edit) |
| Cache dir | `literature/cache/` |
| Notes dir | `literature/notes/` |

### MCP env (in `~/.cursor/mcp.json`)

```json
"LITERATURE_PROJECT_ROOT": "{{PROJECT_ROOT}}",
"LITERATURE_CACHE_DIR": "{{LITERATURE_CACHE_DIR}}",
"ZOTERO_PDF_BASE": "{{ZOTERO_PDF_BASE}}"
```

Omit `LITERATURE_BIB_PATH` to search all `bib/*.bib` files automatically. Set it only when you need a single explicit bib.

## Agent Rules

- When the user references `@citekey` or asks about a paper, use **Literature MCP** tools (`resolve_citekey`, `read_literature`, `search_bib`).
- MCP searches all `bib/*.bib` by default; check `source_bib` in responses.
- If `ambiguous: true`, pass `bib_path` to disambiguate.
- **Do not edit** files in `bib/` — they are Zotero Better BibTeX auto-exports.
- Write structured reading notes to `literature/notes/{citekey}.qmd`.
- Keep Zotero Notes for raw highlights; use Quarto notes for analysis drafts.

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
