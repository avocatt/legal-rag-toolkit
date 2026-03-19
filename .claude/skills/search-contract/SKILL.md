---
name: search-contract
description: Semantic search across indexed legal contracts. Use when the user wants to find contracts, clauses, or provisions by meaning.
argument-hint: "<query in Turkish or English>"
---

# Search Contract

Use the `search_contracts` MCP tool from the `legal-rag-mvp` server to perform hybrid semantic + keyword search across all indexed contracts.

## Workflow

1. Take the user's query (which may be in Turkish or English)
2. Call the `search_contracts` tool with the query
3. Present results in a structured format:

### Result Format

For each result:
- **Document:** filename and contract type
- **Section:** article/section number and title (if available)
- **Relevance:** score (dense + sparse combined)
- **Excerpt:** the matching chunk with the most relevant part highlighted
- **Metadata:** parties, date, contract type

### After presenting results:
- Ask if the user wants to drill deeper into any specific result
- Offer to analyze specific clauses (hand off to /analyze-clause)
- If no results are satisfactory, suggest query refinements

## Arguments

$ARGUMENTS is the search query. Pass it directly to the search tool.
