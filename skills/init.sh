#!/bin/bash
# Init Skill - One-click initialization of Market Report Agent
# Usage: mr-init

set -e

echo "=========================================="
echo "Market Report Agent - One-Click Init"
echo "=========================================="
echo ""

# Get the real script path (resolve symlinks)
SCRIPT_SOURCE="${BASH_SOURCE[0]}"
while [ -h "$SCRIPT_SOURCE" ]; do
    SCRIPT_DIR="$(cd -P "$(dirname "$SCRIPT_SOURCE")" && pwd)"
    SCRIPT_SOURCE="$(readlink "$SCRIPT_SOURCE")"
done
SCRIPT_DIR="$(cd -P "$(dirname "$SCRIPT_SOURCE")" && pwd)"

# Get project directory (parent of skills directory)
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_DIR"

echo "📁 Project directory: $PROJECT_DIR"
echo ""

# Verify we're in the right place
if [ ! -f "requirements.txt" ] || [ ! -d "app" ]; then
    echo "❌ Error: Not in the correct project directory"
    echo "   Expected to find: requirements.txt and app/ directory"
    echo "   Current directory: $PROJECT_DIR"
    exit 1
fi

# Step 1: Check Python
echo "Step 1: Checking Python..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 not found. Please install Python 3.11+"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | awk '{print $2}')
echo "✅ Found Python $PYTHON_VERSION"

# Step 2: Setup virtual environment
echo ""
echo "Step 2: Setting up virtual environment..."

VENV_DIR="$PROJECT_DIR/venv"

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment in $VENV_DIR ..."
    python3 -m venv "$VENV_DIR"
    echo "✅ Virtual environment created"
else
    echo "✅ Virtual environment already exists at $VENV_DIR"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source "$VENV_DIR/bin/activate"

# Update pip
echo "Upgrading pip..."
pip install --quiet --upgrade pip setuptools wheel

# Step 3: Install dependencies
echo ""
echo "Step 3: Installing Python dependencies..."
echo "   This may take 2-3 minutes..."

if pip install -q -r requirements.txt; then
    echo "✅ Dependencies installed successfully"
else
    echo "⚠️  Some packages had issues, checking..."
    # Check critical packages
    CRITICAL="fastapi uvicorn sqlalchemy pandas matplotlib jinja2 httpx"
    for pkg in $CRITICAL; do
        if ! pip show $pkg > /dev/null 2>&1; then
            echo "   Installing $pkg..."
            pip install $pkg
        fi
    done
    echo "✅ Dependencies installed"
fi

# Step 4: Verify installation
echo ""
echo "Step 4: Verifying installation..."
MISSING=0

for pkg in fastapi uvicorn sqlalchemy pandas matplotlib jinja2; do
    if ! python -c "import $pkg" 2>/dev/null; then
        echo "  ❌ $pkg not installed"
        MISSING=1
    fi
done

if [ $MISSING -eq 0 ]; then
    echo "✅ All packages verified"
else
    echo "❌ Some packages missing. Trying to install again..."
    pip install fastapi uvicorn sqlalchemy pandas matplotlib jinja2 httpx aiohttp
fi

# Step 5: Setup environment
echo ""
echo "Step 5: Setting up environment..."

# Use SQLite by default
export DATABASE_URL="sqlite://${PROJECT_DIR}/market_report.db"
export API_BASE="http://localhost:8000"
export PATH="$VENV_DIR/bin:$PATH"

# Create .env if not exists
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
    else
        touch .env
    fi
    echo "DATABASE_URL=sqlite://${PROJECT_DIR}/market_report.db" >> .env
    echo "API_BASE=$API_BASE" >> .env
    echo "✅ Created .env file"
else
    # Ensure DATABASE_URL is set
    if ! grep -q "DATABASE_URL" .env; then
        echo "DATABASE_URL=sqlite://${PROJECT_DIR}/market_report.db" >> .env
    fi
    echo "✅ .env file ready"
fi

# Step 6: Initialize database
echo ""
echo "Step 6: Initializing database..."

if python -c "from app.db import init_db, check_db_connection; check_db_connection() or init_db()" 2>/dev/null; then
    echo "✅ Database initialized"
else
    echo "⚠️  Database init had issues (may need manual setup)"
fi

# Step 7: Create output directories
echo ""
echo "Step 7: Creating directories..."
mkdir -p assets/charts
mkdir -p assets/reports
mkdir -p logs
echo "✅ Directories created"

# Step 8: Check if API is running
echo ""
echo "Step 8: Checking API server..."

if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ API server already running"
else
    echo "🚀 Starting API server in background..."

    # Kill any existing API on port 8000
    pkill -f "uvicorn app.main:app" 2>/dev/null || true
    sleep 1

    # Start API in background using venv python
    cd "$PROJECT_DIR"
    nohup "$VENV_DIR/bin/python" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > logs/api.log 2>&1 &
    API_PID=$!

    # Save PID
    echo $API_PID > .api.pid

    # Wait for API to be ready
    echo "   Waiting for API to start..."
    READY=0
    for i in {1..30}; do
        if curl -s http://localhost:8000/health > /dev/null 2>&1; then
            echo "✅ API server started (PID: $API_PID)"
            READY=1
            break
        fi
        sleep 1
        echo "   Waiting... ($i/30)"
    done

    if [ $READY -eq 0 ]; then
        echo "⚠️  API may not have started properly. Check logs/api.log"
    fi
fi

# Step 9: Save venv path
echo ""
echo "Step 9: Saving configuration..."
echo "$VENV_DIR" > .venv_path
echo "$PROJECT_DIR" > .project_path
echo "✅ Configuration saved"

# Step 10: Test connection
echo ""
echo "Step 10: Testing connection..."

sleep 2  # Give API a moment to fully start

if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ API is responding!"
else
    echo "⚠️  API not responding yet. You may need to check manually:"
    echo "   tail logs/api.log"
fi

# Summary
echo ""
echo "=========================================="
echo "✅ Initialization Complete!"
echo "=========================================="
echo ""
echo "Configuration:"
echo "  Project:    $PROJECT_DIR"
echo "  Python:     $PYTHON_VERSION"
echo "  Virtual Env: $VENV_DIR"
echo "  Database:   ${DATABASE_URL}"
echo "  API:        $API_BASE"
echo ""
echo "Quick commands:"
echo "  source venv/bin/activate  # Activate virtual environment"
echo "  mr-status                  # Check system status"
echo "  mr-universe                # Get Top20 universe"
echo "  mr-conclusions             # Generate market analysis"
echo "  mr-report                  # Generate daily report"
echo ""
echo "Management:"
echo "  Stop API:   kill \$(cat .api.pid)"
echo "  Restart:    mr-restart"
echo "  Logs:       tail -f logs/api.log"
echo ""
echo "🎉 Ready to use in Claude Code!"
echo ""
echo "Test with: mr-status"
