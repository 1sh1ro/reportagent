#!/usr/bin/env python3
"""
Initialize database by executing SQL files directly
"""
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import engine
from sqlalchemy import text

def load_sql_file(filepath):
    """Load and split SQL file into statements"""
    with open(filepath, 'r') as f:
        content = f.read()

    # Split by semicolon but preserve procedural blocks
    statements = []
    current = []
    in_comment = False

    for line in content.split('\n'):
        # Skip comment blocks
        if '--' in line:
            line = line[:line.index('--')]

        line = line.strip()
        if not line:
            continue

        current.append(line)

        # Check if line ends with semicolon
        if line.endswith(';'):
            stmt = ' '.join(current)
            if stmt and not stmt.isspace():
                statements.append(stmt)
            current = []

    return statements

def init_database():
    """Initialize database schema"""
    sql_dir = Path(__file__).parent.parent / "sql"

    with engine.begin() as conn:
        # Process raw schema
        raw_schema = sql_dir / "001_schema_raw.sql"
        print(f"Loading {raw_schema.name}...")
        statements = load_sql_file(raw_schema)
        for stmt in statements:
            try:
                conn.execute(text(stmt))
            except Exception as e:
                if "already exists" not in str(e):
                    print(f"  Warning: {e}")

        # Process metrics schema
        metrics_schema = sql_dir / "002_schema_metrics.sql"
        print(f"Loading {metrics_schema.name}...")
        statements = load_sql_file(metrics_schema)
        for stmt in statements:
            try:
                conn.execute(text(stmt))
            except Exception as e:
                if "already exists" not in str(e):
                    print(f"  Warning: {e}")

    # Verify tables
    with engine.begin() as conn:
        result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"))
        tables = [row[0] for row in result.fetchall()]
        print(f"\n✓ Created {len(tables)} tables:")
        for table in tables[:10]:
            print(f"  - {table}")
        if len(tables) > 10:
            print(f"  ... and {len(tables) - 10} more")

if __name__ == "__main__":
    print("🚀 Initializing database...")
    print("=" * 60)
    init_database()
    print("=" * 60)
    print("✅ Database initialization complete!")
