# -*- coding: utf-8 -*-
"""CLI report 子命令。

生成差异报告，支持 HTML、Markdown、Excel、JSON 格式。
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import click

from ...engine.consistency_engine import ConsistencyResult
from ...models.result import SummaryReport
from ...reporters import ExportFormat, ExportOptions, ReportExporter, ReportGenerator, Visualizer


def _load_analysis_result(
    input_path: str,
) -> Union[ConsistencyResult, SummaryReport, Dict[str, Any]]:
    """加载分析结果文件。

    Args:
        input_path: 输入文件路径（JSON 格式）

    Returns:
        分析结果对象或原始字典

    Raises:
        click.ClickException: 文件不存在或格式无效
    """
    path = Path(input_path)

    if not path.exists():
        raise click.ClickException(f"输入文件不存在: {input_path}")

    if path.suffix.lower() != ".json":
        raise click.ClickException(f"仅支持 JSON 格式的分析结果文件: {path.suffix}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise click.ClickException(f"JSON 文件解析失败: {e}")

    # 尝试识别结果类型并转换
    if _is_consistency_result(data):
        return _dict_to_consistency_result(data)
    elif _is_summary_report(data):
        return _dict_to_summary_report(data)
    else:
        # 返回原始字典，后续处理时直接使用
        return data


def _is_consistency_result(data: Dict[str, Any]) -> bool:
    """判断是否为 ConsistencyResult 格式。

    Args:
        data: 字典数据

    Returns:
        是否为 ConsistencyResult 格式
    """
    # ConsistencyResult 的特征字段
    required_fields = {"total_specimens", "total_issues", "issues"}
    return required_fields.issubset(data.keys())


def _is_summary_report(data: Dict[str, Any]) -> bool:
    """判断是否为 SummaryReport 格式。

    Args:
        data: 字典数据

    Returns:
        是否为 SummaryReport 格式
    """
    # SummaryReport 的特征字段
    required_fields = {"total_specimens", "total_issues", "by_severity", "results"}
    return required_fields.issubset(data.keys())


def _dict_to_consistency_result(data: Dict[str, Any]) -> ConsistencyResult:
    """将字典转换为 ConsistencyResult 对象。

    Args:
        data: 字典数据

    Returns:
        ConsistencyResult 对象
    """
    from ...engine.consistency_engine import ConsistencyIssue, ConsistencySeverity, DetectionPhase

    result = ConsistencyResult(
        total_specimens=data.get("total_specimens", 0),
        total_issues=data.get("total_issues", 0),
    )

    # 设置统计字段
    result.critical_count = data.get("critical_count", 0)
    result.high_count = data.get("high_count", 0)
    result.medium_count = data.get("medium_count", 0)
    result.low_count = data.get("low_count", 0)
    result.execution_time_ms = data.get("execution_time_ms", 0)

    # 转换问题列表
    for issue_data in data.get("issues", []):
        issue = ConsistencyIssue(
            issue_id=issue_data.get("issue_id", ""),
            specimen_id=issue_data.get("specimen_id", ""),
            issue_type=issue_data.get("issue_type", ""),
            severity=ConsistencySeverity(issue_data.get("severity", "medium")),
            phase=DetectionPhase(issue_data.get("phase", "summary")),
            description=issue_data.get("description", ""),
            source_systems=issue_data.get("source_systems", []),
            details=issue_data.get("details", {}),
            recommendations=issue_data.get("recommendations", []),
        )
        result.issues.append(issue)

    return result


def _dict_to_summary_report(data: Dict[str, Any]) -> SummaryReport:
    """将字典转换为 SummaryReport 对象。

    Args:
        data: 字典数据

    Returns:
        SummaryReport 对象
    """
    from ...models.result import DetectionResult, RuleType, RuleTypeStats, Severity, SeverityStats

    # 转换 SeverityStats
    severity_data = data.get("by_severity", {})
    by_severity = SeverityStats(
        critical=severity_data.get("critical", 0),
        high=severity_data.get("high", 0),
        medium=severity_data.get("medium", 0),
        low=severity_data.get("low", 0),
        none=severity_data.get("none", 0),
    )

    # 转换 RuleTypeStats
    rule_type_data = data.get("by_rule_type", {})
    by_rule_type = RuleTypeStats(
        existence=rule_type_data.get("existence", 0),
        status=rule_type_data.get("status", 0),
        time=rule_type_data.get("time", 0),
        cross_system=rule_type_data.get("cross_system", 0),
        project=rule_type_data.get("project", 0),
    )

    # 转换 DetectionResult 列表
    results = []
    for r_data in data.get("results", []):
        try:
            rule_type = RuleType(r_data.get("rule_type", "existence"))
        except ValueError:
            rule_type = RuleType.EXISTENCE

        try:
            severity = Severity(r_data.get("severity", "medium"))
        except ValueError:
            severity = Severity.MEDIUM

        detection_result = DetectionResult(
            rule_name=r_data.get("rule_name", ""),
            rule_type=rule_type,
            specimen_id=r_data.get("specimen_id", ""),
            severity=severity,
            description=r_data.get("description", ""),
            details=r_data.get("details", {}),
            source_systems=(
                r_data.get("source_systems", [])
                if isinstance(r_data.get("source_systems"), list)
                else [r_data.get("source_systems", "")]
            ),
            recommendations=r_data.get("recommendations", []),
        )
        results.append(detection_result)

    return SummaryReport(
        total_specimens=data.get("total_specimens", 0),
        total_issues=data.get("total_issues", 0),
        by_severity=by_severity,
        by_rule_type=by_rule_type,
        results=results,
        execution_time_ms=data.get("execution_time_ms", 0),
        metadata=data.get("metadata", {}),
    )


def _generate_report(
    result: Union[ConsistencyResult, SummaryReport, Dict[str, Any]],
    report_format: str,
    output_dir: str,
    template_path: Optional[str],
    generate_charts: bool,
    verbose: bool,
) -> List[str]:
    """生成报告。

    Args:
        result: 分析结果
        report_format: 报告格式
        output_dir: 输出目录
        template_path: 模板路径
        generate_charts: 是否生成图表
        verbose: 是否详细输出

    Returns:
        生成的文件路径列表
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    generated_files = []

    # 转换结果对象
    if isinstance(result, dict):
        # 尝试转换字典为对象
        if _is_consistency_result(result):
            result_obj = _dict_to_consistency_result(result)
        elif _is_summary_report(result):
            result_obj = _dict_to_summary_report(result)
        else:
            # 直接使用字典创建 SummaryReport
            result_obj = _create_summary_from_dict(result)
    else:
        result_obj = result

    # 生成报告
    if report_format in ("html", "htm"):
        generator = ReportGenerator(
            template_dir=template_path,
            output_dir=output_dir,
        )
        output_file = output_path / "report.html"
        generator.generate_html_report(result_obj, output_file)
        generated_files.append(str(output_file))

        if verbose:
            click.echo(f"  HTML 报告: {output_file}")

    elif report_format in ("markdown", "md"):
        generator = ReportGenerator(output_dir=output_dir)
        output_file = output_path / "report.md"
        generator.generate_markdown_report(result_obj, output_file)
        generated_files.append(str(output_file))

        if verbose:
            click.echo(f"  Markdown 报告: {output_file}")

    elif report_format == "excel":
        exporter = ReportExporter(output_dir=output_dir)
        output_file = output_path / "report.xlsx"
        export_result = exporter.export_to_excel(result_obj, output_file)
        if export_result.success:
            generated_files.append(str(output_file))
            if verbose:
                click.echo(f"  Excel 报告: {output_file}")
        else:
            raise click.ClickException(f"Excel 导出失败: {export_result.error_message}")

    elif report_format == "json":
        exporter = ReportExporter(output_dir=output_dir)
        output_file = output_path / "report.json"
        export_result = exporter.export_to_json(result_obj, output_file)
        if export_result.success:
            generated_files.append(str(output_file))
            if verbose:
                click.echo(f"  JSON 报告: {output_file}")
        else:
            raise click.ClickException(f"JSON 导出失败: {export_result.error_message}")

    # 生成可视化图表
    if generate_charts:
        try:
            charts_dir = output_path / "charts"
            charts_dir.mkdir(parents=True, exist_ok=True)

            visualizer = Visualizer(output_dir=str(charts_dir))

            # 生成综合概览仪表盘
            if isinstance(result_obj, (ConsistencyResult, SummaryReport)):
                dashboard_path = visualizer.generate_summary_dashboard(result_obj)
                generated_files.append(dashboard_path)
                if verbose:
                    click.echo(f"  可视化仪表盘: {dashboard_path}")

                # 生成所有图表
                chart_results = visualizer.generate_all_charts(result_obj)
                for chart_result in chart_results:
                    if chart_result.output_path:
                        generated_files.append(chart_result.output_path)
                        if verbose:
                            click.echo(f"  图表: {chart_result.output_path}")

        except Exception as e:
            click.echo(f"  警告: 图表生成失败 - {e}", err=True)

    return generated_files


