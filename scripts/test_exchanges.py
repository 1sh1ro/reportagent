#!/usr/bin/env python3
"""
测试交易所公开 API（通常不需要 API key）
"""
import asyncio
import httpx

async def test_exchange_apis():
    """测试各个交易所的公开 API"""

    exchanges = [
        ("Binance", "https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT"),
        ("Kraken", "https://api.kraken.com/0/public/Ticker?pair=XBTUSD"),
        ("OKX", "https://www.okx.com/api/v5/market/ticker?instId=BTC-USDT"),
        ("Gate.io", "https://api.gate.io/api2/1/ticker/btc_usdt"),
        ("Bybit", "https://api.bybit.com/v5/market/tickers?category=spot&symbol=BTCUSDT"),
        ("CryptoCompare", "https://min-api.cryptocompare.com/data/price?fsym=BTC&tsyms=USD"),
    ]

    timeout = httpx.Timeout(10.0)

    print("=" * 60)
    print("🔍 测试交易所公开 API")
    print("=" * 60)

    working = []

    for name, url in exchanges:
        print(f"\n🌐 测试 {name}...")
        print(f"  URL: {url[:60]}...")
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(url)
                print(f"  状态码: {response.status_code}")

                if response.status_code == 200:
                    data = response.json()
                    print(f"  ✅ 成功！")
                    working.append((name, url))

                    # 尝试解析价格
                    try:
                        if name == "Binance":
                            price = float(data.get('lastPrice', 0))
                            print(f"     BTC 价格: ${price:,.2f}")
                        elif name == "Kraken":
                            # Kraken 格式复杂
                            print(f"     响应: {str(data)[:100]}...")
                        elif name == "OKX":
                            if data.get('code') == '0' and data.get('data'):
                                price = float(data['data'][0]['last'])
                                print(f"     BTC 价格: ${price:,.2f}")
                        elif name == "CryptoCompare":
                            price = float(data.get('USD', 0))
                            print(f"     BTC 价格: ${price:,.2f}")
                        else:
                            print(f"     响应: {str(data)[:100]}...")
                    except Exception as e:
                        print(f"     解析价格失败: {e}")
                else:
                    print(f"  ❌ HTTP {response.status_code}")
        except Exception as e:
            print(f"  ❌ 失败: {type(e).__name__}")

    print("\n" + "=" * 60)
    print(f"✅ 可用的 API ({len(working)} 个):")
    for name, url in working:
        print(f"  - {name}")
    print("=" * 60)

    return working


if __name__ == "__main__":
    asyncio.run(test_exchange_apis())
