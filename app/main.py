"""
FastAPI Application - Market Report Skills API
"""
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from datetime import date, datetime, timedelta
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
import logging

from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db, init_db, check_db_connection

# Configure logging
logging.basicConfig(
    level=get_settings().log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Secondary Market Report Skills",
    version="1.0.0",
    description="API for crypto market daily/monthly reports",
)

# Add CORS middleware
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Pydantic Models
# ============================================================

class AssetInfo(BaseModel):
    symbol: str
    name: Optional[str] = None
    rank: int
    market_cap_usd: Optional[float] = None
    tags: List[str] = []


class UniverseResponse(BaseModel):
    asof: date
    assets: List[AssetInfo]


class TradfiMetric(BaseModel):
    spx_last: Optional[float] = None
    spx_ret_1d: Optional[float] = None
    spx_ret_7d: Optional[float] = None
    ndx_last: Optional[float] = None
    ndx_ret_1d: Optional[float] = None
    ndx_ret_7d: Optional[float] = None
    dxy_last: Optional[float] = None
    dxy_ret_1d: Optional[float] = None


class AssetMetric(BaseModel):
    symbol: str
    close_usd: Optional[float] = None
    ret_1d: Optional[float] = None
    ret_7d: Optional[float] = None
    vol_7d: Optional[float] = None
    oi_usd: Optional[float] = None
    funding_rate: Optional[float] = None
    liq_total_1d: Optional[float] = None
    netflow_1d: Optional[float] = None


class SectorMetric(BaseModel):
    sector: str
    ret_1d: Optional[float] = None
    ret_7d: Optional[float] = None


class DailyMetricsResponse(BaseModel):
    asof: date
    market: Dict[str, Any]
    tradfi: TradfiMetric
    assets: List[AssetMetric]
    sectors: List[SectorMetric]


class RegimeInfo(BaseModel):
    risk_regime: str
    trend_btc: str
    trend_eth: str
    deleveraging: str
    liquidity: str
    rotation: str


class ConclusionsRequest(BaseModel):
    asof: date = Field(..., description="Analysis date")
    mode: str = Field("default", description="Analysis mode: default/conservative/aggressive")


class ConclusionsResponse(BaseModel):
    asof: date
    regime: RegimeInfo
    scores: Dict[str, float]
    evidence: List[Dict[str, Any]]


class ChartInfo(BaseModel):
    key: str
    path: str
    caption: str
    datasource: str


class ChartsRequest(BaseModel):
    asof: date = Field(..., description="Chart date")
    format: str = Field("png", description="Output format: png/svg")


class ChartsResponse(BaseModel):
    asof: date
    charts: List[ChartInfo]


class ReportRequest(BaseModel):
    asof: date = Field(..., description="Report date")
    output: List[str] = Field(["md"], description="Output formats: md/html/pdf")
    language: str = Field("zh", description="Language: zh/en")


class ReportResponse(BaseModel):
    md_path: Optional[str] = None
    html_path: Optional[str] = None
    pdf_path: Optional[str] = None
    assets: Dict[str, Any] = {}


# ============================================================
# Startup
# ============================================================

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    logger.info("Starting Market Report Skills API")

    # Check database connection
    if not check_db_connection():
        logger.warning("Database connection failed - some endpoints may not work")

    # Initialize database schema (idempotent)
    try:
        init_db()
    except Exception as e:
        logger.error(f"Database init failed: {e}")


@app.get("/")
async def root():
    """Health check"""
    return {
        "service": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "endpoints": [
            "/v1/universe",
            "/v1/snapshot/daily",
            "/v1/metrics/daily",
            "/v1/conclusions/daily",
            "/v1/charts/daily",
            "/v1/report/daily",
        ]
    }


@app.get("/health")
async def health():
    """Health check endpoint"""
    db_ok = check_db_connection()
    return {
        "status": "healthy" if db_ok else "degraded",
        "database": "ok" if db_ok else "error",
    }


# ============================================================
# API Endpoints
# ============================================================

@app.get("/v1/universe", response_model=UniverseResponse)
async def get_universe(
    asof: date = Query(..., description="As-of date"),
    db: Session = Depends(get_db)
):
    """
    Get BTC/ETH + Top20 universe snapshot

    Returns the top 20 assets by market cap (excluding stablecoins),
    plus BTC and ETH (always included).
    """
    from sqlalchemy import text

    query = text("""
        SELECT
            a.symbol,
            a.name,
            us.rank,
            us.market_cap_usd,
            a.is_stablecoin
        FROM universe_snapshot us
        JOIN asset a ON us.asset_id = a.asset_id
        WHERE us.snap_date = :asof
        GROUP BY us.asset_id, a.symbol, a.name, us.rank, us.market_cap_usd, a.is_stablecoin
        ORDER BY us.rank
    """)

    result = db.execute(query, {"asof": asof})
    rows = result.fetchall()

    assets = []
    for row in rows:
        tags = []
        if row.is_stablecoin:
            tags.append("stablecoin")

        assets.append(AssetInfo(
            symbol=row.symbol,
            name=row.name,
            rank=row.rank,
            market_cap_usd=float(row.market_cap_usd) if row.market_cap_usd else None,
            tags=tags
        ))

    return UniverseResponse(asof=asof, assets=assets)


