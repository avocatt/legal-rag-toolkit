#!/bin/bash
# Run the full ingestion pipeline in the background with logging.
# Usage: ./run_ingestion.sh
#
# Logs go to /opt/legal-rag/logs/
# To monitor: tail -f /opt/legal-rag/logs/orchestrator.log

set -euo pipefail

LOGDIR="/opt/legal-rag/logs"
mkdir -p "$LOGDIR"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOGFILE="$LOGDIR/orchestrator_${TIMESTAMP}.log"

echo "Starting ingestion pipeline..."
echo "Log file: $LOGFILE"

cd /opt/legal-rag
nohup node orchestrator.js > "$LOGFILE" 2>&1 &
PID=$!

echo "Orchestrator PID: $PID"
echo "$PID" > "$LOGDIR/orchestrator.pid"
echo ""
echo "Monitor with: tail -f $LOGFILE"
echo "Stop with: kill $PID"
