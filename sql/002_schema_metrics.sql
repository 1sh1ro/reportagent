-- ============================================================
-- Market Report Agent - Metrics Layer Schema
-- ============================================================

-- 日度资产指标（日报核心）
CREATE TABLE IF NOT EXISTS asset_metrics_daily (
  asof_date       DATE NOT NULL,
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),

  -- Price & Returns
  close_usd       NUMERIC,
  ret_1d          NUMERIC,
  ret_7d          NUMERIC,
  ret_30d         NUMERIC,
  vol_7d          NUMERIC,
  range_1d        NUMERIC,

  -- Technical Indicators
  ma_20           NUMERIC,
  ma_50           NUMERIC,
  rsi_14          NUMERIC,
  high_20d        NUMERIC,
  low_20d         NUMERIC,

  -- Volume
  volume_usd_1d   NUMERIC,
  volume_usd_7d_avg NUMERIC,

  -- Derivatives aggregated
  oi_usd          NUMERIC,
  oi_chg_1d       NUMERIC,
  oi_chg_7d       NUMERIC,
  funding_rate    NUMERIC,
  funding_z_30d   NUMERIC,
  liq_total_1d    NUMERIC,
  liq_imbalance   NUMERIC,

  -- Flows
  netflow_1d      NUMERIC,
  netflow_7d      NUMERIC,

  updated_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asof_date, asset_id)
);

-- 市场总览日度指标
CREATE TABLE IF NOT EXISTS market_metrics_daily (
  asof_date       DATE NOT NULL PRIMARY KEY,

  -- Market Overview
  total_mcap_usd  NUMERIC,
  total_volume_usd NUMERIC,
  btc_dominance   NUMERIC,
  eth_dominance   NUMERIC,

  -- Market Breadth / Concentration
  top20_ret_median NUMERIC,
  top20_ret_mean   NUMERIC,
  advancers        INT,
  decliners        INT,
  unchanged        INT,

  -- Risk Gauges
  fear_greed       NUMERIC,
  liq_total_1d     NUMERIC,
  oi_total_usd     NUMERIC,
  oi_total_chg_1d  NUMERIC,

  -- Volatility
  btc_vol_7d      NUMERIC,
  eth_vol_7d      NUMERIC,

  updated_at      TIMESTAMPTZ NOT NULL
);

-- TradFi 日度指标
CREATE TABLE IF NOT EXISTS tradfi_metrics_daily (
  asof_date       DATE NOT NULL PRIMARY KEY,

  -- Returns
  spx_ret_1d      NUMERIC,
  spx_ret_7d      NUMERIC,
  ndx_ret_1d      NUMERIC,
  ndx_ret_7d      NUMERIC,
  dxy_ret_1d      NUMERIC,
  dxy_ret_7d      NUMERIC,
  us10y_chg_bp_1d NUMERIC,
  gold_ret_1d     NUMERIC,
  gold_ret_7d     NUMERIC,

  -- Levels
  spx_close       NUMERIC,
  ndx_close       NUMERIC,
  dxy_close       NUMERIC,
  us10y_close     NUMERIC,
  gold_close      NUMERIC,

  updated_at      TIMESTAMPTZ NOT NULL
);

-- 轮动/板块指标
CREATE TABLE IF NOT EXISTS sector_metrics_daily (
  asof_date       DATE NOT NULL,
  sector          TEXT NOT NULL,
  ret_1d          NUMERIC,
  ret_7d          NUMERIC,
  ret_30d         NUMERIC,
  volume_share    NUMERIC,
  mcap_share      NUMERIC,
  updated_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asof_date, sector)
);

-- 结论引擎输出
CREATE TABLE IF NOT EXISTS report_conclusions_daily (
  asof_date       DATE NOT NULL PRIMARY KEY,

  -- Regime Labels
  risk_regime     TEXT,
  trend_btc       TEXT,
  trend_eth       TEXT,
  deleveraging    TEXT,
  liquidity       TEXT,
  rotation        TEXT,

  -- Scores (-2 to +2)
  score_risk_regime NUMERIC,
  score_trend      NUMERIC,
  score_deleveraging NUMERIC,
  score_liquidity  NUMERIC,
  score_rotation   NUMERIC,
  score_total      NUMERIC,

  -- Evidence JSON
  evidence_json   JSONB NOT NULL,

  created_at      TIMESTAMPTZ NOT NULL
);

-- 报告产物索引
CREATE TABLE IF NOT EXISTS report_artifacts (
  report_id       BIGSERIAL PRIMARY KEY,
  report_type     TEXT NOT NULL,
  date_from       DATE NOT NULL,
  date_to         DATE NOT NULL,
  md_path         TEXT,
  html_path       TEXT,
  pdf_path        TEXT,
  assets_json     JSONB,
  status          TEXT,
  error_message   TEXT,
  created_at      TIMESTAMPTZ NOT NULL
);

-- 月度资产指标
CREATE TABLE IF NOT EXISTS asset_metrics_monthly (
  asof_month      DATE NOT NULL,
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),

  close_usd       NUMERIC,
  ret_1m          NUMERIC,
  ret_3m          NUMERIC,
  vol_30d         NUMERIC,
  high_1m         NUMERIC,
  low_1m          NUMERIC,

  volume_usd_avg  NUMERIC,
  mcap_usd_avg    NUMERIC,

  oi_usd_avg      NUMERIC,
  funding_avg     NUMERIC,

  updated_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asof_month, asset_id)
);

-- 市场月度指标
CREATE TABLE IF NOT EXISTS market_metrics_monthly (
  asof_month      DATE NOT NULL PRIMARY KEY,

  total_mcap_usd_start NUMERIC,
  total_mcap_usd_end   NUMERIC,
  total_mcap_mo_m      NUMERIC,

  total_volume_usd_sum NUMERIC,

  btc_dominance_start NUMERIC,
  btc_dominance_end   NUMERIC,
  btc_dominance_avg   NUMERIC,

  eth_dominance_start NUMERIC,
  eth_dominance_end   NUMERIC,
  eth_dominance_avg   NUMERIC,

  -- Monthly Returns
  btc_ret_1m      NUMERIC,
  eth_ret_1m      NUMERIC,
  top20_ret_median_1m NUMERIC,

  -- Volatility
  btc_vol_30d_avg NUMERIC,
  eth_vol_30d_avg NUMERIC,

  -- Drawdowns
  btc_max_dd      NUMERIC,
  eth_max_dd      NUMERIC,

  updated_at      TIMESTAMPTZ NOT NULL
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_asset_metrics_date ON asset_metrics_daily(asof_date DESC);
CREATE INDEX IF NOT EXISTS idx_asset_metrics_asset ON asset_metrics_daily(asset_id, asof_date DESC);
CREATE INDEX IF NOT EXISTS idx_sector_metrics_date ON sector_metrics_daily(asof_date DESC);
CREATE INDEX IF NOT EXISTS idx_report_conclusions_date ON report_conclusions_daily(asof_date DESC);
CREATE INDEX IF NOT EXISTS idx_report_artifacts_type_date ON report_artifacts(report_type, date_to DESC);
CREATE INDEX IF NOT EXISTS idx_asset_metrics_monthly_month ON asset_metrics_monthly(asof_month DESC);
CREATE INDEX IF NOT EXISTS idx_market_metrics_monthly_month ON market_metrics_monthly(asof_month DESC);