@app.get("/v1/snapshot/daily")
async def get_daily_snapshot(
    asof: date = Query(..., description="As-of date"),
    db: Session = Depends(get_db)
):
    """
    Get raw snapshot for a day (prices, tradfi, derivatives, flows, sentiment, events)

    This endpoint returns the raw data layer used for computing metrics.
    """
    from sqlalchemy import text

    # Get market overview
    market_query = text("""
        SELECT total_mcap_usd, total_volume_usd, btc_dominance, eth_dominance
        FROM market_overview_raw
        WHERE DATE(ts) = :asof
        ORDER BY ts DESC
        LIMIT 1
    """)
    market_result = db.execute(market_query, {"asof": asof}).fetchone()

    # Get asset prices
    assets_query = text("""
        SELECT a.symbol, am.close_usd, am.ret_1d, am.ret_7d, am.volume_usd_1d
        FROM asset_metrics_daily am
        JOIN asset a ON am.asset_id = a.asset_id
        WHERE am.asof_date = :asof
        ORDER BY am.close_usd DESC NULLS LAST
    """)
    assets_result = db.execute(assets_query, {"asof": asof}).fetchall()

    # Get TradFi
    tradfi_query = text("""
        SELECT spx_close, spx_ret_1d, ndx_close, ndx_ret_1d, dxy_close, dxy_ret_1d
        FROM tradfi_metrics_daily
        WHERE asof_date = :asof
    """)
    tradfi_result = db.execute(tradfi_query, {"asof": asof}).fetchone()

    return {
        "asof": asof.isoformat(),
        "market_overview": {
            "total_mcap_usd": float(market_result.total_mcap_usd) if market_result and market_result.total_mcap_usd else None,
            "btc_dominance": float(market_result.btc_dominance) if market_result and market_result.btc_dominance else None,
        } if market_result else {},
        "assets": [
            {
                "symbol": row.symbol,
                "close_usd": float(row.close_usd) if row.close_usd else None,
                "ret_1d": float(row.ret_1d) if row.ret_1d else None,
                "ret_7d": float(row.ret_7d) if row.ret_7d else None,
            }
            for row in assets_result
        ],
        "tradfi": {
            "spx": {"close": float(tradfi_result.spx_close) if tradfi_result and tradfi_result.spx_close else None},
            "ndx": {"close": float(tradfi_result.ndx_close) if tradfi_result and tradfi_result.ndx_close else None},
        } if tradfi_result else {},
    }


