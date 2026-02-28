"""
Universe Collector - Maintains daily Top20 universe snapshot
"""
import logging
from datetime import date, datetime
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import text

from ..providers.coingecko import CoinGeckoProvider
from ..db import get_db_context

logger = logging.getLogger(__name__)


class UniverseCollector:
    """
    Collects and maintains the daily universe snapshot

    Universe definition:
    - BTC + ETH (always included)
    - Top N by market cap (excluding stablecoins, wrapped tokens)
    """

    def __init__(self):
        pass

    async def collect(self, asof: date):
        """
        Collect universe snapshot for a given date

        Args:
            asof: Date to collect for
        """
        logger.info(f"Collecting universe for {asof}")

        # Get universe from CoinGecko
        async with CoinGeckoProvider() as provider:
            universe = await provider.get_universe(
                top_n=20,
                exclude_stablecoins=True,
                exclude_wrapped=True,
            )

        logger.info(f"Got {len(universe)} assets from CoinGecko")

        # Save to database
        with get_db_context() as db:
            self._save_universe(db, asof, universe)

        logger.info(f"Universe snapshot saved for {asof}")

    def _save_universe(
        self,
        db: Session,
        asof: date,
        universe: List[Dict[str, Any]]
    ):
        """Save universe snapshot to database"""

        for asset_data in universe:
            # Ensure asset exists
            self._ensure_asset(db, asset_data)

            # Get asset_id
            asset_id = self._get_asset_id(db, asset_data["symbol"])

            if not asset_id:
                logger.warning(f"Could not find asset_id for {asset_data['symbol']}")
                continue

            # Check if snapshot already exists
            check_query = text("""
                SELECT 1 FROM universe_snapshot
                WHERE snap_date = :asof AND rank = :rank
            """)
            existing = db.execute(
                check_query,
                {"asof": asof, "rank": asset_data["rank"]}
            ).fetchone()

            if existing:
                # Update
                update_query = text("""
                    UPDATE universe_snapshot
                    SET asset_id = :asset_id, market_cap_usd = :mcap,
                        source = :source, fetched_at = NOW()
                    WHERE snap_date = :asof AND rank = :rank
                """)
                db.execute(update_query, {
                    "asset_id": asset_id,
                    "mcap": asset_data.get("market_cap_usd"),
                    "source": "coingecko",
                    "asof": asof,
                    "rank": asset_data["rank"],
                })
            else:
                # Insert
                insert_query = text("""
                    INSERT INTO universe_snapshot
                    (snap_date, rank, asset_id, market_cap_usd, source, fetched_at)
                    VALUES (:asof, :rank, :asset_id, :mcap, :source, NOW())
                """)
                db.execute(insert_query, {
                    "asof": asof,
                    "rank": asset_data["rank"],
                    "asset_id": asset_id,
                    "mcap": asset_data.get("market_cap_usd"),
                    "source": "coingecko",
                })

        db.commit()

    def _ensure_asset(self, db: Session, asset_data: Dict[str, Any]):
        """Ensure asset exists in database"""

        # Check if exists
        check_query = text("""
            SELECT asset_id FROM asset WHERE symbol = :symbol
        """)
        result = db.execute(check_query, {"symbol": asset_data["symbol"]}).fetchone()

        if result:
            return

        # Insert new asset
        insert_query = text("""
            INSERT INTO asset (symbol, name, coingecko_id, created_at)
            VALUES (:symbol, :name, :cg_id, NOW())
            ON CONFLICT (symbol) DO NOTHING
        """)
        db.execute(insert_query, {
            "symbol": asset_data["symbol"],
            "name": asset_data.get("name"),
            "cg_id": asset_data.get("coingecko_id"),
        })
        db.commit()

    def _get_asset_id(self, db: Session, symbol: str) -> int:
        """Get asset_id for symbol"""

        query = text("""
            SELECT asset_id FROM asset WHERE symbol = :symbol
        """)
        result = db.execute(query, {"symbol": symbol}).fetchone()

        return result.asset_id if result else None

    def get_universe_for_date(self, db: Session, asof: date) -> List[str]:
        """Get list of symbols in universe for a date"""

        query = text("""
            SELECT a.symbol
            FROM universe_snapshot us
            JOIN asset a ON us.asset_id = a.asset_id
            WHERE us.snap_date = :asof
            ORDER BY us.rank
        """)

        results = db.execute(query, {"asof": asof}).fetchall()
        return [r.symbol for r in results]
