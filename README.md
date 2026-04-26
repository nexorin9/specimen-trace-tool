# 科研生物库标本跨系统溯源对账工具

## 项目简介

科研生物库标本跨系统溯源对账工具是一个用于自动交叉验证同一标本编号在 LIS（检验记录）、生物库管理系统（入库记录）、科研项目管理系统（关联项目）中状态一致性的专业工具。

该工具能够发现「检验用标本被私自带入科研库」或「科研标本来源与 LIS 记录不匹配」等合规风险，生成可视化差异报告，辅助科研合规审计。

**核心特点**：基于规则引擎和集合运算实现，无 LLM 依赖，结果可解释、可追溯。

## 功能特性

- **多系统数据采集**：支持从 LIS、生物库管理系统、科研项目管理系统采集标本数据
- **标本编码对齐**：自动处理不同系统间的编码差异，实现标本编号的智能匹配
- **一致性检测规则**：
  - 存在性检测：发现跨系统标本缺失或异常存在
  - 状态检测：发现标本状态矛盾（如已销毁标本仍在科研库）
  - 时间序检测：发现时间悖论（如入库时间早于采样时间）
- **可视化差异报告**：生成 HTML/Markdown/Excel 格式的差异报告，支持图表可视化
- **风险分级**：按严重程度对问题进行分级（高风险/中风险/低风险）

## 安装说明

### 环境要求

- Python 3.9+
- pip 或 uv 包管理器

### 安装步骤

```bash
# 克隆仓库
git clone https://github.com/yourusername/specimen-trace-tool.git
cd specimen-trace-tool

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
.\venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

## 使用示例

### 快速开始

使用示例数据快速体验完整工作流：

```bash
# 一键执行完整工作流（采集 → 分析 → 报告）
python run.py run --config config/config.example.yaml --report-format html
```

### 分步执行

#### 1. 配置数据源

复制示例配置文件并修改：

```bash
cp config/config.example.yaml config/config.yaml
```

编辑 `config.yaml`，配置 LIS、生物库、科研项目管理系统的数据源连接信息。

#### 2. 采集数据

```bash
# 从所有系统采集数据
python run.py collect --config config/config.example.yaml

# 仅采集 LIS 数据
python run.py collect --config config/config.example.yaml --system lis

# 并行采集多个系统
python run.py collect --config config/config.example.yaml --parallel
```

**输出示例：**

```
开始数据采集...
配置文件: config/config.example.yaml
输出目录: data/collected

[采集中] LIS 系统... ✓ 16 条标本
[采集中] Biobank 系统... ✓ 16 条标本
[采集中] Project 系统... ✓ 7 条项目

采集完成！
- 总标本数: 32
- LIS 标本: 16
- 生物库标本: 16
- 科研项目: 7
- 耗时: 0.15 秒
```

#### 3. 执行一致性分析

```bash
python run.py analyze --input data/collected --output data/reports
```

**输出示例：**

```
开始一致性检测分析...
输入数据: data/collected
输出目录: data/reports

检测标本总数: 31

问题统计:
  严重问题: 3
  高风险: 31
  中风险: 21
  总计: 55

集合运算检测:
  LIS 独有标本: 16
  生物库独有标本: 15
  交集标本: 0

状态机检测:
  有效流转: 32
  无效流转: 16

时间序检测:
  有效: 29
  异常: 3

分析结果已保存: data/reports/analysis_result.json
```

#### 4. 生成报告

```bash
# 生成 HTML 报告（含可视化图表）
python run.py report --input data/reports/analysis_result.json --format html

# 生成 Markdown 报告
python run.py report --input data/reports/analysis_result.json --format markdown

# 生成 Excel 报告
python run.py report --input data/reports/analysis_result.json --format excel
```

**生成的报告文件：**

```
data/reports/
├── report.html          # HTML 差异报告（54KB）
├── severity_bar_chart.png    # 问题严重程度柱状图
├── severity_pie_chart.png    # 问题严重程度饼图
└── summary_dashboard.png     # 综合概览仪表盘
```

#### 5. 导出结果

```bash
# 导出为 CSV 格式
python run.py export --input data/reports/analysis_result.json --format csv

# 导出为 Excel 格式（含摘要）
python run.py export --input data/reports/analysis_result.json --format excel --include-summary
```

### 检测结果示例

使用示例数据运行后，工具会检测出以下问题：

| 问题类型 | 数量 | 风险等级 | 说明 |
|----------|------|----------|------|
| 已销毁标本仍在科研库 | 2 | 严重 | LIS 标记已销毁，但生物库仍有入库记录 |
| 来源不明标本 | 2 | 高 | 生物库标本在 LIS 中无对应记录 |
| 缺失知情同意 | 2 | 高 | 科研标本无知情同意记录 |
| 时间悖论 | 3 | 高 | 入库时间早于采集时间等 |
| 项目关联标本不存在 | 2 | 中 | 科研项目关联的标本在系统中不存在 |

### 命令行帮助

```bash
# 查看版本
python run.py --version

