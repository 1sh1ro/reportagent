#!/bin/bash
# Charts Skill - Generate Market Charts
# Usage: charts.sh [--date YYYY-MM-DD] [--format png|svg]

set -e

# Defaults
DATE_arg="today"
FORMAT="png"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --date)
            DATE_arg="$2"
            shift 2
            ;;
        --format)
            FORMAT="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--date YYYY-MM-DD] [--format png|svg]"
            exit 1
            ;;
    esac
done

# Validate format
if [[ "$FORMAT" != "png" && "$FORMAT" != "svg" ]]; then
    echo "Error: Invalid format '$FORMAT'. Must be: png or svg" >&2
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
API_URL="$API_BASE/v1/charts/daily"

# Call API
echo "Generating charts for $DATE (format: $FORMAT)..." >&2

if command -v curl &> /dev/null; then
    RESPONSE=$(curl -s -X POST "$API_URL" \
        -H "Content-Type: application/json" \
        -d "{\"asof\": \"$DATE\", \"format\": \"$FORMAT\"}")
elif command -v wget &> /dev/null; then
    RESPONSE=$(wget -qO- --post-data="{\"asof\": \"$DATE\", \"format\": \"$FORMAT\"}" \
        --header="Content-Type: application/json" "$API_URL")
else
    echo "Error: Neither curl nor wget is available" >&2
    exit 1
fi

# Check for errors
if echo "$RESPONSE" | grep -qi "error\|connection refused"; then
    echo "Error: Failed to generate charts" >&2
    echo "$RESPONSE" >&2
    exit 1
fi

# Output response (JSON)
echo "$RESPONSE"

# Show human-readable summary
if command -v jq &> /dev/null; then
    echo "" >&2
    echo "=== Charts Generated ($DATE) ===" >&2
    echo "" >&2

    echo "$RESPONSE" | jq -r '.charts[] |
        "📊 \(.caption)\n   → \(.path)\n   Source: \(.datasource)\n"' >&2

    CHART_COUNT=$(echo "$RESPONSE" | jq '.charts | length')
    echo "" >&2
    echo "Total: $CHART_COUNT charts" >&2

    # Show first chart if on macOS (can preview images)
    if [[ "$OSTYPE" == "darwin"* ]]; then
        FIRST_CHART=$(echo "$RESPONSE" | jq -r '.charts[0].path // empty')
        if [[ -n "$FIRST_CHART" && -f "$FIRST_CHART" ]]; then
            echo "" >&2
            echo "Preview: $FIRST_CHART" >&2
            # Could add: open "$FIRST_CHART"
        fi
    fi
fi

echo "" >&2
echo "✅ Chart generation complete!" >&2
