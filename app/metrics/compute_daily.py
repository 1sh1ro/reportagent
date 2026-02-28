"""
Daily Metrics Computer

Computes daily metrics from raw data tables
"""
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Dict, Any

from sqlalchemy.orm import Session
from sqlalchemy import text

from ..indicators import (
    calculate_sma, calculate_ema, calculate_rsi,
    calculate_volatility, calculate_percentile
)

logger = logging.getLogger(__name__)


class DailyMetricsComputer:
    """
    Compute daily metrics for assets, market, and TradFi
    """

    def __init__(self, db: Session):
        """
        Args:
            db: Database session
        """
        self.db = db

    def compute_asset_metrics(self, asof: date):
        """
        Compute metrics for all assets in universe

        Populates: asset_metrics_daily
        """
        logger.info(f"Computing asset metrics for {asof}")

        # Get universe for date
        universe_query = text("""
            SELECT DISTINCT us.asset_id, a.symbol
            FROM universe_snapshot us
            JOIN asset a ON us.asset_id = a.asset_id
            WHERE us.snap_date = :asof
            ORDER BY us.rank
        """)
        assets = self.db.execute(universe_query, {"asof": asof}).fetchall()

        logger.info(f"Computing metrics for {len(assets)} assets")

        for asset_row in assets:
            try:
                self._compute_single_asset(asof, asset_row.asset_id, asset_row.symbol)
            except Exception as e:
                logger.error(f"Failed to compute metrics for {asset_row.symbol}: {e}")

        logger.info("Asset metrics computation complete")

    def _compute_single_asset(self, asof: date, asset_id: int, symbol: str):
        """Compute metrics for a single asset"""

        # Get OHLCV data for the past 50 days (for MA50 and RSI)
        start_ts = datetime.combine(asof - timedelta(days=60), datetime.min.time())
        end_ts = datetime.combine(asof, datetime.max.time())

        ohlcv_query = text("""
            SELECT ts, open, high, low, close, volume_usd
            FROM ohlcv_raw
            WHERE asset_id = :asset_id AND timeframe = '1d'
            AND ts BETWEEN :start AND :end
            ORDER BY ts
        """)
        ohlcv_results = self.db.execute(
            ohlcv_query,
            {"asset_id": asset_id, "start": start_ts, "end": end_ts}
        ).fetchall()

        if not ohlcv_results:
            logger.warning(f"No OHLCV data for {symbol}")
            return

        # Extract data for indicators
        closes = [float(row.close) for row in ohlcv_results if row.close]
        highs = [float(row.high) for row in ohlcv_results if row.high]
        lows = [float(row.low) for row in ohlcv_results if row.low]
        volumes = [float(row.volume_usd) for row in ohlcv_results if row.volume_usd]

        # Get latest close
        latest_close = closes[-1] if closes else None
        prev_close = closes[-2] if len(closes) > 1 else latest_close

        # Calculate returns
        ret_1d = (latest_close / prev_close - 1) if (latest_close and prev_close and prev_close > 0) else None
        ret_7d = (latest_close / closes[-8] - 1) if len(closes) >= 8 else None
        ret_30d = (latest_close / closes[-31] - 1) if len(closes) >= 31 else None

        # Calculate technical indicators
        ma_20 = calculate_sma(closes, 20)
        ma_50 = calculate_sma(closes, 50)
        rsi_14 = calculate_rsi(closes, 14)
        vol_7d = calculate_volatility(closes, period=7, annualize=False)

        # High/Low for 20d
        high_20d = max(closes[-20:]) if len(closes) >= 20 else None
        low_20d = min(closes[-20:]) if len(closes) >= 20 else None

        # Range (high-low)/close
        range_1d = None
        if latest_close and len(highs) > 0 and len(lows) > 0:
            day_high = highs[-1]
            day_low = lows[-1]
            if latest_close > 0:
                range_1d = (day_high - day_low) / latest_close

        # Volume
        volume_1d = volumes[-1] if volumes else None
        volume_7d_avg = sum(volumes[-7:]) / 7 if len(volumes) >= 7 else None

        # Get derivatives data (if available)
        deriv_metrics = self._get_derivatives_metrics(asof, asset_id)

        # Get flow data (if available)
        flow_metrics = self._get_flow_metrics(asof, asset_id)

        # Insert or update
        upsert_query = text("""
            INSERT INTO asset_metrics_daily
            (asof_date, asset_id, close_usd, ret_1d, ret_7d, ret_30d,
             vol_7d, range_1d, ma_20, ma_50, rsi_14, high_20d, low_20d,
             volume_usd_1d, volume_usd_7d_avg,
             oi_usd, oi_chg_1d, oi_chg_7d, funding_rate, funding_z_30d,
             liq_total_1d, liq_imbalance,
             netflow_1d, netflow_7d, updated_at)
            VALUES
            (:asof, :asset_id, :close, :ret_1d, :ret_7d, :ret_30d,
             :vol_7d, :range_1d, :ma_20, :ma_50, :rsi_14, :high_20d, :low_20d,
             :vol_1d, :vol_7d_avg,
             :oi_usd, :oi_chg_1d, :oi_chg_7d, :funding_rate, :funding_z_30d,
             :liq_total_1d, :liq_imbalance,
             :netflow_1d, :netflow_7d, NOW())
            ON CONFLICT (asof_date, asset_id) DO UPDATE SET
                close_usd = EXCLUDED.close_usd,
                ret_1d = EXCLUDED.ret_1d,
                ret_7d = EXCLUDED.ret_7d,
                ret_30d = EXCLUDED.ret_30d,
                vol_7d = EXCLUDED.vol_7d,
                range_1d = EXCLUDED.range_1d,
                ma_20 = EXCLUDED.ma_20,
                ma_50 = EXCLUDED.ma_50,
                rsi_14 = EXCLUDED.rsi_14,
                high_20d = EXCLUDED.high_20d,
                low_20d = EXCLUDED.low_20d,
                volume_usd_1d = EXCLUDED.volume_usd_1d,
                volume_usd_7d_avg = EXCLUDED.volume_usd_7d_avg,
                oi_usd = EXCLUDED.oi_usd,
                oi_chg_1d = EXCLUDED.oi_chg_1d,
                oi_chg_7d = EXCLUDED.oi_chg_7d,
                funding_rate = EXCLUDED.funding_rate,
                funding_z_30d = EXCLUDED.funding_z_30d,
                liq_total_1d = EXCLUDED.liq_total_1d,
                liq_imbalance = EXCLUDED.liq_imbalance,
                netflow_1d = EXCLUDED.netflow_1d,
                netflow_7d = EXCLUDED.netflow_7d,
                updated_at = NOW()
        """)

        self.db.execute(upsert_query, {
            "asof": asof,
            "asset_id": asset_id,
            "close": latest_close,
            "ret_1d": ret_1d,
            "ret_7d": ret_7d,
            "ret_30d": ret_30d,
            "vol_7d": vol_7d,
            "range_1d": range_1d,
            "ma_20": ma_20,
            "ma_50": ma_50,
            "rsi_14": rsi_14,
            "high_20d": high_20d,
            "low_20d": low_20d,
            "vol_1d": volume_1d,
            "vol_7d_avg": volume_7d_avg,
            "oi_usd": deriv_metrics.get("oi_usd"),
            "oi_chg_1d": deriv_metrics.get("oi_chg_1d"),
            "oi_chg_7d": deriv_metrics.get("oi_chg_7d"),
            "funding_rate": deriv_metrics.get("funding_rate"),
            "funding_z_30d": deriv_metrics.get("funding_z_30d"),
            "liq_total_1d": deriv_metrics.get("liq_total_1d"),
            "liq_imbalance": deriv_metrics.get("liq_imbalance"),
            "netflow_1d": flow_metrics.get("netflow_1d"),
            "netflow_7d": flow_metrics.get("netflow_7d"),
        })

        self.db.commit()

    def _get_derivatives_metrics(self, asof: date, asset_id: int) -> Dict[str, Optional[float]]:
        """Get derivatives metrics for an asset"""

        # For MVP, return empty dict
        # TODO: Implement from derivatives_*_raw tables
        return {}

    def _get_flow_metrics(self, asof: date, asset_id: int) -> Dict[str, Optional[float]]:
        """Get flow metrics for an asset"""

        # For MVP, return empty dict
        # TODO: Implement from flows_exchange_netflow_raw table
        return {}

    def compute_market_metrics(self, asof: date):
        """
        Compute market-level metrics

        Populates: market_metrics_daily
        """
        logger.info(f"Computing market metrics for {asof}")

        # Get market overview from raw table
        market_query = text("""
            SELECT total_mcap_usd, total_volume_usd, btc_dominance, eth_dominance
            FROM market_overview_raw
            WHERE DATE(ts) = :asof
            ORDER BY ts DESC
            LIMIT 1
        """)
        market_row = self.db.execute(market_query, {"asof": asof}).fetchone()

        if not market_row:
            logger.warning(f"No market overview data for {asof}")
            return

        # Get asset returns for breadth calculation
        breadth_query = text("""
            SELECT ret_1d
            FROM asset_metrics_daily am
            JOIN universe_snapshot us ON am.asset_id = us.asset_id
            WHERE am.asof_date = :asof AND us.snap_date = :asof
        """)
        breadth_results = self.db.execute(breadth_query, {"asof": asof}).fetchall()

        # Calculate breadth metrics
        returns = [float(r.ret_1d) for r in breadth_results if r.ret_1d is not None]

        advancers = sum(1 for r in returns if r > 0)
        decliners = sum(1 for r in returns if r < 0)
        unchanged = len(returns) - advancers - decliners

        top20_ret_median = sorted(returns)[len(returns)//2] if returns else None
        top20_ret_mean = sum(returns) / len(returns) if returns else None

        # Get fear_greed
        sentiment_query = text("""
            SELECT value
            FROM sentiment_raw
            WHERE metric = 'fear_greed' AND DATE(ts) = :asof
            ORDER BY ts DESC
            LIMIT 1
        """)
        sentiment_row = self.db.execute(sentiment_query, {"asof": asof}).fetchone()
        fear_greed = float(sentiment_row.value) if sentiment_row else None

        # Get liquidations
        liq_total_1d = self._get_total_liquidations(asof)

        # Get OI change
        oi_total_chg_1d = self._get_oi_change(asof)

        # Insert
        upsert_query = text("""
            INSERT INTO market_metrics_daily
            (asof_date, total_mcap_usd, total_volume_usd, btc_dominance, eth_dominance,
             top20_ret_median, top20_ret_mean, advancers, decliners, unchanged,
             fear_greed, liq_total_1d, oi_total_usd, oi_total_chg_1d, updated_at)
            VALUES
            (:asof, :mcap, :volume, :btc_dom, :eth_dom,
             :ret_med, :ret_mean, :adv, :decl, :unch,
             :fg, :liq, :oi, :oi_chg, NOW())
            ON CONFLICT (asof_date) DO UPDATE SET
                total_mcap_usd = EXCLUDED.total_mcap_usd,
                total_volume_usd = EXCLUDED.total_volume_usd,
                btc_dominance = EXCLUDED.btc_dominance,
                eth_dominance = EXCLUDED.eth_dominance,
                top20_ret_median = EXCLUDED.top20_ret_median,
                top20_ret_mean = EXCLUDED.top20_ret_mean,
                advancers = EXCLUDED.advancers,
                decliners = EXCLUDED.decliners,
                unchanged = EXCLUDED.unchanged,
                fear_greed = EXCLUDED.fear_greed,
                liq_total_1d = EXCLUDED.liq_total_1d,
                oi_total_usd = EXCLUDED.oi_total_usd,
                oi_total_chg_1d = EXCLUDED.oi_total_chg_1d,
                updated_at = NOW()
        """)

        self.db.execute(upsert_query, {
            "asof": asof,
            "mcap": float(market_row.total_mcap_usd) if market_row.total_mcap_usd else None,
            "volume": float(market_row.total_volume_usd) if market_row.total_volume_usd else None,
            "btc_dom": float(market_row.btc_dominance) if market_row.btc_dominance else None,
            "eth_dom": float(market_row.eth_dominance) if market_row.eth_dominance else None,
            "ret_med": top20_ret_median,
            "ret_mean": top20_ret_mean,
            "adv": advancers,
            "decl": decliners,
            "unch": unchanged,
            "fg": fear_greed,
            "liq": liq_total_1d,
            "oi": None,  # TODO
            "oi_chg": oi_total_chg_1d,
        })

        self.db.commit()
        logger.info("Market metrics computed")

    def _get_total_liquidations(self, asof: date) -> Optional[float]:
        """Get total liquidations for the date"""
        # TODO: Implement from derivatives_liquidations_raw
        return None

    def _get_oi_change(self, asof: date) -> Optional[float]:
        """Get OI change for the date"""
        # TODO: Implement from derivatives_oi_raw
        return None

    def compute_tradfi_metrics(self, asof: date):
        """
        Compute TradFi metrics

        Populates: tradfi_metrics_daily
        """
        logger.info(f"Computing TradFi metrics for {asof}")

        # Get 8 days of data (for 7D return calculation)
        start_ts = datetime.combine(asof - timedelta(days=8), datetime.min.time())
        end_ts = datetime.combine(asof, datetime.max.time())

        tradfi_query = text("""
            SELECT ticker, ts, close
            FROM tradfi_ohlcv_raw
            WHERE timeframe = '1d' AND ts BETWEEN :start AND :end
            ORDER BY ticker, ts
        """)
        results = self.db.execute(tradfi_query, {"start": start_ts, "end": end_ts}).fetchall()

        if not results:
            logger.warning("No TradFi data available")
            return

        # Group by ticker
        ticker_data: Dict[str, List[Dict]] = {}
        for row in results:
            if row.ticker not in ticker_data:
                ticker_data[row.ticker] = []
            ticker_data[row.ticker].append({
                "ts": row.ts,
                "close": float(row.close) if row.close else None,
            })

        # Compute metrics for each ticker
        metrics = {}
        for ticker, data in ticker_data.items():
            if len(data) < 2:
                continue

            data = sorted(data, key=lambda x: x["ts"])
            closes = [d["close"] for d in data if d["close"]]

            if len(closes) < 2:
                continue

            latest = closes[-1]
            prev = closes[-2]
            prev_7d = closes[-8] if len(closes) >= 8 else prev

            ret_1d = (latest / prev - 1) if prev > 0 else None
            ret_7d = (latest / prev_7d - 1) if prev_7d > 0 else None

            # Map ticker to our internal names
            if ticker == "^GSPC":
                metrics["spx"] = {"close": latest, "ret_1d": ret_1d, "ret_7d": ret_7d}
            elif ticker == "^NDX":
                metrics["ndx"] = {"close": latest, "ret_1d": ret_1d, "ret_7d": ret_7d}
            elif ticker == "^DXY":
                metrics["dxy"] = {"close": latest, "ret_1d": ret_1d, "ret_7d": ret_7d}
            elif ticker == "^US10Y":
                metrics["us10y"] = {"close": latest, "chg_bp_1d": (latest - prev) * 100}
            elif ticker == "GC=F":
                metrics["gold"] = {"close": latest, "ret_1d": ret_1d, "ret_7d": ret_7d}

        # Insert
        upsert_query = text("""
            INSERT INTO tradfi_metrics_daily
            (asof_date, spx_close, spx_ret_1d, spx_ret_7d,
             ndx_close, ndx_ret_1d, ndx_ret_7d,
             dxy_close, dxy_ret_1d, dxy_ret_7d,
             us10y_close, us10y_chg_bp_1d,
             gold_close, gold_ret_1d, gold_ret_7d, updated_at)
            VALUES
            (:asof, :spx_c, :spx_r1, :spx_r7,
             :ndx_c, :ndx_r1, :ndx_r7,
             :dxy_c, :dxy_r1, :dxy_r7,
             :us10y_c, :us10y_chg,
             :gold_c, :gold_r1, :gold_r7, NOW())
            ON CONFLICT (asof_date) DO UPDATE SET
                spx_close = EXCLUDED.spx_close,
                spx_ret_1d = EXCLUDED.spx_ret_1d,
                spx_ret_7d = EXCLUDED.spx_ret_7d,
                ndx_close = EXCLUDED.ndx_close,
                ndx_ret_1d = EXCLUDED.ndx_ret_1d,
                ndx_ret_7d = EXCLUDED.ndx_ret_7d,
                dxy_close = EXCLUDED.dxy_close,
                dxy_ret_1d = EXCLUDED.dxy_ret_1d,
                dxy_ret_7d = EXCLUDED.dxy_ret_7d,
                us10y_close = EXCLUDED.us10y_close,
                us10y_chg_bp_1d = EXCLUDED.us10y_chg_bp_1d,
                gold_close = EXCLUDED.gold_close,
                gold_ret_1d = EXCLUDED.gold_ret_1d,
                gold_ret_7d = EXCLUDED.gold_ret_7d,
                updated_at = NOW()
        """)

        self.db.execute(upsert_query, {
            "asof": asof,
            "spx_c": metrics.get("spx", {}).get("close"),
            "spx_r1": metrics.get("spx", {}).get("ret_1d"),
            "spx_r7": metrics.get("spx", {}).get("ret_7d"),
            "ndx_c": metrics.get("ndx", {}).get("close"),
            "ndx_r1": metrics.get("ndx", {}).get("ret_1d"),
            "ndx_r7": metrics.get("ndx", {}).get("ret_7d"),
            "dxy_c": metrics.get("dxy", {}).get("close"),
            "dxy_r1": metrics.get("dxy", {}).get("ret_1d"),
            "dxy_r7": metrics.get("dxy", {}).get("ret_7d"),
            "us10y_c": metrics.get("us10y", {}).get("close"),
            "us10y_chg": metrics.get("us10y", {}).get("chg_bp_1d"),
            "gold_c": metrics.get("gold", {}).get("close"),
            "gold_r1": metrics.get("gold", {}).get("ret_1d"),
            "gold_r7": metrics.get("gold", {}).get("ret_7d"),
        })

        self.db.commit()
        logger.info("TradFi metrics computed")

    def compute_sector_metrics(self, asof: date):
        """
        Compute sector-level metrics

        Populates: sector_metrics_daily
        """
        logger.info(f"Computing sector metrics for {asof}")

        from ..config import ASSET_SECTORS

        # Get all asset metrics with sectors
        query = text("""
            SELECT a.symbol, am.ret_1d, am.ret_7d, am.ret_30d, am.volume_usd_1d, am.close_usd
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date = :asof
        """)
        results = self.db.execute(query, {"asof": asof}).fetchall()

        # Group by sector
        sector_data: Dict[str, List[Dict]] = {}
        for row in results:
            sector = ASSET_SECTORS.get(row.symbol, "Other")
            if sector not in sector_data:
                sector_data[sector] = []

            sector_data[sector].append({
                "ret_1d": float(row.ret_1d) if row.ret_1d else None,
                "ret_7d": float(row.ret_7d) if row.ret_7d else None,
                "ret_30d": float(row.ret_30d) if row.ret_30d else None,
                "volume": float(row.volume_usd_1d) if row.volume_usd_1d else None,
                "mcap": float(row.close_usd) if row.close_usd else None,
            })

        # Compute sector metrics
        total_volume = sum(
            d["volume"] for data in sector_data.values() for d in data if d["volume"]
        )
        total_mcap = sum(
            d["mcap"] for data in sector_data.values() for d in data if d["mcap"]
        )

        for sector, data in sector_data.items():
            rets_1d = [d["ret_1d"] for d in data if d["ret_1d"] is not None]
            rets_7d = [d["ret_7d"] for d in data if d["ret_7d"] is not None]
            rets_30d = [d["ret_30d"] for d in data if d["ret_30d"] is not None]

            sector_ret_1d = sum(rets_1d) / len(rets_1d) if rets_1d else None
            sector_ret_7d = sum(rets_7d) / len(rets_7d) if rets_7d else None
            sector_ret_30d = sum(rets_30d) / len(rets_30d) if rets_30d else None

            sector_volume = sum(d["volume"] for d in data if d["volume"])
            sector_mcap = sum(d["mcap"] for d in data if d["mcap"])

            volume_share = sector_volume / total_volume if total_volume > 0 else None
            mcap_share = sector_mcap / total_mcap if total_mcap > 0 else None

            # Insert
            upsert_query = text("""
                INSERT INTO sector_metrics_daily
                (asof_date, sector, ret_1d, ret_7d, ret_30d, volume_share, mcap_share, updated_at)
                VALUES (:asof, :sector, :ret_1d, :ret_7d, :ret_30d, :vol_share, :mcap_share, NOW())
                ON CONFLICT (asof_date, sector) DO UPDATE SET
                    ret_1d = EXCLUDED.ret_1d,
                    ret_7d = EXCLUDED.ret_7d,
                    ret_30d = EXCLUDED.ret_30d,
                    volume_share = EXCLUDED.volume_share,
                    mcap_share = EXCLUDED.mcap_share,
                    updated_at = NOW()
            """)

            self.db.execute(upsert_query, {
                "asof": asof,
                "sector": sector,
                "ret_1d": sector_ret_1d,
                "ret_7d": sector_ret_7d,
                "ret_30d": sector_ret_30d,
                "vol_share": volume_share,
                "mcap_share": mcap_share,
            })

        self.db.commit()
        logger.info("Sector metrics computed")
