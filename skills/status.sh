#!/bin/bash
# Status Skill - Check System Status
# Usage: status.sh

set -e

API_BASE="${API_BASE:-http://localhost:8000}"
API_URL="$API_BASE/health"

echo "=== Market Report Agent Status ===" >&2
echo "" >&2

# Check API health
if command -v curl &> /dev/null; then
    HEALTH=$(curl -s "$API_URL" 2>/dev/null || echo '{"status": "error"}')
elif command -v wget &> /dev/null; then
    HEALTH=$(wget -qO- "$API_URL" 2>/dev/null || echo '{"status": "error"}')
else
    echo "❌ Cannot check status - neither curl nor wget available" >&2
    exit 1
fi

# Parse health status
if echo "$HEALTH" | grep -q '"status":"healthy"'; then
    echo "✅ API Server: Running" >&2
    echo "   URL: $API_BASE" >&2
elif echo "$HEALTH" | grep -q '"status":"degraded"'; then
    echo "⚠️  API Server: Degraded (database issues)" >&2
else
    echo "❌ API Server: Not running" >&2
    echo "" >&2
    echo "Start it with:" >&2
    echo "  uvicorn app.main:app --reload" >&2
    echo "" >&2
    echo "Or with Docker:" >&2
    echo "  docker-compose up -d" >&2
    exit 1
fi

# Check database
echo "" >&2
DB_STATUS=$(echo "$HEALTH" | jq -r '.database // "unknown"' 2>/dev/null)
if [[ "$DB_STATUS" == "ok" ]]; then
    echo "✅ Database: Connected" >&2
else
    echo "⚠️  Database: $DB_STATUS" >&2
fi

# Check endpoints
echo "" >&2
echo "📡 Available Endpoints:" >&2
echo "  GET  $API_BASE/v1/universe" >&2
echo "  GET  $API_BASE/v1/metrics/daily" >&2
echo "  POST $API_BASE/v1/conclusions/daily" >&2
echo "  POST $API_BASE/v1/charts/daily" >&2
echo "  POST $API_BASE/v1/report/daily" >&2

# Check data availability
echo "" >&2
echo "📊 Latest Data:" >&2

LATEST_DATE=$(date +%Y-%m-%d)
UNIVERSE_URL="$API_BASE/v1/universe?asof=$LATEST_DATE"
if command -v curl &> /dev/null; do
    UNIVERSE=$(curl -s "$UNIVERSE_URL" 2>/dev/null || echo '{}')
    ASSET_COUNT=$(echo "$UNIVERSE" | jq -r '.assets | length // 0' 2>/dev/null)
    if [[ $ASSET_COUNT -gt 0 ]]; then
        echo "  ✅ Universe: $ASSET_COUNT assets (today)" >&2
    else
        echo "  ⚠️  Universe: No data for today" >&2
        echo "     Run: python scripts/run_daily.py" >&2
    fi
fi

echo "" >&2
echo "=== Skills Available ===" >&2
echo "  skills/universe.sh       - Get Top20 universe" >&2
echo "  skills/metrics.sh        - Get daily metrics" >&2
echo "  skills/conclusions.sh    - Generate conclusions" >&2
echo "  skills/charts.sh         - Generate charts" >&2
echo "  skills/report-daily.sh   - Generate full report" >&2
echo "  skills/status.sh         - Check system status" >&2

# Output JSON for machine reading
echo "$HEALTH"
