#!/bin/bash
# Restart Skill - Restart the API server
# Usage: mr-restart

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Stop first
"$SCRIPT_DIR/stop.sh"

# Wait a moment
sleep 2

# Start again
echo ""
echo "Restarting API server..."

PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_DIR"

# Get venv path
if [ -f .venv_path ]; then
    VENV_DIR=$(cat .venv_path)
else
    VENV_DIR="$PROJECT_DIR/venv"
fi

# Check if venv exists
if [ ! -d "$VENV_DIR" ]; then
    echo "❌ Virtual environment not found. Run 'mr-init' first."
    exit 1
fi

# Start API using venv python
nohup "$VENV_DIR/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > logs/api.log 2>&1 &
API_PID=$!

# Save PID
echo $API_PID > .api.pid

# Wait for API to be ready
echo "Waiting for API to start..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ API server restarted (PID: $API_PID)"
        break
    fi
    sleep 1
done
