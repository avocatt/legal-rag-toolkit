# Review rules

## Important (blocks merge)

- Turkish text lost or mangled anywhere: encoding guesses in `src/parsers/email_parser.py`, case folding with
  `lower()` on dotted/dotless i, regexes or tokenizers that drop non-ASCII letters, or search that only matches the
  ASCII-transliterated test data.
- A change to the embedding model, vector size, chunk size or table schema in `src/storage/lancedb_store.py` or
  `src/embeddings/model.py` without a note that existing `data/lancedb/` must be rebuilt; mixed vectors give silent
  garbage results.
- Chunking that splits a numbered clause from its heading, loses the `source_file`/`chunk_index` metadata
  `get_document` relies on, or produces empty chunks.
- A dependency bump that crosses a major version without pinning (the server imports `mcp.server.fastmcp`, which is
  gone in `mcp` 2.x).
- A hosted, paid or server-based dependency, or anything that sends document text off the machine.
- MCP tool names or arguments changed in `src/server/mcp_server.py` without updating the skills in `.claude/skills/`
  that call them.
- Real client documents, emails, names or tokens in `test-data/`, code or logs.

Every behavior claim needs a file and line, and a short reason it fails.

## Nit

Style and naming are a Nit. Report five of those at most.

## Skip

Generated files in `test-data/`, fonts in `scripts/fonts/`, and anything CI already checks (syntax, critical lint
rules, full lint on changed files, the parser smoke test).
