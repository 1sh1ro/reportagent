# Market Report Agent - Skills 完整说明

## 📋 所有 Skills 列表

### 1. 🪙 universe.sh - 获取加密货币 Universe
**功能**: 获取 BTC/ETH + Top20 资产列表

```bash
./skills/universe.sh --date 2026-02-28
```

**返回内容**:
- 22 个加密货币资产（BTC, ETH, SOL, BNB, XRP...）
- 每个资产的排名、名称、市值
- 自动排除稳定币和包装币

**用途**: 了解当前市场关注的资产池

---

### 2. 📊 metrics.sh - 获取每日指标
**功能**: 获取每日市场指标数据

```bash
./skills/metrics.sh --date 2026-02-28
```

**返回内容**:
- **市场总览**: 总市值、交易量、BTC/ETH 支配率
- **TradFi**: S&P 500, Nasdaq, DXY, 10年期美债收益率
- **资产指标**: Top22 资产的价格、涨跌幅、波动率
- **板块指标**: L1, DeFi, L2, Meme 等板块表现

**用途**: 查看详细的市场数据和指标

---

### 3. 🎯 conclusions.sh - 五维度市场分析
**功能**: 基于 5 个维度分析市场状态

```bash
./skills/conclusions.sh --date 2026-02-28 --mode default
```

**5 个分析维度**:
1. **风险偏好** (Risk Regime): -2~+2
   - 基于 Fear & Greed 指数、TradFi 表现
   
2. **趋势** (Trend): BTC/ETH 趋势判断
   - 基于 MA、RSI 技术指标
   
3. **去杠杆** (Deleveraging): 清算压力
   - 基于清算量、OI 变化、资金费率
   
4. **流动性** (Liquidity): 资金流向
   - 基于交易所净流入/流出
   
5. **轮动** (Rotation): Altcoin vs BTC
   - 基于 Top20 表现相对 BTC

**输出**: 每个维度的标签（bullish/bearish/neutral）、评分、证据

**用途**: 快速了解市场整体状况和风险水平

---

### 4. 📈 charts.sh - 生成市场图表
**功能**: 生成 8 张标准市场图表

```bash
./skills/charts.sh --date 2026-02-28 --format png
```

**8 张图表**:
1. BTC/ETH 7日价格图
2. 市值 & BTC 支配率
3. Top20 24H 涨跌幅
4. 市场广度（涨跌家数）
5. OI & 资金费率
6. 24H 清算数据
7. 交易所净流入/流出（7D）
8. TradFi 面板（归一化）

**输出**: PNG 格式图表文件到 `assets/charts/`

**用途**: 可视化市场数据，用于报告

---

### 5. 📄 report-daily.sh - 生成日报
**功能**: 生成完整的每日市场报告

```bash
./skills/report-daily.sh --date 2026-02-28 --format md --lang zh
```

**输出格式**:
- `md`: Markdown 文本
- `html`: HTML 网页
- `pdf`: PDF 文件

**语言**: `zh` (中文) 或 `en` (英文)

**报告内容**:
- 一屏摘要（结论 + 证据）
- 关键资产变化表格
- Top20 涨跌幅排行
- 今日关键事件（宏观、Token Unlock）
- Deep Dive 深度分析
- 免责声明

**输出文件**: `assets/reports/daily_report_YYYY-MM-DD.md`

**用途**: 生成专业的市场报告供阅读或分享

---

### 6. 🔧 init.sh - 一键初始化
**功能**: 首次安装或重新初始化系统

```bash
./skills/init.sh
# 或简写
mr-init
```

**执行步骤**:
1. 检查 Python 版本（需要 3.10+）
2. 创建虚拟环境 `venv/`
3. 安装所有依赖包
4. 初始化数据库（创建表）
5. 启动 API 服务器（后台运行）
6. 运行健康检查

**用途**: 第一次使用时运行，自动化所有设置

---

### 7. 🔄 restart.sh - 重启 API
**功能**: 重启 API 服务器

```bash
./skills/restart.sh
# 或简写
mr-restart
```

**用途**: API 出现问题时重启

---

### 8. 🛑 stop.sh - 停止 API
**功能**: 停止 API 服务器

```bash
./skills/stop.sh
# 或简写
mr-stop
```

**用途**: 停止后台 API 服务

---

### 9. 📡 status.sh - 系统状态
**功能**: 检查系统运行状态

```bash
./skills/status.sh
```

**检查内容**:
- API 服务器是否运行
- 数据库连接状态
- 数据库中的数据量
- API 健康状态

**用途**: 诊断问题

---

### 10. 📦 api-wrapper.sh - API 辅助函数
**功能**: 被其他 scripts 引用的辅助库

```bash
source ./skills/api-wrapper.sh
ensure_api_running
```

**提供函数**:
- `ensure_api_running`: 自动启动 API（如果未运行）
- 获取虚拟环境路径

**用途**: 内部使用，用户一般不直接调用

---

### 11. 📝 report.sh - 报告生成（简化版）
**功能**: 快速生成报告的便捷命令

```bash
./skills/report.sh 2026-02-28 md
# 或
mr-report 2026-02-28 md
```

**用途**: report-daily.sh 的简化版本

---

### 12. 📥 install.sh - 安装脚本（已废弃）
**功能**: 现在是 init.sh 的包装器

```bash
./skills/install.sh
```

**说明**: 已被 `mr-init` 取代，保留用于兼容性

---

## 🎯 使用场景示例

### 场景 1: 每日晨报工作流

```bash
# 1. 生成今日市场分析
./skills/conclusions.sh --date today

# 2. 生成图表
./skills/charts.sh --date today

# 3. 生成完整报告
./skills/report-daily.sh --date today --format md --lang zh

# 4. 查看报告
cat assets/reports/daily_report_$(date +%Y-%m-%d).md
```

### 场景 2: 历史数据查询

```bash
# 查看昨天的 universe
./skills/universe.sh --date yesterday

# 查看上周的指标
./skills/metrics.sh --date 2026-02-21
```

### 场景 3: 系统维护

```bash
# 检查状态
./skills/status.sh

# 重启服务
./skills/restart.sh

# 停止服务
./skills/stop.sh
```

---

## 📝 注意事项

1. **所有 scripts 都会自动启动 API**（如果未运行）
2. **默认日期是 `today`**，可以省略 `--date` 参数
3. **报告默认中文**，图表默认 PNG 格式
4. **API 运行在**: http://localhost:8000
5. **日志位置**: `logs/api.log`

---

## 🚀 快速开始

```bash
# 首次使用
./skills/init.sh

# 生成第一份报告
./skills/report-daily.sh --date today

# 查看结果
cat assets/reports/daily_report_$(date +%Y-%m-%d).md
```
