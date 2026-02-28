"""
Alternative.me API Provider (Fear & Greed Index)
"""
import httpx
from typing import Dict, Any, Optional
from datetime import datetime
import logging

from ..config import get_settings

logger = logging.getLogger(__name__)


class AlternativeMeProvider:
    """
    Alternative.me API client for Fear & Greed Index

    Free API - no key required
    """

    def __init__(self):
        self.base_url = settings.alternative_me_base_url
        self._client: Optional[httpx.AsyncClient] = None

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

    async def get_fear_greed(self) -> Dict[str, Any]:
        """
        Get current Fear & Greed index

        Returns:
        - value: 0-100 (0=Extreme Fear, 100=Extreme Greed)
        - text_classification: fear/greed label
        - timestamp: when measured
        """
        if not self._client:
            raise RuntimeError("Client not initialized - use async context manager")

        try:
            response = await self._client.get("/fng/")
            response.raise_for_status()
            data = response.json()

            return {
                "value": int(data["data"][0]["value"]),
                "text_label": data["data"][0]["value_classification"],
                "ts": datetime.fromtimestamp(data["data"][0]["timestamp"]),
            }
        except Exception as e:
            logger.error(f"Failed to fetch Fear & Greed: {e}")
            # Return neutral on error
            return {
                "value": 50,
                "text_label": "Neutral",
                "ts": datetime.utcnow(),
            }


async def test_alternative_me():
    """Test Alternative.me provider"""
    async with AlternativeMeProvider() as provider:
        fg = await provider.get_fear_greed()
        print(f"Fear & Greed: {fg['value']} ({fg['text_label']})")


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_alternative_me())
