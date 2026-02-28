# Market Report Agent

**Python + BTC/ETH + Top20** - 完整的二级市场日报/月报生成系统

## 功能特点

- **数据采集**: CoinGecko (价格/市值)、Coinglass (衍生品)、Alternative.me (情绪)、Stooq (TradFi)
- **自动计算**: MA/RSI/波动率等 50+ 指标
- **结论引擎**: 5 维度分析 (风险偏好/趋势/去杠杆/流动性/轮动)
- **自动出图**: 8 张标准图表 (价格/市值/涨跌/清算/资金流等)
- **报告生成**: Markdown/HTML/PDF 多格式输出
- **FastAPI 接口**: 可作为 LLM (Claude Code) 的工具调用

## 快速开始

### 1. 安装依赖

```bash
# Python 3.11+
pip install -r requirements.txt
```

系统依赖 (如果需要 PDF 生成):
```bash
# Ubuntu/Debian
sudo apt-get install python3-dev libxml2 libxslt1.1 zlib1g-dev

# Alpine
apk add python3-dev libxml2 libxslt zlib-dev
```

### 2. 配置环境

```bash
cp .env.example .env
# 编辑 .env 配置数据库连接和 API keys
```

### 3. 初始化数据库

```bash
# 使用 PostgreSQL (推荐)
export DATABASE_URL="postgresql://user:pass@localhost:5432/market_report"

# 或使用 SQLite (开发/测试)
export DATABASE_URL="sqlite:///./market_report.db"

# 运行初始化
python -c "from app.db import init_db; init_db()"
```

### 4. 生成日报

```bash
# 生成昨天的日报
python scripts/run_daily.py --asof yesterday

# 生成指定日期的日报
python scripts/run_daily.py --asof 2024-01-15

# 生成多种格式
python scripts/run_daily.py --asof yesterday --output md html pdf
```

### 5. 启动 API 服务

```bash
# 开发模式
uvicorn app.main:app --reload --port 8000

# 生产模式
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## Docker 部署

```bash
# 启动数据库 + API
docker-compose up -d

# 查看日志
docker-compose logs -f api

# 停止
docker-compose down
```

## API 端点

### 获取 Universe
```bash
GET /v1/universe?asof=2024-01-15
```

### 获取日度指标
```bash
GET /v1/metrics/daily?asof=2024-01-15
```

### 生成结论
```bash
POST /v1/conclusions/daily
{
  "asof": "2024-01-15",
  "mode": "default"
}
```

### 生成图表
```bash
POST /v1/charts/daily
{
  "asof": "2024-01-15",
  "format": "png"
}
```

### 生成完整报告
```bash
POST /v1/report/daily
{
  "asof": "2024-01-15",
  "output": ["md", "html"],
  "language": "zh"
}
```

## 定时任务

使用 cron 设置定时生成:

```bash
# 每天早上 8:30 生成昨天的日报
30 8 * * * /usr/bin/python /srv/market-report-agent/scripts/run_daily.py --asof yesterday >> /var/log/market_report.log 2>&1

# 每月 1 号 10:00 生成上月月报
0 10 1 * * /usr/bin/python /srv/market-report-agent/scripts/run_monthly.py --month last >> /var/log/market_report.log 2>&1
```

## 项目结构

```
market-report-agent/
├── app/
│   ├── main.py                 # FastAPI 入口
│   ├── config.py               # 配置管理
│   ├── db.py                   # 数据库连接
│   ├── providers/              # 数据源
│   │   ├── coingecko.py
│   │   ├── alternative_me.py
│   │   └── ...
│   ├── collectors/             # 数据采集
│   │   ├── universe.py
│   │   ├── ohlcv.py
│   │   └── tradfi.py
│   ├── metrics/                # 指标计算
│   │   ├── indicators.py
│   │   └── compute_daily.py
│   ├── conclusions/            # 结论引擎
│   │   └── engine.py
│   ├── charts/                 # 图表生成
│   │   └── daily.py
│   └── reporter/               # 报告渲染
│       └── render.py
├── templates/                  # Jinja2 模板
│   └── daily_report.md.j2
├── sql/                        # 数据库 DDL
│   ├── 001_schema_raw.sql
│   └── 002_schema_metrics.sql
├── scripts/                    # 执行脚本
│   └── run_daily.py
├── assets/                     # 输出目录
│   ├── charts/
│   └── reports/
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## 数据库表结构

### Raw 层 (原始数据)
- `asset` - 资产信息
- `universe_snapshot` - 每日 Top20 快照
- `ohlcv_raw` - K线数据
- `market_overview_raw` - 市场总览
- `tradfi_ohlcv_raw` - TradFi 数据
- `derivatives_*_raw` - 衍生品数据
- `sentiment_raw` - 情绪指数
- `events_*_raw` - 事件数据

### Metrics 层 (计算指标)
- `asset_metrics_daily` - 资产日度指标
- `market_metrics_daily` - 市场日度指标
- `tradfi_metrics_daily` - TradFi 日度指标
- `sector_metrics_daily` - 板块日度指标
- `report_conclusions_daily` - 结论引擎输出
- `report_artifacts` - 报告产物索引

## 评分体系说明

### 风险偏好 (-2 ~ +2)
- **+2**: risk_on (TradFi大涨、情绪贪婪、山寨强于BTC)
- **+1**: 温和risk_on
- **0**: 中性
- **-1**: 温和risk_off
- **-2**: risk_off (TradFi大跌、情绪恐惧、资金转向BTC)

### 趋势 (-2 ~ +2)
- **+2**: 强劲上涨 (突破、RSI高)
- **+1**: 上涨
- **0**: 震荡
- **-1**: 下跌
- **-2**: 强劲下跌 (破位、RSI低)

### 去杠杆 (-2 ~ 0)
- **0**: 无去杠杆
- **-1**: 温和去杠杆 (清算>p75或OI下降>3%)
- **-2**: 严重去杠杆 (清算>p90且OI下降>6%)

### 流动性 (-1 ~ +1)
- **+1**: 净流出 (交易所净流出=潜在卖压减少，偏多)
- **0**: 中性
- **-1**: 净流入 (潜在卖压增加)

### 轮动 (-1 ~ +1)
- **+1**: alts_lead (山寨跑赢BTC 1%+)
- **0**: mixed
- **-1**: btc_lead (BTC跑赢山寨，避险情绪)

## 免责声明

本项目仅供研究参考，不构成投资建议。数字资产价格波动大，请自行评估风险。

## License

MIT License
# reportagent
