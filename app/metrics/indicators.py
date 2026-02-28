"""
Technical Indicators Calculation
"""
from typing import List, Optional
from decimal import Decimal
import pandas as pd
import numpy as np


def calculate_sma(prices: List[float], period: int) -> Optional[float]:
    """
    Calculate Simple Moving Average

    Args:
        prices: List of prices (oldest first)
        period: SMA period

    Returns:
        SMA value or None if insufficient data
    """
    if len(prices) < period:
        return None
    return float(np.mean(prices[-period:]))


def calculate_ema(prices: List[float], period: int) -> Optional[float]:
    """
    Calculate Exponential Moving Average

    Args:
        prices: List of prices (oldest first)
        period: EMA period

    Returns:
        EMA value or None if insufficient data
    """
    if len(prices) < period:
        return None

    # Using pandas for EMA calculation
    df = pd.DataFrame({"price": prices})
    ema = df["price"].ewm(span=period, adjust=False).mean()
    return float(ema.iloc[-1])


def calculate_rsi(prices: List[float], period: int = 14) -> Optional[float]:
    """
    Calculate Relative Strength Index

    Args:
        prices: List of prices (oldest first)
        period: RSI period (default 14)

    Returns:
        RSI value (0-100) or None if insufficient data
    """
    if len(prices) < period + 1:
        return None

    # Calculate price changes
    deltas = np.diff(prices)

    # Separate gains and losses
    gains = np.where(deltas > 0, deltas, 0)
    losses = np.where(deltas < 0, -deltas, 0)

    # Calculate average gains and losses
    avg_gains = np.mean(gains[-period:])
    avg_losses = np.mean(losses[-period:])

    if avg_losses == 0:
        return 100.0

    rs = avg_gains / avg_losses
    rsi = 100 - (100 / (1 + rs))

    return float(rsi)


def calculate_volatility(
    prices: List[float],
    period: int = 7,
    annualize: bool = False
) -> Optional[float]:
    """
    Calculate realized volatility (standard deviation of returns)

    Args:
        prices: List of prices (oldest first)
        period: Lookback period
        annualize: Annualize volatility (multiply by sqrt(365))

    Returns:
        Volatility or None if insufficient data
    """
    if len(prices) < period + 1:
        return None

    # Calculate returns
    price_series = pd.Series(prices[-period - 1:])
    returns = price_series.pct_change().dropna()

    if len(returns) == 0:
        return None

    vol = float(returns.std())

    if annualize:
        vol *= np.sqrt(365)

    return vol


def calculate_zscore(value: float, history: List[float]) -> Optional[float]:
    """
    Calculate z-score of a value relative to history

    Args:
        value: Value to score
        history: Historical values

    Returns:
        Z-score or None if insufficient history
    """
    if len(history) < 2:
        return None

    mean = float(np.mean(history))
    std = float(np.std(history))

    if std == 0:
        return 0.0

    return (value - mean) / std


def calculate_bollinger_bands(
    prices: List[float],
    period: int = 20,
    num_std: float = 2.0
) -> Optional[dict]:
    """
    Calculate Bollinger Bands

    Args:
        prices: List of prices (oldest first)
        period: SMA period
        num_std: Number of standard deviations

    Returns:
        Dict with upper, middle, lower bands
    """
    if len(prices) < period:
        return None

    recent = prices[-period:]
    middle = float(np.mean(recent))
    std = float(np.std(recent))

    return {
        "upper": middle + num_std * std,
        "middle": middle,
        "lower": middle - num_std * std,
    }


def calculate_atr(
    highs: List[float],
    lows: List[float],
    closes: List[float],
    period: int = 14
) -> Optional[float]:
    """
    Calculate Average True Range

    Args:
        highs: List of high prices
        lows: List of low prices
        closes: List of close prices
        period: ATR period

    Returns:
        ATR value or None if insufficient data
    """
    if len(highs) < period + 1 or len(lows) < period + 1 or len(closes) < period + 1:
        return None

    # Calculate true ranges
    tr_list = []
    for i in range(1, len(closes)):
        high = highs[i]
        low = lows[i]
        prev_close = closes[i - 1]

        tr = max(
            high - low,
            abs(high - prev_close),
            abs(low - prev_close)
        )
        tr_list.append(tr)

    # ATR is SMA of true ranges
    if len(tr_list) < period:
        return None

    return float(np.mean(tr_list[-period:]))


def calculate_percentile(value: float, history: List[float]) -> Optional[float]:
    """
    Calculate percentile rank of a value in history

    Args:
        value: Value to rank
        history: Historical values

    Returns:
        Percentile (0-100) or None
    """
    if len(history) == 0:
        return None

    count_leq = sum(1 for h in history if h <= value)
    return (count_leq / len(history)) * 100


def calculate_max_drawdown(prices: List[float]) -> Optional[float]:
    """
    Calculate maximum drawdown from peak

    Args:
        prices: List of prices (oldest first)

    Returns:
        Maximum drawdown as percentage (e.g., -0.25 for -25%)
    """
    if len(prices) < 2:
        return None

    peak = prices[0]
    max_dd = 0.0

    for price in prices:
        if price > peak:
            peak = price

        dd = (peak - price) / peak if peak > 0 else 0
        if dd > max_dd:
            max_dd = dd

    return -max_dd  # Return as negative number