def _create_summary_from_dict(data: Dict[str, Any]) -> SummaryReport:
    """从字典创建 SummaryReport。

    Args:
        data: 字典数据

    Returns:
        SummaryReport 对象
    """
    from ...models.result import DetectionResult, RuleType, RuleTypeStats, Severity, SeverityStats

    # 提取统计信息
    critical_count = data.get("critical_count", 0)
    high_count = data.get("high_count", 0)
    medium_count = data.get("medium_count", 0)
    low_count = data.get("low_count", 0)

    by_severity = SeverityStats(
        critical=critical_count,
        high=high_count,
        medium=medium_count,
        low=low_count,
        none=0,
    )

    by_rule_type = RuleTypeStats(
        existence=data.get("existence_count", 0),
        status=data.get("status_count", 0),
        time=data.get("time_count", 0),
        cross_system=data.get("cross_system_count", 0),
        project=data.get("project_count", 0),
    )

    # 转换问题列表
    results = []
    issues = data.get("issues", [])
    for idx, issue in enumerate(issues, 1):
        try:
            severity = Severity(issue.get("severity", "medium"))
        except ValueError:
            severity = Severity.MEDIUM

        detection_result = DetectionResult(
            rule_name=issue.get("issue_type", f"issue_{idx}"),
            rule_type=RuleType.EXISTENCE,
            specimen_id=issue.get("specimen_id", ""),
            severity=severity,
            description=issue.get("description", ""),
            details=issue.get("details", {}),
            source_systems=issue.get("source_systems", []),
            recommendations=issue.get("recommendations", []),
        )
        results.append(detection_result)

    return SummaryReport(
        total_specimens=data.get("total_specimens", 0),
        total_issues=data.get("total_issues", len(issues)),
        by_severity=by_severity,
        by_rule_type=by_rule_type,
        results=results,
        execution_time_ms=data.get("execution_time_ms", 0),
        metadata=data.get("metadata", {}),
    )


