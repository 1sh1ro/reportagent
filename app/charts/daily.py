"""
Daily Chart Generator

Creates 8 standard charts for daily report:
1. Price (BTC/ETH 7D)
2. Market Cap + Dominance
3. Top20 Returns (24H)
4. Breadth (Advancers/Decliners)
5. OI + Funding
6. Liquidations
7. Netflow
8. TradFi Panel
"""
import logging
import os
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import text

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# Set matplotlib style
try:
    plt.style.use(settings.chart_style)
except:
    plt.style.use("default")


class DailyChartGenerator:
    """Generate all charts for daily report"""

    def __init__(self, db: Session):
        """
        Args:
            db: Database session
        """
        self.db = db
        self.output_dir = Path(settings.charts_output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Chart dimensions
        self.width = settings.chart_width
        self.height = settings.chart_height
        self.dpi = settings.chart_dpi

    def generate_all(
        self,
        asof: date,
        format: str = "png"
    ) -> List[Dict[str, str]]:
        """
        Generate all 8 charts

        Returns:
            List of dicts with key, path, caption, datasource
        """
        charts = []

        # Define all chart functions
        chart_specs = [
            {
                "key": "price_btc_eth_7d",
                "func": self._plot_price_btc_eth_7d,
                "caption": "BTC/ETH Price (7D)",
                "datasource": "CoinGecko",
            },
            {
                "key": "mcap_dominance",
                "func": self._plot_mcap_dominance,
                "caption": "Total Market Cap & BTC Dominance",
                "datasource": "CoinGecko",
            },
            {
                "key": "top20_returns_24h",
                "func": self._plot_top20_returns,
                "caption": "Top20+BTC/ETH 24H Returns",
                "datasource": "Computed metrics",
            },
            {
                "key": "breadth_adv_decl",
                "func": self._plot_breadth,
                "caption": "Market Breadth (Top20+BTC/ETH)",
                "datasource": "Computed metrics",
            },
            {
                "key": "oi_funding_btc_eth",
                "func": self._plot_oi_funding,
                "caption": "Open Interest & Funding (BTC/ETH)",
                "datasource": "Coinglass / Exchange APIs",
            },
            {
                "key": "liquidations_24h",
                "func": self._plot_liquidations,
                "caption": "24H Liquidations",
                "datasource": "Coinglass",
            },
            {
                "key": "netflow_btc_eth",
                "func": self._plot_netflow,
                "caption": "Exchange Netflow (7D)",
                "datasource": "CryptoQuant / Exchange",
            },
            {
                "key": "tradfi_panel",
                "func": self._plot_tradfi_panel,
                "caption": "TradFi Panel (Normalized)",
                "datasource": "Stooq / FRED",
            },
        ]

        # Generate each chart
        for spec in chart_specs:
            try:
                path = spec["func"](asof, format)
                if path and os.path.exists(path):
                    charts.append({
                        "key": spec["key"],
                        "path": path,
                        "caption": spec["caption"],
                        "datasource": spec["datasource"],
                    })
                    logger.info(f"Generated chart: {spec['key']}")
                else:
                    logger.warning(f"Chart generation skipped: {spec['key']}")
            except Exception as e:
                logger.error(f"Failed to generate {spec['key']}: {e}")
                # Create placeholder chart
                path = self._create_placeholder(spec["key"], spec["caption"], asof, format)
                if path:
                    charts.append({
                        "key": spec["key"],
                        "path": path,
                        "caption": spec["caption"],
                        "datasource": "Data unavailable",
                    })

        return charts

    def _get_chart_path(self, key: str, asof: date, format: str) -> str:
        """Generate chart file path"""
        filename = f"{key}_{asof}.{format}"
        return str(self.output_dir / filename)

    def _create_placeholder(self, key: str, caption: str, asof: date, format: str) -> Optional[str]:
        """Create placeholder when data unavailable"""
        path = self._get_chart_path(key, asof, format)

        try:
            fig, ax = plt.subplots(figsize=(self.width, self.height))
            ax.text(
                0.5, 0.5,
                f"Data unavailable for {caption}",
                ha="center", va="center",
                fontsize=14,
                color="gray"
            )
            ax.axis("off")
            ax.set_title(caption)
            fig.savefig(path, dpi=self.dpi, bbox_inches="tight")
            plt.close(fig)
            return path
        except:
            return None

    def _plot_price_btc_eth_7d(self, asof: date, format: str) -> Optional[str]:
        """Plot BTC/ETH prices over 7 days"""
        path = self._get_chart_path("price_btc_eth_7d", asof, format)

        # Fetch OHLCV data
        start_ts = datetime.combine(asof - timedelta(days=7), datetime.min.time())
        end_ts = datetime.combine(asof, datetime.max.time())

        query = text("""
            SELECT a.symbol, o.ts, o.close
            FROM ohlcv_raw o
            JOIN asset a ON o.asset_id = a.asset_id
            WHERE o.timeframe = '1d'
            AND o.ts BETWEEN :start AND :end
            AND a.symbol IN ('BTC', 'ETH')
            ORDER BY o.ts, a.symbol
        """)

        results = self.db.execute(query, {"start": start_ts, "end": end_ts}).fetchall()

        if not results:
            return None

        # Create DataFrame
        df = pd.DataFrame([
            {"ts": r.ts, "symbol": r.symbol, "close": float(r.close)}
            for r in results if r.close
        ])

        if df.empty:
            return None

        # Plot
        fig, ax = plt.subplots(figsize=(self.width, self.height))

        for symbol in ["BTC", "ETH"]:
            s_df = df[df["symbol"] == symbol].sort_values("ts")
            if len(s_df) > 0:
                # Normalize to percentage change
                s_df["norm"] = (s_df["close"] / s_df["close"].iloc[0] - 1) * 100
                ax.plot(s_df["ts"], s_df["norm"], label=symbol, marker="o", markersize=4)

        ax.set_title("BTC/ETH Price (7D, % Change)")
        ax.set_xlabel("Date")
        ax.set_ylabel("% Change")
        ax.legend()
        ax.grid(True, alpha=0.3)
        ax.axhline(0, color="black", linewidth=0.5)

        # Format x-axis
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        plt.xticks(rotation=45)

        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path

    def _plot_mcap_dominance(self, asof: date, format: str) -> Optional[str]:
        """Plot market cap and BTC dominance over 7 days"""
        path = self._get_chart_path("mcap_dominance", asof, format)

        start_ts = datetime.combine(asof - timedelta(days=7), datetime.min.time())
        end_ts = datetime.combine(asof, datetime.max.time())

        query = text("""
            SELECT ts, total_mcap_usd, btc_dominance
            FROM market_overview_raw
            WHERE ts BETWEEN :start AND :end
            ORDER BY ts
        """)

        results = self.db.execute(query, {"start": start_ts, "end": end_ts}).fetchall()

        if not results:
            return None

        df = pd.DataFrame([
            {
                "ts": r.ts,
                "mcap": float(r.total_mcap_usd) if r.total_mcap_usd else None,
                "btc_dom": float(r.btc_dominance) * 100 if r.btc_dominance else None
            }
            for r in results
        ])

        if df.empty or df["mcap"].isna().all():
            return None

        # Plot with dual axis
        fig, ax1 = plt.subplots(figsize=(self.width, self.height))

        # Market cap (trillions)
        ax1.plot(df["ts"], df["mcap"] / 1e12, color="blue", label="Total Market Cap")
        ax1.set_xlabel("Date")
        ax1.set_ylabel("Market Cap (USD Trillions)", color="blue")
        ax1.tick_params(axis="y", labelcolor="blue")

        # BTC dominance (percentage)
        ax2 = ax1.twinx()
        ax2.plot(df["ts"], df["btc_dom"], color="orange", linestyle="--", label="BTC Dominance")
        ax2.set_ylabel("BTC Dominance (%)", color="orange")
        ax2.tick_params(axis="y", labelcolor="orange")

        ax1.set_title("Total Market Cap & BTC Dominance (7D)")

        # Format x-axis
        ax1.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
        plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45)

        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path

    def _plot_top20_returns(self, asof: date, format: str) -> Optional[str]:
        """Plot Top20 24H returns as horizontal bar chart"""
        path = self._get_chart_path("top20_returns_24h", asof, format)

        query = text("""
            SELECT a.symbol, am.ret_1d
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date = :asof
            ORDER BY am.ret_1d NULLS LAST
            LIMIT 22
        """)

        results = self.db.execute(query, {"asof": asof}).fetchall()

        if not results:
            return None

        symbols = []
        returns = []

        for r in results:
            if r.ret_1d is not None:
                symbols.append(r.symbol)
                returns.append(float(r.ret_1d) * 100)  # Convert to percentage

        if not returns:
            return None

        # Create horizontal bar chart
        fig, ax = plt.subplots(figsize=(self.width, self.height))

        colors = ["green" if r >= 0 else "red" for r in returns]
        ax.barh(symbols, returns, color=colors)
        ax.set_xlabel("24H Return (%)")
        ax.set_title("Top20+BTC/ETH 24H Returns")
        ax.axvline(0, color="black", linewidth=0.5)
        ax.grid(axis="x", alpha=0.3)

        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path

    def _plot_breadth(self, asof: date, format: str) -> Optional[str]:
        """Plot advancers vs decliners"""
        path = self._get_chart_path("breadth_adv_decl", asof, format)

        query = text("""
            SELECT advancers, decliners, unchanged
            FROM market_metrics_daily
            WHERE asof_date = :asof
        """)

        result = self.db.execute(query, {"asof": asof}).fetchone()

        if not result:
            return None

        adv = result.advancers or 0
        decl = result.decliners or 0
        flat = result.unchanged or 0

        fig, ax = plt.subplots(figsize=(8, 6))

        categories = ["Advancers", "Decliners", "Unchanged"]
        values = [adv, decl, flat]
        colors = ["green", "red", "gray"]

        bars = ax.bar(categories, values, color=colors)
        ax.set_ylabel("Number of Assets")
        ax.set_title("Market Breadth (Top20+BTC/ETH)")

        # Add value labels on bars
        for bar, val in zip(bars, values):
            if val > 0:
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                       str(val), ha="center", va="bottom")

        ax.grid(axis="y", alpha=0.3)

        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path

    def _plot_oi_funding(self, asof: date, format: str) -> Optional[str]:
        """Plot OI and funding for BTC/ETH"""
        path = self._get_chart_path("oi_funding_btc_eth", asof, format)

        # Get 7 days of data
        start_ts = datetime.combine(asof - timedelta(days=7), datetime.min.time())

        query = text("""
            SELECT a.symbol, am.asof_date, am.oi_usd, am.funding_rate
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date <= :asof
            AND am.asof_date > :start
            AND a.symbol IN ('BTC', 'ETH')
            ORDER BY am.asof_date, a.symbol
        """)

        results = self.db.execute(query, {"asof": asof, "start": start_ts}).fetchall()

        if not results:
            return None

        # Build DataFrame
        df = pd.DataFrame([
            {
                "date": r.asof_date,
                "symbol": r.symbol,
                "oi": float(r.oi_usd) if r.oi_usd else None,
                "funding": float(r.funding_rate) if r.funding_rate else None
            }
            for r in results
        ])

        if df.empty:
            return None

        # Create plot with dual axis
        fig, ax1 = plt.subplots(figsize=(self.width, self.height))

        for symbol in ["BTC", "ETH"]:
            s_df = df[df["symbol"] == symbol].dropna(subset=["oi"])
            if len(s_df) > 0:
                ax1.plot(s_df["date"], s_df["oi"] / 1e9, label=f"{symbol} OI", marker="o")

        ax1.set_xlabel("Date")
        ax1.set_ylabel("Open Interest (USD Billion)")
        ax1.legend(loc="upper left")
        ax1.grid(True, alpha=0.3)

        ax2 = ax1.twinx()

        for symbol in ["BTC", "ETH"]:
            s_df = df[df["symbol"] == symbol].dropna(subset=["funding"])
            if len(s_df) > 0:
                ax2.plot(s_df["date"], s_df["funding"] * 100, linestyle="--",
                        label=f"{symbol} Funding", marker="s", markersize=4)

        ax2.set_ylabel("Funding Rate (%)")
        ax2.legend(loc="upper right")

        ax1.set_title("Open Interest & Funding Rate (7D)")

        fig.autofmt_xdate()
        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path

    def _plot_liquidations(self, asof: date, format: str) -> Optional[str]:
        """Plot 24H liquidations"""
        path = self._get_chart_path("liquidations_24h", asof, format)

        # Get data from market metrics (aggregated)
        query = text("""
            SELECT liq_total_1d
            FROM market_metrics_daily
            WHERE asof_date = :asof
        """)

        result = self.db.execute(query, {"asof": asof}).fetchone()

        if not result or not result.liq_total_1d:
            return None

        liq_total = float(result.liq_total_1d)

        # Create simple bar chart
        fig, ax = plt.subplots(figsize=(8, 6))

        ax.bar(["24H Liquidations"], [liq_total / 1e6], color="red")
        ax.set_ylabel("USD (Millions)")
        ax.set_title(f"24H Liquidations: ${liq_total/1e6:.0f}M")

        ax.grid(axis="y", alpha=0.3)

        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path

    def _plot_netflow(self, asof: date, format: str) -> Optional[str]:
        """Plot exchange netflow for BTC/ETH"""
        path = self._get_chart_path("netflow_btc_eth", asof, format)

        # Get 7 days of data
        start_ts = datetime.combine(asof - timedelta(days=7), datetime.min.time())

        query = text("""
            SELECT a.symbol, am.asof_date, am.netflow_1d
            FROM asset_metrics_daily am
            JOIN asset a ON am.asset_id = a.asset_id
            WHERE am.asof_date <= :asof
            AND am.asof_date > :start
            AND a.symbol IN ('BTC', 'ETH')
            AND am.netflow_1d IS NOT NULL
            ORDER BY am.asof_date, a.symbol
        """)

        results = self.db.execute(query, {"asof": asof, "start": start_ts}).fetchall()

        if not results:
            return None

        df = pd.DataFrame([
            {"date": r.asof_date, "symbol": r.symbol, "netflow": float(r.netflow_1d)}
            for r in results
        ])

        if df.empty:
            return None

        fig, ax = plt.subplots(figsize=(self.width, self.height))

        for symbol in ["BTC", "ETH"]:
            s_df = df[df["symbol"] == symbol]
            if len(s_df) > 0:
                ax.plot(s_df["date"], s_df["netflow"] / 1e6, label=symbol, marker="o")

        ax.axhline(0, color="black", linewidth=0.5)
        ax.set_xlabel("Date")
        ax.set_ylabel("Netflow (USD Million)")
        ax.set_title("Exchange Netflow (7D, negative = outflow/bullish)")
        ax.legend()
        ax.grid(True, alpha=0.3)

        fig.autofmt_xdate()
        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path

    def _plot_tradfi_panel(self, asof: date, format: str) -> Optional[str]:
        """Plot TradFi panel (S&P, Nasdaq, DXY, etc.)"""
        path = self._get_chart_path("tradfi_panel", asof, format)

        # Get 7 days of data
        start_ts = datetime.combine(asof - timedelta(days=7), datetime.min.time)

        query = text("""
            SELECT tm.asof_date, tm.spx_close, tm.ndx_close, tm.dxy_close
            FROM tradfi_metrics_daily tm
            WHERE tm.asof_date <= :asof
            AND tm.asof_date > :start
            ORDER BY tm.asof_date
        """)

        results = self.db.execute(query, {"asof": asof, "start": start_ts}).fetchall()

        if not results:
            return None

        df = pd.DataFrame([
            {
                "date": r.asof_date,
                "SPX": float(r.spx_close) if r.spx_close else None,
                "NDX": float(r.ndx_close) if r.ndx_close else None,
                "DXY": float(r.dxy_close) if r.dxy_close else None,
            }
            for r in results
        ])

        # Remove columns that are all NaN
        df = df.dropna(axis=1, how="all")

        if df.empty or len(df.columns) == 1:
            return None

        # Normalize to percentage change from first value
        fig, ax = plt.subplots(figsize=(self.width, self.height))

        for col in df.columns:
            if col == "date":
                continue
            series = df[col].dropna()
            if len(series) > 0:
                norm = (series / series.iloc[0] - 1) * 100
                ax.plot(df["date"][:len(norm)], norm, label=col, marker="o")

        ax.axhline(0, color="black", linewidth=0.5)
        ax.set_xlabel("Date")
        ax.set_ylabel("% Change from Start")
        ax.set_title("TradFi Panel (7D, Normalized)")
        ax.legend()
        ax.grid(True, alpha=0.3)

        fig.autofmt_xdate()
        fig.tight_layout()
        fig.savefig(path, dpi=self.dpi)
        plt.close(fig)

        return path
