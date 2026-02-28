#!/usr/bin/env python3
"""
Insert sample data for testing the Market Report Agent system
"""
import sys
from pathlib import Path
import random
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import engine
from sqlalchemy import text

# Sample assets data
SAMPLE_ASSETS = [
    {"symbol": "BTC", "name": "Bitcoin", "coingecko_id": "bitcoin", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "ETH", "name": "Ethereum", "coingecko_id": "ethereum", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "SOL", "name": "Solana", "coingecko_id": "solana", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "BNB", "name": "BNB", "coingecko_id": "binancecoin", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "XRP", "name": "XRP", "coingecko_id": "ripple", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "ADA", "name": "Cardano", "coingecko_id": "cardano", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "AVAX", "name": "Avalanche", "coingecko_id": "avalanche-2", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "DOGE", "name": "Dogecoin", "coingecko_id": "dogecoin", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "DOT", "name": "Polkadot", "coingecko_id": "polkadot", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "TRX", "name": "TRON", "coingecko_id": "tron", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "LINK", "name": "Chainlink", "coingecko_id": "chainlink", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "MATIC", "name": "Polygon", "coingecko_id": "matic-network", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "UNI", "name": "Uniswap", "coingecko_id": "uniswap", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "LTC", "name": "Litecoin", "coingecko_id": "litecoin", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "ATOM", "name": "Cosmos", "coingecko_id": "cosmos", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "ETC", "name": "Ethereum Classic", "coingecko_id": "ethereum-classic", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "XMR", "name": "Monero", "coingecko_id": "monero", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "XLM", "name": "Stellar", "coingecko_id": "stellar", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "APT", "name": "Aptos", "coingecko_id": "aptos", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "ARB", "name": "Arbitrum", "coingecko_id": "arbitrum", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "OP", "name": "Optimism", "coingecko_id": "optimism", "is_stablecoin": False, "is_wrapped": False},
    {"symbol": "INJ", "name": "Injective", "coingecko_id": "injective-protocol", "is_stablecoin": False, "is_wrapped": False},
]

# Sample price data (approximate)
SAMPLE_PRICES = {
    "BTC": 95000,
    "ETH": 3400,
    "SOL": 240,
    "BNB": 650,
    "XRP": 3.2,
    "ADA": 1.1,
    "AVAX": 42,
    "DOGE": 0.37,
    "DOT": 7.5,
    "TRX": 0.25,
    "LINK": 25,
    "MATIC": 0.52,
    "UNI": 14,
    "LTC": 95,
    "ATOM": 9.8,
    "ETC": 28,
    "XMR": 250,
    "XLM": 0.42,
    "APT": 10.5,
    "ARB": 1.15,
    "OP": 2.1,
    "INJ": 34,
}


def insert_assets():
    """Insert sample assets"""
    with engine.begin() as conn:
        for asset in SAMPLE_ASSETS:
            conn.execute(
                text("""
                    INSERT INTO asset (symbol, name, coingecko_id, is_stablecoin, is_wrapped)
                    VALUES (:symbol, :name, :coingecko_id, :is_stablecoin, :is_wrapped)
                    ON CONFLICT (symbol) DO UPDATE SET
                        name = EXCLUDED.name,
                        coingecko_id = EXCLUDED.coingecko_id
                """),
                asset
            )
        print(f"✓ Inserted {len(SAMPLE_ASSETS)} assets")


def insert_universe_snapshot():
    """Insert universe snapshot for today"""
    today = datetime.now().date()

    with engine.begin() as conn:
        # Use raw connection for SQLite
        dbapi_conn = conn.connection

        # Get asset IDs
        symbols_list = [a["symbol"] for a in SAMPLE_ASSETS[:22]]
        placeholders = ",".join(["?" for _ in symbols_list])
        cursor = dbapi_conn.execute(f"SELECT asset_id, symbol FROM asset WHERE symbol IN ({placeholders})", symbols_list)
        assets = {row[1]: row[0] for row in cursor.fetchall()}

        # Insert universe snapshot
        for rank, asset_data in enumerate(SAMPLE_ASSETS[:22], 1):
            symbol = asset_data["symbol"]
            if symbol in assets:
                dbapi_conn.execute("""
                    INSERT INTO universe_snapshot (snap_date, rank, asset_id, market_cap_usd, source, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT (snap_date, rank) DO UPDATE SET
                        asset_id = excluded.asset_id,
                        market_cap_usd = excluded.market_cap_usd
                """, (
                    today,
                    rank,
                    assets[symbol],
                    SAMPLE_PRICES.get(symbol, 100) * random.randint(1000000, 50000000000),
                    "sample",
                    datetime.now()
                ))
        print(f"✓ Inserted universe snapshot for {today}")