def _display_report_summary(
    result: Union[ConsistencyResult, SummaryReport, Dict[str, Any]],
    generated_files: List[str],
) -> None:
    """显示报告摘要。

    Args:
        result: 分析结果
        generated_files: 生成的文件列表
    """
    click.echo("\n" + "=" * 60)
    click.echo("报告生成完成")
    click.echo("=" * 60)

    # 显示统计信息
    if isinstance(result, ConsistencyResult):
        click.echo(f"标本总数: {result.total_specimens}")
        click.echo(f"问题总数: {result.total_issues}")
        click.echo(f"  严重: {result.critical_count}")
        click.echo(f"  高风险: {result.high_count}")
        click.echo(f"  中风险: {result.medium_count}")
        click.echo(f"  低风险: {result.low_count}")
    elif isinstance(result, SummaryReport):
        click.echo(f"标本总数: {result.total_specimens}")
        click.echo(f"问题总数: {result.total_issues}")
        click.echo(f"  严重: {result.by_severity.critical}")
        click.echo(f"  高风险: {result.by_severity.high}")
        click.echo(f"  中风险: {result.by_severity.medium}")
        click.echo(f"  低风险: {result.by_severity.low}")
    elif isinstance(result, dict):
        click.echo(f"标本总数: {result.get('total_specimens', 0)}")
        click.echo(f"问题总数: {result.get('total_issues', 0)}")
        click.echo(f"  严重: {result.get('critical_count', 0)}")
        click.echo(f"  高风险: {result.get('high_count', 0)}")
        click.echo(f"  中风险: {result.get('medium_count', 0)}")
        click.echo(f"  低风险: {result.get('low_count', 0)}")

    # 显示生成的文件
    click.echo("\n生成的文件:")
    for file_path in generated_files:
        click.echo(f"  - {file_path}")

    click.echo("=" * 60)


