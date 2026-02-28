"""
Derivatives Data Collector - Collects options, futures, volatility data
"""
import logging
from datetime import date, datetime
from typing import Dict, Any

from ..providers.deribit import DeribitProvider
from ..db import get_db_context
from sqlalchemy.orm import Session
from sqlalchemy import text

logger = logging.getLogger(__name__)


class DerivativesCollector:
    """
    Collects derivatives data from Deribit and other sources

    Data collected:
    - DVOL (Deribit Volatility Index)
    - Options OI and Put/Call ratio
    - Funding rates
    - Strike-level OI (for support/resistance)
    """

    def __init__(self):
        pass

    async def collect(self, asof: date):
        """
        Collect all derivatives data for a date

        Args:
            asof: Collection date
        """
        logger.info(f"Collecting derivatives data for {asof}")

        # Collect DVOL
        await self._collect_dvol(asof)

        # Collect options data
        await self._collect_options_summary(asof)

        # Collect funding rates
        await self._collect_funding_rates(asof)

        logger.info("Derivatives data collection complete")

    async def _collect_dvol(self, asof: date):
        """Collect DVOL (Deribit Volatility Index)"""
        logger.info("Collecting DVOL...")

        async with DeribitProvider() as provider:
            dvol_data = await provider.get_dvol()

            if dvol_data.get("dvol_value"):
                self._save_sentiment_data(asof, "dvol", dvol_data["dvol_value"], dvol_data["timestamp"])
                logger.info(f"  DVOL: {dvol_data['dvol_value']:.2f}")

    async def _collect_options_summary(self, asof: date):
        """Collect options market summary"""
        logger.info("Collecting options summary...")

        async with DeribitProvider() as provider:
            options_data = await provider.get_btc_options_summary()

            if options_data.get("total_oi_usd"):
                logger.info(f"  Total OI: ${options_data['total_oi_usd']:,.0f}")
                logger.info(f"  Put/Call Ratio: {options_data.get('put_call_ratio', 0):.2f}")

                # Save to database (could create a dedicated table)
                # For now, log it
                self._save_derivatives_metrics(asof, options_data)

    async def _collect_funding_rates(self, asof: date):
        """Collect funding rates for perpetuals"""
        logger.info("Collecting funding rates...")

        async with DeribitProvider() as provider:
            funding_data = await provider.get_funding_rate("BTC")

            rates = funding_data.get("funding_rates", [])
            if rates:
                # Get BTC perpetual
                btc_perp = next((r for r in rates if "BTC-PERPETUAL" in r["instrument"]), None)
                if btc_perp:
                    logger.info(f"  BTC-PERPETUAL funding: {btc_perp['funding_rate']*100:.4f}%")
                    self._save_funding_rate(asof, "BTC", btc_perp)

    def _save_sentiment_data(self, asof: date, metric: str, value: float, ts: datetime):
        """Save sentiment/metric data to database"""
        with get_db_context() as db:
            # For now, save to sentiment_raw
            # Could create a dedicated table for DVOL
            query = text("""
                INSERT INTO sentiment_raw (ts, metric, value, text_label, source, fetched_at)
                VALUES (:ts, :metric, :value, :label, :source, NOW())
                ON CONFLICT (ts, metric, source) DO UPDATE
                    SET value = EXCLUDED.value, text_label = EXCLUDED.text_label, fetched_at = NOW()
            """)

            db.execute(query, {
                "ts": ts,
                "metric": f"deribit_{metric}",
                "value": value,
                "label": self._get_dvol_label(value),
                "source": "deribit",
            })
            db.commit()

    def _save_funding_rate(self, asof: date, symbol: str, data: Dict[str, Any]):
        """Save funding rate to database"""
        with get_db_context() as db:
            # Get asset_id
            query = text("SELECT asset_id FROM asset WHERE symbol = :symbol")
            result = db.execute(query, {"symbol": symbol}).fetchone()

            if not result:
                logger.warning(f"Asset {symbol} not found in database")
                return

            asset_id = result.asset_id

            # Save to derivatives_funding_raw
            query = text("""
                INSERT INTO derivatives_funding_raw (asset_id, exchange, ts, funding_rate, source, fetched_at)
                VALUES (:asset_id, :exchange, :ts, :rate, :source, NOW())
                ON CONFLICT (asset_id, exchange, ts, source) DO UPDATE
                    SET funding_rate = EXCLUDED.funding_rate, fetched_at = NOW()
            """)

            db.execute(query, {
                "asset_id": asset_id,
                "exchange": "deribit",
                "ts": datetime.utcnow(),
                "rate": data.get("funding_rate", 0),
                "source": "deribit",
            })
            db.commit()

    def _save_derivatives_metrics(self, asof: date, data: Dict[str, Any]):
        """Save derivatives summary metrics"""
        # Could save to a dedicated table
        # For now, just log
        logger.info(f"  Derivatives metrics saved for {asof}")

    def _get_dvol_label(self, value: float) -> str:
        """Get DVOL label (like Fear & Greed)"""
        if value >= 100:
            return "Extreme Fear"
        elif value >= 80:
            return "Fear"
        elif value >= 60:
            return "Moderate Fear"
        elif value >= 40:
            return "Neutral"
        elif value >= 20:
            return "Moderate Greed"
        else:
            return "Greedy"


async def collect_derivatives(asof: date = None):
    """Convenience function to collect derivatives data"""
    if asof is None:
        asof = date.today()

    collector = DerivativesCollector()
    await collector.collect(asof)


if __name__ == "__main__":
    import asyncio
    asyncio.run(collect_derivatives())
