# 配置文件说明

本文档详细介绍配置文件的结构和各配置项的含义。

## 配置文件格式

支持 YAML 和 JSON 两种格式，推荐使用 YAML 格式。

### 配置文件位置

默认配置文件路径：`config/config.yaml`

可通过命令行参数 `-c` 或 `--config` 指定其他路径。

## 配置结构

```yaml
# 应用信息
app_name: "Specimen Trace Tool"
version: "1.0.0"

# 数据源配置
data_sources:
  - system_name: "..."
    connection_type: "..."
    # ...

# 检测规则配置
rules:
  - rule_name: "..."
    rule_type: "..."
    # ...

# 输出配置
output:
  output_dir: "..."
  # ...
```

## 应用信息配置

| 配置项 | 类型 | 必需 | 默认值 | 说明 |
|--------|------|------|--------|------|
| app_name | 字符串 | 否 | Specimen Trace Tool | 应用名称 |
| version | 字符串 | 否 | 1.0.0 | 应用版本 |

**示例：**

```yaml
app_name: "科研生物库标本溯源对账工具"
version: "1.0.0"
```

## 数据源配置

`data_sources` 是一个列表，每个元素代表一个数据源。

### 通用配置项

| 配置项 | 类型 | 必需 | 默认值 | 说明 |
|--------|------|------|--------|------|
| system_name | 字符串 | 是 | - | 系统名称（LIS/Biobank/Project） |
| connection_type | 字符串 | 是 | - | 连接类型（database/api/file） |
| connection_params | 对象 | 是 | - | 连接参数 |
| enabled | 布尔 | 否 | true | 是否启用 |
| description | 字符串 | 否 | - | 数据源描述 |

### 文件数据源

适用于 CSV、JSON、Excel 文件。

```yaml
- system_name: "LIS"
  connection_type: "file"
  connection_params:
    path: "data/sample_lis_data.csv"  # 文件路径
    encoding: "utf-8"                  # 编码（可选）
    delimiter: ","                     # CSV 分隔符（可选）
  enabled: true
  description: "LIS 系统数据文件"
```

支持的文件格式：
- `.csv` - CSV 文件
- `.json` - JSON 文件
- `.xlsx` / `.xls` - Excel 文件

### 数据库数据源

适用于 MySQL、PostgreSQL、SQLite、SQL Server。

```yaml
- system_name: "LIS"
  connection_type: "database"
  connection_params:
    driver: "mysql+pymysql"            # 数据库驱动
    host: "localhost"                  # 主机地址
    port: 3306                         # 端口
    database: "lis_db"                 # 数据库名
    user: "root"                       # 用户名
    password: "password"               # 密码
    query: "SELECT * FROM specimens"   # 查询语句
  enabled: true
  description: "LIS 数据库连接"
```

**常用驱动：**

| 数据库 | 驱动 | 依赖包 |
|--------|------|--------|
| MySQL | mysql+pymysql | pymysql |
| PostgreSQL | postgresql+psycopg2 | psycopg2 |
| SQLite | sqlite | 内置 |
| SQL Server | mssql+pyodbc | pyodbc |

**SQLite 示例：**

```yaml
- system_name: "LIS"
  connection_type: "database"
  connection_params:
    driver: "sqlite"
    database: "/path/to/lis.db"
    query: "SELECT * FROM specimens"
  enabled: true
```

### API 数据源

适用于 REST API 接口。

```yaml
- system_name: "Biobank"
  connection_type: "api"
  connection_params:
    url: "http://biobank.example.com/api/specimens"  # API 地址
    method: "GET"                                     # 请求方法
    api_key: "your-api-key"                          # API 密钥
    api_key_header: "X-API-Key"                      # 密钥头名称
    timeout: 30                                       # 超时时间（秒）
    params:                                           # 查询参数
      status: "active"
    headers:                                          # 自定义请求头
      X-Custom-Header: "value"
  enabled: true
  description: "生物库 API 连接"
```

**认证方式：**

1. **API Key 认证**（默认）：
```yaml
api_key: "your-api-key"
api_key_header: "X-API-Key"  # 默认值
```

2. **Bearer Token 认证**：
```yaml
headers:
  Authorization: "Bearer your-token"
```

3. **Basic 认证**：
```yaml
auth:
  username: "user"
  password: "pass"
```

## 检测规则配置

`rules` 是一个列表，每个元素代表一条检测规则。

### 通用配置项

| 配置项 | 类型 | 必需 | 默认值 | 说明 |
|--------|------|------|--------|------|
| rule_name | 字符串 | 是 | - | 规则名称 |
| rule_type | 字符串 | 是 | - | 规则类型（existence/status/time） |
| rule_params | 对象 | 否 | {} | 规则参数 |
| enabled | 布尔 | 否 | true | 是否启用 |
| severity | 字符串 | 否 | medium | 严重程度（critical/high/medium/low） |
| description | 字符串 | 否 | - | 规则描述 |

### 存在性规则 (existence)

检测标本在不同系统中的存在性。

