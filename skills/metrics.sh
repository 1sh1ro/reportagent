#!/bin/bash
# Metrics Skill - Get Daily Market Metrics
# Usage: metrics.sh [--date YYYY-MM-DD]

set -e

# Default to today
DATE_arg="today"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --date)
            DATE_arg="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--date YYYY-MM-DD]"
            exit 1
            ;;
    esac
done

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
API_URL="$API_BASE/v1/metrics/daily?asof=$DATE"

# Call API
echo "Fetching metrics for $DATE..." >&2

if command -v curl &> /dev/null; then
    RESPONSE=$(curl -s "$API_URL")
elif command -v wget &> /dev/null; then
    RESPONSE=$(wget -qO- "$API_URL")
else
    echo "Error: Neither curl nor wget is available" >&2
    exit 1
fi

# Check for errors
if echo "$RESPONSE" | grep -qi "error\|not found\|connection refused"; then
    echo "Error: Failed to fetch metrics" >&2
    echo "$RESPONSE" >&2
    exit 1
fi

# Output response
echo "$RESPONSE"

# Show summary if jq available
if command -v jq &> /dev/null; then
    echo "" >&2
    echo "=== Market Summary ($DATE) ===" >&2

    # Market overview
    echo "$RESPONSE" | jq -r '
        if .market then
            "Market Cap: " + (
                if .market.total_mcap_usd then
                    (.market.total_mcap_usd / 1e12 | floor | tostring) + "T"
                else
                    "N/A"
                end
            ) +
            "\nBTC Dominance: " + (
                if .market.btc_dominance then
                    (.market.btc_dominance * 100 | floor | tostring) + "%"
                else
                    "N/A"
                end
            ) +
            "\nFear & Greed: " + (
                if .market.fear_greed then
                    (.market.fear_greed | tostring)
                else
                    "N/A"
                end
            ) +
            "\nAdvancers/Decliners: " + (
                if .market.advancers then
                    (.market.advancers | tostring) + "/" + (.market.decliners | tostring)
                else
                    "N/A"
                end
            )
        else
            "Market data unavailable"
        end
    ' >&2

    echo "" >&2
    echo "=== Key Assets ===" >&2
    echo "$RESPONSE" | jq -r '.assets[] | select(.symbol == "BTC" or .symbol == "ETH") |
        "\(.symbol): $" + (
            if .close_usd then
                (.close_usd | floor | tostring)
            else
                "N/A"
            end
        ) + " (" + (
            if .ret_1d then
                ((.ret_1d * 100 | floor * 10) / 10 | tostring) + "%"
            else
                "N/A"
            end
        ) + " 24h)"' >&2
fi
