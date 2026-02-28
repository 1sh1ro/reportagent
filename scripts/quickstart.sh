#!/bin/bash
# Quick Start Script for Market Report Agent

set -e

echo "=========================================="
echo "Market Report Agent - Quick Start"
echo "=========================================="

# 1. Check Python version
echo ""
echo "Step 1: Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Found Python $python_version"

# 2. Create virtual environment (optional)
echo ""
read -p "Create virtual environment? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    echo "Virtual environment activated"
fi

# 3. Install dependencies
echo ""
echo "Step 2: Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# 4. Setup environment
echo ""
echo "Step 3: Setting up environment..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env file - please edit with your configuration"
    echo "Minimum required: DATABASE_URL"
else
    echo ".env file already exists"
fi

# 5. Setup database
echo ""
read -p "Initialize database now? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Initializing database..."
    python -c "from app.db import init_db; init_db()"
    echo "Database initialized"
fi

# 6. Create output directories
echo ""
echo "Step 4: Creating output directories..."
mkdir -p assets/charts
mkdir -p assets/reports
mkdir -p logs
echo "Directories created"

# 7. Test data collection
echo ""
read -p "Test data collection? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Testing CoinGecko connection..."
    python -m app.providers.coingecko
fi

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Edit .env with your configuration"
echo "2. Run: python scripts/run_daily.py --asof yesterday"
echo "3. Start API: uvicorn app.main:app --reload"
echo ""
echo "For more info, see README.md"