```yaml
# 规则：LIS 标本在生物库中存在
- rule_name: "lis_in_biobank"
  rule_type: "existence"
  rule_params:
    source_systems: ["LIS", "Biobank"]
  enabled: true
  severity: "high"
  description: "检测 LIS 标本是否在生物库中存在（检验标本被带入科研库）"

# 规则：生物库标本在 LIS 中不存在
- rule_name: "biobank_in_lis"
  rule_type: "existence"
  rule_params:
    source_systems: ["Biobank", "LIS"]
  enabled: true
  severity: "high"
  description: "检测生物库标本是否在 LIS 中存在（科研标本来源不明）"

# 规则：科研项目关联标本存在性
- rule_name: "project_specimens"
  rule_type: "existence"
  rule_params:
    source_systems: ["Project", "LIS", "Biobank"]
  enabled: true
  severity: "medium"
  description: "检测科研项目关联的标本是否存在"
```

### 状态规则 (status)

检测标本状态的一致性。

```yaml
# 规则：已销毁标本在生物库中存在
- rule_name: "destroyed_in_biobank"
  rule_type: "status"
  rule_params: {}
  enabled: true
  severity: "high"
  description: "检测已销毁标本是否在生物库中存在"

# 规则：状态矛盾
- rule_name: "status_conflict"
  rule_type: "status"
  rule_params: {}
  enabled: true
  severity: "high"
  description: "检测标本状态矛盾"
```

### 时间规则 (time)

检测时间逻辑的正确性。

```yaml
# 规则：入库时间早于采集时间
- rule_name: "storage_before_collection"
  rule_type: "time"
  rule_params: {}
  enabled: true
  severity: "high"
  description: "检测入库时间是否早于采样时间"

# 规则：出库时间早于入库时间
- rule_name: "withdraw_before_storage"
  rule_type: "time"
  rule_params: {}
  enabled: true
  severity: "high"
  description: "检测出库时间是否早于入库时间"
```

## 输出配置

`output` 配置项控制输出行为。

| 配置项 | 类型 | 必需 | 默认值 | 说明 |
|--------|------|------|--------|------|
| output_dir | 字符串 | 否 | ./output | 输出目录 |
| report_format | 字符串 | 否 | html | 报告格式（html/markdown/excel/json） |
| include_visualization | 布尔 | 否 | true | 是否包含可视化图表 |
| log_level | 字符串 | 否 | INFO | 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL） |
| log_file | 字符串 | 否 | null | 日志文件路径（null 表示不输出到文件） |

**示例：**

```yaml
output:
  output_dir: "./output"
  report_format: "html"
  include_visualization: true
  log_level: "INFO"
  log_file: "logs/app.log"
```

## 完整配置示例

```yaml
# 应用信息
app_name: "Specimen Trace Tool"
version: "1.0.0"

# 数据源配置
data_sources:
  # LIS 数据文件
  - system_name: "LIS"
    connection_type: "file"
    connection_params:
      path: "data/sample_lis_data.csv"
    enabled: true
    description: "检验信息系统数据源"

  # 生物库数据文件
  - system_name: "Biobank"
    connection_type: "file"
    connection_params:
      path: "data/sample_biobank_data.csv"
    enabled: true
    description: "生物库管理系统数据源"

  # 科研项目数据文件
  - system_name: "Project"
    connection_type: "file"
    connection_params:
      path: "data/sample_project_data.csv"
    enabled: true
    description: "科研项目管理系统数据源"

# 检测规则配置
rules:
  - rule_name: "lis_in_biobank"
    rule_type: "existence"
    rule_params:
      source_systems: ["LIS", "Biobank"]
    enabled: true
    severity: "high"
    description: "检测 LIS 标本是否在生物库中存在"

  - rule_name: "biobank_in_lis"
    rule_type: "existence"
    rule_params:
      source_systems: ["Biobank", "LIS"]
    enabled: true
    severity: "high"
    description: "检测生物库标本是否在 LIS 中存在"

  - rule_name: "project_specimens"
    rule_type: "existence"
    rule_params:
      source_systems: ["Project", "LIS", "Biobank"]
    enabled: true
    severity: "medium"
    description: "检测科研项目关联的标本是否存在"

  - rule_name: "destroyed_in_biobank"
    rule_type: "status"
    rule_params: {}
    enabled: true
    severity: "high"
    description: "检测已销毁标本是否在生物库中存在"

  - rule_name: "status_conflict"
    rule_type: "status"
    rule_params: {}
    enabled: true
    severity: "high"
    description: "检测标本状态矛盾"

  - rule_name: "storage_before_collection"
    rule_type: "time"
    rule_params: {}
    enabled: true
    severity: "high"
    description: "检测入库时间是否早于采样时间"

  - rule_name: "withdraw_before_storage"
    rule_type: "time"
    rule_params: {}
    enabled: true
    severity: "high"
    description: "检测出库时间是否早于入库时间"

# 输出配置
output:
  output_dir: "./output"
  report_format: "html"
  include_visualization: true
  log_level: "INFO"
  log_file: null
```

## 环境变量

支持使用环境变量覆盖配置：

| 环境变量 | 说明 |
|----------|------|
| SPECIMEN_TRACE_CONFIG | 配置文件路径 |
| SPECIMEN_TRACE_OUTPUT | 输出目录 |
| SPECIMEN_TRACE_LOG_LEVEL | 日志级别 |

**使用方式：**

```bash
# Linux/macOS
export SPECIMEN_TRACE_OUTPUT=/custom/output
python run.py run

# Windows
set SPECIMEN_TRACE_OUTPUT=C:\custom\output
python run.py run
```

## 配置验证

工具在启动时会自动验证配置：

1. 检查必需配置项是否存在
2. 检查数据源连接是否有效
3. 检查规则配置是否完整
4. 检查输出目录是否可写

如配置有误，工具会输出详细的错误信息并退出。