@app.get("/v1/metrics/daily", response_model=DailyMetricsResponse)
async def get_daily_metrics(
    asof: date = Query(..., description="As-of date"),
    db: Session = Depends(get_db)
):
    """
    Get computed daily metrics used by reports and conclusions

    Returns the processed metrics layer for report generation.
    """
    from sqlalchemy import text

    # Market metrics
    market_query = text("""
        SELECT * FROM market_metrics_daily
        WHERE asof_date = :asof
    """)
    market_row = db.execute(market_query, {"asof": asof}).fetchone()

    # TradFi metrics
    tradfi_query = text("""
        SELECT * FROM tradfi_metrics_daily
        WHERE asof_date = :asof
    """)
    tradfi_row = db.execute(tradfi_query, {"asof": asof}).fetchone()

    # Asset metrics (Top20 + BTC/ETH)
    assets_query = text("""
        SELECT a.symbol, am.*
        FROM asset_metrics_daily am
        JOIN asset a ON am.asset_id = a.asset_id
        WHERE am.asof_date = :asof
        ORDER BY am.close_usd DESC NULLS LAST
        LIMIT 22
    """)
    assets_rows = db.execute(assets_query, {"asof": asof}).fetchall()

    # Sector metrics
    sectors_query = text("""
        SELECT * FROM sector_metrics_daily
        WHERE asof_date = :asof
    """)
    sectors_rows = db.execute(sectors_query, {"asof": asof}).fetchall()

    # Build response
    market = {}
    if market_row:
        market = {
            "total_mcap_usd": float(market_row.total_mcap_usd) if market_row.total_mcap_usd else None,
            "btc_dominance": float(market_row.btc_dominance) if market_row.btc_dominance else None,
            "top20_ret_median": float(market_row.top20_ret_median) if market_row.top20_ret_median else None,
            "advancers": market_row.advancers,
            "decliners": market_row.decliners,
            "fear_greed": float(market_row.fear_greed) if market_row.fear_greed else None,
        }

    tradfi = TradfiMetric()
    if tradfi_row:
        tradfi = TradfiMetric(
            spx_last=float(tradfi_row.spx_close) if tradfi_row.spx_close else None,
            spx_ret_1d=float(tradfi_row.spx_ret_1d) if tradfi_row.spx_ret_1d else None,
            ndx_last=float(tradfi_row.ndx_close) if tradfi_row.ndx_close else None,
            ndx_ret_1d=float(tradfi_row.ndx_ret_1d) if tradfi_row.ndx_ret_1d else None,
            dxy_last=float(tradfi_row.dxy_close) if tradfi_row.dxy_close else None,
            dxy_ret_1d=float(tradfi_row.dxy_ret_1d) if tradfi_row.dxy_ret_1d else None,
        )

    assets = []
    for row in assets_rows:
        assets.append(AssetMetric(
            symbol=row.symbol,
            close_usd=float(row.close_usd) if row.close_usd else None,
            ret_1d=float(row.ret_1d) if row.ret_1d else None,
            ret_7d=float(row.ret_7d) if row.ret_7d else None,
            vol_7d=float(row.vol_7d) if row.vol_7d else None,
            oi_usd=float(row.oi_usd) if row.oi_usd else None,
            funding_rate=float(row.funding_rate) if row.funding_rate else None,
            liq_total_1d=float(row.liq_total_1d) if row.liq_total_1d else None,
            netflow_1d=float(row.netflow_1d) if row.netflow_1d else None,
        ))

    sectors = []
    for row in sectors_rows:
        sectors.append(SectorMetric(
            sector=row.sector,
            ret_1d=float(row.ret_1d) if row.ret_1d else None,
            ret_7d=float(row.ret_7d) if row.ret_7d else None,
        ))

    return DailyMetricsResponse(
        asof=asof,
        market=market,
        tradfi=tradfi,
        assets=assets,
        sectors=sectors
    )


@app.post("/v1/conclusions/daily", response_model=ConclusionsResponse)
async def generate_conclusions(
    request: ConclusionsRequest,
    db: Session = Depends(get_db)
):
    """
    Generate daily conclusions (5 dimensions) from metrics

    Returns:
    - risk_regime: risk_on / neutral / risk_off
    - trend_btc/eth: up / range / down
    - deleveraging: none / mild / severe
    - liquidity: inflow / neutral / outflow
    - rotation: btc_lead / alts_lead / mixed
    """
    from .conclusions.engine import ConclusionsEngine

    engine = ConclusionsEngine(db, mode=request.mode)
    result = engine.generate(request.asof)

    return ConclusionsResponse(
        asof=request.asof,
        regime=RegimeInfo(**result["regime"]),
        scores=result["scores"],
        evidence=result["evidence"]
    )


@app.post("/v1/charts/daily", response_model=ChartsResponse)
async def generate_charts(
    request: ChartsRequest,
    db: Session = Depends(get_db)
):
    """
    Render daily charts and return asset paths + captions

    Generates 8 standard charts for daily report:
    1. Price (BTC/ETH 7D)
    2. Market Cap + Dominance
    3. Top20 Returns (24H)
    4. Breadth (Advancers/Decliners)
    5. OI + Funding
    6. Liquidations
    7. Netflow
    8. TradFi Panel
    """
    from .charts.daily import DailyChartGenerator

    generator = DailyChartGenerator(db)
    charts = generator.generate_all(request.asof, format=request.format)

    return ChartsResponse(
        asof=request.asof,
        charts=[
            ChartInfo(
                key=c["key"],
                path=c["path"],
                caption=c["caption"],
                datasource=c["datasource"]
            )
            for c in charts
        ]
    )


@app.post("/v1/report/daily", response_model=ReportResponse)
async def generate_daily_report(
    request: ReportRequest,
    db: Session = Depends(get_db)
):
    """
    Generate full daily report (md/html/pdf)

    This is the main endpoint that:
    1. Computes/loads metrics
    2. Generates conclusions
    3. Creates charts
    4. Renders report from template
    """
    from .reporter.render import DailyReportRenderer

    renderer = DailyReportRenderer(db)
    result = renderer.generate(
        asof=request.asof,
        output_formats=request.output,
        language=request.language
    )

    return ReportResponse(**result)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )
