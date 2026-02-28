#!/bin/bash
# Universe Skill - Get Top20 Crypto Universe
# Usage: universe.sh [--date YYYY-MM-DD]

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
API_URL="$API_BASE/v1/universe?asof=$DATE"

# Call API
echo "Fetching universe for $DATE..." >&2

if command -v curl &> /dev/null; then
    RESPONSE=$(curl -s "$API_URL")
elif command -v wget &> /dev/null; then
    RESPONSE=$(wget -qO- "$API_URL")
else
    echo "Error: Neither curl nor wget is available" >&2
    exit 1
fi

# Check if API is running
if echo "$RESPONSE" | grep -q "Connection refused"; then
    echo "Error: API server is not running" >&2
    echo "Start it with: uvicorn app.main:app --reload" >&2
    exit 1
fi

# Output response
echo "$RESPONSE"

# Also show human-readable summary
if command -v jq &> /dev/null; then
    echo "" >&2
    echo "=== Universe Summary ($DATE) ===" >&2
    echo "$RESPONSE" | jq -r '.assets[] | "\(.rank). \(.symbol) - $\(if .market_cap_usd then (.market_cap_usd / 1e9 | floor) else "N/A" end)B"' >&2
fi
