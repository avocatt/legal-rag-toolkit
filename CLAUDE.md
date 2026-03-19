# Legal RAG MVP

MCP server providing semantic search over Turkish legal contracts and emails for Claude Desktop/Code.

See CONTEXT.md for architecture, decisions, and open questions.

## Stack
- **MCP Server:** TypeScript (`@modelcontextprotocol/sdk` + `@lancedb/lancedb`)
- **Parsing:** Python sidecar (PyMuPDF, pdfplumber, python-docx, imap_tools)
- **Embeddings:** BAAI/bge-m3 (hybrid dense+sparse, 8K context, Turkish support)
- **Vector DB:** LanceDB (embedded, file-based, hybrid search)

## Constraints
- All infrastructure must be free/open-source. Claude is the only paid component.
- Turkish language support is non-negotiable for all text processing.
- KVKK (Turkish GDPR) awareness: PII masking is a future addition, not MVP.
- Architecture must allow swapping Claude for a local LLM via OpenAI-compatible API.
