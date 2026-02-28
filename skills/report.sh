#!/bin/bash
# Report Skill - Shortcut for report-daily
# Usage: mr-report [date] [format]

set -e

DATE_arg="yesterday"
FORMATS="md"
LANG="zh"

# Parse arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --date|-d)
            DATE_arg="$2"
            shift 2
            ;;
        --format|-f)
            FORMATS="$2"
            shift 2
            ;;
        *)
            # Treat as date
            DATE_arg="$1"
            shift
            ;;
    esac
done

# Call report-daily.sh
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$SCRIPT_DIR/report-daily.sh" --date "$DATE_arg" --format "$FORMATS" --lang "$LANG"
