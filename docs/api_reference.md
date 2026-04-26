# API 参考文档

本文档详细说明了标本溯源对账工具的各个模块 API。

## 目录

- [数据模型 (models)](#数据模型-models)
- [数据采集 (collectors)](#数据采集-collectors)
- [数据处理 (processors)](#数据处理-processors)
- [检测规则 (rules)](#检测规则-rules)
- [检测引擎 (engine)](#检测引擎-engine)
- [报告生成 (reporters)](#报告生成-reporters)
- [配置管理 (config)](#配置管理-config)
- [工具类 (utils)](#工具类-utils)
- [工作流 (workflow)](#工作流-workflow)

---

## 数据模型 (models)

### 标本模型 (specimen.py)

#### SpecimenStatus

标本状态枚举。

```python
from src.models import SpecimenStatus

# LIS 系统状态
SpecimenStatus.COLLECTED   # 已采集
SpecimenStatus.TESTED      # 已检验
SpecimenStatus.DESTROYED   # 已销毁

# 生物库系统状态
SpecimenStatus.STORED      # 已入库
SpecimenStatus.WITHDRAWN   # 已出库
SpecimenStatus.CONSUMED    # 已使用
```

#### SpecimenType

标本类型枚举。

```python
from src.models import SpecimenType

SpecimenType.BLOOD   # 血液
SpecimenType.URINE   # 尿液
SpecimenType.TISSUE  # 组织
SpecimenType.SERUM   # 血清
SpecimenType.PLASMA  # 血浆
SpecimenType.DNA     # DNA
SpecimenType.RNA     # RNA
SpecimenType.OTHER   # 其他
```

#### Specimen

标本基类。

```python
from src.models import Specimen, SpecimenType, SpecimenStatus
from datetime import datetime

specimen = Specimen(
    specimen_id="SPC-001",           # 标本编号（必填）
    source_system="LIS",             # 来源系统（必填）
    specimen_type=SpecimenType.BLOOD,
    status=SpecimenStatus.COLLECTED,
    collection_time=datetime.now(),  # 采集时间（可选）
    process_time=None,               # 处理时间（可选）
    related_project=None,            # 关联项目（可选）
    patient_id=None,                 # 患者编号（可选）
    remarks=None                     # 备注（可选）
)

# 转换为字典
data = specimen.to_dict()
```

#### LISSpecimen

LIS 系统标本类，继承自 Specimen。

```python
from src.models import LISSpecimen, SpecimenType, SpecimenStatus

lis_specimen = LISSpecimen(
    specimen_id="LIS-001",
    specimen_type=SpecimenType.BLOOD,
    status=SpecimenStatus.TESTED,
    test_items=["血常规", "生化"],    # 检验项目列表
    test_result="正常",               # 检验结果
    destroy_time=None,                # 销毁时间
    destroy_reason=None               # 销毁原因
)

# 检查是否已销毁
is_destroyed = lis_specimen.is_destroyed()
```

#### BiobankSpecimen

生物库标本类，继承自 Specimen。

```python
from src.models import BiobankSpecimen, SpecimenType, SpecimenStatus

biobank_specimen = BiobankSpecimen(
    specimen_id="BIO-001",
    specimen_type=SpecimenType.SERUM,
    status=SpecimenStatus.STORED,
    storage_location="A区-1排-2列",   # 存储位置
    storage_time=datetime.now(),      # 入库时间
    withdraw_time=None,               # 出库时间
    withdraw_reason=None,             # 出库原因
    consent_form_signed=True,         # 是否签署知情同意书
    ethics_approval_id="ETH-2024-001" # 伦理审批编号
)

# 检查是否已出库
is_withdrawn = biobank_specimen.is_withdrawn()

# 检查是否有有效知情同意
has_consent = biobank_specimen.has_valid_consent()
```

### 项目模型 (project.py)

#### ProjectStatus

项目状态枚举。

```python
from src.models import ProjectStatus

ProjectStatus.PENDING    # 待审批
ProjectStatus.APPROVED   # 已批准
ProjectStatus.ONGOING    # 进行中
ProjectStatus.COMPLETED  # 已完成
ProjectStatus.TERMINATED # 已终止
ProjectStatus.SUSPENDED  # 已暂停
```

#### ResearchProject

科研项目类。

```python
from src.models import ResearchProject, ProjectStatus

project = ResearchProject(
    project_id="PRJ-001",             # 项目编号（必填）
    project_name="肿瘤标志物研究",     # 项目名称（必填）
    project_status=ProjectStatus.ONGOING,
    principal_investigator="张医生",  # 项目负责人
    department="检验科",              # 所属科室
    start_date=datetime.now(),        # 开始日期
    end_date=None,                    # 结束日期
    ethics_approval_id="ETH-2024-001",# 伦理审批编号
    specimen_list=["BIO-001", "BIO-002"],  # 关联标本列表
    remarks=None
)

# 添加标本
project.add_specimen("BIO-003")

# 移除标本
project.remove_specimen("BIO-001")

# 检查是否包含标本
has_specimen = project.has_specimen("BIO-002")

# 检查项目是否活动
is_active = project.is_active()

# 检查项目是否过期
is_expired = project.is_expired()
```

### 配置模型 (config.py)

#### ConnectionType

数据源连接类型枚举。

```python
from src.models import ConnectionType

ConnectionType.DATABASE  # 数据库连接
ConnectionType.API       # API 连接
ConnectionType.FILE      # 文件连接
```

#### RuleType

规则类型枚举。

```python
from src.models import RuleType

RuleType.EXISTENCE  # 存在性检测
RuleType.STATUS     # 状态检测
RuleType.TIME       # 时间序检测
```

#### DataSourceConfig

数据源配置类。

```python
from src.models import DataSourceConfig, ConnectionType

# 文件数据源
file_config = DataSourceConfig(
    system_name="LIS",
    connection_type=ConnectionType.FILE,
    connection_params={"path": "data/lis_data.csv"},
    enabled=True,
    description="LIS 标本数据文件"
)

# 数据库数据源
db_config = DataSourceConfig(
    system_name="LIS",
    connection_type=ConnectionType.DATABASE,
    connection_params={
        "host": "localhost",
        "port": 3306,
        "database": "lis_db",
        "user": "root",
        "password": "password"
    },
    enabled=True
)

# API 数据源
api_config = DataSourceConfig(
    system_name="Biobank",
    connection_type=ConnectionType.API,
    connection_params={
        "url": "https://api.biobank.example.com",
        "api_key": "your-api-key",
        "endpoint": "/specimens"
    },
    enabled=True
)

# 验证配置
file_config.validate()

# 转换为字典
data = file_config.to_dict()
```

#### RuleConfig

规则配置类。

```python
from src.models import RuleConfig, RuleType

rule_config = RuleConfig(
    rule_name="lis_in_biobank",
    rule_type=RuleType.EXISTENCE,
    rule_params={"source_systems": ["LIS", "Biobank"]},
    enabled=True,
    severity="high",
    description="检测 LIS 标本是否在生物库中存在"
)

# 验证配置
rule_config.validate()
```

#### OutputConfig

输出配置类。

```python
from src.models import OutputConfig

output_config = OutputConfig(
    output_dir="./output",
    report_format="html",           # html/md/excel/json
    include_visualization=True,     # 是否包含可视化图表
    log_level="INFO",               # DEBUG/INFO/WARNING/ERROR/CRITICAL
    log_file=None                   # 日志文件路径
)

# 验证配置
output_config.validate()
```

#### AppConfig

应用配置类。

```python
from src.models import AppConfig, DataSourceConfig, RuleConfig, OutputConfig

app_config = AppConfig(
    data_sources=[file_config, db_config],
    rules=[rule_config],
    output=output_config,
    app_name="Specimen Trace Tool",
    version="1.0.0"
)

# 验证配置
app_config.validate()

# 获取启用的数据源
enabled_sources = app_config.get_enabled_data_sources()

# 获取启用的规则
enabled_rules = app_config.get_enabled_rules()

# 按名称获取数据源
source = app_config.get_data_source_by_name("LIS")

# 按名称获取规则
rule = app_config.get_rule_by_name("lis_in_biobank")

# 从字典创建
app_config = AppConfig.from_dict(config_dict)
```

### 结果模型 (result.py)

#### RuleType

规则类型枚举。

```python
from src.models.result import RuleType

RuleType.EXISTENCE     # 存在性规则
RuleType.STATUS        # 状态规则
RuleType.TIME          # 时间规则
RuleType.CROSS_SYSTEM  # 跨系统规则
RuleType.PROJECT       # 项目规则
```

#### Severity

严重程度枚举。

```python
from src.models.result import Severity

Severity.CRITICAL  # 严重：明确违规，需立即处理
Severity.HIGH      # 高风险：可能违规，需优先核查
Severity.MEDIUM    # 中风险：需要核查
Severity.LOW       # 低风险：轻微异常
Severity.NONE      # 无异常
```

#### DetectionResult

检测结果类。

```python
from src.models.result import DetectionResult, RuleType, Severity

result = DetectionResult(
    rule_name="lis_in_biobank",
    rule_type=RuleType.EXISTENCE,
    specimen_id="LIS-001",
    severity=Severity.HIGH,
    description="LIS 标本在生物库中存在",
    details={"biobank_status": "stored"},
    source_systems=["LIS", "Biobank"],
    recommendations=["核查知情同意书签署情况"]
)

# 检查是否严重问题
is_critical = result.is_critical()

# 检查是否高风险问题
is_high_risk = result.is_high_risk()

# 转换为字典/JSON
data = result.to_dict()
json_str = result.to_json()

# 从字典/JSON 创建
result = DetectionResult.from_dict(data)
result = DetectionResult.from_json(json_str)
```

#### SummaryReport

汇总报告类。

```python
from src.models.result import SummaryReport, DetectionResult, Severity

report = SummaryReport(
    total_specimens=100,
    total_issues=5,
    detected_time=datetime.now(),
    execution_time_ms=1500
)

# 添加检测结果
report.add_result(detection_result)

# 批量添加
report.add_results([result1, result2])

# 按严重程度获取结果
critical_results = report.get_results_by_severity(Severity.CRITICAL)

# 按规则类型获取结果
existence_results = report.get_results_by_rule_type(RuleType.EXISTENCE)

# 按标本编号获取结果
specimen_results = report.get_results_by_specimen("LIS-001")

# 检查是否有严重问题
has_critical = report.has_critical_issues()

# 检查是否有高风险问题
has_high_risk = report.has_high_risk_issues()

# 获取问题比例
ratio = report.get_issue_ratio()

# 获取最严重的 N 个问题
top_issues = report.get_top_issues(10)

# 生成摘要文本
summary_text = report.get_summary_text()

# 导出为 CSV
report.to_csv("output/issues.csv")

# 转换为字典/JSON
data = report.to_dict()
json_str = report.to_json()

# 从字典/JSON 创建
report = SummaryReport.from_dict(data)
report = SummaryReport.from_json(json_str)
```

---

## 数据采集 (collectors)

### LIS 采集器 (lis_collector.py)

#### LISCollector

LIS 数据采集器，支持数据库、API、文件三种数据源。

```python
from src.collectors import LISCollector
from src.models import DataSourceConfig, ConnectionType

# 文件数据源
config = DataSourceConfig(
    system_name="LIS",
    connection_type=ConnectionType.FILE,
    connection_params={"path": "data/sample_lis_data.csv"}
)

collector = LISCollector(config)

# 使用上下文管理器
with collector:
    # 获取原始数据
    raw_data = collector.fetch_data()

    # 转换为标本对象
    specimens = collector.convert_to_specimens(raw_data)

# 或使用 collect 方法一次性完成
specimens = collector.collect()
```

#### 数据库连接示例

```python
config = DataSourceConfig(
    system_name="LIS",
    connection_type=ConnectionType.DATABASE,
    connection_params={
        "path": "lis.db"  # SQLite 数据库
    }
)

collector = LISCollector(config)
specimens = collector.collect(query="SELECT * FROM specimens WHERE status = 'tested'")
```

#### API 连接示例

```python
config = DataSourceConfig(
    system_name="LIS",
    connection_type=ConnectionType.API,
    connection_params={
        "url": "https://api.lis.example.com",
        "api_key": "your-api-key",
        "endpoint": "/specimens"
    }
)

collector = LISCollector(config)
specimens = collector.collect(query="/active")  # 自定义端点
```

### 生物库采集器 (biobank_collector.py)

#### BiobankCollector

生物库数据采集器。

```python
from src.collectors import BiobankCollector
from src.models import DataSourceConfig, ConnectionType

config = DataSourceConfig(
    system_name="Biobank",
    connection_type=ConnectionType.FILE,
    connection_params={"path": "data/sample_biobank_data.csv"}
)

collector = BiobankCollector(config)
specimens = collector.collect()
```

### 项目采集器 (project_collector.py)

#### ProjectCollector

科研项目数据采集器。

```python
from src.collectors import ProjectCollector
from src.models import DataSourceConfig, ConnectionType

config = DataSourceConfig(
    system_name="Project",
    connection_type=ConnectionType.FILE,
    connection_params={"path": "data/sample_project_data.csv"}
)

collector = ProjectCollector(config)
projects = collector.collect()
```

### 采集协调器 (coordinator.py)

#### DataCollectorCoordinator

协调 LIS、生物库、科研项目三个采集模块。

```python
from src.collectors import DataCollectorCoordinator
from src.models import AppConfig

# 使用配置初始化
coordinator = DataCollectorCoordinator(app_config)

# 获取可用系统列表
available_systems = coordinator.get_available_systems()

# 从单个系统采集
lis_result = coordinator.collect_from_system("LIS")
biobank_result = coordinator.collect_from_system("Biobank")

# 串行采集所有系统
summary = coordinator.collect_all(parallel=False)

# 并行采集所有系统
summary = coordinator.collect_all(parallel=True)

# 获取采集结果
print(f"总标本数: {summary.total_specimens}")
print(f"LIS 标本: {len(summary.lis_specimens)}")
print(f"生物库标本: {len(summary.biobank_specimens)}")
print(f"科研项目: {len(summary.projects)}")
print(f"成功系统数: {summary.successful_systems}")
print(f"失败系统数: {summary.failed_systems}")
```

---

## 数据处理 (processors)

### 数据清洗器 (cleaner.py)

#### DataCleaner

数据清洗和标准化。

```python
from src.processors import DataCleaner
from src.models import LISSpecimen, SpecimenType, SpecimenStatus

cleaner = DataCleaner()

# 清洗单个标本
specimen = LISSpecimen(
    specimen_id="  LIS-001  ",  # 包含空格
    specimen_type=SpecimenType.BLOOD,
    status=SpecimenStatus.COLLECTED
)

cleaned_specimen, result, stats = cleaner.clean_specimen(specimen)
print(f"清洗后编号: {cleaned_specimen.specimen_id}")  # "LIS-001"

# 批量清洗标本
specimens = [specimen1, specimen2, specimen3]
cleaned_specimens, results, stats = cleaner.clean_specimens(specimens)

print(f"有效标本: {stats.valid_specimens}")
print(f"无效标本: {stats.invalid_specimens}")
print(f"变更数量: {stats.total_changes}")

# 清洗科研项目
cleaned_projects, results, stats = cleaner.clean_projects(projects)
```

#### 清洗功能

- 标本编号标准化（去除空格、统一大小写、标准化前缀）
- 状态标准化（支持中英文映射）
- 类型标准化（支持中英文映射）
- 日期时间解析（多种格式）
- 数据验证（完整性、时间逻辑）
- 重复检测和去重

```python
# 检测重复编号
duplicates = cleaner.get_duplicate_ids(specimens)

# 去重标本
unique_specimens = cleaner.deduplicate_specimens(specimens)
```

### 编码对齐器 (aligner.py)

#### SpecimenAligner

不同系统标本编码的对齐和匹配。

```python
from src.processors import SpecimenAligner

aligner = SpecimenAligner(
    enable_fuzzy_match=True,    # 启用模糊匹配
    fuzzy_threshold=0.85        # 模糊匹配阈值
)

# 对齐 LIS 和生物库标本
results, mappings, stats = aligner.align_specimens(
    lis_specimens,
    biobank_specimens
)

print(f"对齐成功: {stats.aligned_specimens}")
print(f"精确匹配: {stats.exact_matches}")
print(f"前缀匹配: {stats.prefix_matches}")
print(f"模糊匹配: {stats.fuzzy_matches}")
print(f"冲突数量: {stats.conflicts}")

# 检测编码冲突
conflicts = aligner.detect_conflicts(lis_specimens, biobank_specimens)

# LIS 独有标本（中风险）
print(f"LIS 独有: {conflicts['lis_only']}")

# 生物库独有标本（高风险，来源不明）
print(f"生物库独有: {conflicts['biobank_only']}")

# 构建索引加速查询
aligner.build_index(lis_specimens, biobank_specimens)
result = aligner.quick_lookup("LIS-001")
```

---

## 检测规则 (rules)

### 存在性规则 (existence_rules.py)

#### LISInBiobankRule

检测 LIS 标本是否在生物库中存在。

```python
from src.rules import LISInBiobankRule

rule = LISInBiobankRule()
result = rule.check(lis_specimen, biobank_specimens)

if not result.passed:
    print(f"问题: {result.description}")
    print(f"严重程度: {result.severity}")
```

#### BiobankInLISRule

检测生物库标本是否在 LIS 中存在（来源不明检测）。

```python
from src.rules import BiobankInLISRule

rule = BiobankInLISRule()
result = rule.check(biobank_specimen, lis_specimens)
```

#### ProjectSpecimensRule

检测科研项目关联标本是否存在。

```python
from src.rules import ProjectSpecimensRule

rule = ProjectSpecimensRule()
result = rule.check(project, all_specimen_ids)
```

### 状态规则 (status_rules.py)

#### DestroyedInBiobankRule

检测已销毁标本是否在生物库中存在。

```python
from src.rules import DestroyedInBiobankRule

rule = DestroyedInBiobankRule()
result = rule.check(lis_specimen, biobank_specimen)
```

#### StatusConflictRule

检测状态矛盾。

```python
from src.rules import StatusConflictRule

rule = StatusConflictRule()
result = rule.check(lis_specimen, biobank_specimen)
```

### 时间规则 (time_rules.py)

#### StorageBeforeCollectionRule

检测入库时间是否早于采集时间。

```python
from src.rules import StorageBeforeCollectionRule

rule = StorageBeforeCollectionRule()
result = rule.check(biobank_specimen, lis_specimen)
```

#### WithdrawBeforeStorageRule

检测出库时间是否早于入库时间。

```python
from src.rules import WithdrawBeforeStorageRule

rule = WithdrawBeforeStorageRule()
result = rule.check(biobank_specimen)
```

---

## 检测引擎 (engine)

### 规则引擎 (rule_engine.py)

#### RuleEngine

规则引擎核心，管理规则加载、执行和结果收集。

```python
from src.engine import RuleEngine, RulePriority

# 创建规则引擎
engine = RuleEngine()

# 从配置加载规则
engine.load_rules_from_config(rule_configs)

# 添加规则
engine.add_rule("lis_in_biobank", LISInBiobankRule(), RulePriority.HIGH)

# 执行单条规则
result = engine.execute_rule("lis_in_biobank", data)

# 执行所有规则
summary = engine.execute_all(lis_specimens, biobank_specimens)

# 按类型执行规则
summary = engine.execute_by_type(RuleType.EXISTENCE, data)

# 按名称执行规则
summary = engine.execute_by_names(["lis_in_biobank", "biobank_in_lis"], data)

# 启用/禁用规则
engine.enable_rule("lis_in_biobank")
engine.disable_rule("lis_in_biobank")

# 设置规则优先级
engine.set_rule_priority("lis_in_biobank", RulePriority.CRITICAL)

# 获取规则信息
rule_info = engine.get_rule_info("lis_in_biobank")
enabled_rules = engine.get_enabled_rules()
```

### 集合运算检测器 (set_detector.py)

#### SetDetector

基于集合运算的存在性检测。

```python
from src.engine import SetDetector

detector = SetDetector(use_pandas=True)

# 计算交集
intersection = detector.compute_intersection(lis_ids, biobank_ids)

# 计算 LIS 独有
lis_only = detector.compute_lis_only(lis_ids, biobank_ids)

# 计算生物库独有（高风险）
biobank_only = detector.compute_biobank_only(lis_ids, biobank_ids)

# 执行所有集合检测
summary = detector.detect_all(lis_ids, biobank_ids)

# 检测异常标本
anomalies = detector.detect_anomalies(lis_ids, biobank_ids)

# 获取统计信息
stats = detector.get_statistics(lis_ids, biobank_ids)

# 大数据集批量检测
summary = detector.batch_detect(lis_ids, biobank_ids, batch_size=1000)
```

### 状态机检测器 (state_detector.py)

#### StateDetector

基于状态机的状态流转检测。

```python
from src.engine import StateDetector

detector = StateDetector()

# 验证 LIS 标本状态流转
result = detector.validate_lis_specimen(lis_specimen)

# 验证生物库标本状态流转
result = detector.validate_biobank_specimen(biobank_specimen)

# 验证跨系统状态流转
result = detector.validate_cross_system(lis_specimen, biobank_specimen)

# 执行所有状态检测
summary = detector.detect_all(lis_specimens, biobank_specimens)

# 获取状态流转图
flow_diagram = detector.get_state_flow_diagram()

# 生成非法流转报告
report = detector.get_invalid_transitions_report(summary)
```

### 时间序检测器 (time_detector.py)

#### TimeDetector

基于时间序的时间矛盾检测。

```python
from src.engine import TimeDetector

detector = TimeDetector(
    max_storage_gap_days=7,      # 入库与采集最大间隔天数
    max_withdraw_gap_years=10    # 出库与入库最大间隔年数
)

# 验证 LIS 标本时间序
result = detector.validate_lis_specimen(lis_specimen)

# 验证生物库标本时间序
result = detector.validate_biobank_specimen(biobank_specimen)

# 验证跨系统时间序
result = detector.validate_cross_system(lis_specimen, biobank_specimen)

# 执行所有时间检测
summary = detector.detect_all(lis_specimens, biobank_specimens)

# 按类型获取异常
anomalies = detector.get_anomalies_by_type(summary, "storage_before_collection")

# 生成异常报告
report = detector.get_anomalies_report(summary)

# 获取时间间隔统计
gap_stats = detector.get_time_gap_statistics(summary)
```

### 一致性检测引擎 (consistency_engine.py)

#### ConsistencyEngine

整合集合检测、状态检测和时间检测的统一引擎。

```python
from src.engine import ConsistencyEngine

engine = ConsistencyEngine(
    enable_set_detection=True,
    enable_state_detection=True,
    enable_time_detection=True,
    enable_project_validation=True,
    max_storage_gap_days=7,
    max_withdraw_gap_years=10,
    use_pandas=True
)

# 执行完整的一致性检测
result = engine.detect(
    lis_specimens,
    biobank_specimens,
    projects  # 可选
)

# 检测单个标本
issues = engine.detect_by_specimen(
    "LIS-001",
    lis_specimens,
    biobank_specimens
)

# 获取检测统计
stats = engine.get_detection_statistics(result)

# 导出问题到 CSV
engine.export_issues_to_csv(result, "output/issues.csv")

# 查询结果
critical_issues = result.get_issues_by_severity(ConsistencySeverity.CRITICAL)
specimen_issues = result.get_issues_by_specimen("LIS-001")
phase_issues = result.get_issues_by_phase(DetectionPhase.STATE_MACHINE)

# 检查是否有严重问题
has_critical = result.has_critical_issues()

# 获取摘要报告
summary_report = result.get_summary_report()
```

---

## 报告生成 (reporters)

### 报告生成器 (report_generator.py)

#### ReportGenerator

生成差异报告。

```python
from src.reporters import ReportGenerator
from pathlib import Path

generator = ReportGenerator(
    template_dir=Path("templates"),
    output_dir=Path("output/reports")
)

# 准备报告数据
report_data = generator.prepare_report_data(consistency_result)

# 生成 HTML 报告
generator.generate_html_report(
    consistency_result,
    output_path=Path("output/reports/report.html"),
    title="标本一致性检测报告"
)

# 生成 Markdown 报告
generator.generate_markdown_report(
    consistency_result,
    output_path=Path("output/reports/report.md"),
    title="标本一致性检测报告"
)

# 统一报告生成入口
report_path = generator.generate_report(
    consistency_result,
    format="html",  # html/markdown
    output_path=Path("output/reports/report.html")
)

# 生成摘要文本
summary_text = generator.generate_summary_text(consistency_result)

# 获取问题摘要
issue_summary = generator.get_issue_summary_by_severity(consistency_result)

# 获取最严重问题
top_issues = generator.get_top_issues(consistency_result, n=10)
```

### 可视化生成器 (visualizer.py)

#### Visualizer

生成可视化图表。

```python
from src.reporters import Visualizer, ChartConfig, OutputFormat

visualizer = Visualizer(
    output_dir=Path("output/charts"),
    default_config=ChartConfig(
        figsize=(10, 6),
        dpi=100,
        color_scheme="default"  # default/pastel/dark/ocean
    )
)

# 生成问题严重程度柱状图
visualizer.generate_severity_bar_chart(
    consistency_result,
    output_path=Path("output/charts/severity_bar.png")
)

# 生成问题严重程度饼图
visualizer.generate_severity_pie_chart(
    consistency_result,
    output_path=Path("output/charts/severity_pie.png")
)

# 生成规则类型柱状图
visualizer.generate_rule_type_bar_chart(
    consistency_result,
    output_path=Path("output/charts/rule_type_bar.png")
)

# 生成标本来源对比图
visualizer.generate_source_comparison_chart(
    consistency_result,
    output_path=Path("output/charts/source_comparison.png")
)

# 生成时间线图表
visualizer.generate_timeline_chart(
    consistency_result,
    output_path=Path("output/charts/timeline.png")
)

# 生成综合概览仪表盘
visualizer.generate_summary_dashboard(
    consistency_result,
    output_path=Path("output/charts/dashboard.png")
)

# 生成所有图表
chart_paths = visualizer.generate_all_charts(
    consistency_result,
    output_dir=Path("output/charts")
)
```

### 报告导出器 (exporter.py)

#### ReportExporter

导出报告为多种格式。

```python
from src.reporters import ReportExporter

exporter = ReportExporter()

# 导出为 HTML
exporter.export_to_html(consistency_result, "output/report.html")

# 导出为 Markdown
exporter.export_to_markdown(consistency_result, "output/report.md")

# 导出为 Excel
exporter.export_to_excel(consistency_result, "output/report.xlsx")

# 导出为 JSON
exporter.export_to_json(consistency_result, "output/report.json")
```

---

## 配置管理 (config)

### 配置管理器 (config_manager.py)

#### ConfigManager

配置文件加载和管理。

```python
from src.config import ConfigManager
from pathlib import Path

# 从文件加载配置
manager = ConfigManager.from_file(Path("config/config.yaml"))

# 获取配置对象
config = manager.config

# 验证配置
is_valid = manager.validate()

# 保存配置
manager.save(Path("config/config_new.yaml"))

# 获取数据源配置
data_source = manager.get_data_source("LIS")

# 获取规则配置
rule = manager.get_rule("lis_in_biobank")

# 添加数据源
manager.add_data_source(new_data_source_config)

# 移除数据源
manager.remove_data_source("LIS")

# 添加规则
manager.add_rule(new_rule_config)

# 移除规则
manager.remove_rule("lis_in_biobank")

# 设置输出目录
manager.set_output_dir("./output")

# 设置报告格式
manager.set_report_format("html")

# 设置日志级别
manager.set_log_level("DEBUG")

# 创建默认配置
manager = ConfigManager.create_default()

# 转换为字典
config_dict = manager.to_dict()
```

---

## 工具类 (utils)

### 日志管理器 (logger.py)

#### LogManager

日志记录和管理。

```python
from src.utils import LogManager, setup_logger, get_logger, LogConfig

# 使用便捷函数设置日志
logger = setup_logger(
    name="specimen_trace",
    level="INFO",
    log_dir="logs",
    console_output=True,
    file_output=True
)

# 获取已设置的日志器
logger = get_logger("specimen_trace")

# 使用 LogManager 类
manager = LogManager()
manager.setup(LogConfig(
    name="specimen_trace",
    level="INFO",
    log_dir="logs",
    console_output=True,
    file_output=True,
    max_file_size=10 * 1024 * 1024,  # 10MB
    backup_count=5
))

# 创建按日期分割的日志器
logger = manager.create_date_based_logger(
    name="daily_log",
    log_dir="logs/daily",
    when="midnight"  # 每天午夜分割
)

# 列出所有日志器
loggers = manager.list_loggers()

# 移除日志器
manager.remove_logger("specimen_trace")
```

#### ContextLogger

上下文日志器，支持带上下文信息记录日志。

```python
from src.utils import ContextLogger

logger = ContextLogger("specimen_trace")

# 设置上下文
logger.set_context("specimen_id", "LIS-001")
logger.set_context("operation", "collect")

# 记录日志（自动包含上下文）
logger.info("开始采集数据")
# 输出: [specimen_id=LIS-001] [operation=collect] 开始采集数据

# 清除上下文
logger.clear_context()
```

---

## 工作流 (workflow)

### 管道 (pipeline.py)

#### Pipeline

执行从数据采集到报告生成的完整工作流。

```python
from src.workflow import Pipeline, PipelineStage
from pathlib import Path

# 创建管道
pipeline = Pipeline(
    config_path=Path("config/config.yaml"),
    output_dir=Path("output"),
    report_format="html",
    enable_charts=True,
    parallel_collect=True,
    verbose=True,
    log_level="INFO",
    progress_callback=lambda stage, msg, progress: print(f"[{stage.value}] {msg} ({progress}%)")
)

# 执行完整工作流
result = pipeline.run()

# 检查结果
if result.success:
    print(f"工作流成功完成，耗时: {result.duration:.2f} 秒")
    print(f"报告路径: {result.report_path}")
else:
    print(f"工作流失败: {result.error}")

# 获取结果摘要
summary = result.get_summary()

# 仅执行数据采集
collection_summary = pipeline.collect_only()

# 仅执行一致性检测分析
consistency_result = pipeline.analyze_only(
    lis_specimens,
    biobank_specimens,
    projects
)

# 仅生成报告
report_path = pipeline.report_only(
    consistency_result,
    output_path=Path("output/report.html")
)

# 使用已有数据执行工作流
result = pipeline.run(
    skip_collect=True,
    collected_data=collection_summary
)

# 获取阶段信息
stage_info = pipeline.get_stage_info()
```

#### PipelineStage

工作流阶段枚举。

```python
from src.workflow import PipelineStage

PipelineStage.INIT     # 初始化
PipelineStage.COLLECT  # 数据采集
PipelineStage.CLEAN    # 数据清洗
PipelineStage.ALIGN    # 编码对齐
PipelineStage.DETECT   # 一致性检测
PipelineStage.REPORT   # 报告生成
PipelineStage.COMPLETE # 完成
PipelineStage.ERROR    # 错误
```

#### PipelineResult

工作流执行结果。

```python
# 结果属性
result.success             # 是否成功
result.start_time          # 开始时间
result.end_time            # 结束时间
result.duration            # 耗时（秒）
result.current_stage       # 当前阶段
result.stage_results       # 各阶段结果
result.collection_summary  # 数据采集汇总
result.cleaning_stats      # 数据清洗统计
result.alignment_stats     # 编码对齐统计
result.consistency_result  # 一致性检测结果
result.report_path         # 报告文件路径
result.error               # 错误信息

# 转换为字典
data = result.to_dict()

# 获取摘要
summary = result.get_summary()
```

---

## 完整使用示例

### 基本使用

```python
from src.workflow import Pipeline

# 创建管道并执行
pipeline = Pipeline(
    config_path="config/config.yaml",
    output_dir="output"
)

result = pipeline.run()

if result.success:
    print(f"检测完成，发现 {result.consistency_result.total_issues} 个问题")
    print(f"报告已生成: {result.report_path}")
```

### 自定义配置

```python
from src.models import AppConfig, DataSourceConfig, RuleConfig, OutputConfig, ConnectionType, RuleType
from src.workflow import Pipeline

# 创建自定义配置
config = AppConfig(
    data_sources=[
        DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "data/lis_data.csv"}
        ),
        DataSourceConfig(
            system_name="Biobank",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "data/biobank_data.csv"}
        )
    ],
    rules=[
        RuleConfig(
            rule_name="lis_in_biobank",
            rule_type=RuleType.EXISTENCE,
            severity="high"
        )
    ],
    output=OutputConfig(
        output_dir="output",
        report_format="html"
    )
)

# 使用自定义配置
pipeline = Pipeline(config=config)
result = pipeline.run()
```

### 编程式使用

```python
from src.collectors import DataCollectorCoordinator
from src.processors import DataCleaner, SpecimenAligner
from src.engine import ConsistencyEngine
from src.reporters import ReportGenerator

# 1. 数据采集
coordinator = DataCollectorCoordinator(config)
summary = coordinator.collect_all()

# 2. 数据清洗
cleaner = DataCleaner()
cleaned_lis, _, _ = cleaner.clean_specimens(summary.lis_specimens)
cleaned_biobank, _, _ = cleaner.clean_specimens(summary.biobank_specimens)

# 3. 编码对齐
aligner = SpecimenAligner()
results, mappings, stats = aligner.align_specimens(cleaned_lis, cleaned_biobank)

# 4. 一致性检测
engine = ConsistencyEngine()
result = engine.detect(cleaned_lis, cleaned_biobank, summary.projects)

# 5. 报告生成
generator = ReportGenerator()
generator.generate_html_report(result, "output/report.html")
```
