"""
Application Configuration
"""
from typing import List
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings"""

    # Application
    app_name: str = "Market Report Agent"
    app_version: str = "1.0.0"
    debug: bool = False

    # Database
    database_url: str = "postgresql://user:pass@localhost:5432/market_report"
    # For SQLite fallback: database_url: str = "sqlite:///./market_report.db"

    # API Keys
    coingecko_api_key: str = ""
    coinglass_api_key: str = ""
    coinmarketcap_api_key: str = ""
    deribit_client_id: str = ""
    deribit_client_secret: str = ""
    coinmetrics_api_key: str = ""

    # Extra API config
    cmc_api_key: str = ""  # For compatibility with .env

    # Data Sources Configuration
    coingecko_base_url: str = "https://api.coingecko.com/api/v3"
    coinglass_base_url: str = "https://api.coinglass.com/api"
    alternative_me_base_url: str = "https://api.alternative.me"
    deribit_base_url: str = "https://www.deribit.com/api/v2"
    coinmetrics_base_url: str = "https://community-api.coinmetrics.io/v4"

    # Scheduling
    daily_report_time: str = "08:30"

    # CORS
    cors_origins: list = ["http://localhost:8000", "http://localhost:3000"]

    # Extra fields from .env
    daily_collection_time: str = "02:00"
    timezone_config: str = "UTC"
    cache_ttl: int = 3600
    enable_caching: bool = True
    log_level_config: str = "INFO"

    # Rate Limiting
    coingecko_rate_limit: int = 50  # With API key
    coingecko_rate_burst: int = 100

    # Universe Configuration
    universe_top_n: int = 20
    universe_exclude_stablecoins: bool = True
    universe_exclude_wrapped: bool = True
    universe_fixed_assets: str = "BTC,ETH"  # Always include BTC/ETH

    # Thresholds for Conclusions Engine
    # Risk Regime
    fear_greed_risk_on_threshold: int = 60
    fear_greed_risk_off_threshold: int = 45
    tradfi_risk_on_threshold: float = 1.0  # Nasdaq 1D return > 1%
    tradfi_risk_off_threshold: float = -1.0

    # Deleveraging
    liquidation_severe_percentile: float = 90.0
    liquidation_mild_percentile: float = 75.0
    oi_change_severe_threshold: float = -6.0
    oi_change_mild_threshold: float = -3.0

    # Rotation
    alts_outperform_threshold: float = 1.0  # Top20 median - BTC return > 1%
    btc_lead_threshold: float = -0.5  # Top20 median - BTC return < -0.5%

    # Chart Configuration
    chart_width: int = 12
    chart_height: int = 6
    chart_dpi: int = 160
    chart_style: str = "seaborn-v0_8-darkgrid"

    # Output Paths
    charts_output_dir: str = "./assets/charts"
    reports_output_dir: str = "./assets/reports"

    # Timezone
    timezone: str = "Asia/Taipei"

    # Cache
    cache_ttl_seconds: int = 3600
    enable_cache: bool = True

    # Logging
    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Allow extra fields in .env


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Universe configuration
STABLECOINS = [
    "USDT", "USDC", "DAI", "FDUSD", "USDe", "PYUSD",
    "TUSD", "BUSD", "USDD", "FRAX", "USDP"
]

WRAPPED_TOKENS = [
    "WBTC", "WETH", "WBETH", "WSTETH",
    "RENBTC", "HBTC", "PBTC"
]

# Asset to sector mapping (for rotation analysis)
ASSET_SECTORS = {
    # L1
    "BTC": "L1", "ETH": "L1", "SOL": "L1", "BNB": "L1",
    "XRP": "L1", "ADA": "L1", "AVAX": "L1", "DOT": "L1",
    "NEAR": "L1", "APT": "L1", "SUI": "L1",

    # DeFi
    "UNI": "DeFi", "AAVE": "DeFi", "MKR": "DeFi", "SNX": "DeFi",
    "CRV": "DeFi", "COMP": "DeFi", "YFI": "DeFi",

    # L2 / Scaling
    "OP": "L2", "ARB": "L2", "MATIC": "L2", "IMX": "L2",

    # Meme
    "DOGE": "Meme", "SHIB": "Meme", "PEPE": "Meme", "FLOKI": "Meme",
    "BONK": "Meme", "WIF": "Meme",

    # CEX
    "BGB": "CEX", "LEO": "CEX", "KCS": "CEX",

    # AI
    "FET": "AI", "AGIX": "AI", "RNDR": "AI", "TAO": "AI",

    # Gaming
    "AXS": "Gaming", "SAND": "Gaming", "MANA": "Gaming", "IMX": "Gaming",

    # Storage
    "FIL": "Storage", "AR": "Storage", "STORJ": "Storage",
}

# Default asset list for initial seeding
DEFAULT_ASSETS = {
    "BTC": {"coingecko_id": "bitcoin", "name": "Bitcoin"},
    "ETH": {"coingecko_id": "ethereum", "name": "Ethereum"},
    "SOL": {"coingecko_id": "solana", "name": "Solana"},
    "BNB": {"coingecko_id": "binancecoin", "name": "BNB"},
    "XRP": {"coingecko_id": "ripple", "name": "XRP"},
    "ADA": {"coingecko_id": "cardano", "name": "Cardano"},
    "AVAX": {"coingecko_id": "avalanche-2", "name": "Avalanche"},
    "DOGE": {"coingecko_id": "dogecoin", "name": "Dogecoin"},
    "DOT": {"coingecko_id": "polkadot", "name": "Polkadot"},
    "TRX": {"coingecko_id": "tron", "name": "TRON"},
    "LINK": {"coingecko_id": "chainlink", "name": "Chainlink"},
    "MATIC": {"coingecko_id": "matic-network", "name": "Polygon"},
    "UNI": {"coingecko_id": "uniswap", "name": "Uniswap"},
    "LTC": {"coingecko_id": "litecoin", "name": "Litecoin"},
    "BTC": {"coingecko_id": "bitcoin", "name": "Bitcoin"},
    "ATOM": {"coingecko_id": "cosmos", "name": "Cosmos"},
    "ETC": {"coingecko_id": "ethereum-classic", "name": "Ethereum Classic"},
    "XMR": {"coingecko_id": "monero", "name": "Monero"},
    "XLM": {"coingecko_id": "stellar", "name": "Stellar"},
    "APT": {"coingecko_id": "aptos", "name": "Aptos"},
    "ARB": {"coingecko_id": "arbitrum", "name": "Arbitrum"},
}