def execute_report(
    input_path: str,
    report_format: str,
    output_dir: str,
    template_path: Optional[str],
    generate_charts: bool,
    verbose: bool,
) -> int:
    """执行报告生成。

    Args:
        input_path: 输入文件路径
        report_format: 报告格式
        output_dir: 输出目录
        template_path: 模板路径
        generate_charts: 是否生成图表
        verbose: 是否详细输出

    Returns:
        退出码（0=成功，1=失败）
    """
    try:
        # 加载分析结果
        if verbose:
            click.echo(f"加载分析结果: {input_path}")

        result = _load_analysis_result(input_path)

        if verbose:
            if isinstance(result, ConsistencyResult):
                click.echo(f"  类型: ConsistencyResult")
                click.echo(f"  标本数: {result.total_specimens}")
                click.echo(f"  问题数: {result.total_issues}")
            elif isinstance(result, SummaryReport):
                click.echo(f"  类型: SummaryReport")
                click.echo(f"  标本数: {result.total_specimens}")
                click.echo(f"  问题数: {result.total_issues}")
            else:
                click.echo(f"  类型: dict")
                click.echo(f"  标本数: {result.get('total_specimens', 0)}")
                click.echo(f"  问题数: {result.get('total_issues', 0)}")

        # 生成报告
        click.echo(f"\n生成 {report_format.upper()} 格式报告...")

        generated_files = _generate_report(
            result,
            report_format,
            output_dir,
            template_path,
            generate_charts,
            verbose,
        )

        # 显示摘要
        _display_report_summary(result, generated_files)

        return 0

    except click.ClickException:
        raise
    except Exception as e:
        raise click.ClickException(f"报告生成失败: {e}")


def create_report_command() -> click.Command:
    """创建 report 子命令。

    Returns:
        Click 命令对象
    """

    @click.command()
    @click.option(
        "--input",
        "-i",
        "input_path",
        type=click.Path(exists=True),
        required=True,
        help="分析结果文件路径（JSON 格式）",
    )
    @click.option(
        "--format",
        "-f",
        "report_format",
        type=click.Choice(["html", "markdown", "md", "excel", "json"]),
        default="html",
        help="报告格式（html/markdown/excel/json）",
    )
    @click.option(
        "--output",
        "-o",
        "output_dir",
        type=click.Path(file_okay=False),
        default="data/reports",
        help="输出目录",
    )
    @click.option(
        "--template",
        "-t",
        "template_path",
        type=click.Path(exists=True, dir_okay=False),
        default=None,
        help="自定义模板路径",
    )
    @click.option(
        "--charts/--no-charts",
        "generate_charts",
        default=True,
        help="生成可视化图表",
    )
    @click.pass_context
    def report(
        ctx: click.Context,
        input_path: str,
        report_format: str,
        output_dir: str,
        template_path: Optional[str],
        generate_charts: bool,
    ) -> None:
        """生成差异报告。

        根据分析结果生成可视化差异报告，支持多种格式。

        \b
        示例:
        # 生成 HTML 报告
        specimen-trace report -i results.json -f html

        # 生成 Markdown 报告
        specimen-trace report -i results.json -f markdown

        # 生成 Excel 报告
        specimen-trace report -i results.json -f excel -o ./reports

        # 不生成图表
        specimen-trace report -i results.json --no-charts
        """
        verbose = ctx.obj.get("verbose", False)

        exit_code = execute_report(
            input_path=input_path,
            report_format=report_format,
            output_dir=output_dir,
            template_path=template_path,
            generate_charts=generate_charts,
            verbose=verbose,
        )

        ctx.exit(exit_code)

    return report
