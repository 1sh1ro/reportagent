# Claude Code Skills 配置指南

## 📋 什么是 Claude Code Skills？

Claude Code Skills 是让 Claude Code 能够执行特定任务的配置文件。当你在对话中提到相关问题时，Claude Code 会自动调用对应的 shell 脚本。

## 🎯 本项目的 7 个 Skills

| Skill 文件 | 功能 | 触发示例 |
|-----------|------|---------|
| `universe.skill` | 获取 Top20 资产 | "今天有哪些币？" |
| `metrics.skill` | 获取市场指标 | "今天市场表现如何？" |
| `conclusions.skill` | 五维度分析 | "分析当前市场状态" |
| `charts.skill` | 生成图表 | "生成今天的市场图表" |
| `report-daily.skill` | 生成日报 | "生成今天的日报" |
| `status.skill` | 系统状态 | "检查系统状态" |
| `init.skill` | 初始化系统 | "初始化系统" |

## 🔧 安装步骤

### 方法 1: 符号链接（推荐）

```bash
# 创建 Claude Code skills 目录
mkdir -p ~/.config/claude-code/skills

# 链接所有 skills
cd /root/reportagent
for skill in skills/*.skill; do
    ln -sf "$(pwd)/$skill" ~/.config/claude-code/skills/
done

# 验证
ls -la ~/.config/claude-code/skills/
```

### 方法 2: 复制文件

```bash
# 创建目录
mkdir -p ~/.config/claude-code/skills

# 复制 skills
cp /root/reportagent/skills/*.skill ~/.config/claude-code/skills/

# 验证
ls -la ~/.config/claude-code/skills/
```

## 🎮 使用示例

安装后，在 Claude Code 对话中直接说：

### 1. 初始化系统
```
初始化市场报告系统
```
Claude Code 会自动调用 `mr-init`

### 2. 获取 universe
```
今天 Top20 有哪些币？
```
Claude Code 会自动调用 `mr-universe`

### 3. 生成报告
```
生成今天的市场日报
```
Claude Code 会自动调用 `mr-report`

### 4. 检查状态
```
系统状态怎么样？
```
Claude Code 会自动调用 `mr-status`

## 📝 Skill 文件格式

每个 `.skill` 文件包含：

```markdown
# Skill 名称

简短描述

## Usage

命令使用方法

## What it does

功能说明

## Integration with Claude Code

触发短语示例
```

## 🔍 自定义触发词

编辑 `.skill` 文件的 `Integration with Claude Code` 部分来添加更多触发词。

例如在 `universe.skill` 中：

```markdown
## Integration with Claude Code

当用户问类似问题时使用此 skill：
- "今天 Top20 是什么？"
- "当前 universe 有哪些币？"
- "BTC 排名第几？"
- "稳定币有哪些？"
- "查看市场资产列表"
```

## ⚙️ 技巧

1. **清晰的触发词**: 在 `.skill` 文件中明确列出触发短语
2. **简短描述**: 帮助 Claude Code 理解何时使用
3. **输出格式**: 说明返回什么，方便 Claude Code 解析

## 🧪 测试安装

安装后，在 Claude Code 中测试：

```bash
# 测试 1: 获取 universe
"今天有哪些加密货币？"

# 测试 2: 生成报告
"生成今天的日报"

# 测试 3: 检查状态
"系统运行正常吗？"
```

## 📚 相关文档

- Claude Code Skills 官方文档
- 本项目的 `skills/SKILLS_CN.md` - 详细使用说明
