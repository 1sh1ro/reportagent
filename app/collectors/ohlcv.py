"""
OHLCV Collector - Collects price data from CoinGecko
"""
import logging
from datetime import date, datetime
from typing import List
from sqlalchemy.orm import Session
from sqlalchemy import text

from ..providers.coingecko import CoinGeckoProvider
from ..db import get_db_context

logger = logging.getLogger(__name__)


class OHLCVCollector:
    """
    Collects OHLCV data for universe assets
    """

    def __init__(self):
        pass

    async def collect(self, asof: date, days_back: int = 30):
        """
        Collect OHLCV data for a date range

        Args:
            asof: End date
            days_back: Number of days to collect
        """
        logger.info(f"Collecting OHLCV for {asof} - {days_back} days")

        # Get universe symbols
        with get_db_context() as db:
            from ..collectors.universe import UniverseCollector
            uc = UniverseCollector()
            symbols = uc.get_universe_for_date(db, asof)

        if not symbols:
            logger.warning("No universe found - skipping OHLCV collection")
            return

        logger.info(f"Collecting OHLCV for {len(symbols)} assets")

        # Collect for each asset
        async with CoinGeckoProvider() as provider:
            for symbol in symbols:
                try:
                    await self._collect_asset(provider, db, symbol, asof, days_back)
                except Exception as e:
                    logger.error(f"Failed to collect OHLCV for {symbol}: {e}")

        logger.info("OHLCV collection complete")

    async def _collect_asset(
        self,
        provider: CoinGeckoProvider,
        db: Session,
        symbol: str,
        asof: date,
        days_back: int
    ):
        """Collect OHLCV for a single asset"""

        # Get coingecko_id
        asset_id, coingecko_id = self._get_asset_info(db, symbol)
        if not coingecko_id:
            logger.warning(f"No coingecko_id for {symbol}")
            return

        # Fetch OHLCV data
        ohlcv_data = await provider.get_coin_ohlcv(coingecko_id, days=days_back)

        if not ohlcv_data:
            logger.warning(f"No OHLCV data for {symbol}")
            return

        # Save to database
        self._save_ohlcv(db, asset_id, ohlcv_data, asof)

    def _get_asset_info(self, db: Session, symbol: str) -> tuple:
        """Get asset_id and coingecko_id for symbol"""

        query = text("""
            SELECT asset_id, coingecko_id FROM asset WHERE symbol = :symbol
        """)
        result = db.execute(query, {"symbol": symbol}).fetchone()

        if result:
            return result.asset_id, result.coingecko_id
        return None, None

    def _save_ohlcv(
        self,
        db: Session,
        asset_id: int,
        ohlcv_data: List[dict],
        asof: date
    ):
        """Save OHLCV data to database"""

        for entry in ohlcv_data:
            # Check if exists
            check_query = text("""
                SELECT 1 FROM ohlcv_raw
                WHERE asset_id = :asset_id AND ts = :ts AND timeframe = '1d'
            """)
            existing = db.execute(check_query, {
                "asset_id": asset_id,
                "ts": entry["ts"],
            }).fetchone()

            if existing:
                # Update
                update_query = text("""
                    UPDATE ohlcv_raw
                    SET open = :open, high = :high, low = :low,
                        close = :close, volume_usd = :volume,
                        fetched_at = NOW()
                    WHERE asset_id = :asset_id AND ts = :ts AND timeframe = '1d'
                """)
                db.execute(update_query, {
                    "asset_id": asset_id,
                    "ts": entry["ts"],
                    "open": entry["open"],
                    "high": entry["high"],
                    "low": entry["low"],
                    "close": entry["close"],
                    "volume": entry.get("volume"),  # CoinGecko OHLCV doesn't include volume
                })
            else:
                # Insert
                insert_query = text("""
                    INSERT INTO ohlcv_raw
                    (asset_id, ts, timeframe, open, high, low, close, volume_usd, source, fetched_at)
                    VALUES (:asset_id, :ts, '1d', :open, :high, :low, :close, :volume, 'coingecko', NOW())
                    ON CONFLICT (asset_id, ts, timeframe, source) DO UPDATE
                    SET open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low,
                        close = EXCLUDED.close, volume_usd = EXCLUDED.volume_usd,
                        fetched_at = NOW()
                """)
                db.execute(insert_query, {
                    "asset_id": asset_id,
                    "ts": entry["ts"],
                    "open": entry["open"],
                    "high": entry["high"],
                    "low": entry["low"],
                    "close": entry["close"],
                    "volume": None,  # CoinGecko OHLCV API doesn't return volume
                })

        db.commit()
