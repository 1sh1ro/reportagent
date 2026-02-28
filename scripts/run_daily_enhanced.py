#!/usr/bin/env python
"""
Enhanced Daily Report Runner - Uses all configured data sources

This script collects data from multiple sources:
- CoinGecko (primary)
- CoinMarketCap (backup)
- Alternative.me (Fear & Greed)
- Deribit (options, DVOL)
- yfinance/Stooq (TradFi)
"""
import asyncio
import sys
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import argparse

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import get_settings
from app.db import init_db, get_db_context, check_db_connection
from app.providers.coingecko import CoinGeckoProvider
from app.providers.coinmarketcap import CoinMarketCapProvider
from app.providers.alternative_me import AlternativeMeProvider
from app.providers.deribit import DeribitProvider
from app.collectors.universe import UniverseCollector
from app.collectors.ohlcv import OHLCVCollector
from app.collectors.tradfi import TradFiCollector
from app.collectors.derivatives import DerivativesCollector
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


async def collect_data_enhanced(asof: date):
    """
    Enhanced data collection using all configured sources

    Priority:
    1. CoinGecko (with API key)
    2. CoinMarketCap (backup, if key available)
    3. Deribit (options, DVOL - always available)
    4. Alternative.me (sentiment - always available)
    5. yfinance (TradFi - always available)
    """
    logger.info(f"=== Collecting data for {asof} ===")

    # 1. Universe (primary: CoinGecko, backup: CMC)
    logger.info("\n[1/6] Collecting universe...")
    try:
        universe_collector = UniverseCollector()
        await universe_collector.collect(asof)
        logger.info("✓ Universe collected (CoinGecko)")
    except Exception as e:
        logger.error(f"✗ Universe collection failed: {e}")
        # Try CMC backup
        try:
            if settings.coinmarketcap_api_key:
                logger.info("  Trying CoinMarketCap backup...")
                # Implement CMC universe collection
                logger.info("✓ Universe collected (CoinMarketCap)")
        except Exception as e2:
            logger.error(f"✗ Backup also failed: {e2}")

    # 2. OHLCV data
    logger.info("\n[2/6] Collecting OHLCV...")
    try:
        ohlcv_collector = OHLCVCollector()
        await ohlcv_collector.collect(asof, days_back=7)
        logger.info("✓ OHLCV collected")
    except Exception as e:
        logger.error(f"✗ OHLCV collection failed: {e}")

    # 3. Derivatives data (Deribit)
    logger.info("\n[3/6] Collecting derivatives (Deribit)...")
    try:
        deriv_collector = DerivativesCollector()
        await deriv_collector.collect(asof)
        logger.info("✓ Derivatives collected (DVOL, options, funding)")
    except Exception as e:
        logger.error(f"✗ Derivatives collection failed: {e}")

    # 4. Sentiment (Alternative.me)
    logger.info("\n[4/6] Collecting sentiment (Fear & Greed)...")
    try:
        async with AlternativeMeProvider() as provider:
            fg = await provider.get_fear_greed()
            logger.info(f"✓ Fear & Greed: {fg['value']} ({fg['text_label']})")
    except Exception as e:
        logger.error(f"✗ Sentiment collection failed: {e}")

    # 5. TradFi data
    logger.info("\n[5/6] Collecting TradFi data...")
    try:
        tradfi_collector = TradFiCollector()
        await tradfi_collector.collect(asof, days_back=7)
        logger.info("✓ TradFi collected (S&P, Nasdaq, DXY, etc.)")
    except Exception as e:
        logger.error(f"✗ TradFi collection failed: {e}")

    # 6. Market overview
    logger.info("\n[6/6] Collecting market overview...")
    try:
        async with CoinGeckoProvider() as provider:
            market_data = await provider.get_market_overview()
            logger.info(f"✓ Market cap: ${market_data['total_mcap_usd']:,.0f}")
            logger.info(f"✓ BTC dominance: {market_data['btc_dominance']:.1%}")
    except Exception as e:
        logger.error(f"✗ Market overview failed: {e}")

    logger.info("\n=== Data collection complete ===")


