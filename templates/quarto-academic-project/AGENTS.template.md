# {{PROJECT_NAME}} — Project Memory

## Literature Workflow

This project uses the **Literature MCP** server for citekey → PDF resolution.

### Paths (fill in after copying template)

| Setting | Value |
|---|---|
| Bib file | `{{LITERATURE_BIB_PATH}}` e.g. `bib/my-zotero.bib` |
| Cache dir | `{{LITERATURE_CACHE_DIR}}` e.g. `literature/cache/` |
| Notes dir | `literature/notes/` |

### MCP env (in `~/.cursor/mcp.json`)

```json
"LITERATURE_BIB_PATH": "{{LITERATURE_BIB_PATH}}",
"LITERATURE_CACHE_DIR": "{{LITERATURE_CACHE_DIR}}"
```

## Agent Rules

- When the user references `@citekey` or asks about a paper, use **Literature MCP** tools (`resolve_citekey`, `read_literature`, `search_bib`).
- **Do not edit** files in `bib/` — they are Zotero Better BibTeX auto-exports.
- Write structured reading notes to `literature/notes/{citekey}.qmd`.
- Keep Zotero Notes for raw highlights; use Quarto notes for analysis drafts.

## Quarto Bibliography

In `_quarto.yml`:

```yaml
bibliography: bib/my-zotero.bib
```

In `.qmd` files, cite with `@citekey`.
