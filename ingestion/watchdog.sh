#!/bin/bash
# Watchdog: restarts orchestrator if throughput drops or workers die
# Runs every 30 min via cron

BOT_TOKEN="${TELEGRAM_BOT_TOKEN:?Set TELEGRAM_BOT_TOKEN}"
CHAT_ID="${TELEGRAM_CHAT_ID:?Set TELEGRAM_CHAT_ID}"
LOCKFILE="/tmp/legal-rag-watchdog.lock"

send_telegram() {
  curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
    -d chat_id="$CHAT_ID" -d text="$1" -d parse_mode="Markdown" > /dev/null 2>&1
}

# Prevent concurrent runs
if [ -f "$LOCKFILE" ]; then
  exit 0
fi
touch "$LOCKFILE"
trap "rm -f $LOCKFILE" EXIT

# Check workers alive
WORKERS=$(ps aux | grep playwright_worker | grep -v grep | wc -l | tr -d " ")

# Check throughput: docs ingested in last 30 min
RECENT=$(PGPASSWORD=legal_rag psql -h 127.0.0.1 -p 5433 -U legal_rag -d legal_rag -t -c \
  "SELECT COUNT(*) FROM ruling_versions WHERE ingested_at > now() - interval 30 minutes;" 2>/dev/null | tr -d " ")

# Check if orchestrator is running
ORCH=$(ps aux | grep "node orchestrator" | grep -v grep | wc -l | tr -d " ")

NEEDS_RESTART=0
REASON=""

if [ "$ORCH" -eq 0 ]; then
  NEEDS_RESTART=1
  REASON="Orchestrator is dead"
elif [ "$WORKERS" -lt 3 ]; then
  NEEDS_RESTART=1
  REASON="Only ${WORKERS}/5 workers alive"
elif [ "$RECENT" -lt 3000 ] && [ "$WORKERS" -gt 0 ]; then
  NEEDS_RESTART=1
  REASON="Throughput too low: ${RECENT} docs in 30min (workers: ${WORKERS})"
fi

if [ "$NEEDS_RESTART" -eq 1 ]; then
  send_telegram "🔄 *Watchdog Restart*
Reason: ${REASON}
Killing and restarting..."

  # Kill everything
  pkill -9 -f "node orchestrator" 2>/dev/null
  pkill -9 -f playwright_worker 2>/dev/null
  sleep 2
  pkill -9 -f chrome-headless 2>/dev/null
  sleep 3

  # Restart
  cd /opt/legal-rag
  LOGFILE="/opt/legal-rag/logs/orchestrator_$(date +%Y%m%d_%H%M%S).log"
  nohup node orchestrator.js > "$LOGFILE" 2>&1 &

  sleep 15
  NEW_WORKERS=$(ps aux | grep playwright_worker | grep -v grep | wc -l | tr -d " ")
  send_telegram "✅ *Restarted*
Workers: ${NEW_WORKERS}/5
Log: $(basename $LOGFILE)"
fi
