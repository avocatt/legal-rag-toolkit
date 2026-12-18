---
name: verify
description: Prove a change works through the MCP server, not only in the parser smoke test. Use before calling a change done, or when asked to verify, check or demo a change.
---

# Verify a change

Run from the repo root of a fresh clone. No screen is needed.

1. Static gate: `bash scripts/check.sh`. It must end with `check.sh: all checks passed`.
2. Parser or chunker change: run the change against a real file and show the chunks, for example
   `.venv/bin/python -c "from src.parsers.document import parse_document as p; from src.parsers.chunker import chunk_document as c; print([len(x['text']) for x in c(p('test-data/contracts/kira_sozlesmesi_008.pdf'))])"`.
   Also run one input that should be rejected (`parse_document('x.txt')` raises `ValueError`).
3. Server change: full install in a separate venv (pulls the ML stack, ~20 s with uv):
   `uv venv -p 3.12 /tmp/lrt && uv pip install -p /tmp/lrt/bin/python -e . "mcp<2"`.
   `mcp>=1.26` alone now resolves to 2.x, where `mcp.server.fastmcp` no longer exists and the server fails at import.
4. Talk to the server over stdio. Set `HF_TOKEN=unused` so it does not read the keychain:
   ```
   { printf '%s\n' \
     '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"smoke","version":"0"}}}' \
     '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
     '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' \
     '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_document","arguments":{}}}'; sleep 8; } \
   | HF_TOKEN=unused /tmp/lrt/bin/python src/server/mcp_server.py 2>/dev/null
   ```
   Expect the six tools in the `id:2` reply and a validation error (missing `source_file`) in the `id:3` reply.
5. Search or ingest calls load the embedding model (~2.2 GB download on first use) and write `data/lancedb/`.
   Ask the user before running them; ingest only `test-data/`, never real client files.

Report what you ran and the output. If a step could not run, say which one and why.