# 查看帮助
python run.py --help
python run.py collect --help
python run.py analyze --help
python run.py report --help
python run.py export --help
```

## 示例数据

项目包含示例数据文件，用于演示和测试：

- `data/sample_lis_data.csv` - 16 条 LIS 标本数据（含 4 条异常标本）
- `data/sample_biobank_data.csv` - 16 条生物库标本数据（含 6 条异常标本）
- `data/sample_project_data.csv` - 7 条科研项目数据（含 2 条异常项目）

### 异常标本说明

示例数据中包含以下异常情况，用于测试检测规则：

| 标本编号 | 异常类型 | 说明 |
|----------|----------|------|
| LIS-009, LIS-010 | 已销毁但在生物库 | LIS 标记已销毁，但生物库有入库记录 |
| BIO-007, BIO-008 | 来源不明 | 生物库标本在 LIS 中无对应记录 |
| BIO-009, BIO-010 | 缺失知情同意 | 科研标本无知情同意记录 |
| BIO-011 | 时间悖论 | 入库时间早于采集时间 |
| BIO-012 | 时间逻辑错误 | 出库时间早于入库时间 |
| LIS-013 | 时间异常 | 检验时间早于采集时间 |
| LIS-014 | 未来时间 | 采集时间为未来日期 |
| PRJ-003, PRJ-007 | 关联标本不存在 | 项目关联的标本在系统中不存在 |

## 技术架构

```
specimen-trace-tool/
├── src/
│   ├── models/          # 数据模型定义
│   │   ├── specimen.py  # 标本模型（LIS/生物库）
│   │   ├── project.py   # 科研项目模型
│   │   ├── config.py    # 配置模型
│   │   └── result.py    # 检测结果模型
│   ├── collectors/      # 数据采集模块
│   │   ├── lis_collector.py      # LIS 采集器
│   │   ├── biobank_collector.py  # 生物库采集器
│   │   ├── project_collector.py  # 项目采集器
│   │   └── coordinator.py        # 采集协调器
│   ├── processors/      # 数据处理模块
│   │   ├── cleaner.py   # 数据清洗
│   │   └── aligner.py   # 编码对齐
│   ├── rules/           # 检测规则定义
│   │   ├── existence_rules.py  # 存在性规则
│   │   ├── status_rules.py     # 状态规则
│   │   └── time_rules.py       # 时间规则
│   ├── engine/          # 规则引擎
│   │   ├── rule_engine.py       # 规则引擎核心
│   │   ├── set_detector.py      # 集合运算检测器
│   │   ├── state_detector.py    # 状态机检测器
│   │   ├── time_detector.py     # 时间序检测器
│   │   └── consistency_engine.py # 一致性检测引擎
│   ├── reporters/       # 报告生成模块
│   │   ├── report_generator.py  # 报告生成器
│   │   ├── visualizer.py        # 可视化生成器
│   │   └── exporter.py          # 报告导出器
│   ├── cli/             # 命令行接口
│   │   ├── main.py      # CLI 主入口
│   │   └── commands/    # 子命令实现
│   ├── config/          # 配置管理
│   ├── workflow/        # 工作流管道
│   └── utils/           # 工具函数
├── tests/               # 测试文件（1167 个测试用例）
├── data/                # 数据目录
├── config/              # 配置文件
├── templates/           # 报告模板
└── docs/                # 文档
```

### 核心模块

- **数据采集层**：支持数据库、API、文件三种数据源
- **数据处理层**：数据清洗、编码对齐、格式标准化
- **规则引擎层**：集合运算检测器、状态机检测器、时间序检测器
- **报告生成层**：多格式报告生成、可视化图表

### 数据流图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              数据采集阶段                                     │
├─────────────────┬─────────────────┬─────────────────┐
│   LIS 系统       │   生物库系统     │   项目管理系统   │
│  (检验记录)      │  (入库记录)      │  (关联项目)      │
└────────┬────────┴────────┬────────┴────────┬────────┘
         │                 │                 │
         ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────┐
│                      数据清洗与对齐                           │
│  - 标本编号标准化（去除空格、统一大小写、处理前缀）            │
│  - 状态标准化（中英文映射）                                   │
│  - 编码对齐（模糊匹配、规则匹配）                             │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      一致性检测引擎                          │
├─────────────────┬─────────────────┬─────────────────┐
│  集合运算检测    │  状态机检测      │  时间序检测      │
│  - 交集/差集    │  - 流转验证      │  - 时间悖论      │
│  - 来源不明     │  - 状态矛盾      │  - 间隔异常      │
└────────┬────────┴────────┬────────┴────────┬────────┘
         │                 │                 │
         ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────┐
│                      报告生成                                │
│  - HTML/Markdown/Excel 报告                                 │
│  - 可视化图表（柱状图、饼图、仪表盘）                         │
│  - 问题分级（严重/高/中/低）                                 │
└─────────────────────────────────────────────────────────────┘
```

## 检测规则说明

### 存在性规则

| 规则 | 说明 | 风险等级 |
|------|------|----------|
| LIS标本在生物库存在 | 检验标本被带入科研库 | 高 |
| 生物库标本在LIS不存在 | 科研标本来源不明 | 高 |
| 科研项目关联标本缺失 | 项目数据不完整 | 中 |

### 状态规则

| 规则 | 说明 | 风险等级 |
|------|------|----------|
| LIS已销毁但生物库仍有记录 | 标本状态矛盾 | 高 |
| 生物库状态与LIS状态矛盾 | 跨系统状态不一致 | 中 |

### 时间序规则

| 规则 | 说明 | 风险等级 |
|------|------|----------|
| 科研入库早于LIS采样 | 时间悖论 | 高 |
| 生物库出库早于入库 | 时间逻辑错误 | 高 |

## 文档

- [用户使用指南](docs/user_guide.md) - 安装、配置、使用详解
- [配置文件说明](docs/configuration.md) - 配置文件结构和参数说明
- [检测规则参考](docs/rules_reference.md) - 规则定义和说明

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
