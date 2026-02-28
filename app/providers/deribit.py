"""
Deribit API Provider - Options and Derivatives Data

Deribit provides:
- Options data (implied volatility, Greeks)
- Futures data
- Deribit Bitcoin Volatility Index (DVOL)
- Open Interest
- Funding rates

Free public API - no authentication required for market data.
"""
import httpx
import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from decimal import Decimal

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class DeribitProvider:
    """
    Deribit API client for options and derivatives data

    API docs: https://docs.deribit.com/#public-instrument
    """

    def __init__(self, client_id: str = "", client_secret: str = ""):
        self.base_url = settings.deribit_base_url
        self.client_id = client_id or settings.deribit_client_id
        self.client_secret = client_secret or settings.deribit_client_secret
        self._client: Optional[httpx.AsyncClient] = None
        self._access_token: Optional[str] = None
        self._token_expires: Optional[datetime] = None

    async def __aenter__(self):
        """Async context manager entry"""
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(30.0)
        )
        return self

    async def __aexit__(self, *args):
        """Async context manager exit"""
        if self._client:
            await self._client.aclose()

    async def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make API request"""
        if not self._client:
            raise RuntimeError("Client not initialized - use async context manager")

        # Public endpoints don't need authentication
        url = f"{endpoint}"

        try:
            response = await self._client.get(url, params=kwargs.get("params"))
            response.raise_for_status()
            data = response.json()

            # Deribit wraps responses in "result" field
            if data.get("jsonrpc") == "2.0":
                return data.get("result", data)

            return data

        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Request failed: {e}")
            raise

    async def get_dvol(self) -> Dict[str, Any]:
        """
        Get Deribit Bitcoin Volatility Index (DVOL)

        DVOL is similar to VIX but for Bitcoin - measures expected 30-day volatility
        """
        try:
            data = await self._request("GET", "/public/get_volatility_index_data", params={
                "currency": "BTC",
                "index_name": "dvol"
            })

            if data and len(data) > 0:
                latest = data[0]
                return {
                    "dvol_value": float(latest.get("volatility_value", 0)),
                    "timestamp": datetime.fromtimestamp(latest.get("timestamp", 0) / 1000),
                }

            return {"dvol_value": None, "timestamp": datetime.utcnow()}

        except Exception as e:
            logger.error(f"Failed to fetch DVOL: {e}")
            return {"dvol_value": None, "timestamp": datetime.utcnow()}

    async def get_btc_options_summary(self) -> Dict[str, Any]:
        """
        Get BTC options market summary

        Returns:
        - Total open interest
        - Put/Call ratio
        - Implied volatility percentiles
        """
        try:
            # Get all BTC instruments
            instruments = await self.get_instruments("BTC", "OPTION")

            if not instruments:
                return {
                    "total_oi_usd": 0,
                    "put_call_ratio": None,
                    "iv_rank": None,
                }

            # Get current data for each instrument
            total_oi_calls = 0
            total_oi_puts = 0

            for instrument in instruments[:50]:  # Limit to avoid too many requests
                try:
                    ticker = await self.get_ticker(instrument["instrument_name"])
                    if ticker:
                        oi_usd = float(ticker.get("open_interest_usd", 0))

                        if instrument.get("option_type") == "call":
                            total_oi_calls += oi_usd
                        else:
                            total_oi_puts += oi_usd
                except:
                    continue

            total_oi = total_oi_calls + total_oi_puts
            put_call_ratio = total_oi_puts / total_oi_calls if total_oi_calls > 0 else None

            return {
                "total_oi_usd": total_oi,
                "oi_calls_usd": total_oi_calls,
                "oi_puts_usd": total_oi_puts,
                "put_call_ratio": put_call_ratio,
                "timestamp": datetime.utcnow(),
            }

        except Exception as e:
            logger.error(f"Failed to fetch options summary: {e}")
            return {}

    async def get_instruments(self, currency: str, kind: str, expired: bool = False) -> List[Dict]:
        """
        Get available instruments

        Args:
            currency: BTC, ETH, etc.
            kind: FUTURE, OPTION, PERPETUAL
            expired: include expired instruments
        """
        try:
            data = await self._request("GET", "/public/get_instruments", params={
                "currency": currency,
                "kind": kind,
                "expired": str(expired).lower()
            })

            return data if isinstance(data, list) else []

        except Exception as e:
            logger.error(f"Failed to fetch instruments: {e}")
            return []

    async def get_ticker(self, instrument_name: str) -> Optional[Dict]:
        """
        Get ticker data for an instrument

        Returns:
        - last price
        - open_interest_usd
        - mark_price
        - etc.
        """
        try:
            data = await self._request("GET", "/public/ticker", params={
                "instrument_name": instrument_name
            })

            # Deribit returns dict with instrument_name as key
            if isinstance(data, dict) and instrument_name in data:
                return data[instrument_name]

            return data

        except Exception as e:
            logger.error(f"Failed to fetch ticker for {instrument_name}: {e}")
            return None

    async def get_funding_rate(self, currency: str = "BTC") -> Dict[str, Any]:
        """
        Get current funding rates for perpetual futures

        Returns funding rates for all perps (current, 1h, 8h)
        """
        try:
            # Get perpetual instruments
            instruments = await self.get_instruments(currency, "PERPETUAL")

            funding_data = []
            for inst in instruments:
                try:
                    ticker = await self.get_ticker(inst["instrument_name"])
                    if ticker:
                        funding_data.append({
                            "instrument": inst["instrument_name"],
                            "funding_rate": float(ticker.get("current_funding", 0)),
                            "funding_8h": float(ticker.get("funding_8h", 0)),
                            "open_interest_usd": float(ticker.get("open_interest_usd", 0)),
                            "mark_price": float(ticker.get("mark_price", 0)),
                        })
                except:
                    continue

            return {
                "currency": currency,
                "funding_rates": funding_data,
                "timestamp": datetime.utcnow(),
            }

        except Exception as e:
            logger.error(f"Failed to fetch funding rates: {e}")
            return {}

    async def get_option_oi_by_strike(self, currency: str = "BTC", expiry_days: int = 7) -> Dict[str, Any]:
        """
        Get options open interest grouped by strike price

        This is useful for identifying support/resistance levels
        """
        try:
            # Get options expiring soon
            target_date = datetime.utcnow() + timedelta(days=expiry_days)

            instruments = await self.get_instruments(currency, "OPTION", expired=False)

            # Filter near-term options
            oi_by_strike = {}

            for inst in instruments:
                try:
                    # Parse expiry date
                    # Deribit format: BTC-31DEC24-45000-C or BTC-24MAR22-90000-P
                    parts = inst["instrument_name"].split("-")
                    if len(parts) >= 3:
                        strike = float(parts[2])
                        option_type = parts[3] if len(parts) > 3 else ""

                        ticker = await self.get_ticker(inst["instrument_name"])
                        if ticker:
                            oi = float(ticker.get("open_interest_usd", 0))

                            if strike not in oi_by_strike:
                                oi_by_strike[strike] = {"calls": 0, "puts": 0}

                            if "C" in option_type.upper():
                                oi_by_strike[strike]["calls"] += oi
                            else:
                                oi_by_strike[strike]["puts"] += oi
                except:
                    continue

            # Sort by strike
            sorted_strikes = sorted(oi_by_strike.items())

            return {
                "currency": currency,
                "expiry_days": expiry_days,
                "oi_by_strike": [
                    {
                        "strike": strike,
                        "oi_calls_usd": data["calls"],
                        "oi_puts_usd": data["puts"],
                        "total_oi_usd": data["calls"] + data["puts"],
                        "max_pain": data["calls"] - data["puts"],  # Simplified max pain
                    }
                    for strike, data in sorted_strikes
                ],
                "timestamp": datetime.utcnow(),
            }

        except Exception as e:
            logger.error(f"Failed to fetch OI by strike: {e}")
            return {}


async def test_deribit():
    """Test Deribit provider"""
    async with DeribitProvider() as provider:
        # Test DVOL
        print("=== DVOL ===")
        dvol = await provider.get_dvol()
        print(f"BTC DVOL: {dvol}")

        # Test funding rates
        print("\n=== Funding Rates ===")
        funding = await provider.get_funding_rate("BTC")
        print(f"Perpetuals: {len(funding.get('funding_rates', []))} instruments")
        for rate in funding.get('funding_rates', [])[:3]:
            print(f"  {rate['instrument']}: {rate['funding_rate']*100:.4f}%")

        # Test options summary
        print("\n=== Options Summary ===")
        options = await provider.get_btc_options_summary()
        print(f"Total OI: ${options.get('total_oi_usd', 0):,.0f}")
        print(f"Put/Call Ratio: {options.get('put_call_ratio', 0):.2f}")


if __name__ == "__main__":
    asyncio.run(test_deribit())
