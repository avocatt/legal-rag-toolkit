---
name: draft-response
description: Generate new contract language, response letters, or legal content based on existing indexed contracts. Use when the user wants to draft, redraft, or create new legal text.
argument-hint: "<what to draft and any constraints>"
disable-model-invocation: true
---

# Draft Response

Generate new legal content grounded in the existing contract corpus.

## Workflow

1. Understand what the user wants to draft from $ARGUMENTS
2. Search the contract corpus for relevant precedent using `search_contracts`
3. Retrieve the most relevant full documents/sections using `get_document`
4. Draft the requested content, grounding it in existing contract language

### Drafting Principles

- **Ground in precedent:** Always base drafts on language from the indexed corpus. Cite which contract/clause inspired each section.
- **Turkish legal conventions:** Follow Turkish contract drafting conventions (madde numbering, formal register).
- **Balanced language:** Unless instructed otherwise, draft balanced terms. Flag where the draft favors one party.
- **KVKK awareness:** If the draft involves personal data, include appropriate KVKK provisions.
- **Track sources:** For each major provision, note which existing contract it was derived from.

### Output Format

Present the draft with:
1. The drafted text (in Turkish unless otherwise requested)
2. Source references for key provisions
3. Notes on choices made and alternatives considered
4. Flagged items that need attorney review

### Important
This skill generates drafts for attorney review. Always remind the user that the output requires legal review before use.
