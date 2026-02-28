#!/usr/bin/env python3
"""
Initial Data Collection Script
Populate database with market data for testing
"""
import asyncio
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import get_db, engine
from app.providers.coingecko import CoinGeckoProvider
from app.providers.alternative_me import AlternativeMeProvider
from app.providers.deribit import DeribitProvider
from sqlalchemy import text
from loguru import logger


async def collect_universe_snapshot():
    """Collect top 20 assets + BTC, ETH"""
    logger.info("Collecting universe snapshot...")

    async with CoinGeckoProvider() as provider:
        # Get universe: BTC/ETH + Top 20
        data = await provider.get_universe(top_n=20)

        async with get_db() as db:
            today = datetime.now().date()

            for rank, item in enumerate(data, 1):
                # Check if asset exists
                result = await db.execute(
                    text("SELECT asset_id FROM asset WHERE symbol = :symbol"),
                    {"symbol": item["symbol"]}
                )
                asset_row = result.fetchone()

                if not asset_row:
                    # Insert new asset
                    await db.execute(
                        text("""
                            INSERT INTO asset (symbol, name, coingecko_id, is_stablecoin, is_wrapped)
                            VALUES (:symbol, :name, :coingecko_id, :is_stablecoin, :is_wrapped)
                            RETURNING asset_id
                        """),
                        {
                            "symbol": item["symbol"],
                            "name": item["name"],
                            "coingecko_id": item.get("id", ""),
                            "is_stablecoin": item.get("is_stablecoin", False),
                            "is_wrapped": item.get("is_wrapped", False)
                        }
                    )

                # Get asset_id
                result = await db.execute(
                    text("SELECT asset_id FROM asset WHERE symbol = :symbol"),
                    {"symbol": item["symbol"]}
                )
                asset_row = result.fetchone()
                asset_id = asset_row[0] if asset_row else None

                if asset_id:
                    # Insert universe snapshot
                    await db.execute(
                        text("""
                            INSERT INTO universe_snapshot (snap_date, rank, asset_id, market_cap_usd, source, fetched_at)
                            VALUES (:snap_date, :rank, :asset_id, :market_cap_usd, :source, :fetched_at)
                            ON CONFLICT (snap_date, rank) DO NOTHING
                        """),
                        {
                            "snap_date": today,
                            "rank": rank,
                            "asset_id": asset_id,
                            "market_cap_usd": item.get("market_cap_usd"),
                            "source": "coingecko",
                            "fetched_at": datetime.now()
                        }
                    )

            await db.commit()
            logger.info(f"✓ Universe snapshot collected: {len(data)} assets")


async def collect_market_overview():
    """Collect global market data"""
    logger.info("Collecting market overview...")

    async with CoinGeckoProvider() as provider:
        data = await provider.get_market_overview()

        async with get_db() as db:
            await db.execute(
                text("""
                    INSERT INTO market_overview_raw (ts, total_mcap_usd, total_volume_usd, btc_dominance, eth_dominance, source, fetched_at)
                    VALUES (:ts, :total_mcap_usd, :total_volume_usd, :btc_dominance, :eth_dominance, :source, :fetched_at)
                    ON CONFLICT (ts, source) DO NOTHING
                """),
                {
                    "ts": datetime.now(),
                    "total_mcap_usd": data.get("total_market_cap_usd"),
                    "total_volume_usd": data.get("total_volume_usd"),
                    "btc_dominance": data.get("btc_dominance"),
                    "eth_dominance": data.get("eth_dominance"),
                    "source": "coingecko",
                    "fetched_at": datetime.now()
                }
            )
            await db.commit()
            logger.info("✓ Market overview collected")


async def collect_fear_greed():
    """Collect Fear & Greed index"""
    logger.info("Collecting Fear & Greed index...")

    async with AlternativeMeProvider() as provider:
        data = await provider.get_fear_greed()

        async with get_db() as db:
            await db.execute(
                text("""
                    INSERT INTO sentiment_raw (ts, metric, value, text_label, source, fetched_at)
                    VALUES (:ts, :metric, :value, :text_label, :source, :fetched_at)
                    ON CONFLICT (ts, metric, source) DO NOTHING
                """),
                {
                    "ts": datetime.now(),
                    "metric": "fear_greed",
                    "value": data.get("value"),
                    "text_label": data.get("text_classification"),
                    "source": "alternative_me",
                    "fetched_at": datetime.now()
                }
            )
            await db.commit()
            logger.info(f"✓ Fear & Greed collected: {data.get('text_classification')} ({data.get('value')})")


async def collect_derivatives_data():
    """Collect derivatives data from Deribit"""
    logger.info("Collecting derivatives data...")

    async with DeribitProvider() as provider:
        # Get BTC DVOL
        dvol = await provider.get_dvol()
        logger.info(f"  BTC DVOL: {dvol.get('btc_volatility')}")

        # Get options summary
        options = await provider.get_btc_options_summary()
        logger.info(f"  Put/Call Ratio: {options.get('put_call_ratio')}")

        # Get funding rate
        funding = await provider.get_funding_rate("BTC")
        logger.info(f"  BTC Funding: {funding.get('funding_rate')}%")

        logger.info("✓ Derivatives data collected (stored in memory for now)")


async def check_database():
    """Check what data we have"""
    async with get_db() as db:
        # Count assets
        result = await db.execute(text("SELECT COUNT(*) FROM asset"))
        asset_count = result.fetchone()[0]

        # Count universe snapshots
        result = await db.execute(text("SELECT COUNT(*) FROM universe_snapshot"))
        snapshot_count = result.fetchone()[0]

        # Count market overview
        result = await db.execute(text("SELECT COUNT(*) FROM market_overview_raw"))
        overview_count = result.fetchone()[0]

        # Count sentiment
        result = await db.execute(text("SELECT COUNT(*) FROM sentiment_raw"))
        sentiment_count = result.fetchone()[0]

        logger.info(f"""
📊 Database Status:
  Assets: {asset_count}
  Universe Snapshots: {snapshot_count}
  Market Overview Records: {overview_count}
  Sentiment Records: {sentiment_count}
        """)


async def main():
    """Main data collection workflow"""
    logger.info("🚀 Starting initial data collection...")
    logger.info("=" * 60)

    try:
        # Collect data
        await collect_universe_snapshot()
        await collect_market_overview()
        await collect_fear_greed()
        await collect_derivatives_data()

        # Check results
        await check_database()

        logger.info("=" * 60)
        logger.info("✅ Initial data collection complete!")

    except Exception as e:
        logger.error(f"❌ Error during data collection: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
