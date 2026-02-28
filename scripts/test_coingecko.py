#!/usr/bin/env python3
"""
CoinGecko API 连接测试脚本
测试网络连接和 API 密钥
"""
import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.providers.coingecko import CoinGeckoProvider
from app.config import get_settings

async def test_coingecko():
    """测试 CoinGecko API 连接"""
    settings = get_settings()

    print("=" * 60)
    print("🔍 CoinGecko API 连接测试")
    print("=" * 60)

    # 检查配置
    print(f"\n📋 配置信息:")
    print(f"  API Base URL: {settings.coingecko_base_url}")
    print(f"  API Key: {'已配置' if settings.coingecko_api_key else '未配置'}")
    print(f"  API Key (前10位): {settings.coingecko_api_key[:10]}..." if settings.coingecko_api_key else "  API Key: None")

    async with CoinGeckoProvider() as provider:
        print(f"\n🌐 测试 1: 获取市场总览...")
        try:
            overview = await provider.get_market_overview()
            print(f"  ✅ 成功！")
            print(f"     总市值: ${overview['total_mcap_usd']:,.0f}")
            print(f"     总交易量: ${overview['total_volume_usd']:,.0f}")
            print(f"     BTC 支配率: {overview['btc_dominance']:.1%}")
            print(f"     ETH 支配率: {overview['eth_dominance']:.1%}")
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            return False

        print(f"\n🌐 测试 2: 获取 Top 10 币种...")
        try:
            coins = await provider.get_top_coins(per_page=10)
            print(f"  ✅ 成功！获取到 {len(coins)} 个币种")
            print(f"\n     排名  币种    价格        24H涨跌")
            print(f"     {'-'*50}")
            for coin in coins[:5]:
                price = coin.get('price_usd', 0)
                change = coin.get('price_change_24h_pct', 0)
                print(f"     {coin['rank']:>2}    {coin['symbol']:<6}  ${price:>10,.2f}  {change:>+6.2f}%")
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            return False

        print(f"\n🌐 测试 3: 获取 Universe (BTC/ETH + Top20)...")
        try:
            universe = await provider.get_universe(top_n=20)
            print(f"  ✅ 成功！获取到 {len(universe)} 个资产")
            print(f"\n     Universe 前10个:")
            for i, asset in enumerate(universe[:10], 1):
                print(f"     {i}. {asset['symbol']} - ${asset.get('market_cap_usd', 0)/1e9:,.2f}B")
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            return False

        print(f"\n🌐 测试 4: 获取 BTC OHLCV 数据...")
        try:
            ohlcv = await provider.get_coin_ohlcv("bitcoin", days=7)
            print(f"  ✅ 成功！获取到 {len(ohlcv)} 条 K线数据")
            if ohlcv:
                latest = ohlcv[-1]
                print(f"     最新价格: ${latest['close']:,.2f}")
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            return False

    print("\n" + "=" * 60)
    print("✅ 所有测试通过！CoinGecko API 连接正常")
    print("=" * 60)
    return True


async def test_network():
    """测试基础网络连接"""
    import httpx

    print("\n" + "=" * 60)
    print("🌐 基础网络连接测试")
    print("=" * 60)

    urls = [
        ("CoinGecko API", "https://api.coingecko.com/api/v3/ping"),
        ("Alternative.me", "https://api.alternative.me/fng/"),
        ("Google DNS", "https://8.8.8.8"),  # 应该失败
    ]

    timeout = httpx.Timeout(10.0)

    for name, url in urls:
        print(f"\n测试连接到: {name}")
        print(f"  URL: {url}")
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(url)
                print(f"  ✅ 成功！状态码: {response.status_code}")
                if response.status_code == 200:
                    print(f"  响应: {response.text[:100]}...")
        except Exception as e:
            print(f"  ❌ 失败: {type(e).__name__}: {e}")


async def main():
    """主函数"""
    print("🚀 开始测试 CoinGecko API 连接...\n")

    # 先测试基础网络
    await test_network()

    print("\n" + "⏱️" * 30)
    print("\n")

    # 再测试 CoinGecko API
    success = await test_coingecko()

    if not success:
        print("\n" + "=" * 60)
        print("❌ CoinGecko API 连接失败")
        print("=" * 60)
        print("\n可能的原因:")
        print("  1. 网络防火墙阻止")
        print("  2. 需要配置代理")
        print("  3. API 速率限制")
        print("  4. API 服务器暂时不可用")
        print("\n建议:")
        print("  - 检查防火墙设置")
        print("  - 尝试使用 VPN 或代理")
        print("  - 使用 CoinMarketCap 作为备用数据源")
        return 1

    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
