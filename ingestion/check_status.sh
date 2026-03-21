#!/bin/bash
export PATH="$HOME/.local/bin:$PATH"
cd /opt/legal-rag/repo

STATUS=$(DATABASE_URL="postgresql://legal_rag:legal_rag@localhost:5433/legal_rag" uv run python3 -c "
import asyncio, asyncpg
async def c():
    p = await asyncpg.create_pool(\"postgresql://legal_rag:legal_rag@localhost:5433/legal_rag\")
    total = await p.fetchval(\"SELECT count(*) FROM rulings\")
    pct = total / 283438 * 100
    recent = await p.fetchval(\"SELECT count(*) FROM ruling_versions WHERE ingested_at > now() - interval '6 hours'\" )
    rate = recent / 21600 if recent else 0
    eta = (283438 - total) / rate / 3600 if rate > 0 else 0
    print(f\"{total:,d} / 283,438 ({pct:.1f}%) | last 6h: {recent:,d} ({rate:.2f}/s) | ETA: {eta:.0f}h\")
    await p.close()
asyncio.run(c())
" 2>&1)

RUNNING=$(tmux has-session -t legal-rag 2>/dev/null && echo "RUNNING" || echo "STOPPED")
ERRORS=$(grep -c http_429 /opt/legal-rag/ingestion.log 2>/dev/null || echo 0)

echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $RUNNING | $STATUS | 429s: $ERRORS" >> /opt/legal-rag/status.log
