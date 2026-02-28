#!/usr/bin/env python3
"""
CoinMarketCap API 连接测试
"""
import asyncio
import httpx
from datetime import datetime

API_KEY = "bf75e518-3f97-4088-adcc-d729c34e8a4a"
BASE_URL = "https://pro-api.coinmarketcap.com"

async def test_coinmarketcap():
    """测试 CoinMarketCap API"""
    print("=" * 60)
    print("🔍 CoinMarketCap API 连接测试")
    print("=" * 60)

    headers = {
        "Accepts": "application/json",
        "X-CMC_PRO_API_KEY": API_KEY,
    }

    timeout = httpx.Timeout(30.0)

    print(f"\n📋 配置:")
    print(f"  API URL: {BASE_URL}")
    print(f"  API Key: {API_KEY[:15]}...")

    # 测试 1: 获取市场总览
    print(f"\n🌐 测试 1: 获取全局市场数据...")
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                f"{BASE_URL}/v1/global-metrics/quotes/latest",
                headers=headers
            )
            print(f"  状态码: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                quote = data['data']['BTC']
                print(f"  ✅ 成功！")
                print(f"     BTC 价格: ${quote['quote']['USD']['price']:,.2f}")
                print(f"     BTC 支配率: {quote['quote']['USD']['market_cap_dominance']:.2f}%")
            else:
                print(f"  ❌ 失败: {response.text[:200]}")
    except Exception as e:
        print(f"  ❌ 异常: {e}")

    # 测试 2: 获取 Top 10 币种
    print(f"\n🌐 测试 2: 获取 Top 10 币种...")
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                f"{BASE_URL}/v1/cryptocurrency/listings/latest",
                headers=headers,
                params={"limit": 10, "convert": "USD"}
            )
            print(f"  状态码: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                print(f"  ✅ 成功！获取到 {len(data['data'])} 个币种")
                print(f"\n     排名  币种      价格        24H涨跌")
                print(f"     {'-'*55}")
                for coin in data['data'][:5]:
                    symbol = coin['symbol']
                    price = coin['quote']['USD']['price']
                    change = coin['quote']['USD']['percent_change_24h']
                    print(f"     {coin['cmc_rank']:>2}    {symbol:<8}  ${price:>10,.2f}  {change:>+6.2f}%")
            else:
                print(f"  ❌ 失败: {response.text[:200]}")
    except Exception as e:
        print(f"  ❌ 异常: {e}")

    # 测试 3: 获取 BTC 信息
    print(f"\n🌐 测试 3: 获取 BTC 详细信息...")
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(
                f"{BASE_URL}/v2/cryptocurrency/quotes/latest",
                headers=headers,
                params={"symbol": "BTC", "convert": "USD"}
            )
            print(f"  状态码: {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                btc = data['data']['BTC']
                print(f"  ✅ 成功！")
                print(f"     名称: {btc['name']}")
                print(f"     价格: ${btc['quote']['USD']['price']:,.2f}")
                print(f"     市值: ${btc['quote']['USD']['market_cap']:,.0f}")
            else:
                print(f"  ❌ 失败: {response.text[:200]}")
    except Exception as e:
        print(f"  ❌ 异常: {e}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(test_coinmarketcap())
