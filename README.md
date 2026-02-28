# Market Report Agent

加密货币市场日报生成系统 - 自动化数据收集、分析和报告生成

## ✨ 功能

- 🪙 **Universe 获取**: BTC/ETH + Top20 资产
- 📊 **市场指标**: 价格、涨跌幅、波动率、市值等
- 🎯 **五维度分析**: 风险偏好、趋势、去杠杆、流动性、轮动
- 📈 **图表生成**: 8 张标准市场图表
- 📄 **报告生成**: Markdown/HTML/PDF 格式日报
- 🤖 **Shell Skills**: 命令行工具，一键生成报告

## 🚀 快速开始

### 1. 安装

```bash
git clone https://github.com/1sh1ro/reportagent.git
cd reportagent
./skills/init.sh
```

### 2. 生成第一份报告

```bash
./skills/report-daily.sh --date today
```

### 3. 查看报告

```bash
cat assets/reports/daily_report_$(date +%Y-%m-%d).md
```

## 📋 Skills 说明

| Skill | 功能 | 命令 |
|-------|------|------|
| `universe.sh` | 获取 Top22 资产 | `./skills/universe.sh --date today` |
| `metrics.sh` | 获取每日指标 | `./skills/metrics.sh --date today` |
| `conclusions.sh` | 五维度分析 | `./skills/conclusions.sh --date today` |
| `charts.sh` | 生成图表 | `./skills/charts.sh --date today` |
| `report-daily.sh` | 生成日报 | `./skills/report-daily.sh --date today` |
| `status.sh` | 系统状态 | `./skills/status.sh` |
| `restart.sh` | 重启 API | `./skills/restart.sh` |
| `stop.sh` | 停止 API | `./skills/stop.sh` |

详细说明见 [skills/SKILLS_CN.md](skills/SKILLS_CN.md)

## 📊 报告示例

每日报告包含：
- 一屏摘要（结论 + 证据）
- 关键资产变化表格
- Top20 涨跌幅排行
- 市场图表（8张）
- 今日关键事件
- Deep Dive 深度分析

## 🔧 技术栈

- **后端**: FastAPI + SQLAlchemy
- **数据库**: SQLite/PostgreSQL
- **数据源**: CoinGecko, Alternative.me, Deribit
- **图表**: Matplotlib
- **报告**: Jinja2 Templates

## 📁 项目结构

```
reportagent/
├── app/                    # FastAPI 应用
│   ├── main.py            # API 入口
│   ├── config.py          # 配置
│   ├── db.py              # 数据库
│   ├── providers/         # 数据提供者
│   ├── collectors/        # 数据收集器
│   ├── metrics/           # 指标计算
│   ├── conclusions/       # 结论引擎
│   ├── charts/            # 图表生成
│   └── reports/           # 报告生成
├── skills/                # Shell 脚本
├── sql/                   # 数据库 schema
├── scripts/               # 工具脚本
├── logs/                  # 日志文件
├── assets/                # 图表和报告
│   ├── charts/
│   └── reports/
└── requirements.txt       # Python 依赖
```

## ⚙️ 配置

复制 `.env.example` 到 `.env` 并配置 API 密钥：

```bash
cp .env.example .env
# 编辑 .env 添加你的 API 密钥
```

## 🔑 API 密钥

可选的 API 密钥（用于获取真实数据）：
- **CoinGecko**: https://www.coingecko.com/en/api
- **CoinMarketCap**: https://coinmarketcap.com/api
- **Deribit**: 公开 API（无需密钥）

## 📝 注意事项

- 系统使用样本数据演示（如无真实 API）
- 所有 API 调用有速率限制
- 建议使用虚拟环境运行

## 🤝 贡献

欢迎提交 Issue 和 Pull Request！

## 📄 许可证

MIT License

## 📞 联系方式

GitHub: [@1sh1ro](https://github.com/1sh1ro)
