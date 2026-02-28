"""
CoinMarketCap API Provider (Backup data source)

Can be used as alternative to CoinGecko
"""
import httpx
import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from decimal import Decimal

from ..config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class CoinMarketCapProvider:
    """
    CoinMarketCap API client

    Has a good backup if CoinGecko fails
    """

    def __init__(self, api_key: str = ""):
        self.base_url = "https://pro-api.coinmarketcap.com/v1"
        self.api_key = api_key or settings.coinmarketcap_api_key
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        """Async context manager entry"""
        if not self.api_key:
            raise ValueError("CoinMarketCap API key is required")

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=httpx.Timeout(30.0),
            headers={
                "X-CMC_PRO_API_KEY": self.api_key,
                "Accept": "application/json"
            }
        )
        return self

    async def __aexit__(self, *args):
        """Async context manager exit"""
        if self._client:
            await self._client.aclose()

    async def get_listings(
        self,
        limit: int = 100,
        convert: str = "USD"
    ) -> List[Dict[str, Any]]:
        """
        Get cryptocurrency listings

        Similar to CoinGecko's get_top_coins
        """
        if not self._client:
            raise RuntimeError("Client not initialized")

        try:
            response = await self._client.get(
                "/cryptocurrency/listings/latest",
                params={
                    "start": "1",
                    "limit": str(limit),
                    "convert": convert
                }
            )
            response.raise_for_status()
            data = response.json()

            if data.get("status", {}).get("error_code") != 0:
                logger.error(f"CMC API error: {data}")
                return []

            # Transform to our format
            result = []
            for coin in data.get("data", []):
                quote = coin.get("quote", {}).get(convert, {})

                result.append({
                    "symbol": coin["symbol"],
                    "name": coin["name"],
                    "cmc_id": coin["id"],
                    "rank": coin.get("cmc_rank"),
                    "price_usd": Decimal(str(quote.get("price", 0))),
                    "volume_24h_usd": Decimal(str(quote.get("volume_24h", 0))),
                    "market_cap_usd": Decimal(str(quote.get("market_cap", 0))),
                    "price_change_24h_pct": quote.get("percent_change_24h"),
                    "price_change_7d_pct": None,  # Not in listings endpoint
                })

            return result

        except Exception as e:
            logger.error(f"Failed to fetch listings: {e}")
            return []

    async def get_global_metrics(self) -> Dict[str, Any]:
        """Get global market metrics"""
        if not self._client:
            raise RuntimeError("Client not initialized")

        try:
            response = await self._client.get("/global-metrics/quotes/latest")
            response.raise_for_status()
            data = response.json()

            btc_dominance = data.get("data", {}).get("btc_dominance", 0)
            eth_dominance = data.get("data", {}).get("eth_dominance", 0)

            return {
                "total_mcap_usd": Decimal(str(data.get("data", {}).get("quote", {}).get("USD", {}).get("total_market_cap", 0))),
                "total_volume_usd": Decimal(str(data.get("data", {}).get("quote", {}).get("USD", {}).get("total_volume_24h", 0))),
                "btc_dominance": Decimal(str(btc_dominance)) / 100 if btc_dominance else None,
                "eth_dominance": Decimal(str(eth_dominance)) / 100 if eth_dominance else None,
                "ts": datetime.utcnow(),
            }

        except Exception as e:
            logger.error(f"Failed to fetch global metrics: {e}")
            return {}


async def test_cmc():
    """Test CoinMarketCap provider"""
    from ..config import get_settings
    settings = get_settings()

    if not settings.coinmarketcap_api_key:
        print("CoinMarketCap API key not set - skipping test")
        return

    async with CoinMarketCapProvider() as provider:
        print("=== Top 5 Coins ===")
        coins = await provider.get_listings(limit=5)
        for coin in coins:
            print(f"  {coin['rank']}. {coin['symbol']} - ${coin.get('price_usd', 0):,.2f}")

        print("\n=== Global Metrics ===")
        global_metrics = await provider.get_global_metrics()
        print(f"  Market Cap: ${global_metrics.get('total_mcap_usd', 0):,.0f}")
        print(f"  BTC Dominance: {global_metrics.get('btc_dominance', 0)*100:.1f}%")


if __name__ == "__main__":
    asyncio.run(test_cmc())
