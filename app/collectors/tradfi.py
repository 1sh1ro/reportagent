"""
TradFi Collector - Collects traditional finance data
"""
import logging
from datetime import date, datetime, timedelta
from typing import Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import text

from ..db import get_db_context

logger = logging.getLogger(__name__)


class TradFiCollector:
    """
    Collects TradFi index data

    Data sources:
    - Stooq (free, no API key needed)
    - FRED (for US treasuries)
    """

    # Stooq tickers
    TICKERS = {
        "SPX": "^GSPC",   # S&P 500
        "NDX": "^NDX",    # Nasdaq 100
        "DXY": "^DXY",    # US Dollar Index
        "US10Y": "^US10Y",  # US 10 Year Treasury
        "GOLD": "GC=F",   # Gold Futures
    }

    def __init__(self):
        pass

    async def collect(self, asof: date, days_back: int = 7):
        """
        Collect TradFi data

        For MVP, we'll use yfinance (Stooq backend)
        """
        logger.info(f"Collecting TradFi data for {asof}")

        try:
            import yfinance as yf
        except ImportError:
            logger.error("yfinance not installed - skipping TradFi collection")
            logger.info("Install with: pip install yfinance")
            return

        # Collect data for each ticker
        for symbol, ticker in self.TICKERS.items():
            try:
                self._collect_ticker(symbol, ticker, asof, days_back)
            except Exception as e:
                logger.error(f"Failed to collect {symbol}: {e}")

        logger.info("TradFi collection complete")

    def _collect_ticker(
        self,
        symbol: str,
        ticker: str,
        asof: date,
        days_back: int
    ):
        """Collect data for a single ticker"""

        import yfinance as yf

        # Calculate date range
        start_date = asof - timedelta(days=days_back)
        end_date = asof + timedelta(days=1)  # Include asof day

        # Fetch data
        logger.info(f"Fetching {symbol} ({ticker})...")
        tkr = yf.Ticker(ticker)
        hist = tkr.history(start=start_date.strftime("%Y-%m-%d"),
                          end=end_date.strftime("%Y-%m-%d"))

        if hist.empty:
            logger.warning(f"No data for {symbol}")
            return

        # Save to database
        with get_db_context() as db:
            for ts, row in hist.iterrows():
                self._save_ohlcv(db, symbol, ts, row)

    def _save_ohlcv(self, db: Session, ticker: str, ts, row):
        """Save TradFi OHLCV to database"""

        check_query = text("""
            SELECT 1 FROM tradfi_ohlcv_raw
            WHERE ticker = :ticker AND ts = :ts AND timeframe = '1d'
        """)
        existing = db.execute(check_query, {
            "ticker": ticker,
            "ts": ts,
        }).fetchone()

        if existing:
            # Skip if exists
            return

        insert_query = text("""
            INSERT INTO tradfi_ohlcv_raw
            (ticker, ts, timeframe, open, high, low, close, volume, source, fetched_at)
            VALUES (:ticker, :ts, '1d', :open, :high, :low, :close, :volume, 'stooq', NOW())
            ON CONFLICT (ticker, ts, timeframe, source) DO NOTHING
        """)

        db.execute(insert_query, {
            "ticker": ticker,
            "ts": ts,
            "open": float(row['Open']) if 'Open' in row else None,
            "high": float(row['High']) if 'High' in row else None,
            "low": float(row['Low']) if 'Low' in row else None,
            "close": float(row['Close']) if 'Close' in row else None,
            "volume": float(row['Volume']) if 'Volume' in row and row['Volume'] else None,
        })

        db.commit()
