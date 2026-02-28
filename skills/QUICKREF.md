# 🎯 Market Report Agent - 快速参考

## ⚡ 超简单开始（2 条命令）

```bash
cd /root/reportagent/skills
./install.sh    # 安装 Skills
mr-init         # 一键初始化（自动安装依赖、配置数据库、启动API）
```

**就这么简单！然后就可以在 Claude Code 中使用了。**

---

## 📋 可用命令（9 个）

| 命令 | 功能 | 自动启动API |
|------|------|------------|
| `mr-init` | 🔧 初始化系统 | ✅ |
| `mr-status` | 📊 检查状态 | ✅ |
| `mr-universe` | 🪙 获取 Top20 | ✅ |
| `mr-metrics` | 📈 获取指标 | ✅ |
| `mr-conclusions` | 🎯 生成结论 | ✅ |
| `mr-charts` | 📊 生成图表 | ✅ |
| `mr-report` | 📄 生成报告 | ✅ |
| `mr-stop` | ⏹️ 停止API | - |
| `mr-restart` | 🔄 重启API | - |

> 💡 所有 skills 都会**自动检测并启动 API**，无需手动操作！

---

## 💬 Claude Code 使用示例

### 日常分析
```
今天市场怎么样？
→ [自动调用 mr-conclusions]
→ 5 维度分析 + 总评分
```

### 生成报告
```
出一份今天的日报
→ [自动调用 mr-report]
→ 完整报告（MD/HTML/PDF）
```

### 快速查询
```
BTC 涨了多少？
→ [自动调用 mr-metrics]
→ 实时数据 + 技术分析
```

### 系统状态
```
系统正常吗？
→ [自动调用 mr-status]
→ API/数据库状态检查
```

---

## 🔧 常用操作

### 查看不同日期
```bash
mr-universe --date yesterday
mr-metrics --date 2024-01-15
```

### 生成多种格式
```bash
mr-report --format md html pdf
```

### 不同分析模式
```bash
mr-conclusions --mode conservative  # 保守
mr-conclusions --mode aggressive   # 激进
```

---

## 📂 项目结构

```
market-report-agent/
├── market_report.db      # 数据库（SQLite）
├── logs/
│   └── api.log          # API 日志
├── assets/
│   ├── charts/          # 图表
│   └── reports/         # 报告
└── .api.pid            # API 进程 ID
```

---

## 🐛 故障排查

### API 无法启动？
```bash
mr-restart      # 重启 API
mr-init         # 或重新初始化
```

### 查看日志
```bash
tail -f logs/api.log
```

### 数据缺失？
```bash
python scripts/run_daily.py --asof yesterday
```

---

## 🎓 核心概念

### 1. API 自动管理
- ✅ 所有 skills 自动检测并启动 API
- ✅ 无需手动管理后台服务
- ✅ 失败时自动提示修复方法

### 2. 零配置数据库
- ✅ 默认使用 SQLite（无需安装）
- ✅ 数据库文件自动创建
- ✅ 需要时可切换 PostgreSQL

### 3. 一键初始化
- ✅ 自动安装 Python 依赖
- ✅ 自动配置环境
- ✅ 自动启动 API
- ✅ 自动测试功能

---

## 🚀 完整流程

```bash
# 第一次使用
cd /root/reportagent/skills
./install.sh
mr-init

# 以后直接用 Claude Code
# 问：今天市场怎么样？
# [Claude 自动调用 mr-conclusions]

# 定期更新数据
cd /root/reportagent
python scripts/run_daily.py --asof yesterday

# 停止服务（可选）
mr-stop
```

---

## 📚 更多文档

- [一键设置指南](../docs/SKILLS_ONE_CLICK.md)
- [完整 Skills 指南](../docs/CLAUDE_CODE_SKILLS.md)
- [实现细节](../docs/IMPLEMENTATION_GUIDE.md)

---

**就这么简单！🎉**
