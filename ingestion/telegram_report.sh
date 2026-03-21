#!/bin/bash
BOT_TOKEN="${TELEGRAM_BOT_TOKEN:?Set TELEGRAM_BOT_TOKEN}"
CHAT_ID="${TELEGRAM_CHAT_ID:?Set TELEGRAM_CHAT_ID}"

# DB stats
TOTAL=$(PGPASSWORD=legal_rag psql -h 127.0.0.1 -p 5433 -U legal_rag -d legal_rag -t -c "SELECT COUNT(*) FROM rulings;" 2>/dev/null | tr -d " ")
RECENT=$(PGPASSWORD=legal_rag psql -h 127.0.0.1 -p 5433 -U legal_rag -d legal_rag -t -c "SELECT COUNT(*) FROM ruling_versions WHERE ingested_at > now() - interval '1 hour';" 2>/dev/null | tr -d " ")

# Workers alive
WORKERS=$(ps aux | grep playwright_worker | grep -v grep | wc -l | tr -d " ")

# Memory
MEM_FREE=$(free -m | awk "/Mem:/ {print \$4}")
SWAP_USED=$(free -m | awk "/Swap:/ {print \$3}")

# Rate
if [ "$RECENT" -gt 0 ] 2>/dev/null; then
  RATE=$(echo "scale=1; $RECENT / 3600" | bc)
else
  RATE="0"
fi

# Latest log - 429s and crashes in LAST HOUR only
LOG=$(ls -t /opt/legal-rag/logs/orchestrator_*.log 2>/dev/null | head -1)
HOUR=$(date -u +%H)
PREV_HOUR=$(date -u -d "1 hour ago" +%H 2>/dev/null || date -u -v-1H +%H 2>/dev/null || echo "XX")
LAST_429=$(grep "Rate limited" "$LOG" 2>/dev/null | grep -cE "\[${HOUR}:|\[${PREV_HOUR}:" || echo 0)
CRASHES=$(grep "exited with code 1" "$LOG" 2>/dev/null | grep -cE "\[${HOUR}:|\[${PREV_HOUR}:" || echo 0)

# OOM
OOM=$(dmesg -T 2>/dev/null | grep -c "oom-kill" || echo "?")

MSG="📊 *Ingestion Report*

📁 Total rulings: *${TOTAL}*
⏱ Last 1h: *${RECENT}* (${RATE}/s)
👷 Workers: *${WORKERS}/5*
💾 Free RAM: *${MEM_FREE}MB* | Swap: *${SWAP_USED}MB*
🚫 429s (last 1h): *${LAST_429}*
💥 Crashes (last 1h): *${CRASHES}*
☠️ OOM kills (since boot): *${OOM}*"

curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
  -d chat_id="$CHAT_ID" \
  -d text="$MSG" \
  -d parse_mode="Markdown" > /dev/null 2>&1
