# -*- coding: utf-8 -*-
"""差异报告生成器。

基于检测结果生成 HTML 和 Markdown 格式的差异报告。
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from jinja2 import Environment, FileSystemLoader, Template

from ..engine.consistency_engine import (
    ConsistencyIssue,
    ConsistencyResult,
    ConsistencySeverity,
    DetectionPhase,
)
from ..models.result import DetectionResult, SummaryReport


@dataclass
class ReportData:
    """报告数据结构。

    Attributes:
        title: 报告标题
        generated_time: 生成时间
        total_specimens: 标本总数
        total_issues: 问题总数
        critical_count: 严重问题数量
        high_count: 高风险问题数量
        medium_count: 中风险问题数量
        low_count: 低风险问题数量
        issues: 问题列表
        set_summary: 集合检测结果摘要
        state_summary: 状态机检测结果摘要
        time_summary: 时间序检测结果摘要
        recommendations: 建议处理措施
        metadata: 元数据
    """

    title: str = "标本一致性检测报告"
    generated_time: datetime = field(default_factory=datetime.now)
    total_specimens: int = 0
    total_issues: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    issues: List[Dict[str, Any]] = field(default_factory=list)
    set_summary: Optional[Dict[str, Any]] = None
    state_summary: Optional[Dict[str, Any]] = None
    time_summary: Optional[Dict[str, Any]] = None
    recommendations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """将报告数据转换为字典。

        Returns:
            包含报告数据的字典
        """
        return {
            "title": self.title,
            "generated_time": self.generated_time.isoformat(),
            "total_specimens": self.total_specimens,
            "total_issues": self.total_issues,
            "critical_count": self.critical_count,
            "high_count": self.high_count,
            "medium_count": self.medium_count,
            "low_count": self.low_count,
            "issues": self.issues,
            "set_summary": self.set_summary,
            "state_summary": self.state_summary,
            "time_summary": self.time_summary,
            "recommendations": self.recommendations,
            "metadata": self.metadata,
        }


class ReportGenerator:
    """差异报告生成器。

    基于检测结果生成 HTML 和 Markdown 格式的差异报告。

    Attributes:
        template_dir: 模板目录路径
        output_dir: 输出目录路径
        env: Jinja2 环境
    """

    def __init__(
        self,
        template_dir: Optional[Union[str, Path]] = None,
        output_dir: Optional[Union[str, Path]] = None,
    ):
        """初始化报告生成器。

        Args:
            template_dir: 模板目录路径，默认为 templates/
            output_dir: 输出目录路径，默认为 reports/
        """
        self.template_dir = Path(template_dir or "templates")
        self.output_dir = Path(output_dir or "reports")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 初始化 Jinja2 环境
        if self.template_dir.exists():
            self.env = Environment(
                loader=FileSystemLoader(str(self.template_dir)),
                autoescape=True,
            )
        else:
            # 使用内置模板
            self.env = Environment()
            self._register_builtin_templates()

    def _register_builtin_templates(self) -> None:
        """注册内置模板。"""
        # HTML 模板
        html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: 'Microsoft YaHei', 'SimHei', Arial, sans-serif;
            background-color: #f5f5f5;
            color: #333;
            line-height: 1.6;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 20px;
        }
        .header h1 {
            font-size: 28px;
            margin-bottom: 10px;
        }
        .header .time {
            font-size: 14px;
            opacity: 0.8;
        }
        .summary {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }
        .summary-card {
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .summary-card h3 {
            font-size: 14px;
            color: #666;
            margin-bottom: 10px;
        }
        .summary-card .value {
            font-size: 32px;
            font-weight: bold;
        }
        .summary-card.total .value { color: #333; }
        .summary-card.critical .value { color: #dc3545; }
        .summary-card.high .value { color: #fd7e14; }
        .summary-card.medium .value { color: #ffc107; }
        .summary-card.low .value { color: #28a745; }
        .section {
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }
        .section h2 {
            font-size: 20px;
            margin-bottom: 15px;
            padding-bottom: 10px;
            border-bottom: 2px solid #eee;
        }
        .severity-badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
        }
        .severity-critical { background: #dc3545; color: white; }
        .severity-high { background: #fd7e14; color: white; }
        .severity-medium { background: #ffc107; color: #333; }
        .severity-low { background: #28a745; color: white; }
        .issue-table {
            width: 100%;
            border-collapse: collapse;
        }
        .issue-table th,
        .issue-table td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }
        .issue-table th {
            background: #f8f9fa;
            font-weight: bold;
        }
        .issue-table tr:hover {
            background: #f8f9fa;
        }
        .recommendations {
            list-style: none;
        }
        .recommendations li {
            padding: 10px 15px;
            margin-bottom: 8px;
            background: #f8f9fa;
            border-radius: 5px;
            border-left: 4px solid #667eea;
        }
        .phase-badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 11px;
            background: #e9ecef;
            color: #495057;
        }
        .footer {
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{{ title }}</h1>
            <div class="time">生成时间: {{ generated_time }}</div>
        </div>

        <div class="summary">
            <div class="summary-card total">
                <h3>标本总数</h3>
                <div class="value">{{ total_specimens }}</div>
            </div>
            <div class="summary-card critical">
                <h3>严重问题</h3>
                <div class="value">{{ critical_count }}</div>
            </div>
            <div class="summary-card high">
                <h3>高风险问题</h3>
                <div class="value">{{ high_count }}</div>
            </div>
            <div class="summary-card medium">
                <h3>中风险问题</h3>
                <div class="value">{{ medium_count }}</div>
            </div>
            <div class="summary-card low">
                <h3>低风险问题</h3>
                <div class="value">{{ low_count }}</div>
            </div>
        </div>

        {% if issues %}
        <div class="section">
            <h2>问题列表</h2>
            <table class="issue-table">
                <thead>
                    <tr>
                        <th>问题编号</th>
                        <th>标本编号</th>
                        <th>问题类型</th>
                        <th>严重程度</th>
                        <th>检测阶段</th>
                        <th>问题描述</th>
                        <th>来源系统</th>
                    </tr>
                </thead>
                <tbody>
                    {% for issue in issues %}
                    <tr>
                        <td>{{ issue.issue_id }}</td>
                        <td>{{ issue.specimen_id }}</td>
                        <td>{{ issue.issue_type }}</td>
                        <td>
                            <span class="severity-badge severity-{{ issue.severity }}">
                                {{ issue.severity }}
                            </span>
                        </td>
                        <td>
                            <span class="phase-badge">{{ issue.phase }}</span>
                        </td>
                        <td>{{ issue.description }}</td>
                        <td>{{ issue.source_systems | join(', ') }}</td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        {% endif %}

        {% if recommendations %}
        <div class="section">
            <h2>处理建议</h2>
            <ul class="recommendations">
                {% for rec in recommendations %}
                <li>{{ rec }}</li>
                {% endfor %}
            </ul>
        </div>
        {% endif %}

        {% if set_summary %}
        <div class="section">
            <h2>集合运算检测结果</h2>
            <table class="issue-table">
                <tr>
                    <th>LIS 标本总数</th>
                    <td>{{ set_summary.lis_total }}</td>
                </tr>
                <tr>
                    <th>生物库标本总数</th>
                    <td>{{ set_summary.biobank_total }}</td>
                </tr>
                <tr>
                    <th>交集标本数</th>
                    <td>{{ set_summary.intersection }}</td>
                </tr>
                <tr>
                    <th>LIS 独有标本数</th>
                    <td>{{ set_summary.lis_only }}</td>
                </tr>
                <tr>
                    <th>生物库独有标本数</th>
                    <td>{{ set_summary.biobank_only }}</td>
                </tr>
            </table>
        </div>
        {% endif %}

        {% if state_summary %}
        <div class="section">
            <h2>状态机检测结果</h2>
            <table class="issue-table">
                <tr>
                    <th>检测标本总数</th>
                    <td>{{ state_summary.total }}</td>
                </tr>
                <tr>
                    <th>状态流转有效</th>
                    <td>{{ state_summary.valid }}</td>
                </tr>
                <tr>
                    <th>状态流转异常</th>
                    <td>{{ state_summary.invalid }}</td>
                </tr>
                <tr>
                    <th>严重异常</th>
                    <td>{{ state_summary.critical }}</td>
                </tr>
            </table>
        </div>
        {% endif %}

        {% if time_summary %}
        <div class="section">
            <h2>时间序检测结果</h2>
            <table class="issue-table">
                <tr>
                    <th>检测标本总数</th>
                    <td>{{ time_summary.total }}</td>
                </tr>
                <tr>
                    <th>时间序正常</th>
                    <td>{{ time_summary.valid }}</td>
                </tr>
                <tr>
                    <th>时间序异常</th>
                    <td>{{ time_summary.invalid }}</td>
                </tr>
                <tr>
                    <th>严重异常</th>
                    <td>{{ time_summary.critical }}</td>
                </tr>
            </table>
        </div>
        {% endif %}

        <div class="footer">
            科研生物库标本跨系统溯源对账工具 | 生成时间: {{ generated_time }}
        </div>
    </div>
</body>
</html>
"""
        # Store HTML template
        self._html_template = html_template

        # Markdown 模板
        md_template = """
# {{ title }}

**生成时间**: {{ generated_time }}

---

## 检测概览

| 指标 | 数值 |
|------|------|
| 标本总数 | {{ total_specimens }} |
| 问题总数 | {{ total_issues }} |
| 严重问题 | {{ critical_count }} |
| 高风险问题 | {{ high_count }} |
| 中风险问题 | {{ medium_count }} |
| 低风险问题 | {{ low_count }} |

---

{% if issues %}
## 问题列表

| 问题编号 | 标本编号 | 问题类型 | 严重程度 | 检测阶段 | 问题描述 | 来源系统 |
|----------|----------|----------|----------|----------|----------|----------|
{% for issue in issues %}
| {{ issue.issue_id }} | {{ issue.specimen_id }} | {{ issue.issue_type }} | {{ issue.severity }} | {{ issue.phase }} | {{ issue.description }} | {{ issue.source_systems | join(', ') }} |
{% endfor %}

{% endif %}

{% if recommendations %}
## 处理建议

{% for rec in recommendations %}
- {{ rec }}
{% endfor %}

{% endif %}

{% if set_summary %}
## 集合运算检测结果

| 指标 | 数值 |
|------|------|
| LIS 标本总数 | {{ set_summary.lis_total }} |
| 生物库标本总数 | {{ set_summary.biobank_total }} |
| 交集标本数 | {{ set_summary.intersection }} |
| LIS 独有标本数 | {{ set_summary.lis_only }} |
| 生物库独有标本数 | {{ set_summary.biobank_only }} |

{% endif %}

{% if state_summary %}
## 状态机检测结果

| 指标 | 数值 |
|------|------|
| 检测标本总数 | {{ state_summary.total }} |
| 状态流转有效 | {{ state_summary.valid }} |
| 状态流转异常 | {{ state_summary.invalid }} |
| 严重异常 | {{ state_summary.critical }} |

{% endif %}

{% if time_summary %}
## 时间序检测结果

| 指标 | 数值 |
|------|------|
| 检测标本总数 | {{ time_summary.total }} |
| 时间序正常 | {{ time_summary.valid }} |
| 时间序异常 | {{ time_summary.invalid }} |
| 严重异常 | {{ time_summary.critical }} |

{% endif %}

---

*科研生物库标本跨系统溯源对账工具*
"""
        # Store Markdown template
        self._md_template = md_template

    def prepare_report_data(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        title: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ReportData:
        """准备报告数据。

        Args:
            result: 检测结果（ConsistencyResult 或 SummaryReport）
            title: 报告标题
            metadata: 元数据

        Returns:
            报告数据
        """
        data = ReportData(
            title=title or "标本一致性检测报告",
            generated_time=datetime.now(),
            metadata=metadata or {},
        )

        # 处理 ConsistencyResult
        if isinstance(result, ConsistencyResult):
            data.total_specimens = result.total_specimens
            data.total_issues = result.total_issues
            data.critical_count = result.critical_count
            data.high_count = result.high_count
            data.medium_count = result.medium_count
            data.low_count = result.low_count

            # 转换问题列表
            data.issues = [issue.to_dict() for issue in result.issues]

            # 集合检测结果摘要
            if result.set_summary:
                data.set_summary = {
                    "lis_total": result.set_summary.total_lis_specimens,
                    "biobank_total": result.set_summary.total_biobank_specimens,
                    "intersection": result.set_summary.intersection_count,
                    "lis_only": result.set_summary.lis_only_count,
                    "biobank_only": result.set_summary.biobank_only_count,
                }

            # 状态机检测结果摘要
            if result.state_summary:
                data.state_summary = {
                    "total": result.state_summary.total_specimens,
                    "valid": result.state_summary.valid_count,
                    "invalid": result.state_summary.invalid_count,
                    "critical": result.state_summary.critical_count,
                    "high": result.state_summary.high_count,
                    "medium": result.state_summary.medium_count,
                }

            # 时间序检测结果摘要
            if result.time_summary:
                data.time_summary = {
                    "total": result.time_summary.total_specimens,
                    "valid": result.time_summary.valid_count,
                    "invalid": result.time_summary.invalid_count,
                    "critical": result.time_summary.critical_count,
                    "high": result.time_summary.high_count,
                    "medium": result.time_summary.medium_count,
                    "low": result.time_summary.low_count,
                }

            # 建议处理措施
            data.recommendations = result.get_summary_report().get("recommendations", [])

        # 处理 SummaryReport
        elif isinstance(result, SummaryReport):
            data.total_specimens = result.total_specimens
            data.total_issues = result.total_issues
            data.critical_count = result.by_severity.critical
            data.high_count = result.by_severity.high
            data.medium_count = result.by_severity.medium
            data.low_count = result.by_severity.low

            # 转换问题列表
            data.issues = [r.to_dict() for r in result.results]

            # 建议处理措施
            data.recommendations = self._generate_recommendations_from_summary(result)

        return data

    def _generate_recommendations_from_summary(
        self,
        report: SummaryReport,
    ) -> List[str]:
        """从 SummaryReport 生成建议。

        Args:
            report: 汇总报告

        Returns:
            建议列表
        """
        recommendations = []

        if report.by_severity.critical > 0:
            recommendations.append(f"发现 {report.by_severity.critical} 个严重问题，需立即核查处理")

        if report.by_severity.high > 0:
            recommendations.append(f"发现 {report.by_severity.high} 个高风险问题，建议优先核查")

        if report.by_severity.medium > 0:
            recommendations.append(f"发现 {report.by_severity.medium} 个中风险问题，建议核查")

        if not recommendations:
            recommendations.append("标本数据一致性良好，建议定期复查")

        return recommendations

    def load_template(self, template_name: str) -> Template:
        """加载报告模板。

        Args:
            template_name: 模板名称（如 report_template.html）

        Returns:
            Jinja2 模板对象
        """
        try:
            return self.env.get_template(template_name)
        except Exception:
            # 使用内置模板
            if template_name.endswith(".html"):
                return self.env.from_string(getattr(self, "_html_template", ""))
            elif template_name.endswith(".md"):
                return self.env.from_string(getattr(self, "_md_template", ""))
            else:
                raise ValueError(f"不支持的模板格式: {template_name}")

    def render_report(
        self,
        data: ReportData,
        template_name: str = "report_template.html",
    ) -> str:
        """渲染报告。

        Args:
            data: 报告数据
            template_name: 模板名称

        Returns:
            渲染后的报告内容
        """
        template = self.load_template(template_name)
        return template.render(**data.to_dict())

    def generate_html_report(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Optional[Union[str, Path]] = None,
        title: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """生成 HTML 格式报告。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            title: 报告标题
            metadata: 元数据

        Returns:
            HTML 报告内容
        """
        data = self.prepare_report_data(result, title, metadata)
        html_content = self.render_report(data, "report_template.html")

        # 写入文件
        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(html_content, encoding="utf-8")

        return html_content

    def generate_markdown_report(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Optional[Union[str, Path]] = None,
        title: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """生成 Markdown 格式报告。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            title: 报告标题
            metadata: 元数据

        Returns:
            Markdown 报告内容
        """
        data = self.prepare_report_data(result, title, metadata)
        md_content = self.render_report(data, "report_template.md")

        # 写入文件
        if output_path:
            output_path = Path(output_path)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(md_content, encoding="utf-8")

        return md_content

    def generate_report(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        format: str = "html",
        output_path: Optional[Union[str, Path]] = None,
        title: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """生成报告。

        Args:
            result: 检测结果
            format: 报告格式（html 或 md）
            output_path: 输出文件路径
            title: 报告标题
            metadata: 元数据

        Returns:
            报告内容
        """
        if format.lower() in ("html", "htm"):
            return self.generate_html_report(result, output_path, title, metadata)
        elif format.lower() in ("md", "markdown"):
            return self.generate_markdown_report(result, output_path, title, metadata)
        else:
            raise ValueError(f"不支持的报告格式: {format}")

    def generate_summary_text(
        self,
        result: Union[ConsistencyResult, SummaryReport],
    ) -> str:
        """生成摘要文本。

        Args:
            result: 检测结果

        Returns:
            摘要文本
        """
        if isinstance(result, ConsistencyResult):
            lines = [
                f"标本总数: {result.total_specimens}",
                f"问题总数: {result.total_issues}",
                "",
                "按严重程度统计:",
                f"  严重: {result.critical_count}",
                f"  高风险: {result.high_count}",
                f"  中风险: {result.medium_count}",
                f"  低风险: {result.low_count}",
                "",
                "按检测阶段统计:",
            ]

            for phase in DetectionPhase:
                count = len(result.get_issues_by_phase(phase))
                lines.append(f"  {phase.value}: {count}")

            if result.execution_time_ms > 0:
                lines.extend(
                    [
                        "",
                        f"执行耗时: {result.execution_time_ms} ms",
                    ]
                )

            return "\n".join(lines)

        elif isinstance(result, SummaryReport):
            return result.get_summary_text()

        else:
            return ""

    def get_issue_summary_by_severity(
        self,
        result: Union[ConsistencyResult, SummaryReport],
    ) -> Dict[str, int]:
        """获取按严重程度统计的问题摘要。

        Args:
            result: 检测结果

        Returns:
            统计字典
        """
        if isinstance(result, ConsistencyResult):
            return {
                "critical": result.critical_count,
                "high": result.high_count,
                "medium": result.medium_count,
                "low": result.low_count,
            }
        elif isinstance(result, SummaryReport):
            return result.by_severity.to_dict()
        else:
            return {}

    def get_top_issues(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        n: int = 10,
    ) -> List[Dict[str, Any]]:
        """获取最严重的 N 个问题。

        Args:
            result: 检测结果
            n: 问题数量

        Returns:
            问题列表
        """
        if isinstance(result, ConsistencyResult):
            severity_order = {
                ConsistencySeverity.CRITICAL: 0,
                ConsistencySeverity.HIGH: 1,
                ConsistencySeverity.MEDIUM: 2,
                ConsistencySeverity.LOW: 3,
                ConsistencySeverity.NONE: 4,
            }

            sorted_issues = sorted(
                result.issues,
                key=lambda i: (severity_order.get(i.severity, 5), i.detected_time),
            )

            return [issue.to_dict() for issue in sorted_issues[:n]]

        elif isinstance(result, SummaryReport):
            return [r.to_dict() for r in result.get_top_issues(n)]

        else:
            return []
