"""
Conclusions Engine - 5 Dimension Analysis

Generates market regime conclusions based on metrics and rules:
1. Risk Regime (risk_on / neutral / risk_off)
2. Trend (BTC/ETH: up / range / down)
3. Deleveraging (none / mild / severe)
4. Liquidity/Flow (inflow / neutral / outflow)
5. Rotation (btc_lead / alts_lead / mixed)
"""
from typing import Dict, Any, List, Optional, Tuple
from datetime import date, datetime, timedelta
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import text
import logging

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class ConclusionsEngine:
    """
    Generate daily conclusions from computed metrics

    Output format:
    - regime: labels for 5 dimensions
    - scores: numeric scores (-2 to +2)
    - evidence: bullet points with data backing each conclusion
    """

    def __init__(self, db: Session, mode: str = "default"):
        """
        Args:
            db: Database session
            mode: Analysis mode (default/conservative/aggressive)
        """
        self.db = db
        self.mode = mode
        self.thresholds = self._get_thresholds()

    def _get_thresholds(self) -> Dict[str, Any]:
        """Get thresholds based on mode"""
        base = {
            # Fear & Greed
            "fg_risk_on": settings.fear_greed_risk_on_threshold,
            "fg_risk_off": settings.fear_greed_risk_off_threshold,

            # TradFi returns
            "tradfi_risk_on": settings.tradfi_risk_on_threshold,
            "tradfi_risk_off": settings.tradfi_risk_off_threshold,

            # Deleveraging
            "liq_severe_pct": settings.liquidation_severe_percentile,
            "liq_mild_pct": settings.liquidation_mild_percentile,
            "oi_severe_chg": settings.oi_change_severe_threshold,
            "oi_mild_chg": settings.oi_change_mild_threshold,

            # Rotation
            "alts_outperform": settings.alts_outperform_threshold,
            "btc_lead": settings.btc_lead_threshold,
        }

        # Adjust based on mode
        if self.mode == "conservative":
            base["fg_risk_on"] += 5
            base["fg_risk_off"] -= 5
            base["tradfi_risk_on"] += 0.5
            base["tradfi_risk_off"] -= 0.5

        elif self.mode == "aggressive":
            base["fg_risk_on"] -= 5
            base["fg_risk_off"] += 5
            base["tradfi_risk_on"] -= 0.5
            base["tradfi_risk_off"] += 0.5

        return base

    def generate(self, asof: date) -> Dict[str, Any]:
        """
        Generate conclusions for a given date

        Returns:
            Dict with regime, scores, evidence
        """
        # Fetch metrics
        market_metrics = self._fetch_market_metrics(asof)
        tradfi_metrics = self._fetch_tradfi_metrics(asof)
        asset_metrics = self._fetch_asset_metrics(asof)
        derivatives_metrics = self._fetch_derivatives_metrics(asof)

        # Calculate each dimension
        risk_regime, risk_score, risk_evidence = self._analyze_risk_regime(
            market_metrics, tradfi_metrics
        )

        trend_btc, trend_eth, trend_score, trend_evidence = self._analyze_trend(
            asset_metrics
        )

        deleveraging, del_score, del_evidence = self._analyze_deleveraging(
            derivatives_metrics, asof
        )

        liquidity, liq_score, liq_evidence = self._analyze_liquidity(
            asset_metrics
        )

        rotation, rot_score, rot_evidence = self._analyze_rotation(
            market_metrics, asset_metrics
        )

        # Total score
        total_score = risk_score + trend_score + del_score + liq_score + rot_score

        # Build evidence map
        evidence_map = {
            "risk_regime": risk_evidence,
            "trend": trend_evidence,
            "deleveraging": del_evidence,
            "liquidity": liq_evidence,
            "rotation": rot_evidence,
        }

        # Build evidence list for API response
        evidence_list = [
            {"dimension": dim, "bullets": bullets}
            for dim, bullets in evidence_map.items()
        ]

        return {
            "regime": {
                "risk_regime": risk_regime,
                "trend_btc": trend_btc,
                "trend_eth": trend_eth,
                "deleveraging": deleveraging,
                "liquidity": liquidity,
                "rotation": rotation,
            },
            "scores": {
                "risk_regime": risk_score,
                "trend": trend_score,
                "deleveraging": del_score,
                "liquidity": liq_score,
                "rotation": rot_score,
                "total": total_score,
            },
            "evidence": evidence_list,
            "evidence_map": evidence_map,
        }

    def _fetch_market_metrics(self, asof: date) -> Optional[Dict[str, Any]]:
        """Fetch market metrics for the date"""
        query = text("""
            SELECT
                top20_ret_median, advancers, decliners, fear_greed,
                btc_dominance, eth_dominance
            FROM market_metrics_daily
            WHERE asof_date = :asof
        """)
        result = self.db.execute(query, {"asof": asof}).fetchone()
        if result:
            return {
                "top20_ret_median": float(result.top20_ret_median) if result.top20_ret_median else None,
                "advancers": result.advancers or 0,
                "decliners": result.decliners or 0,
                "fear_greed": float(result.fear_greed) if result.fear_greed else None,
                "btc_dominance": float(result.btc_dominance) if result.btc_dominance else None,
            }
        return None

    def _fetch_tradfi_metrics(self, asof: date) -> Optional[Dict[str, Any]]:
        """Fetch TradFi metrics for the date"""
        query = text("""
            SELECT spx_ret_1d, ndx_ret_1d, dxy_ret_1d
            FROM tradfi_metrics_daily
            WHERE asof_date = :asof
        """)
        result = self.db.execute(query, {"asof": asof}).fetchone()
        if result:
            return {
                "spx_ret_1d": float(result.spx_ret_1d) if result.spx_ret_1d else None,
                "ndx_ret_1d": float(result.ndx_ret_1d) if result.ndx_ret_1d else None,
                "dxy_ret_1d": float(result.dxy_ret_1d) if result.dxy_ret_1d else None,
            }
        return None

    def _fetch_asset_metrics(self, asof: date) -> Dict[str, Any]:
        """Fetch asset metrics for BTC/ETH"""
        query = text("""
            SELECT a.symbol, am.*
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date = :asof
            AND a.symbol IN ('BTC', 'ETH')
        """)
        results = self.db.execute(query, {"asof": asof}).fetchall()

        metrics = {}
        for row in results:
            metrics[row.symbol] = {
                "close_usd": float(row.close_usd) if row.close_usd else None,
                "ret_1d": float(row.ret_1d) if row.ret_1d else None,
                "ret_7d": float(row.ret_7d) if row.ret_7d else None,
                "ma_20": float(row.ma_20) if row.ma_20 else None,
                "ma_50": float(row.ma_50) if row.ma_50 else None,
                "rsi_14": float(row.rsi_14) if row.rsi_14 else None,
                "high_20d": float(row.high_20d) if row.high_20d else None,
                "low_20d": float(row.low_20d) if row.low_20d else None,
                "netflow_1d": float(row.netflow_1d) if row.netflow_1d else None,
                "netflow_7d": float(row.netflow_7d) if row.netflow_7d else None,
            }

        return metrics

    def _fetch_derivatives_metrics(self, asof: date) -> Optional[Dict[str, Any]]:
        """Fetch derivatives metrics from market_metrics_daily"""
        query = text("""
            SELECT
                liq_total_1d, oi_total_chg_1d
            FROM market_metrics_daily
            WHERE asof_date = :asof
        """)
        result = self.db.execute(query, {"asof": asof}).fetchone()
        if result:
            return {
                "liq_total_1d": float(result.liq_total_1d) if result.liq_total_1d else None,
                "oi_total_chg_1d": float(result.oi_total_chg_1d) if result.oi_total_chg_1d else None,
            }

        # Also get historical percentiles
        pct_query = text("""
            SELECT liq_total_1d
            FROM market_metrics_daily
            WHERE asof_date >= :start_date AND asof_date < :asof
            ORDER BY asof_date DESC
            LIMIT 180
        """)
        start_date = asof - timedelta(days=180)
        pct_results = self.db.execute(
            pct_query, {"start_date": start_date, "asof": asof}
        ).fetchall()

        percentiles = None
        if pct_results and result and result.liq_total_1d:
            values = [float(r.liq_total_1d) for r in pct_results if r.liq_total_1d]
            if values:
                import numpy as np
                percentiles = {
                    "p75": float(np.percentile(values, 75)),
                    "p90": float(np.percentile(values, 90)),
                }

        return {
            "liq_total_1d": float(result.liq_total_1d) if result and result.liq_total_1d else None,
            "oi_total_chg_1d": float(result.oi_total_chg_1d) if result and result.oi_total_chg_1d else None,
            "percentiles": percentiles,
        }

    def _analyze_risk_regime(
        self,
        market: Optional[Dict[str, Any]],
        tradfi: Optional[Dict[str, Any]]
    ) -> Tuple[str, int, List[str]]:
        """
        Analyze risk-on vs risk-off conditions

        Uses:
        - TradFi returns (Nasdaq 1D)
        - Fear & Greed
        - Market breadth (Top20 median vs BTC)
        """
        evidence = []
        score = 0

        # Get components
        ndx_ret = tradfi.get("ndx_ret_1d", 0) if tradfi else 0
        fear_greed = market.get("fear_greed", 50) if market else 50

        # Scoring
        ndx_score = 0
        if ndx_ret >= self.thresholds["tradfi_risk_on"]:
            ndx_score = 2
            evidence.append(f"Nasdaq 1D +{ndx_ret:.1f}% (strong risk-on)")
        elif ndx_ret <= self.thresholds["tradfi_risk_off"]:
            ndx_score = -2
            evidence.append(f"Nasdaq 1D {ndx_ret:.1f}% (risk-off)")
        elif ndx_ret > 0:
            ndx_score = 1
            evidence.append(f"Nasdaq 1D +{ndx_ret:.1f}%")
        elif ndx_ret < 0:
            ndx_score = -1
            evidence.append(f"Nasdaq 1D {ndx_ret:.1f}%")

        # Fear & Greed bucket
        if fear_greed >= 70:
            fg_score = 2
            evidence.append(f"Fear & Greed={fear_greed} (Extreme Greed)")
        elif fear_greed >= self.thresholds["fg_risk_on"]:
            fg_score = 1
            evidence.append(f"Fear & Greed={fear_greed} (Greed)")
        elif fear_greed <= self.thresholds["fg_risk_off"]:
            fg_score = -2
            evidence.append(f"Fear & Greed={fear_greed} (Fear)")
        else:
            fg_score = 0
            evidence.append(f"Fear & Greed={fear_greed} (Neutral)")

        # Combined score (0.4 TradFi + 0.3 Fear&Greed + 0.3 Breadth placeholder)
        # TODO: Add breadth component
        score = int(round(0.4 * ndx_score + 0.3 * fg_score))
        score = max(-2, min(2, score))

        # Determine label
        if score >= 1:
            label = "risk_on"
        elif score <= -1:
            label = "risk_off"
        else:
            label = "neutral"

        return label, score, evidence

    def _analyze_trend(
        self,
        assets: Dict[str, Any]
    ) -> Tuple[str, str, int, List[str]]:
        """
        Analyze trend for BTC and ETH

        Uses:
        - Price vs MA20/MA50
        - 7D return
        - RSI
        """
        evidence = []

        # BTC trend
        btc = assets.get("BTC", {})
        btc_trend, btc_score, btc_bullets = self._determine_trend(btc, "BTC")
        evidence.extend(btc_bullets)

        # ETH trend
        eth = assets.get("ETH", {})
        eth_trend, eth_score, eth_bullets = self._determine_trend(eth, "ETH")
        evidence.extend(eth_bullets)

        # Combined score
        combined_score = int(round((btc_score + eth_score) / 2))

        return btc_trend, eth_trend, combined_score, evidence

    def _determine_trend(
        self,
        asset: Dict[str, Any],
        symbol: str
    ) -> Tuple[str, int, List[str]]:
        """
        Determine trend for a single asset

        Rules:
        - UP: close > MA20 > MA50 AND ret_7d > 0 AND RSI >= 55
        - DOWN: close < MA20 < MA50 AND ret_7d < 0 AND RSI <= 45
        - RANGE: otherwise
        """
        bullets = []
        score = 0

        close = asset.get("close_usd")
        ma20 = asset.get("ma_20")
        ma50 = asset.get("ma_50")
        ret_7d = asset.get("ret_7d", 0)
        rsi = asset.get("rsi_14", 50)

        if not all([close, ma20, ma50]):
            return "unknown", 0, [f"{symbol}: Insufficient data"]

        # Check alignment
        ma_up = close > ma20 > ma50
        ma_down = close < ma20 < ma50

        if ma_up and ret_7d > 0 and rsi >= 55:
            trend = "up"
            score = 1
            bullets.append(f"{symbol}: Price > MA20 > MA50")
            bullets.append(f"{symbol}: 7D return {ret_7d:.1f}%, RSI={rsi:.0f}")

            # Bonus for strong uptrend
            if rsi >= 70:
                score = 2
                bullets.append(f"{symbol}: Strong momentum (RSI={rsi:.0f})")

        elif ma_down and ret_7d < 0 and rsi <= 45:
            trend = "down"
            score = -1
            bullets.append(f"{symbol}: Price < MA20 < MA50")
            bullets.append(f"{symbol}: 7D return {ret_7d:.1f}%, RSI={rsi:.0f}")

            # Extra bearish
            if rsi <= 30:
                score = -2
                bullets.append(f"{symbol}: Oversold/weak (RSI={rsi:.0f})")

        else:
            trend = "range"
            score = 0
            bullets.append(f"{symbol}: Range-bound (MA alignment unclear)")

        return trend, score, bullets

    def _analyze_deleveraging(
        self,
        deriv: Optional[Dict[str, Any]],
        asof: date
    ) -> Tuple[str, int, List[str]]:
        """
        Analyze deleveraging activity

        Uses:
        - 24h liquidations (vs p75/p90)
        - OI change (1D)
        - Funding rate z-score (optional)
        """
        evidence = []
        score = 0

        if not deriv:
            return "unknown", 0, ["Derivatives data unavailable"]

        liq_24h = deriv.get("liq_total_1d", 0) or 0
        oi_chg = deriv.get("oi_total_chg_1d", 0) or 0
        pct = deriv.get("percentiles", {})

        # Determine severity
        if pct and liq_24h > 0:
            p75 = pct.get("p75", 0)
            p90 = pct.get("p90", 0)

            if liq_24h >= p90 and oi_chg <= self.thresholds["oi_severe_chg"]:
                label = "severe"
                score = -2
                evidence.append(f"24h liquidations ${liq_24h/1e6:.0f}M (p90+)")
                evidence.append(f"OI {oi_chg:.1f}% 1D (severe deleveraging)")
            elif liq_24h >= p75 or oi_chg <= self.thresholds["oi_mild_chg"]:
                label = "mild"
                score = -1
                evidence.append(f"24h liquidations ${liq_24h/1e6:.0f}M (p75+)")
                if oi_chg < 0:
                    evidence.append(f"OI {oi_chg:.1f}% 1D")
            else:
                label = "none"
                score = 0
                evidence.append(f"24h liquidations ${liq_24h/1e6:.0f}M (normal)")
        else:
            # Fallback to OI change only
            if oi_chg is None:
                label = "unknown"
                score = 0
                evidence.append("OI change data unavailable")
            elif oi_chg <= self.thresholds["oi_severe_chg"]:
                label = "severe"
                score = -2
                evidence.append(f"OI {oi_chg:.1f}% 1D (severe drop)")
            elif oi_chg <= self.thresholds["oi_mild_chg"]:
                label = "mild"
                score = -1
                evidence.append(f"OI {oi_chg:.1f}% 1D (moderate drop)")
            else:
                label = "none"
                score = 0
                evidence.append(f"OI {oi_chg:.1f}% 1D (stable)")

        return label, score, evidence

    def _analyze_liquidity(
        self,
        assets: Dict[str, Any]
    ) -> Tuple[str, int, List[str]]:
        """
        Analyze liquidity flows

        Uses:
        - Exchange netflow (1D and 7D) for BTC/ETH
        - Negative netflow = outflow from exchanges (bullish)
        - Positive netflow = inflow to exchanges (bearish)
        """
        evidence = []
        score = 0

        btc = assets.get("BTC", {})
        eth = assets.get("ETH", {})

        btc_netflow_1d = btc.get("netflow_1d", 0)
        btc_netflow_7d = btc.get("netflow_7d", 0)
        eth_netflow_1d = eth.get("netflow_1d", 0)
        eth_netflow_7d = eth.get("netflow_7d", 0)

        # Simple heuristic: outflow is bullish
        btc_outflow = btc_netflow_1d is not None and btc_netflow_1d < 0
        eth_outflow = eth_netflow_1d is not None and eth_netflow_1d < 0

        btc_outflow_7d = btc_netflow_7d is not None and btc_netflow_7d < 0
        eth_outflow_7d = eth_netflow_7d is not None and eth_netflow_7d < 0

        if btc_outflow and eth_outflow and btc_outflow_7d and eth_outflow_7d:
            label = "outflow"
            score = 1
            evidence.append("BTC/ETH: Net outflow from exchanges (bullish)")
            if btc_netflow_1d:
                evidence.append(f"BTC netflow: ${btc_netflow_1d/1e6:.0f}M (24h)")
            if eth_netflow_1d:
                evidence.append(f"ETH netflow: ${eth_netflow_1d/1e6:.0f}M (24h)")
        elif not btc_outflow and not eth_outflow:
            label = "inflow"
            score = -1
            evidence.append("BTC/ETH: Net inflow to exchanges (potential sell pressure)")
        else:
            label = "neutral"
            score = 0
            evidence.append("BTC/ETH: Mixed flow signals")

        return label, score, evidence

    def _analyze_rotation(
        self,
        market: Optional[Dict[str, Any]],
        assets: Dict[str, Any]
    ) -> Tuple[str, int, List[str]]:
        """
        Analyze rotation (BTC leadership vs alt leadership)

        Uses:
        - Top20 median return - BTC return
        - BTC dominance change
        """
        evidence = []
        score = 0

        top20_median = market.get("top20_ret_median", 0) if market else 0
        btc_ret_1d = assets.get("BTC", {}).get("ret_1d", 0)

        # Breadth: how alts perform vs BTC
        breadth = top20_median - btc_ret_1d if top20_median and btc_ret_1d else 0

        btc_dom = market.get("btc_dominance") if market else None

        if breadth >= self.thresholds["alts_outperform"]:
            label = "alts_lead"
            score = 1
            evidence.append(f"Alts outperform BTC by {breadth:.1f}%")
            if btc_dom:
                evidence.append(f"BTC dominance: {btc_dom:.1f}%")
        elif breadth <= self.thresholds["btc_lead"]:
            label = "btc_lead"
            score = -1
            evidence.append(f"BTC outperforms alts (rotation to safety)")
            if btc_dom:
                evidence.append(f"BTC dominance: {btc_dom:.1f}%")
        else:
            label = "mixed"
            score = 0
            evidence.append(f"Mixed performance (alts vs BTC: {breadth:+.1f}%)")

        return label, score, evidence
