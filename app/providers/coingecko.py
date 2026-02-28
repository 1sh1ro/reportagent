"""
CoinGecko API Provider
"""
import httpx
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from decimal import Decimal
import logging
from tenacity import retry, stop_after_attempt, wait_exponential

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class CoinGeckoProvider:
    """
    CoinGecko API client with rate limiting and caching

    Free tier limits:
    - 10-30 calls/minute
    - Need to implement proper rate limiting
    """

    def __init__(self, api_key: str = ""):
        self.base_url = settings.coingecko_base_url
        self.api_key = api_key or settings.coingecko_api_key
        self.rate_limit_delay = 6.0  # seconds between requests (conservative)

        self._client: Optional[httpx.AsyncClient] = None
        self._last_request_time = 0.0

    async def __aenter__(self):
        """Async context manager entry"""
        timeout = httpx.Timeout(30.0)
        headers = {}
        if self.api_key:
            headers["x-cg-demo-api-key"] = self.api_key

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers=headers
        )
        return self

    async def __aexit__(self, *args):
        """Async context manager exit"""
        if self._client:
            await self._client.aclose()

    async def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        Make API request with rate limiting
        """
        # Rate limiting
        import time
        time_since_last = time.time() - self._last_request_time
        if time_since_last < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - time_since_last)

        if not self._client:
            raise RuntimeError("Client not initialized - use async context manager")

        try:
            response = await self._client.request(method, endpoint, **kwargs)
            response.raise_for_status()
            self._last_request_time = time.time()
            return response.json()
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error: {e.response.status_code} - {e.response.text}")
            raise
        except Exception as e:
            logger.error(f"Request failed: {e}")
            raise

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_market_overview(
        self,
        vs_currency: str = "usd"
    ) -> Dict[str, Any]:
        """
        Get global market data

        Returns: total_market_cap, total_volume, btc_dominance, eth_dominance
        """
        data = await self._request("GET", "/global")
        return {
            "total_mcap_usd": Decimal(str(data["data"]["total_market_cap"]["usd"])),
            "total_volume_usd": Decimal(str(data["data"]["total_volume"]["usd"])),
            "btc_dominance": Decimal(str(data["data"]["market_cap_percentage"]["btc"])) / 100,
            "eth_dominance": Decimal(str(data["data"]["market_cap_percentage"]["eth"])) / 100,
            "ts": datetime.utcnow(),
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_top_coins(
        self,
        vs_currency: str = "usd",
        order: str = "market_cap_desc",
        per_page: int = 250,
        page: int = 1,
        sparkline: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Get top coins by market cap

        Returns list of coins with:
        - id, symbol, name
        - market_cap, current_price, market_cap_rank
        - price_change_percentage_24h, price_change_percentage_7d_in_currency
        - total_volume
        - circulating_supply
        """
        data = await self._request(
            "GET",
            "/coins/markets",
            params={
                "vs_currency": vs_currency,
                "order": order,
                "per_page": per_page,
                "page": page,
                "sparkline": sparkline,
            }
        )

        # Transform to our format
        result = []
        for coin in data:
            result.append({
                "coingecko_id": coin["id"],
                "symbol": coin["symbol"].upper(),
                "name": coin["name"],
                "market_cap_usd": Decimal(str(coin.get("market_cap", 0))) if coin.get("market_cap") else None,
                "price_usd": Decimal(str(coin["current_price"])) if coin.get("current_price") else None,
                "volume_24h_usd": Decimal(str(coin.get("total_volume", 0))) if coin.get("total_volume") else None,
                "rank": coin.get("market_cap_rank"),
                "price_change_24h_pct": Decimal(str(coin.get("price_change_percentage_24h", 0))) if coin.get("price_change_percentage_24h") else None,
                "price_change_7d_pct": Decimal(str(coin.get("price_change_percentage_7d_in_currency", 0))) if coin.get("price_change_percentage_7d_in_currency") else None,
                "circulating_supply": Decimal(str(coin.get("circulating_supply", 0))) if coin.get("circulating_supply") else None,
            })

        return result

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_coin_ohlcv(
        self,
        coin_id: str,
        vs_currency: str = "usd",
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        """
        Get OHLCV data for a coin

        Returns list of [time, open, high, low, close] entries
        """
        data = await self._request(
            "GET",
            f"/coins/{coin_id}/ohlc",
            params={"vs_currency": vs_currency, "days": days}
        )

        result = []
        for entry in data:
            result.append({
                "ts": datetime.fromtimestamp(entry[0] / 1000),
                "open": Decimal(str(entry[1])),
                "high": Decimal(str(entry[2])),
                "low": Decimal(str(entry[3])),
                "close": Decimal(str(entry[4])),
            })

        return result

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def get_coin_info(self, coin_id: str) -> Dict[str, Any]:
        """
        Get detailed coin information

        Returns categories, description, links, etc.
        """
        data = await self._request("GET", f"/coins/{coin_id}")

        return {
            "coingecko_id": data["id"],
            "symbol": data["symbol"].upper(),
            "name": data["name"],
            "categories": data.get("categories", []),
            "description": data.get("description", ""),
            "homepage": data.get("links", {}).get("homepage", []),
            "is_stablecoin": any(cat.lower() in ["stablecoins", "stablecoin"] for cat in data.get("categories", [])),
        }

    async def get_universe(
        self,
        top_n: int = 20,
        exclude_stablecoins: bool = True,
        exclude_wrapped: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Get universe: BTC/ETH + TopN by market cap

        Args:
            top_n: Number of top coins (excluding BTC/ETH)
            exclude_stablecoins: Exclude stablecoins from top N
            exclude_wrapped: Exclude wrapped tokens from top N

        Returns:
            List of asset dicts with coingecko_id, symbol, name, rank, market_cap
        """
        # Get more coins than needed (for filtering)
        per_page = top_n + 50

        # First pass: get all top coins
        coins = await self.get_top_coins(per_page=per_page)

        # Filter out BTC/ETH (we'll add them back explicitly)
        filtered = [c for c in coins if c["symbol"] not in ["BTC", "ETH"]]

        # Filter out stablecoins
        if exclude_stablecoins:
            filtered = [c for c in filtered if not self._is_stablecoin(c["symbol"], c.get("coingecko_id", ""))]

        # Filter out wrapped tokens
        if exclude_wrapped:
            from ..config import WRAPPED_TOKENS
            filtered = [c for c in filtered if c["symbol"] not in WRAPPED_TOKENS]

        # Take top N
        top_coins = filtered[:top_n]

        # Add BTC and ETH at the beginning
        btc = next((c for c in coins if c["symbol"] == "BTC"), None)
        eth = next((c for c in coins if c["symbol"] == "ETH"), None)

        result = []
        if btc:
            result.append({**btc, "rank": 1})
        if eth:
            result.append({**eth, "rank": 2})

        # Re-rank the rest
        for i, coin in enumerate(top_coins, start=3):
            result.append({**coin, "rank": i})

        return result

    def _is_stablecoin(self, symbol: str, coingecko_id: str) -> bool:
        """
        Check if a coin is a stablecoin

        Uses symbol matching and known stablecoin list
        """
        from ..config import STABLECOINS

        if symbol in STABLECOINS:
            return True

        # Check by ID patterns
        stablecoin_patterns = ["usd", "tether", "usdc", "dai", "fdusd", "usde"]
        if any(pattern in coingecko_id.lower() for pattern in stablecoin_patterns):
            return True

        return False


async def test_coingecko():
    """Test CoinGecko provider"""
    async with CoinGeckoProvider() as provider:
        # Test market overview
        overview = await provider.get_market_overview()
        print(f"Market cap: ${overview['total_mcap_usd']:,.0f}")
        print(f"BTC dominance: {overview['btc_dominance']:.1%}")

        # Test top coins
        coins = await provider.get_top_coins(per_page=10)
        print(f"\nTop 5 coins:")
        for coin in coins[:5]:
            print(f"  {coin['rank']}. {coin['symbol']} - ${coin.get('price_usd', 0):,.2f}")

        # Test universe
        universe = await provider.get_universe(top_n=20)
        print(f"\nUniverse size: {len(universe)}")
        print("Top 10:")
        for coin in universe[:10]:
            print(f"  {coin['rank']}. {coin['symbol']} - ${coin.get('market_cap_usd', 0):,.0f}")


if __name__ == "__main__":
    asyncio.run(test_coingecko())
