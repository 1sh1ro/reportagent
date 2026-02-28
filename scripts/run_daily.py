#!/usr/bin/env python
"""
Daily Report Runner

Collects data, computes metrics, generates conclusions,
creates charts, and renders the daily report.

Usage:
    python run_daily.py --asof 2024-01-15
    python run_daily.py --asof yesterday
    python run_daily.py  # defaults to yesterday
"""
import asyncio
import sys
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import argparse

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import get_settings
from app.db import init_db, get_db_context, check_db_connection
from app.providers.coingecko import CoinGeckoProvider
from app.providers.alternative_me import AlternativeMeProvider
from app.collectors.universe import UniverseCollector
from app.collectors.ohlcv import OHLCVCollector
from app.collectors.tradfi import TradFiCollector
from app.metrics.compute_daily import DailyMetricsComputer
from app.conclusions.engine import ConclusionsEngine
from app.charts.daily import DailyChartGenerator
from app.reporter.render import DailyReportRenderer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("daily_report.log")
    ]
)
logger = logging.getLogger(__name__)
settings = get_settings()


def parse_date(date_str: str) -> date:
    """Parse date string or special values"""
    if date_str.lower() == "today":
        return date.today()
    elif date_str.lower() == "yesterday":
        return date.today() - timedelta(days=1)
    else:
        try:
            return datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            raise argparse.ArgumentTypeError(f"Invalid date: {date_str}. Use YYYY-MM-DD or 'yesterday'")


async def collect_data(asof: date):
    """
    Step 1: Collect raw data from external APIs

    This populates the raw_* tables
    """
    logger.info(f"=== Collecting data for {asof} ===")

    # Collect universe snapshot (Top20 + BTC/ETH)
    logger.info("Collecting universe snapshot...")
    universe_collector = UniverseCollector()
    await universe_collector.collect(asof)

    # Collect OHLCV data
    logger.info("Collecting OHLCV data...")
    ohlcv_collector = OHLCVCollector()
    await ohlcv_collector.collect(asof, days_back=7)

    # Collect market overview
    logger.info("Collecting market overview...")
    async with CoinGeckoProvider() as provider:
        market_data = await provider.get_market_overview()
        logger.info(f"  Total mcap: ${market_data['total_mcap_usd']:,.0f}")
        # TODO: Save to market_overview_raw

    # Collect TradFi data
    logger.info("Collecting TradFi data...")
    tradfi_collector = TradFiCollector()
    await tradfi_collector.collect(asof, days_back=7)

    # Collect Fear & Greed
    logger.info("Collecting Fear & Greed index...")
    async with AlternativeMeProvider() as provider:
        fg = await provider.get_fear_greed()
        logger.info(f"  Fear & Greed: {fg['value']} ({fg['text_label']})")
        # TODO: Save to sentiment_raw

    logger.info("Data collection complete")


def compute_metrics(asof: date):
    """
    Step 2: Compute daily metrics from raw data

    This populates the *_metrics_daily tables
    """
    logger.info(f"=== Computing metrics for {asof} ===")

    with get_db_context() as db:
        computer = DailyMetricsComputer(db)

        # Compute asset metrics
        logger.info("Computing asset metrics...")
        computer.compute_asset_metrics(asof)

        # Compute market metrics
        logger.info("Computing market metrics...")
        computer.compute_market_metrics(asof)

        # Compute TradFi metrics
        logger.info("Computing TradFi metrics...")
        computer.compute_tradfi_metrics(asof)

        # Compute sector metrics
        logger.info("Computing sector metrics...")
        computer.compute_sector_metrics(asof)

    logger.info("Metrics computation complete")


def generate_conclusions(asof: date):
    """
    Step 3: Generate conclusions using rules engine

    This populates report_conclusions_daily
    """
    logger.info(f"=== Generating conclusions for {asof} ===")

    with get_db_context() as db:
        engine = ConclusionsEngine(db)
        result = engine.generate(asof)

        logger.info(f"  Risk regime: {result['regime']['risk_regime']}")
        logger.info(f"  Trend BTC: {result['regime']['trend_btc']}")
        logger.info(f"  Trend ETH: {result['regime']['trend_eth']}")
        logger.info(f"  Deleveraging: {result['regime']['deleveraging']}")
        logger.info(f"  Liquidity: {result['regime']['liquidity']}")
        logger.info(f"  Rotation: {result['regime']['rotation']}")
        logger.info(f"  Total score: {result['scores']['total']}")

        # TODO: Save to report_conclusions_daily

    logger.info("Conclusions generation complete")


def generate_charts(asof: date):
    """
    Step 4: Generate all charts

    Creates PNG files in assets/charts/
    """
    logger.info(f"=== Generating charts for {asof} ===")

    with get_db_context() as db:
        generator = DailyChartGenerator(db)
        charts = generator.generate_all(asof, format="png")

        logger.info(f"  Generated {len(charts)} charts")
        for chart in charts:
            logger.info(f"    - {chart['key']}: {chart['path']}")

    logger.info("Chart generation complete")


def generate_report(asof: date, output_formats: list = None):
    """
    Step 5: Render final report

    Generates MD/HTML/PDF outputs
    """
    if output_formats is None:
        output_formats = ["md"]

    logger.info(f"=== Generating report for {asof} ===")

    with get_db_context() as db:
        renderer = DailyReportRenderer(db)
        result = renderer.generate(
            asof=asof,
            output_formats=output_formats,
            language="zh"
        )

        logger.info(f"  Markdown: {result['md_path']}")
        if result['html_path']:
            logger.info(f"  HTML: {result['html_path']}")
        if result['pdf_path']:
            logger.info(f"  PDF: {result['pdf_path']}")
        logger.info(f"  Charts: {result['assets']['chart_count']}")

    logger.info("Report generation complete")


def main():
    parser = argparse.ArgumentParser(description="Generate daily market report")
    parser.add_argument(
        "--asof",
        type=str,
        default="yesterday",
        help="Report date (YYYY-MM-DD, 'today', or 'yesterday')"
    )
    parser.add_argument(
        "--skip-collection",
        action="store_true",
        help="Skip data collection step"
    )
    parser.add_argument(
        "--skip-metrics",
        action="store_true",
        help="Skip metrics computation step"
    )
    parser.add_argument(
        "--skip-conclusions",
        action="store_true",
        help="Skip conclusions generation step"
    )
    parser.add_argument(
        "--skip-charts",
        action="store_true",
        help="Skip chart generation step"
    )
    parser.add_argument(
        "--skip-report",
        action="store_true",
        help="Skip report rendering step"
    )
    parser.add_argument(
        "--output",
        nargs="+",
        default=["md"],
        choices=["md", "html", "pdf"],
        help="Output formats"
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="Initialize database schema"
    )

    args = parser.parse_args()

    # Parse date
    asof = parse_date(args.asof)
    logger.info(f"Generating daily report for {asof}")

    # Initialize database if requested
    if args.init_db:
        logger.info("Initializing database...")
        init_db()

    # Check database connection
    if not check_db_connection():
        logger.error("Database connection failed!")
        sys.exit(1)

    # Run pipeline
    try:
        if not args.skip_collection:
            asyncio.run(collect_data(asof))

        if not args.skip_metrics:
            compute_metrics(asof)

        if not args.skip_conclusions:
            generate_conclusions(asof)

        if not args.skip_charts:
            generate_charts(asof)

        if not args.skip_report:
            generate_report(asof, args.output)

        logger.info(f"=== Daily report for {asof} completed successfully ===")

    except Exception as e:
        logger.error(f"Error generating report: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
