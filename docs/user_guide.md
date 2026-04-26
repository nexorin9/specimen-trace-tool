# 用户使用指南

本文档详细介绍科研生物库标本跨系统溯源对账工具的安装、配置和使用方法。

## 目录

- [环境要求](#环境要求)
- [安装步骤](#安装步骤)
- [快速开始](#快速开始)
- [命令详解](#命令详解)
- [工作流程](#工作流程)
- [常见问题](#常见问题)

## 环境要求

### 系统要求

- 操作系统：Windows 10+、Linux、macOS
- Python：3.9 或更高版本
- 内存：建议 4GB 以上
- 磁盘空间：至少 100MB 可用空间

### Python 依赖

| 依赖包 | 版本要求 | 用途 |
|--------|----------|------|
| pandas | >= 2.0.0 | 数据处理 |
| click | >= 8.0.0 | 命令行界面 |
| jinja2 | >= 3.0.0 | 报告模板渲染 |
| matplotlib | >= 3.7.0 | 图表生成 |
| openpyxl | >= 3.0.0 | Excel 导出 |
| python-dotenv | >= 1.0.0 | 环境变量管理 |
| pyyaml | >= 6.0.0 | YAML 配置解析 |

## 安装步骤

### 方式一：从源码安装

```bash
# 1. 克隆仓库
git clone https://github.com/yourusername/specimen-trace-tool.git
cd specimen-trace-tool

# 2. 创建虚拟环境
python -m venv venv

# 3. 激活虚拟环境
# Linux/macOS
source venv/bin/activate
# Windows
.\venv\Scripts\activate

# 4. 安装依赖
pip install -r requirements.txt

# 5. 验证安装
python -m src.cli.main --version
```

### 方式二：使用 pip 安装

```bash
pip install specimen-trace-tool
```

## 快速开始

### 使用示例数据快速体验

项目自带示例数据，可以直接体验完整工作流：

```bash
# 一键执行完整工作流（采集 → 分析 → 报告）
python run.py run --config config/config.example.yaml --report-format html
```

执行完成后，查看生成的报告：
- `data/reports/report.html` - HTML 格式差异报告
- `data/reports/summary_dashboard.png` - 综合概览仪表盘

### 第一步：准备配置文件

```bash
# 复制示例配置
cp config/config.example.yaml config/config.yaml
```

### 第二步：准备数据文件

将您的数据文件放入 `data/` 目录：

- `sample_lis_data.csv` - LIS 系统标本数据
- `sample_biobank_data.csv` - 生物库标本数据
- `sample_project_data.csv` - 科研项目数据

### 第三步：执行完整工作流

```bash
# 一键执行：采集 → 分析 → 报告
python run.py run --config config/config.yaml
```

### 第四步：查看报告

报告将生成在 `data/reports/` 目录下：

- `report.html` - HTML 格式差异报告
- `severity_bar_chart.png` - 问题严重程度柱状图
- `severity_pie_chart.png` - 问题严重程度饼图
- `summary_dashboard.png` - 综合概览仪表盘

### 实际运行示例

使用示例数据运行完整工作流：

```bash
$ python run.py run --config config/config.example.yaml --report-format html

开始执行完整工作流...
配置文件: config/config.example.yaml
输出目录: output

[阶段 1/5] 数据采集...
  - LIS 系统: 16 条标本 ✓
  - Biobank 系统: 16 条标本 ✓
  - Project 系统: 7 条项目 ✓
  耗时: 0.15 秒

[阶段 2/5] 数据清洗...
  - 清洗标本: 32 条
  - 有效标本: 32 条
  耗时: 0.02 秒

[阶段 3/5] 编码对齐...
  - LIS 标本: 16
  - 生物库标本: 16
  - 对齐成功: 0
  耗时: 0.01 秒

[阶段 4/5] 一致性检测...
  检测标本总数: 31
  问题统计:
    - 严重: 3
    - 高风险: 31
    - 中风险: 21
    - 总计: 55
  耗时: 0.08 秒

[阶段 5/5] 报告生成...
  - HTML 报告: data/reports/report.html (54KB)
  - 可视化图表: 3 张
  耗时: 0.25 秒

工作流完成！总耗时: 0.51 秒
```

### 检测结果解读

使用示例数据运行后，工具会检测出以下问题：

| 问题类型 | 数量 | 风险等级 | 处理建议 |
|----------|------|----------|----------|
| 已销毁标本仍在科研库 | 2 | 严重 | 立即核查生物库入库记录，确认标本实际状态 |
| 来源不明标本 | 2 | 高 | 核查标本来源，补充 LIS 采集记录或确认合规路径 |
| 缺失知情同意 | 2 | 高 | 补充知情同意文件，确认伦理审批流程 |
| 时间悖论 | 3 | 高 | 核查时间记录准确性，修正数据错误 |
| 项目关联标本不存在 | 2 | 中 | 更新项目关联标本清单或补充标本记录 |

## 命令详解

### 全局选项

| 选项 | 简写 | 说明 |
|------|------|------|
| --version | -v | 显示版本信息 |
| --verbose | -V | 启用详细输出 |
| --config | -c | 指定配置文件路径 |
| --log-level | | 设置日志级别（DEBUG/INFO/WARNING/ERROR） |

### collect 子命令

从各系统采集标本数据。

```bash
python run.py collect [选项]
```

| 选项 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| --config | -c | config/config.yaml | 配置文件路径 |
| --output | -o | data/collected | 输出目录 |
| --system | -s | all | 目标系统（lis/biobank/project/all，可多次指定） |
| --format | -f | json | 输出格式（json/csv） |
| --parallel | -p | false | 并行采集 |
| --serial | | false | 串行采集 |

**示例：**

```bash
# 从所有系统采集数据
python run.py collect

# 仅采集 LIS 数据
python run.py collect --system lis

# 并行采集 LIS 和生物库数据
python run.py collect -s lis -s biobank --parallel

# 指定输出目录和格式
python run.py collect --output ./mydata --format csv
```

### analyze 子命令

执行一致性检测分析。

```bash
python run.py analyze [选项]
```

| 选项 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| --input | -i | data/collected | 输入数据路径（文件或目录） |
| --rules | -r | | 规则配置文件 |
| --output | -o | data/reports | 输出目录 |
| --format | -f | json | 输出格式（json/csv） |

**示例：**

```bash
# 分析采集的数据
python run.py analyze --input data/collected

# 使用自定义规则配置
python run.py analyze -i data/collected -r config/rules.yaml

# 指定输出格式
python run.py analyze --format csv
```

### report 子命令

生成差异报告。

```bash
python run.py report [选项]
```

| 选项 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| --input | -i | | 分析结果文件（必需） |
| --format | -f | html | 报告格式（html/markdown/excel/json） |
| --output | -o | output | 输出目录 |
| --template | -t | | 自定义模板路径 |
| --charts | | true | 生成可视化图表 |

**示例：**

```bash
# 生成 HTML 报告
python run.py report --input data/reports/analysis.json

# 生成 Markdown 报告
python run.py report -i data/reports/analysis.json --format markdown

# 生成 Excel 报告
python run.py report -i data/reports/analysis.json -f excel

# 使用自定义模板
python run.py report -i data/reports/analysis.json --template my_template.html
```

### export 子命令

导出检测结果。

```bash
python run.py export [选项]
```

| 选项 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| --input | -i | | 检测结果文件（必需） |
| --format | -f | json | 导出格式（json/csv/excel） |
| --output | -o | | 输出文件路径 |
| --include-summary | | false | 包含摘要信息 |

**示例：**

```bash
# 导出为 JSON
python run.py export -i data/reports/analysis.json

# 导出为 CSV
python run.py export -i data/reports/analysis.json --format csv

# 导出为 Excel（包含摘要）
python run.py export -i data/reports/analysis.json -f excel --include-summary
```

### run 子命令

执行完整工作流（采集 → 分析 → 报告）。

```bash
python run.py run [选项]
```

| 选项 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| --config | -c | config/config.yaml | 配置文件 |
| --output | -o | output | 输出目录 |
| --report-format | -f | html | 报告格式 |

**示例：**

```bash
# 执行完整工作流
python run.py run

# 指定配置和输出目录
python run.py run -c my_config.yaml -o ./results

# 生成 Markdown 报告
python run.py run --report-format markdown
```

## 工作流程

### 标准工作流程

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   采集数据   │ ──▶ │   清洗对齐   │ ──▶ │   一致性检测  │ ──▶ │   生成报告   │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
      │                   │                   │                   │
      ▼                   ▼                   ▼                   ▼
  LIS 数据           标准化编号          集合运算检测         HTML 报告
  生物库数据         对齐编码            状态机检测           Markdown 报告
  项目数据           验证完整性          时间序检测           Excel 报告
```

### 检测阶段

1. **集合运算检测**：计算 LIS 与生物库标本集合的交集、差集，发现跨系统标本异常
2. **状态机检测**：验证标本状态流转是否符合规范，发现状态矛盾
3. **时间序检测**：检查时间逻辑，发现时间悖论

### 问题分级

| 级别 | 说明 | 示例 |
|------|------|------|
| 严重 (CRITICAL) | 严重违规，需立即处理 | 已销毁标本仍在科研库 |
| 高风险 (HIGH) | 高风险问题，需优先处理 | 科研标本来源不明 |
| 中风险 (MEDIUM) | 中等风险，建议处理 | 项目关联标本缺失 |
| 低风险 (LOW) | 低风险，可延后处理 | 数据格式不规范 |

## 数据文件格式

### LIS 数据文件

CSV 格式，必需字段：

| 字段名 | 类型 | 说明 |
|--------|------|------|
| specimen_id | 字符串 | 标本编号 |
| specimen_type | 字符串 | 标本类型（血液/尿液/组织等） |
| status | 字符串 | 状态（采集/检验/销毁） |
| collection_time | 日期时间 | 采集时间 |
| test_item | 字符串 | 检验项目 |
| test_result | 字符串 | 检验结果 |
| process_time | 日期时间 | 处理时间 |
| destroy_time | 日期时间 | 销毁时间 |
| destroy_reason | 字符串 | 销毁原因 |
| related_project | 字符串 | 关联项目 |

### 生物库数据文件

CSV 格式，必需字段：

| 字段名 | 类型 | 说明 |
|--------|------|------|
| specimen_id | 字符串 | 标本编号 |
| specimen_type | 字符串 | 标本类型 |
| status | 字符串 | 状态（入库/出库/使用） |
| collection_time | 日期时间 | 采集时间 |
| storage_location | 字符串 | 存储位置 |
| storage_time | 日期时间 | 入库时间 |
| withdraw_time | 日期时间 | 出库时间 |
| informed_consent | 布尔 | 知情同意 |
| ethics_approval | 字符串 | 伦理审批号 |
| related_project | 字符串 | 关联项目 |

### 项目数据文件

CSV 格式，必需字段：

| 字段名 | 类型 | 说明 |
|--------|------|------|
| project_id | 字符串 | 项目编号 |
| project_name | 字符串 | 项目名称 |
| project_status | 字符串 | 项目状态 |
| principal_investigator | 字符串 | 负责人 |
| department | 字符串 | 所属科室 |
| specimen_list | 字符串 | 关联标本（逗号分隔） |
| ethics_approval | 字符串 | 伦理审批号 |
| start_date | 日期 | 开始日期 |
| end_date | 日期 | 结束日期 |

## 常见问题

### Q: 如何处理标本编号格式不一致？

A: 工具会自动进行编号标准化：
- 去除前后空格
- 统一大小写
- 处理常见前缀（BIO-、LIS-、SPC- 等）

如需自定义规则，可在配置文件中添加 `id_mapping` 配置。

### Q: 支持哪些数据库连接？

A: 目前支持：
- SQLite（内置）
- MySQL（需安装 pymysql）
- PostgreSQL（需安装 psycopg2）
- SQL Server（需安装 pyodbc）

### Q: 如何自定义检测规则？

A: 在配置文件的 `rules` 部分添加或修改规则：

```yaml
rules:
  - rule_name: "my_custom_rule"
    rule_type: "existence"
    rule_params:
      source_systems: ["LIS", "Biobank"]
    enabled: true
    severity: "high"
    description: "自定义规则描述"
```

### Q: 报告生成失败怎么办？

A: 检查以下事项：
1. 确保已执行 analyze 命令生成分析结果
2. 检查模板文件是否存在
3. 查看日志输出获取详细错误信息

### Q: 如何处理大数据集？

A: 对于大数据集（>10万条记录）：
1. 使用 `--parallel` 选项启用并行处理
2. 确保系统有足够内存
3. 考虑分批处理数据

## 技术支持

如有问题，请提交 Issue 或联系开发团队。
