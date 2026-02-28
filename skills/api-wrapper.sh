#!/bin/bash
# Helper function to ensure API is running
# Source this in other scripts: source api-wrapper.sh

ensure_api_running() {
    local max_wait=10
    local api_base="${API_BASE:-http://localhost:8000}"

    # Check if API is already running
    if curl -s "$api_base/health" > /dev/null 2>&1; then
        return 0
    fi

    # API not running - try to start it
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

    echo "⚠️  API not running. Starting..." >&2

    cd "$PROJECT_DIR"

    # Get venv path
    if [ -f .venv_path ]; then
        VENV_DIR=$(cat .venv_path)
    else
        VENV_DIR="$PROJECT_DIR/venv"
    fi

    # Check if venv exists
    if [ ! -d "$VENV_DIR" ]; then
        echo "❌ Virtual environment not found. Run 'mr-init' first." >&2
        return 1
    fi

    # Start API using venv python
    nohup "$VENV_DIR/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > /dev/null 2>&1 &
    local pid=$!

    # Save PID
    echo $pid > .api.pid

    # Wait for it to be ready
    for i in $(seq 1 $max_wait); do
        if curl -s "$api_base/health" > /dev/null 2>&1; then
            echo "✅ API started" >&2
            return 0
        fi
        sleep 1
    done

    echo "❌ API failed to start. Run 'mr-init' first." >&2
    return 1
}
