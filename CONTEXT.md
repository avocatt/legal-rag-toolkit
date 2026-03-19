# Project Context -- Legal RAG MVP

## Problem Statement

A Turkish law office has ~3,000-4,000 contracts (PDF/DOCX) and ~30,000+ emails. They need semantic search, Q&A, and eventually AI-assisted contract drafting. The system must be KVKK-aware for handling personal data in documents.

Rather than a standalone web app, this system works **as an MCP server** that plugs into Claude Desktop or Claude Code. Claude serves as both the UI and the LLM. The backend handles: document ingestion, email ingestion, chunking, embedding, vector storage, and semantic search.

## Architecture

```
Claude Desktop / Claude Code
        |
        | (MCP protocol via stdio)
        |
[legal-rag-mvp MCP Server] (TypeScript, Node.js)
  |-- Tool: search_contracts    (hybrid dense+sparse vector search)
  |-- Tool: search_emails       (semantic search over email corpus)
  |-- Tool: get_document        (retrieve full doc/chunk by ID)
  |-- Tool: ingest_documents    (trigger PDF/DOCX parsing pipeline)
  |-- Tool: ingest_emails       (pull from IMAP, parse, embed, store)
  |-- Tool: list_sources        (show indexed documents/stats)
  |
  |-- LanceDB (embedded vector DB, Lance columnar files on disk)
  |-- Python sidecar (document parsing + embedding generation)
        |-- PyMuPDF + pdfplumber (PDF: text + tables)
        |-- python-docx (DOCX: structural parsing)
        |-- imap_tools (email fetching)
        |-- BAAI/bge-m3 via FlagEmbedding (embedding model)
```

**Claude Code Skills** encode legal workflows on top of the MCP tools:
- `/search-contract` -- semantic search + result formatting
- `/analyze-clause` -- deep analysis of retrieved provisions
- `/draft-response` -- generate content based on existing contracts
- `/ingest-emails` -- trigger email pipeline
- `/ingest-docs` -- trigger document pipeline

## Key Technical Decisions

| Date | Decision | Reasoning |
|------|----------|-----------|
| 2026-03-19 | LanceDB over ChromaDB/Qdrant | Zero-server embedded DB, native TS support, built-in hybrid search, file-based (easy backup). ChromaDB JS client needs a server; Qdrant needs Docker. |
| 2026-03-19 | BAAI/bge-m3 for embeddings | 8K token context (critical for legal clauses), hybrid dense+sparse+ColBERT retrieval, MIT license, best multilingual retrieval scores. Turkish not in MIRACL benchmark but trained on Turkish via XLM-RoBERTa. |
| 2026-03-19 | Python MCP server (was: TS + Python sidecar) | Changed from TypeScript to Python for MVP. All heavy lifting (parsing, embedding, LanceDB) is Python. Single-language avoids cross-process embedding calls. Python MCP SDK (FastMCP) is mature. Can revisit TS if needed later. |
| 2026-03-19 | PyMuPDF + pdfplumber over Docling | Faster, lighter, sufficient for MVP. Docling (IBM, 37K stars) is the upgrade path if OCR or complex layouts are needed later. |
| 2026-03-19 | IMAP (imap_tools) over Gmail API | No OAuth setup, no Google Cloud Console, simple app password auth, handles Turkish charset (ISO-8859-9). |
| 2026-03-19 | Structure-aware chunking (future) | MVP starts with recursive character splitting. V2 upgrades to clause-boundary detection using heading styles and font-size changes. |

## Embedding Model Comparison (for reference)

| Model | Dims | Context | Params | Turkish | Hybrid | License |
|-------|------|---------|--------|---------|--------|---------|
| **BAAI/bge-m3** (chosen) | 1024 | 8192 | 568M | Yes | Dense+Sparse+ColBERT | MIT |
| Alibaba-NLP/gte-multilingual-base | 768 | 8192 | 305M | Yes | Dense+Sparse | Apache 2.0 |
| intfloat/multilingual-e5-large | 1024 | 512 | 560M | Yes | Dense only | MIT |
| nomic-embed-text-v2-moe | 768 | 512 | 305M active | Yes | Dense only | Apache 2.0 |
| msbayindir/legal-text-embedding-turkish-v1 | 768 | 256 | 82M | Native | Dense only | Unspecified |

Note: `msbayindir/legal-text-embedding-turkish-v1` is a Turkish legal-specific model worth benchmarking as a re-ranker or secondary signal alongside BGE-M3 for our domain.

## Future Upgrade Paths

- **Docling (IBM):** Replace PyMuPDF+pdfplumber for OCR, multi-column layouts, complex tables. Has its own MCP server (docling-mcp).
- **KVKK PII Masking:** Inspired by @yapayzekahocasi's Qwen 3.5 2B fine-tune for Turkish legal PII detection. Mask before indexing.
- **Local LLM:** Architecture is MCP-native, so any MCP client works. Swap Claude for Ollama/vLLM with an OpenAI-compatible MCP client.
- **Structure-aware chunking:** Parse heading styles and font sizes to detect clause boundaries. Use LlamaIndex HierarchicalNodeParser for parent-child chunk relationships.
- **Cross-encoder reranking:** Add `BAAI/bge-reranker-v2-m3` for top-k reranking after initial retrieval.

## Known Issues / TODOs

- **Test data uses ASCII Turkish:** Generated contracts/emails currently use ASCII transliteration ("sozlesme", "tasinmaz") instead of proper Unicode Turkish ("sozlesme", "tasinmaz"). Needs a pass to add proper Turkish characters (c, g, i, o, s, u) for realistic test data. Real-world documents exist in both forms, so the parser must handle both.

## Open Questions

- What is the optimal dense/sparse weight ratio for Turkish legal text? (Start with 0.6/0.4, tune empirically)
- Should emails and contracts share a single LanceDB table or be separated? (Separate for MVP, merge if cross-search is needed)
- How to handle scanned PDFs with no extractable text? (Out of scope for MVP, Docling upgrade path)
