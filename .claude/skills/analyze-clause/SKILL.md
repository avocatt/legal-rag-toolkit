---
name: analyze-clause
description: Deep analysis of a specific contract clause or provision. Use when the user wants to understand implications, risks, or compare a clause against market norms.
argument-hint: "<clause text or document reference>"
---

# Analyze Clause

Perform deep legal analysis of a specific contract clause or provision.

## Workflow

1. If $ARGUMENTS is a document reference, use `get_document` to retrieve the full clause
2. If $ARGUMENTS is raw clause text, analyze it directly
3. Produce a structured analysis:

### Analysis Format

**Clause Summary:** Plain-language explanation of what the clause does

**Risk Assessment:**
- Severity: High / Medium / Low
- Who bears the risk and why
- Potential exposure scenarios

**Market Comparison:**
- Is this clause standard for this type of contract?
- What would a typical alternative look like?
- What terms would strengthen/weaken the position?

**Cross-Reference Check:**
- Does this clause interact with or contradict other provisions?
- Are there missing companion clauses that should exist?

**KVKK Implications:**
- Does this clause involve personal data processing?
- Are there KVKK compliance gaps?

### After analysis:
- Offer to search for similar clauses in other contracts (/search-contract)
- Offer to draft alternative language (/draft-response)
