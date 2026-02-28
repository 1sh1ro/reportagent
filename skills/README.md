# Market Report Agent Skills

Claude Code skills for crypto market analysis and reporting.

## Available Skills

| Skill | Description |
|-------|-------------|
| `universe` | Get Top20 crypto universe (BTC/ETH + top by market cap) |
| `metrics` | Get daily market metrics (prices, returns, volatility, etc.) |
| `conclusions` | Generate 5-dimension market analysis (risk, trend, deleveraging, liquidity, rotation) |
| `charts` | Generate 8 market charts (price, market cap, returns, liquidations, flows, etc.) |
| `report-daily` | Generate complete daily report (Markdown/HTML/PDF) |
| `status` | Check system status and data availability |

## Quick Start

```bash
# 1. Install skills
./install.sh

# 2. Start API server
cd ..
uvicorn app.main:app --reload

# 3. Use in Claude Code
# Just ask questions like:
# - "What's the market status today?"
# - "Generate a daily report"
# - "Show me the conclusions"
```

## Usage Examples

```bash
# Check system status
mr-status

# Get current universe
mr-universe

# Get yesterday's universe
mr-universe --date yesterday

# Get market metrics
mr-metrics

# Generate conclusions (conservative mode)
mr-conclusions --mode conservative

# Generate charts
mr-charts

# Generate full daily report
mr-report-daily --format md html
```

## Requirements

- Python 3.11+
- API server running (`uvicorn app.main:app`)
- Database configured

See [../README.md](../README.md) for full setup instructions.

## Documentation

- [Skills Integration Guide](../docs/CLAUDE_CODE_SKILLS.md) - Detailed guide for Claude Code integration
- [Implementation Guide](../docs/IMPLEMENTATION_GUIDE.md) - Architecture and API details
- [README](../README.md) - Project overview

## Files

- `*.sh` - Executable skill scripts
- `*.skill` - Skill documentation
- `install.sh` - Installation script
