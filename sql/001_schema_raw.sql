-- ============================================================
-- Market Report Agent - Raw Layer Schema
-- ============================================================

-- 资产与标识
CREATE TABLE IF NOT EXISTS asset (
  asset_id        BIGSERIAL PRIMARY KEY,
  symbol          TEXT NOT NULL,
  name            TEXT,
  coingecko_id    TEXT,
  cmc_id          TEXT,
  is_stablecoin   BOOLEAN DEFAULT FALSE,
  is_wrapped      BOOLEAN DEFAULT FALSE,
  created_at      TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(symbol)
);

-- 每日 TopN universe 快照（保证可复盘）
CREATE TABLE IF NOT EXISTS universe_snapshot (
  snap_date       DATE NOT NULL,
  rank            INT NOT NULL,
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),
  market_cap_usd  NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (snap_date, rank)
);

-- 行情：分钟/小时/日K
CREATE TABLE IF NOT EXISTS ohlcv_raw (
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),
  ts              TIMESTAMPTZ NOT NULL,
  timeframe       TEXT NOT NULL,
  open            NUMERIC,
  high            NUMERIC,
  low             NUMERIC,
  close           NUMERIC,
  volume_usd      NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asset_id, ts, timeframe, source)
);

-- 市场总览：total mcap / dominance
CREATE TABLE IF NOT EXISTS market_overview_raw (
  ts              TIMESTAMPTZ NOT NULL,
  total_mcap_usd  NUMERIC,
  total_volume_usd NUMERIC,
  btc_dominance   NUMERIC,
  eth_dominance   NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (ts, source)
);

-- TradFi 指数/资产
CREATE TABLE IF NOT EXISTS tradfi_ohlcv_raw (
  ticker          TEXT NOT NULL,
  ts              TIMESTAMPTZ NOT NULL,
  timeframe       TEXT NOT NULL,
  open            NUMERIC,
  high            NUMERIC,
  low             NUMERIC,
  close           NUMERIC,
  volume          NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (ticker, ts, timeframe, source)
);

-- 衍生品：资金费率
CREATE TABLE IF NOT EXISTS derivatives_funding_raw (
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),
  exchange        TEXT NOT NULL,
  ts              TIMESTAMPTZ NOT NULL,
  funding_rate    NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asset_id, exchange, ts, source)
);

-- 衍生品：OI
CREATE TABLE IF NOT EXISTS derivatives_oi_raw (
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),
  exchange        TEXT NOT NULL,
  ts              TIMESTAMPTZ NOT NULL,
  open_interest_usd NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asset_id, exchange, ts, source)
);

-- 衍生品：清算
CREATE TABLE IF NOT EXISTS derivatives_liquidations_raw (
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),
  exchange        TEXT NOT NULL,
  ts              TIMESTAMPTZ NOT NULL,
  liq_long_usd    NUMERIC,
  liq_short_usd   NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asset_id, exchange, ts, source)
);

-- 资金流：交易所净流入/净流出
CREATE TABLE IF NOT EXISTS flows_exchange_netflow_raw (
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),
  exchange        TEXT NOT NULL,
  ts              TIMESTAMPTZ NOT NULL,
  inflow          NUMERIC,
  outflow         NUMERIC,
  netflow         NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (asset_id, exchange, ts, source)
);

-- 情绪指数
CREATE TABLE IF NOT EXISTS sentiment_raw (
  ts              TIMESTAMPTZ NOT NULL,
  metric          TEXT NOT NULL,
  value           NUMERIC NOT NULL,
  text_label      TEXT,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (ts, metric, source)
);

-- 事件：宏观日历
CREATE TABLE IF NOT EXISTS events_macro_raw (
  event_id        BIGSERIAL PRIMARY KEY,
  ts              TIMESTAMPTZ NOT NULL,
  region          TEXT,
  title           TEXT NOT NULL,
  importance      INT,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL
);

-- 事件：Token Unlock
CREATE TABLE IF NOT EXISTS events_unlock_raw (
  unlock_id       BIGSERIAL PRIMARY KEY,
  asset_id        BIGINT NOT NULL REFERENCES asset(asset_id),
  ts              TIMESTAMPTZ NOT NULL,
  amount          NUMERIC,
  amount_usd      NUMERIC,
  percent_circulating NUMERIC,
  source          TEXT NOT NULL,
  fetched_at      TIMESTAMPTZ NOT NULL
);

-- 新闻/公告
CREATE TABLE IF NOT EXISTS news_raw (
  news_id         BIGSERIAL PRIMARY KEY,
  ts              TIMESTAMPTZ NOT NULL,
  source          TEXT NOT NULL,
  title           TEXT NOT NULL,
  url             TEXT,
  body            TEXT,
  lang            TEXT,
  fetched_at      TIMESTAMPTZ NOT NULL
);

-- 索引优化
CREATE INDEX IF NOT EXISTS idx_ohlcv_raw_asset_ts ON ohlcv_raw(asset_id, ts DESC);
CREATE INDEX IF NOT EXISTS idx_ohlcv_raw_timeframe ON ohlcv_raw(timeframe, ts DESC);
CREATE INDEX IF NOT EXISTS idx_market_overview_ts ON market_overview_raw(ts DESC);
CREATE INDEX IF NOT EXISTS idx_tradfi_ohlcv_ticker_ts ON tradfi_ohlcv_raw(ticker, ts DESC);
CREATE INDEX IF NOT EXISTS idx_derivatives_funding_ts ON derivatives_funding_raw(ts DESC);
CREATE INDEX IF NOT EXISTS idx_derivatives_oi_ts ON derivatives_oi_raw(ts DESC);
CREATE INDEX IF NOT EXISTS idx_derivatives_liquidations_ts ON derivatives_liquidations_raw(ts DESC);
CREATE INDEX IF NOT EXISTS idx_flows_netflow_ts ON flows_exchange_netflow_raw(ts DESC);
CREATE INDEX IF NOT EXISTS idx_sentiment_ts ON sentiment_raw(ts DESC);
CREATE INDEX IF NOT EXISTS idx_events_macro_ts ON events_macro_raw(ts);
CREATE INDEX IF NOT EXISTS idx_events_unlock_ts ON events_unlock_raw(ts);
CREATE INDEX IF NOT EXISTS idx_events_unlock_asset ON events_unlock_raw(asset_id, ts);
CREATE INDEX IF NOT EXISTS idx_news_ts ON news_raw(ts DESC);