def insert_market_overview():
    """Insert market overview data"""
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO market_overview_raw (ts, total_mcap_usd, total_volume_usd, btc_dominance, eth_dominance, source, fetched_at)
                VALUES (:ts, :total_mcap_usd, :total_volume_usd, :btc_dominance, :eth_dominance, :source, :fetched_at)
            """),
            {
                "ts": datetime.now(),
                "total_mcap_usd": 3200000000000,
                "total_volume_usd": 95000000000,
                "btc_dominance": 52.3,
                "eth_dominance": 12.8,
                "source": "sample",
                "fetched_at": datetime.now()
            }
        )
        print("✓ Inserted market overview")


def insert_sentiment():
    """Insert Fear & Greed data"""
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO sentiment_raw (ts, metric, value, text_label, source, fetched_at)
                VALUES (:ts, :metric, :value, :text_label, :source, :fetched_at)
            """),
            {
                "ts": datetime.now(),
                "metric": "fear_greed",
                "value": 11,
                "text_label": "Extreme Fear",
                "source": "alternative_me",
                "fetched_at": datetime.now()
            }
        )
        print("✓ Inserted Fear & Greed: Extreme Fear (11)")


def insert_ohlcv_data():
    """Insert sample OHLCV data for recent days"""
    with engine.begin() as conn:
        # Use raw connection for SQLite
        dbapi_conn = conn.connection

        # Get asset IDs
        symbols_list = ["BTC", "ETH", "SOL"]
        placeholders = ",".join(["?" for _ in symbols_list])
        cursor = dbapi_conn.execute(f"SELECT asset_id, symbol FROM asset WHERE symbol IN ({placeholders})", symbols_list)
        assets = {row[1]: row[0] for row in cursor.fetchall()}

        # Insert last 7 days of data
        for days_ago in range(7, 0, -1):
            ts = datetime.now() - timedelta(days=days_ago)

            for symbol, asset_id in assets.items():
                base_price = SAMPLE_PRICES.get(symbol, 100)
                # Generate random daily candle
                open_price = base_price * random.uniform(0.98, 1.02)
                high_price = open_price * random.uniform(1.0, 1.05)
                low_price = open_price * random.uniform(0.95, 1.0)
                close_price = open_price * random.uniform(0.98, 1.02)
                volume = base_price * random.randint(100000, 10000000)

                dbapi_conn.execute("""
                    INSERT INTO ohlcv_raw (asset_id, ts, timeframe, open, high, low, close, volume_usd, source, fetched_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT (asset_id, ts, timeframe, source) DO NOTHING
                """, (
                    asset_id,
                    ts,
                    "1d",
                    round(open_price, 2),
                    round(high_price, 2),
                    round(low_price, 2),
                    round(close_price, 2),
                    round(volume, 2),
                    "sample",
                    datetime.now()
                ))

        print("✓ Inserted OHLCV data for BTC/ETH/SOL (last 7 days)")


def check_database():
    """Check what data we have"""
    with engine.begin() as conn:
        # Count assets
        result = conn.execute(text("SELECT COUNT(*) FROM asset"))
        asset_count = result.fetchone()[0]

        # Count universe snapshots
        result = conn.execute(text("SELECT COUNT(*) FROM universe_snapshot"))
        snapshot_count = result.fetchone()[0]

        # Count market overview
        result = conn.execute(text("SELECT COUNT(*) FROM market_overview_raw"))
        overview_count = result.fetchone()[0]

        # Count sentiment
        result = conn.execute(text("SELECT COUNT(*) FROM sentiment_raw"))
        sentiment_count = result.fetchone()[0]

        # Count OHLCV
        result = conn.execute(text("SELECT COUNT(*) FROM ohlcv_raw"))
        ohlcv_count = result.fetchone()[0]

        print(f"""
📊 Database Status:
  Assets: {asset_count}
  Universe Snapshots: {snapshot_count}
  Market Overview Records: {overview_count}
  Sentiment Records: {sentiment_count}
  OHLCV Records: {ohlcv_count}
        """)


def main():
    """Main workflow"""
    print("🚀 Inserting sample data...")
    print("=" * 60)

    try:
        insert_assets()
        insert_universe_snapshot()
        insert_market_overview()
        insert_sentiment()
        insert_ohlcv_data()

        check_database()

        print("=" * 60)
        print("✅ Sample data insertion complete!")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
