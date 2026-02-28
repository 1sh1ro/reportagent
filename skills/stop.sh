#!/bin/bash
# Stop Skill - Stop the API server
# Usage: mr-stop

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$PROJECT_DIR/.api.pid"

cd "$PROJECT_DIR"

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo "Stopping API server (PID: $PID)..."
        kill "$PID"
        rm -f "$PID_FILE"
        echo "✅ API server stopped"
    else
        echo "⚠️  API server not running (stale PID file)"
        rm -f "$PID_FILE"
    fi
else
    echo "⚠️  No PID file found. API server may not be running."
    echo ""
    echo "To manually stop:"
    echo "  pkill -f 'uvicorn app.main:app'"
    echo "Or kill processes using the virtual environment:"
    echo "  pkill -f '$PROJECT_DIR/venv/bin/python'"
fi
