#!/usr/bin/env bash
# Local and CI gate: every fast check this repo has. Runs from a fresh clone.
# Installs only the parsing dependencies (not the embedding model or vector DB), so it stays fast and offline
# after the first install. Exits non-zero if any check fails and lists the failures at the end.
set -u
cd "$(dirname "$0")/.."

# Keep in step with pyproject.toml.
deps="pymupdf>=1.24 pdfplumber>=0.11 python-docx>=1.1 beautifulsoup4>=4.12 ruff==0.12.0"
if [ ! -x .venv/bin/python ] || [ ! -x .venv/bin/ruff ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv -q -p 3.12 .venv && uv pip install -q -p .venv/bin/python $deps || exit 1
  else
    "${PYTHON:-python3}" -m venv .venv && .venv/bin/pip install -q $deps || exit 1
  fi
fi
py=.venv/bin/python

base=$(git merge-base HEAD "${CHECK_BASE:-origin/main}" 2>/dev/null || git rev-parse HEAD)

failed=()
run() {
  local name="$1"; shift
  echo "==> $name"
  if ! "$@"; then failed+=("$name"); fi
}

run "compile" $py -m compileall -q src scripts
# Syntax errors and undefined names everywhere.
run "lint (critical)" .venv/bin/ruff check --select E9,F63,F7,F82 src scripts
# Full project rules on changed Python files only; older files still carry lint debt.
changed=()
while IFS= read -r f; do changed+=("$f"); done < <(
  { git diff --name-only --diff-filter=d "$base" -- '*.py'; git ls-files --others --exclude-standard -- '*.py'; } | sort -u)
if [ "${#changed[@]}" -gt 0 ]; then
  run "lint (${#changed[@]} changed files)" .venv/bin/ruff check "${changed[@]}"
fi

run "parser smoke" $py -W ignore - <<'PY'
from pathlib import Path
from src.parsers.document import parse_document
from src.parsers.email_parser import parse_eml
from src.parsers.chunker import chunk_document

bad = []
docs = sorted(Path("test-data/contracts").iterdir())
emails = sorted(Path("test-data/emails").glob("*.eml"))
for p in docs:
    chunks = chunk_document(parse_document(str(p)))
    if not chunks or not all(c["text"].strip() for c in chunks):
        bad.append(p.name)
for p in emails:
    chunks = chunk_document(parse_eml(str(p)))
    if not chunks or "email_subject" not in chunks[0]:
        bad.append(p.name)
try:
    parse_document("x.txt")
    bad.append("unsupported extension accepted")
except ValueError:
    pass
print(f"{len(docs)} documents, {len(emails)} emails parsed")
if bad:
    raise SystemExit("parse failures: " + ", ".join(bad))
PY

echo
if [ ${#failed[@]} -eq 0 ]; then
  echo "check.sh: all checks passed"
  exit 0
fi
echo "check.sh: FAILED: ${failed[*]}"
exit 1
