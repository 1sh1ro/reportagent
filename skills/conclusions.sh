#!/bin/bash
# Conclusions Skill - Generate Market Conclusions (5 Dimensions)
# Usage: conclusions.sh [--date YYYY-MM-DD] [--mode default|conservative|aggressive]

set -e

# Defaults
DATE_arg="today"
MODE="default"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --date)
            DATE_arg="$2"
            shift 2
            ;;
        --mode)
            MODE="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--date YYYY-MM-DD] [--mode default|conservative|aggressive]"
            exit 1
            ;;
    esac
done

# Validate mode
if [[ "$MODE" != "default" && "$MODE" != "conservative" && "$MODE" != "aggressive" ]]; then
    echo "Error: Invalid mode '$MODE'. Must be: default, conservative, or aggressive" >&2
    exit 1
fi

# Convert date argument
if [[ "$DATE_arg" == "yesterday" ]]; then
    DATE=$(date -d "yesterday" +%Y-%m-%d 2>/dev/null || date -v-1d +%Y-%m-%d)
elif [[ "$DATE_arg" == "today" ]]; then
    DATE=$(date +%Y-%m-%d)
else
    DATE="$DATE_arg"
fi

# Get venv and API setup
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

if [ -f "$PROJECT_DIR/.venv_path" ]; then
    VENV_DIR=$(cat "$PROJECT_DIR/.venv_path")
else
    VENV_DIR="$PROJECT_DIR/venv"
fi

# Ensure API is running
source "$SCRIPT_DIR/api-wrapper.sh"
ensure_api_running || exit 1

# API endpoint
API_BASE="${API_BASE:-http://localhost:8000}"
API_URL="$API_BASE/v1/conclusions/daily"

# Call API
echo "Generating conclusions for $DATE (mode: $MODE)..." >&2

if command -v curl &> /dev/null; then
    RESPONSE=$(curl -s -X POST "$API_URL" \
        -H "Content-Type: application/json" \
        -d "{\"asof\": \"$DATE\", \"mode\": \"$MODE\"}")
elif command -v wget &> /dev/null; then
    RESPONSE=$(wget -qO- --post-data="{\"asof\": \"$DATE\", \"mode\": \"$MODE\"}" \
        --header="Content-Type: application/json" "$API_URL")
else
    echo "Error: Neither curl nor wget is available" >&2
    exit 1
fi

# Check for errors
if echo "$RESPONSE" | grep -qi "error\|connection refused"; then
    echo "Error: Failed to generate conclusions" >&2
    echo "$RESPONSE" >&2
    exit 1
fi

# Output response (JSON)
echo "$RESPONSE"

# Show human-readable summary
if command -v jq &> /dev/null; then
    echo "" >&2
    echo "=== Market Conclusions ($DATE) ===" >&2
    echo "" >&2

    # Risk Regime
    RISK=$(echo "$RESPONSE" | jq -r '.regime.risk_regime // "unknown"')
    RISK_SCORE=$(echo "$RESPONSE" | jq -r '.scores.risk_regime // 0')
    echo "🎯 Risk Regime: $RISK (score: $RISK_SCORE)" >&2
    echo "$RESPONSE" | jq -r '.evidence[] | select(.dimension == "risk_regime") | .bullets[] | "  - \(.)"' >&2
    echo "" >&2

    # Trend
    TREND_BTC=$(echo "$RESPONSE" | jq -r '.regime.trend_btc // "unknown"')
    TREND_ETH=$(echo "$RESPONSE" | jq -r '.regime.trend_eth // "unknown"')
    TREND_SCORE=$(echo "$RESPONSE" | jq -r '.scores.trend // 0')
    echo "📈 Trend: BTC=$TREND_BTC / ETH=$TREND_ETH (score: $TREND_SCORE)" >&2
    echo "$RESPONSE" | jq -r '.evidence[] | select(.dimension == "trend") | .bullets[] | "  - \(.)"' >&2
    echo "" >&2

    # Deleveraging
    DELEV=$(echo "$RESPONSE" | jq -r '.regime.deleveraging // "unknown"')
    DELEV_SCORE=$(echo "$RESPONSE" | jq -r '.scores.deleveraging // 0')
    echo "💥 Deleveraging: $DELEV (score: $DELEV_SCORE)" >&2
    echo "$RESPONSE" | jq -r '.evidence[] | select(.dimension == "deleveraging") | .bullets[] | "  - \(.)"' >&2
    echo "" >&2

    # Liquidity
    LIQ=$(echo "$RESPONSE" | jq -r '.regime.liquidity // "unknown"')
    LIQ_SCORE=$(echo "$RESPONSE" | jq -r '.scores.liquidity // 0')
    echo "💰 Liquidity: $LIQ (score: $LIQ_SCORE)" >&2
    echo "$RESPONSE" | jq -r '.evidence[] | select(.dimension == "liquidity") | .bullets[] | "  - \(.)"' >&2
    echo "" >&2

    # Rotation
    ROT=$(echo "$RESPONSE" | jq -r '.regime.rotation // "unknown"')
    ROT_SCORE=$(echo "$RESPONSE" | jq -r '.scores.rotation // 0')
    echo "🔄 Rotation: $ROT (score: $ROT_SCORE)" >&2
    echo "$RESPONSE" | jq -r '.evidence[] | select(.dimension == "rotation") | .bullets[] | "  - \(.)"' >&2
    echo "" >&2

    # Total
    TOTAL=$(echo "$RESPONSE" | jq -r '.scores.total // 0')
    echo "📊 Total Score: $TOTAL / 10" >&2

    if [[ $TOTAL -ge 5 ]]; then
        echo "   → Strong bullish signal" >&2
    elif [[ $TOTAL -ge 2 ]]; then
        echo "   → Mild bullish" >&2
    elif [[ $TOTAL -le -5 ]]; then
        echo "   → Strong bearish signal" >&2
    elif [[ $TOTAL -le -2 ]]; then
        echo "   → Mild bearish" >&2
    else
        echo "   → Neutral market" >&2
    fi
fi
