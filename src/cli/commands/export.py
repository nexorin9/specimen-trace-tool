# -*- coding: utf-8 -*-
"""CLI export 子命令。

导出检测结果为多种格式：JSON、CSV、Excel。
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import click

from ...engine.consistency_engine import ConsistencyResult
from ...models.result import SummaryReport
from ...reporters import ExportFormat, ExportOptions, ExportResult, ReportExporter


def _load_detection_result(
    input_path: str,
) -> Union[ConsistencyResult, SummaryReport, Dict[str, Any]]:
    """加载检测结果文件。

    Args:
        input_path: 输入文件路径（JSON 格式）

    Returns:
        检测结果对象或原始字典

    Raises:
        click.ClickException: 文件不存在或格式无效
    """
    path = Path(input_path)

    if not path.exists():
        raise click.ClickException(f"输入文件不存在: {input_path}")

    if path.suffix.lower() != ".json":
        raise click.ClickException(f"仅支持 JSON 格式的检测结果文件: {path.suffix}")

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


def _get_export_format(format_str: str) -> ExportFormat:
    """获取导出格式枚举值。

    Args:
        format_str: 格式字符串

    Returns:
        ExportFormat 枚举值

    Raises:
        click.ClickException: 不支持的格式
    """
    format_map = {
        "json": ExportFormat.JSON,
        "csv": ExportFormat.CSV,
        "excel": ExportFormat.EXCEL,
        "xlsx": ExportFormat.EXCEL,
    }

    format_lower = format_str.lower()
    if format_lower not in format_map:
        raise click.ClickException(f"不支持的导出格式: {format_str}。支持的格式: json, csv, excel")

    return format_map[format_lower]


def _get_output_filename(
    input_path: str,
    export_format: ExportFormat,
    output_file: Optional[str],
) -> Path:
    """获取输出文件路径。

    Args:
        input_path: 输入文件路径
        export_format: 导出格式
        output_file: 用户指定的输出文件

    Returns:
        输出文件路径
    """
    if output_file:
        return Path(output_file)

    # 根据格式生成默认文件名
    input_name = Path(input_path).stem
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    extensions = {
        ExportFormat.JSON: "json",
        ExportFormat.CSV: "csv",
        ExportFormat.EXCEL: "xlsx",
    }

    ext = extensions.get(export_format, export_format.value)
    return Path("data/exported") / f"{input_name}_{timestamp}.{ext}"


def _export_result(
    result: Union[ConsistencyResult, SummaryReport, Dict[str, Any]],
    export_format: ExportFormat,
    output_path: Path,
    include_summary: bool,
    verbose: bool,
) -> ExportResult:
    """执行导出操作。

    Args:
        result: 检测结果
        export_format: 导出格式
        output_path: 输出文件路径
        include_summary: 是否包含摘要
        verbose: 是否详细输出

    Returns:
        导出结果
    """
    # 确保输出目录存在
    output_path.parent.mkdir(parents=True, exist_ok=True)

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

    # 创建导出选项
    options = ExportOptions(
        include_summary=include_summary,
        include_details=True,
        include_recommendations=True,
    )

    # 创建导出器
    exporter = ReportExporter(
        output_dir=str(output_path.parent),
        options=options,
    )

    if verbose:
        click.echo(f"  导出格式: {export_format.value}")
        click.echo(f"  输出路径: {output_path}")
        if isinstance(result_obj, ConsistencyResult):
            click.echo(f"  标本数: {result_obj.total_specimens}")
            click.echo(f"  问题数: {result_obj.total_issues}")
        elif isinstance(result_obj, SummaryReport):
            click.echo(f"  标本数: {result_obj.total_specimens}")
            click.echo(f"  问题数: {result_obj.total_issues}")

    # 执行导出
    export_result = exporter.export(result_obj, export_format, output_path, options)

    return export_result


def _display_export_summary(
    result: Union[ConsistencyResult, SummaryReport, Dict[str, Any]],
    export_result: ExportResult,
) -> None:
    """显示导出摘要。

    Args:
        result: 检测结果
        export_result: 导出结果
    """
    click.echo("\n" + "=" * 60)
    click.echo("导出完成")
    click.echo("=" * 60)

    # 显示统计信息
    if isinstance(result, ConsistencyResult):
        click.echo(f"标本总数: {result.total_specimens}")
        click.echo(f"问题总数: {result.total_issues}")
    elif isinstance(result, SummaryReport):
        click.echo(f"标本总数: {result.total_specimens}")
        click.echo(f"问题总数: {result.total_issues}")
    elif isinstance(result, dict):
        click.echo(f"标本总数: {result.get('total_specimens', 0)}")
        click.echo(f"问题总数: {result.get('total_issues', 0)}")

    # 显示导出结果
    if export_result.success:
        click.echo(f"\n导出格式: {export_result.format.value}")
        click.echo(f"输出文件: {export_result.output_path}")
        if export_result.file_size > 0:
            size_kb = export_result.file_size / 1024
            click.echo(f"文件大小: {size_kb:.2f} KB")
        click.echo(f"导出时间: {export_result.export_time.strftime('%Y-%m-%d %H:%M:%S')}")
    else:
        click.echo(f"\n导出失败: {export_result.error_message}")

    click.echo("=" * 60)


def execute_export(
    input_path: str,
    export_format: str,
    output_file: Optional[str],
    include_summary: bool,
    verbose: bool,
) -> int:
    """执行数据导出。

    Args:
        input_path: 输入文件路径
        export_format: 导出格式
        output_file: 输出文件路径
        include_summary: 是否包含摘要
        verbose: 是否详细输出

    Returns:
        退出码（0=成功，1=失败）
    """
    try:
        # 加载检测结果
        if verbose:
            click.echo(f"加载检测结果: {input_path}")

        result = _load_detection_result(input_path)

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

        # 解析导出格式
        format_enum = _get_export_format(export_format)

        # 获取输出文件路径
        output_path = _get_output_filename(input_path, format_enum, output_file)

        # 执行导出
        click.echo(f"\n导出数据为 {export_format.upper()} 格式...")

        export_result = _export_result(
            result,
            format_enum,
            output_path,
            include_summary,
            verbose,
        )

        # 显示摘要
        _display_export_summary(result, export_result)

        # 返回退出码
        if export_result.success:
            return 0
        else:
            raise click.ClickException(f"导出失败: {export_result.error_message}")

    except click.ClickException:
        raise
    except Exception as e:
        raise click.ClickException(f"导出失败: {e}")


def create_export_command() -> click.Command:
    """创建 export 子命令。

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
        help="检测结果文件路径（JSON 格式）",
    )
    @click.option(
        "--format",
        "-f",
        "export_format",
        type=click.Choice(["json", "csv", "excel"]),
        default="csv",
        help="导出格式（json/csv/excel）",
    )
    @click.option(
        "--output",
        "-o",
        "output_file",
        type=click.Path(dir_okay=False),
        default=None,
        help="输出文件路径",
    )
    @click.option(
        "--include-summary",
        is_flag=True,
        default=True,
        help="包含摘要信息",
    )
    @click.pass_context
    def export(
        ctx: click.Context,
        input_path: str,
        export_format: str,
        output_file: Optional[str],
        include_summary: bool,
    ) -> None:
        """导出检测结果。

        将检测结果导出为指定格式，便于数据分析和报告生成。

        \b
        示例:
        # 导出为 CSV
        specimen-trace export -i results.json -f csv

        # 导出为 Excel
        specimen-trace export -i results.json -f excel -o report.xlsx

        # 导出为 JSON（包含摘要）
        specimen-trace export -i results.json -f json --include-summary
        """
        verbose = ctx.obj.get("verbose", False)

        exit_code = execute_export(
            input_path=input_path,
            export_format=export_format,
            output_file=output_file,
            include_summary=include_summary,
            verbose=verbose,
        )

        ctx.exit(exit_code)

    return export