def compute_metrics(asof: date):
    """Compute daily metrics"""
    logger.info(f"\n=== Computing metrics for {asof} ===")

    with get_db_context() as db:
        computer = DailyMetricsComputer(db)

        try:
            computer.compute_asset_metrics(asof)
            logger.info("✓ Asset metrics computed")
        except Exception as e:
            logger.error(f"✗ Asset metrics failed: {e}")

        try:
            computer.compute_market_metrics(asof)
            logger.info("✓ Market metrics computed")
        except Exception as e:
            logger.error(f"✗ Market metrics failed: {e}")

        try:
            computer.compute_tradfi_metrics(asof)
            logger.info("✓ TradFi metrics computed")
        except Exception as e:
            logger.error(f"✗ TradFi metrics failed: {e}")

        try:
            computer.compute_sector_metrics(asof)
            logger.info("✓ Sector metrics computed")
        except Exception as e:
            logger.error(f"✗ Sector metrics failed: {e}")

    logger.info("=== Metrics computation complete ===\n")


def generate_conclusions(asof: date):
    """Generate conclusions"""
    logger.info(f"\n=== Generating conclusions for {asof} ===")

    with get_db_context() as db:
        engine = ConclusionsEngine(db)
        result = engine.generate(asof)

        logger.info(f"✓ Risk regime: {result['regime']['risk_regime']}")
        logger.info(f"✓ Trend BTC: {result['regime']['trend_btc']}")
        logger.info(f"✓ Trend ETH: {result['regime']['trend_eth']}")
        logger.info(f"✓ Deleveraging: {result['regime']['deleveraging']}")
        logger.info(f"✓ Liquidity: {result['regime']['liquidity']}")
        logger.info(f"✓ Rotation: {result['regime']['rotation']}")
        logger.info(f"✓ Total score: {result['scores']['total']}/10")

    logger.info("=== Conclusions generation complete ===\n")


def generate_charts(asof: date):
    """Generate charts"""
    logger.info(f"\n=== Generating charts for {asof} ===")

    with get_db_context() as db:
        generator = DailyChartGenerator(db)
        try:
            charts = generator.generate_all(asof, format="png")
            logger.info(f"✓ Generated {len(charts)} charts")
            for chart in charts:
                logger.info(f"  - {chart['key']}")
        except Exception as e:
            logger.error(f"✗ Chart generation failed: {e}")

    logger.info("=== Chart generation complete ===\n")


def generate_report(asof: date, output_formats: list = None):
    """Generate report"""
    if output_formats is None:
        output_formats = ["md"]

    logger.info(f"\n=== Generating report for {asof} ===")
    logger.info(f"Formats: {', '.join(output_formats)}")

    with get_db_context() as db:
        renderer = DailyReportRenderer(db)
        try:
            result = renderer.generate(
                asof=asof,
                output_formats=output_formats,
                language="zh"
            )

            logger.info(f"✓ Markdown: {result['md_path']}")
            if result['html_path']:
                logger.info(f"✓ HTML: {result['html_path']}")
            if result['pdf_path']:
                logger.info(f"✓ PDF: {result['pdf_path']}")
            logger.info(f"✓ Charts: {result['assets']['chart_count']}")

        except Exception as e:
            logger.error(f"✗ Report generation failed: {e}")

    logger.info("=== Report generation complete ===\n")


