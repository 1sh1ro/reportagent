#!/bin/bash
# Report Daily Skill - Generate Complete Daily Report
# Usage: report-daily.sh [--date YYYY-MM-DD] [--format md|html|pdf] [--lang zh|en]

set -e

# Defaults
DATE_arg="yesterday"
FORMATS="md"
LANG="zh"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --date)
            DATE_arg="$2"
            shift 2
            ;;
        --format)
            FORMATS="$2"
            shift 2
            ;;
        --lang)
            LANG="$2"
            shift 2
            ;;
        *)
            echo "Unknown option: $1"
            echo "Usage: $0 [--date YYYY-MM-DD] [--format md|html|pdf] [--lang zh|en]"
            exit 1
            ;;
    esac
done

# Validate lang
if [[ "$LANG" != "zh" && "$LANG" != "en" ]]; then
    echo "Error: Invalid language '$LANG'. Must be: zh or en" >&2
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

# Parse formats (convert space-separated to array)
FORMAT_ARRAY=($FORMATS)
FORMAT_JSON="["
for i in "${!FORMAT_ARRAY[@]}"; do
    if [[ $i -gt 0 ]]; then
        FORMAT_JSON+=","
    fi
    FORMAT_JSON+="\"${FORMAT_ARRAY[$i]}\""
done
FORMAT_JSON+="]"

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
API_URL="$API_BASE/v1/report/daily"

# Call API
echo "Generating daily report for $DATE..." >&2
echo "Formats: $FORMATS" >&2
echo "Language: $LANG" >&2
echo "" >&2

if command -v curl &> /dev/null; then
    RESPONSE=$(curl -s -X POST "$API_URL" \
        -H "Content-Type: application/json" \
        -d "{\"asof\": \"$DATE\", \"output\": $FORMAT_JSON, \"language\": \"$LANG\"}")
elif command -v wget &> /dev/null; then
    JSON_DATA="{\"asof\": \"$DATE\", \"output\": $FORMAT_JSON, \"language\": \"$LANG\"}"
    RESPONSE=$(wget -qO- --post-data="$JSON_DATA" \
        --header="Content-Type: application/json" "$API_URL")
else
    echo "Error: Neither curl nor wget is available" >&2
    exit 1
fi

# Check for errors
if echo "$RESPONSE" | grep -qi "error\|connection refused"; then
    echo "Error: Failed to generate report" >&2
    echo "$RESPONSE" >&2
    exit 1
fi

# Output response (JSON for machine reading)
echo "$RESPONSE"

# Show human-readable output
echo "" >&2
echo "=== Report Generated ===" >&2

# Extract paths using jq or grep
if command -v jq &> /dev/null; then
    MD_PATH=$(echo "$RESPONSE" | jq -r '.md_path // empty')
    HTML_PATH=$(echo "$RESPONSE" | jq -r '.html_path // empty')
    PDF_PATH=$(echo "$RESPONSE" | jq -r '.pdf_path // empty')
    CHART_COUNT=$(echo "$RESPONSE" | jq -r '.assets.chart_count // 0')

    [[ -n "$MD_PATH" ]] && echo "📄 Markdown: $MD_PATH" >&2
    [[ -n "$HTML_PATH" ]] && echo "🌐 HTML: $HTML_PATH" >&2
    [[ -n "$PDF_PATH" ]] && echo "📕 PDF: $PDF_PATH" >&2
    echo "📊 Charts generated: $CHART_COUNT" >&2

    # Show preview of Markdown if available
    if [[ -n "$MD_PATH" && -f "$MD_PATH" ]]; then
        echo "" >&2
        echo "=== Report Preview ===" >&2
        head -n 30 "$MD_PATH" >&2
        echo "" >&2
        echo "... (truncated)" >&2
        echo "Full report at: $MD_PATH" >&2

        # Suggest opening command
        if command -v cat &> /dev/null; then
            echo "" >&2
            echo "To view full report:" >&2
            echo "  cat $MD_PATH" >&2
        fi

        if [[ "$MD_PATH" == *.md ]] && command -v glow &> /dev/null; then
            echo "  glow $MD_PATH" >&2
        fi
    fi
else
    # Fallback without jq
    echo "$RESPONSE" | grep -o '"md_path":"[^"]*"' | cut -d'"' -f4 | while read -r path; do
        echo "📄 Markdown: $path" >&2
    done
fi

echo "" >&2
echo "✅ Report generation complete!" >&2
