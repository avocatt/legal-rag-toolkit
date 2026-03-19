---
name: ingest-docs
description: Ingest new PDF or DOCX documents into the legal RAG pipeline. Use when the user wants to add new contracts or legal documents to the search index.
argument-hint: "<file path or directory path>"
disable-model-invocation: true
---

# Ingest Documents

Add new PDF/DOCX files to the legal RAG search index.

## Workflow

1. Validate the file path(s) from $ARGUMENTS exist
2. Call the `ingest_documents` MCP tool with the path(s)
3. Report results:
   - Number of documents processed
   - Number of chunks created
   - Any parsing errors or warnings
   - Documents skipped (already indexed)

## Supported formats
- PDF (text-based; scanned/image PDFs are not supported in MVP)
- DOCX (Microsoft Word)

## Notes
- Large batches may take several minutes due to embedding generation
- The pipeline: parse -> chunk -> embed with BGE-M3 -> store in LanceDB
- Duplicate detection is by file hash; re-ingesting the same file is a no-op