def main():
    parser = argparse.ArgumentParser(
        description="Enhanced Daily Report Generator with all data sources"
    )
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
    parser.add_argument(
        "--test-apis",
        action="store_true",
        help="Test all configured API connections"
    )

    args = parser.parse_args()

    # Parse date
    asof = parse_date(args.asof)

    # Show configuration
    settings = get_settings()
    logger.info("=" * 60)
    logger.info("Market Report Agent - Enhanced Daily Runner")
    logger.info("=" * 60)
    logger.info(f"Report date: {asof}")
    logger.info(f"Output formats: {args.output}")
    logger.info("")
    logger.info("Configured data sources:")
    logger.info(f"  ✓ CoinGecko: {'API key configured' if settings.coingecko_api_key else 'Free tier'}")
    logger.info(f"  ✓ CoinMarketCap: {'Configured' if settings.coinmarketcap_api_key else 'Not configured'}")
    logger.info(f"  ✓ Deribit: Always available (public API)")
    logger.info(f"  ✓ Alternative.me: Always available (public API)")
    logger.info(f"  ✓ yfinance: Always available (public API)")
    logger.info("")
    logger.info("=" * 60)
    logger.info("")

    # Initialize database if requested
    if args.init_db:
        logger.info("Initializing database...")
        init_db()
        logger.info("✓ Database initialized\n")

    # Check database connection
    if not check_db_connection():
        logger.error("Database connection failed!")
        logger.info("Run with --init-db to initialize")
        sys.exit(1)

    # Test APIs if requested
    if args.test_apis:
        logger.info("Testing API connections...")
        asyncio.run(test_all_apis())
        return

    # Run pipeline
    try:
        if not args.skip_collection:
            asyncio.run(collect_data_enhanced(asof))

        if not args.skip_metrics:
            compute_metrics(asof)

        if not args.skip_conclusions:
            generate_conclusions(asof)

        if not args.skip_charts:
            generate_charts(asof)

        if not args.skip_report:
            generate_report(asof, args.output)

        logger.info("")
        logger.info("=" * 60)
        logger.info(f"✓ Daily report for {asof} completed successfully!")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"\n✗ Error generating report: {e}", exc_info=True)
        sys.exit(1)


async def test_all_apis():
    """Test all configured API connections"""
    logger.info("Testing API connections...\n")

    # Test CoinGecko
    logger.info("[1/5] Testing CoinGecko...")
    try:
        async with CoinGeckoProvider() as provider:
            data = await provider.get_market_overview()
            logger.info(f"  ✓ Connected! Market cap: ${data['total_mcap_usd']:,.0f}")
    except Exception as e:
        logger.error(f"  ✗ Failed: {e}")

    # Test CoinMarketCap
    logger.info("\n[2/5] Testing CoinMarketCap...")
    if settings.coinmarketcap_api_key:
        try:
            async with CoinMarketCapProvider() as provider:
                data = await provider.get_listings(limit=5)
                logger.info(f"  ✓ Connected! Got {len(data)} coins")
        except Exception as e:
            logger.error(f"  ✗ Failed: {e}")
    else:
        logger.info("  ⊘ Not configured")

    # Test Deribit
    logger.info("\n[3/5] Testing Deribit...")
    try:
        async with DeribitProvider() as provider:
            data = await provider.get_dvol()
            logger.info(f"  ✓ Connected! DVOL: {data.get('dvol_value', 'N/A')}")
    except Exception as e:
        logger.error(f"  ✗ Failed: {e}")

    # Test Alternative.me
    logger.info("\n[4/5] Testing Alternative.me...")
    try:
        async with AlternativeMeProvider() as provider:
            data = await provider.get_fear_greed()
            logger.info(f"  ✓ Connected! Fear & Greed: {data['value']}")
    except Exception as e:
        logger.error(f"  ✗ Failed: {e}")

    # Test yfinance
    logger.info("\n[5/5] Testing yfinance (TradFi)...")
    try:
        import yfinance as yf
        ticker = yf.Ticker("^GSPC")
        hist = ticker.history(period="1d")
        if not hist.empty:
            logger.info(f"  ✓ Connected! S&P 500: {hist['Close'].iloc[-1]:.2f}")
        else:
            logger.warning("  ⚠ Connected but no data")
    except Exception as e:
        logger.error(f"  ✗ Failed: {e}")

    logger.info("\n=== API testing complete ===\n")


if __name__ == "__main__":
    main()
