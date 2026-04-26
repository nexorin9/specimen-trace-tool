# -*- coding: utf-8 -*-
"""报告导出器。

支持将检测结果导出为多种格式：HTML、Markdown、Excel、JSON。
"""

import csv
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from ..engine.consistency_engine import (
    ConsistencyIssue,
    ConsistencyResult,
    ConsistencySeverity,
    DetectionPhase,
)
from ..models.result import DetectionResult, Severity, SummaryReport


class ExportFormat(str, Enum):
    """导出格式枚举。"""

    HTML = "html"
    MARKDOWN = "md"
    EXCEL = "xlsx"
    JSON = "json"
    CSV = "csv"


@dataclass
class ExportResult:
    """导出结果。

    Attributes:
        format: 导出格式
        output_path: 输出文件路径
        success: 是否成功
        file_size: 文件大小（字节）
        error_message: 错误信息
        export_time: 导出时间
    """

    format: ExportFormat
    output_path: str
    success: bool = True
    file_size: int = 0
    error_message: str = ""
    export_time: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """将导出结果转换为字典。

        Returns:
            包含导出结果的字典
        """
        return {
            "format": self.format.value,
            "output_path": self.output_path,
            "success": self.success,
            "file_size": self.file_size,
            "error_message": self.error_message,
            "export_time": self.export_time.isoformat(),
        }


@dataclass
class ExportOptions:
    """导出选项。

    Attributes:
        include_summary: 是否包含摘要
        include_details: 是否包含详细信息
        include_recommendations: 是否包含建议
        max_issues: 最大问题数量（0 表示无限制）
        sheet_name: Excel 工作表名称
        title: 报告标题
    """

    include_summary: bool = True
    include_details: bool = True
    include_recommendations: bool = True
    max_issues: int = 0
    sheet_name: str = "检测结果"
    title: str = "标本一致性检测报告"


class ReportExporter:
    """报告导出器。

    支持将检测结果导出为多种格式。

    Attributes:
        output_dir: 输出目录
        options: 导出选项
    """

    def __init__(
        self,
        output_dir: Optional[Union[str, Path]] = None,
        options: Optional[ExportOptions] = None,
    ):
        """初始化报告导出器。

        Args:
            output_dir: 输出目录，默认为 reports/
            options: 导出选项
        """
        self.output_dir = Path(output_dir or "reports")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.options = options or ExportOptions()

    def export(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        format: Union[ExportFormat, str],
        output_path: Optional[Union[str, Path]] = None,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """导出检测结果。

        Args:
            result: 检测结果
            format: 导出格式
            output_path: 输出文件路径
            options: 导出选项

        Returns:
            导出结果
        """
        # 解析格式
        parsed_format: ExportFormat
        if isinstance(format, str):
            try:
                parsed_format = ExportFormat(format.lower())
            except ValueError as e:
                return ExportResult(
                    format=ExportFormat.HTML,
                    output_path=str(output_path) if output_path else "",
                    success=False,
                    error_message=f"不支持的导出格式: {format}",
                )
        else:
            parsed_format = format

        # 使用传入选项或默认选项
        opts = options or self.options

        # 生成默认输出路径
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            ext = self._get_extension(parsed_format)
            output_path = self.output_dir / f"report_{timestamp}.{ext}"
        else:
            output_path = Path(output_path)

        try:
            # 根据格式调用对应的导出方法
            if parsed_format == ExportFormat.HTML:
                self._export_html(result, output_path, opts)
            elif parsed_format == ExportFormat.MARKDOWN:
                self._export_markdown(result, output_path, opts)
            elif parsed_format == ExportFormat.EXCEL:
                self._export_excel(result, output_path, opts)
            elif parsed_format == ExportFormat.JSON:
                self._export_json(result, output_path, opts)
            elif parsed_format == ExportFormat.CSV:
                self._export_csv(result, output_path, opts)
            else:
                raise ValueError(f"不支持的导出格式: {parsed_format}")

            # 获取文件大小
            file_size = output_path.stat().st_size if output_path.exists() else 0

            return ExportResult(
                format=parsed_format,
                output_path=str(output_path),
                success=True,
                file_size=file_size,
            )

        except Exception as e:
            return ExportResult(
                format=parsed_format,
                output_path=str(output_path),
                success=False,
                error_message=str(e),
            )

    def export_all(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_dir: Optional[Union[str, Path]] = None,
        formats: Optional[List[Union[ExportFormat, str]]] = None,
        options: Optional[ExportOptions] = None,
    ) -> List[ExportResult]:
        """导出为所有格式。

        Args:
            result: 检测结果
            output_dir: 输出目录
            formats: 导出格式列表，默认为所有格式
            options: 导出选项

        Returns:
            导出结果列表
        """
        if formats is None:
            formats = list(ExportFormat)

        if output_dir:
            original_dir = self.output_dir
            self.output_dir = Path(output_dir)
            self.output_dir.mkdir(parents=True, exist_ok=True)

        results = []
        for fmt in formats:
            export_result = self.export(result, fmt, options=options)
            results.append(export_result)

        if output_dir:
            self.output_dir = original_dir

        return results

    def _get_extension(self, format: ExportFormat) -> str:
        """获取文件扩展名。

        Args:
            format: 导出格式

        Returns:
            文件扩展名
        """
        extensions = {
            ExportFormat.HTML: "html",
            ExportFormat.MARKDOWN: "md",
            ExportFormat.EXCEL: "xlsx",
            ExportFormat.JSON: "json",
            ExportFormat.CSV: "csv",
        }
        return extensions.get(format, format.value)

    def _export_html(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Path,
        options: ExportOptions,
    ) -> None:
        """导出为 HTML 格式。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            options: 导出选项
        """
        html_content = self._generate_html_content(result, options)
        output_path.write_text(html_content, encoding="utf-8")

    def _generate_html_content(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        options: ExportOptions,
    ) -> str:
        """生成 HTML 内容。

        Args:
            result: 检测结果
            options: 导出选项

        Returns:
            HTML 内容
        """
        # 提取数据
        data = self._extract_data(result, options)

        # 生成 HTML
        lines = [
            "<!DOCTYPE html>",
            '<html lang="zh-CN">',
            "<head>",
            '    <meta charset="UTF-8">',
            '    <meta name="viewport" content="width=device-width, initial-scale=1.0">',
            f"    <title>{options.title}</title>",
            "    <style>",
            "        * { margin: 0; padding: 0; box-sizing: border-box; }",
            '        body { font-family: "Microsoft YaHei", "SimHei", Arial, sans-serif; background-color: #f5f5f5; color: #333; line-height: 1.6; }',
            "        .container { max-width: 1200px; margin: 0 auto; padding: 20px; }",
            "        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 10px; margin-bottom: 20px; }",
            "        .header h1 { font-size: 28px; margin-bottom: 10px; }",
            "        .header .time { font-size: 14px; opacity: 0.8; }",
            "        .summary { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }",
            "        .summary-card { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }",
            "        .summary-card h3 { font-size: 14px; color: #666; margin-bottom: 10px; }",
            "        .summary-card .value { font-size: 32px; font-weight: bold; }",
            "        .summary-card.total .value { color: #333; }",
            "        .summary-card.critical .value { color: #dc3545; }",
            "        .summary-card.high .value { color: #fd7e14; }",
            "        .summary-card.medium .value { color: #ffc107; }",
            "        .summary-card.low .value { color: #28a745; }",
            "        .section { background: white; padding: 20px; border-radius: 10px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); margin-bottom: 20px; }",
            "        .section h2 { font-size: 20px; margin-bottom: 15px; padding-bottom: 10px; border-bottom: 2px solid #eee; }",
            "        .severity-badge { display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: bold; }",
            "        .severity-critical { background: #dc3545; color: white; }",
            "        .severity-high { background: #fd7e14; color: white; }",
            "        .severity-medium { background: #ffc107; color: #333; }",
            "        .severity-low { background: #28a745; color: white; }",
            "        .issue-table { width: 100%; border-collapse: collapse; }",
            "        .issue-table th, .issue-table td { padding: 12px; text-align: left; border-bottom: 1px solid #eee; }",
            "        .issue-table th { background: #f8f9fa; font-weight: bold; }",
            "        .issue-table tr:hover { background: #f8f9fa; }",
            "        .recommendations { list-style: none; }",
            "        .recommendations li { padding: 10px 15px; margin-bottom: 8px; background: #f8f9fa; border-radius: 5px; border-left: 4px solid #667eea; }",
            "        .footer { text-align: center; padding: 20px; color: #666; font-size: 12px; }",
            "    </style>",
            "</head>",
            "<body>",
            '    <div class="container">',
            f'        <div class="header">',
            f"            <h1>{options.title}</h1>",
            f'            <div class="time">生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</div>',
            "        </div>",
        ]

        # 添加摘要卡片
        if options.include_summary:
            lines.extend(
                [
                    '        <div class="summary">',
                    f'            <div class="summary-card total">',
                    f"                <h3>标本总数</h3>",
                    f'                <div class="value">{data["total_specimens"]}</div>',
                    "            </div>",
                    f'            <div class="summary-card critical">',
                    f"                <h3>严重问题</h3>",
                    f'                <div class="value">{data["critical_count"]}</div>',
                    "            </div>",
                    f'            <div class="summary-card high">',
                    f"                <h3>高风险问题</h3>",
                    f'                <div class="value">{data["high_count"]}</div>',
                    "            </div>",
                    f'            <div class="summary-card medium">',
                    f"                <h3>中风险问题</h3>",
                    f'                <div class="value">{data["medium_count"]}</div>',
                    "            </div>",
                    f'            <div class="summary-card low">',
                    f"                <h3>低风险问题</h3>",
                    f'                <div class="value">{data["low_count"]}</div>',
                    "            </div>",
                    "        </div>",
                ]
            )

        # 添加问题列表
        if data["issues"] and options.include_details:
            lines.extend(
                [
                    '        <div class="section">',
                    "            <h2>问题列表</h2>",
                    '            <table class="issue-table">',
                    "                <thead>",
                    "                    <tr>",
                    "                        <th>编号</th>",
                    "                        <th>标本编号</th>",
                    "                        <th>问题类型</th>",
                    "                        <th>严重程度</th>",
                    "                        <th>问题描述</th>",
                    "                        <th>来源系统</th>",
                    "                    </tr>",
                    "                </thead>",
                    "                <tbody>",
                ]
            )

            for idx, issue in enumerate(data["issues"], 1):
                severity_class = f'severity-{issue.get("severity", "low")}'
                lines.extend(
                    [
                        "                    <tr>",
                        f"                        <td>{idx}</td>",
                        f'                        <td>{issue.get("specimen_id", "")}</td>',
                        f'                        <td>{issue.get("issue_type", issue.get("rule_name", ""))}</td>',
                        f'                        <td><span class="severity-badge {severity_class}">{issue.get("severity", "")}</span></td>',
                        f'                        <td>{issue.get("description", "")}</td>',
                        f'                        <td>{", ".join(issue.get("source_systems", []))}</td>',
                        "                    </tr>",
                    ]
                )

            lines.extend(
                [
                    "                </tbody>",
                    "            </table>",
                    "        </div>",
                ]
            )

        # 添加建议
        if options.include_recommendations and data.get("recommendations"):
            lines.extend(
                [
                    '        <div class="section">',
                    "            <h2>处理建议</h2>",
                    '            <ul class="recommendations">',
                ]
            )

            for rec in data["recommendations"]:
                lines.append(f"                <li>{rec}</li>")

            lines.extend(
                [
                    "            </ul>",
                    "        </div>",
                ]
            )

        # 添加页脚
        lines.extend(
            [
                '        <div class="footer">',
                "            科研生物库标本跨系统溯源对账工具",
                "        </div>",
                "    </div>",
                "</body>",
                "</html>",
            ]
        )

        return "\n".join(lines)

    def _export_markdown(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Path,
        options: ExportOptions,
    ) -> None:
        """导出为 Markdown 格式。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            options: 导出选项
        """
        md_content = self._generate_markdown_content(result, options)
        output_path.write_text(md_content, encoding="utf-8")

    def _generate_markdown_content(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        options: ExportOptions,
    ) -> str:
        """生成 Markdown 内容。

        Args:
            result: 检测结果
            options: 导出选项

        Returns:
            Markdown 内容
        """
        data = self._extract_data(result, options)

        lines = [
            f"# {options.title}",
            "",
            f'**生成时间**: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
            "",
            "---",
            "",
        ]

        # 添加摘要
        if options.include_summary:
            lines.extend(
                [
                    "## 检测概览",
                    "",
                    "| 指标 | 数值 |",
                    "|------|------|",
                    f'| 标本总数 | {data["total_specimens"]} |',
                    f'| 问题总数 | {data["total_issues"]} |',
                    f'| 严重问题 | {data["critical_count"]} |',
                    f'| 高风险问题 | {data["high_count"]} |',
                    f'| 中风险问题 | {data["medium_count"]} |',
                    f'| 低风险问题 | {data["low_count"]} |',
                    "",
                    "---",
                    "",
                ]
            )

        # 添加问题列表
        if data["issues"] and options.include_details:
            lines.extend(
                [
                    "## 问题列表",
                    "",
                    "| 编号 | 标本编号 | 问题类型 | 严重程度 | 问题描述 | 来源系统 |",
                    "|------|----------|----------|----------|----------|----------|",
                ]
            )

            for idx, issue in enumerate(data["issues"], 1):
                lines.append(
                    f'| {idx} | {issue.get("specimen_id", "")} | '
                    f'{issue.get("issue_type", issue.get("rule_name", ""))} | '
                    f'{issue.get("severity", "")} | '
                    f'{issue.get("description", "")} | '
                    f'{", ".join(issue.get("source_systems", []))} |'
                )

            lines.extend(["", "---", ""])

        # 添加建议
        if options.include_recommendations and data.get("recommendations"):
            lines.extend(
                [
                    "## 处理建议",
                    "",
                ]
            )

            for rec in data["recommendations"]:
                lines.append(f"- {rec}")

            lines.extend(["", "---", ""])

        lines.append("*科研生物库标本跨系统溯源对账工具*")

        return "\n".join(lines)

    def _export_excel(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Path,
        options: ExportOptions,
    ) -> None:
        """导出为 Excel 格式。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            options: 导出选项
        """
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Font, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError:
            raise ImportError("导出 Excel 需要安装 openpyxl: pip install openpyxl")

        data = self._extract_data(result, options)

        wb = Workbook()

        # 创建摘要工作表
        if options.include_summary:
            ws_summary = wb.active
            ws_summary.title = "摘要"

            # 标题
            ws_summary["A1"] = options.title
            ws_summary["A1"].font = Font(bold=True, size=16)
            ws_summary.merge_cells("A1:B1")

            ws_summary["A2"] = f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

            # 摘要数据
            summary_data = [
                ("标本总数", data["total_specimens"]),
                ("问题总数", data["total_issues"]),
                ("严重问题", data["critical_count"]),
                ("高风险问题", data["high_count"]),
                ("中风险问题", data["medium_count"]),
                ("低风险问题", data["low_count"]),
            ]

            for row_idx, (label, value) in enumerate(summary_data, start=4):
                ws_summary[f"A{row_idx}"] = label
                ws_summary[f"B{row_idx}"] = value

            # 调整列宽
            ws_summary.column_dimensions["A"].width = 15
            ws_summary.column_dimensions["B"].width = 15

        # 创建问题列表工作表
        if data["issues"] and options.include_details:
            ws_issues = wb.create_sheet(title=options.sheet_name)

            # 表头
            headers = [
                "编号",
                "标本编号",
                "问题类型",
                "严重程度",
                "问题描述",
                "来源系统",
                "建议处理措施",
            ]
            for col_idx, header in enumerate(headers, start=1):
                cell = ws_issues.cell(row=1, column=col_idx, value=header)
                cell.font = Font(bold=True)
                cell.fill = PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid")
                cell.alignment = Alignment(horizontal="center")

            # 数据
            for row_idx, issue in enumerate(data["issues"], start=2):
                ws_issues.cell(row=row_idx, column=1, value=row_idx - 1)
                ws_issues.cell(row=row_idx, column=2, value=issue.get("specimen_id", ""))
                ws_issues.cell(
                    row=row_idx, column=3, value=issue.get("issue_type", issue.get("rule_name", ""))
                )
                ws_issues.cell(row=row_idx, column=4, value=issue.get("severity", ""))
                ws_issues.cell(row=row_idx, column=5, value=issue.get("description", ""))
                ws_issues.cell(
                    row=row_idx, column=6, value=", ".join(issue.get("source_systems", []))
                )
                ws_issues.cell(
                    row=row_idx, column=7, value="; ".join(issue.get("recommendations", []))
                )

                # 根据严重程度设置颜色
                severity = issue.get("severity", "")
                severity_colors = {
                    "critical": "FFCCCC",
                    "high": "FFE0B2",
                    "medium": "FFF9C4",
                    "low": "C8E6C9",
                }
                if severity in severity_colors:
                    ws_issues.cell(row=row_idx, column=4).fill = PatternFill(
                        start_color=severity_colors[severity],
                        end_color=severity_colors[severity],
                        fill_type="solid",
                    )

            # 调整列宽
            column_widths = [8, 20, 20, 12, 40, 20, 30]
            for col_idx, width in enumerate(column_widths, start=1):
                ws_issues.column_dimensions[get_column_letter(col_idx)].width = width

        # 创建建议工作表
        if options.include_recommendations and data.get("recommendations"):
            ws_rec = wb.create_sheet(title="处理建议")

            ws_rec["A1"] = "处理建议"
            ws_rec["A1"].font = Font(bold=True, size=14)

            for row_idx, rec in enumerate(data["recommendations"], start=3):
                ws_rec.cell(row=row_idx, column=1, value=f"{row_idx - 2}. {rec}")

            ws_rec.column_dimensions["A"].width = 80

        wb.save(output_path)

    def _export_json(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Path,
        options: ExportOptions,
    ) -> None:
        """导出为 JSON 格式。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            options: 导出选项
        """
        data = self._extract_data(result, options)

        # 添加元数据
        export_data = {
            "title": options.title,
            "export_time": datetime.now().isoformat(),
            "options": {
                "include_summary": options.include_summary,
                "include_details": options.include_details,
                "include_recommendations": options.include_recommendations,
            },
            "data": data,
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

    def _export_csv(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Path,
        options: ExportOptions,
    ) -> None:
        """导出为 CSV 格式。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            options: 导出选项
        """
        data = self._extract_data(result, options)

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow(
                ["编号", "标本编号", "问题类型", "严重程度", "问题描述", "来源系统", "建议处理措施"]
            )

            # 写入数据
            for idx, issue in enumerate(data["issues"], 1):
                writer.writerow(
                    [
                        idx,
                        issue.get("specimen_id", ""),
                        issue.get("issue_type", issue.get("rule_name", "")),
                        issue.get("severity", ""),
                        issue.get("description", ""),
                        ", ".join(issue.get("source_systems", [])),
                        "; ".join(issue.get("recommendations", [])),
                    ]
                )

    def _extract_data(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        options: ExportOptions,
    ) -> Dict[str, Any]:
        """从检测结果提取数据。

        Args:
            result: 检测结果
            options: 导出选项

        Returns:
            提取的数据字典
        """
        if isinstance(result, ConsistencyResult):
            issues = [issue.to_dict() for issue in result.issues]

            # 限制问题数量
            if options.max_issues > 0:
                issues = issues[: options.max_issues]

            recommendations = []
            if result.critical_count > 0:
                recommendations.append(f"发现 {result.critical_count} 个严重问题，需立即核查处理")
            if result.high_count > 0:
                recommendations.append(f"发现 {result.high_count} 个高风险问题，建议优先核查")
            if result.medium_count > 0:
                recommendations.append(f"发现 {result.medium_count} 个中风险问题，建议核查")
            if not recommendations:
                recommendations.append("标本数据一致性良好，建议定期复查")

            return {
                "total_specimens": result.total_specimens,
                "total_issues": result.total_issues,
                "critical_count": result.critical_count,
                "high_count": result.high_count,
                "medium_count": result.medium_count,
                "low_count": result.low_count,
                "issues": issues,
                "recommendations": recommendations,
                "execution_time_ms": result.execution_time_ms,
            }

        elif isinstance(result, SummaryReport):
            issues = [r.to_dict() for r in result.results]

            if options.max_issues > 0:
                issues = issues[: options.max_issues]

            recommendations = []
            if result.by_severity.critical > 0:
                recommendations.append(
                    f"发现 {result.by_severity.critical} 个严重问题，需立即核查处理"
                )
            if result.by_severity.high > 0:
                recommendations.append(f"发现 {result.by_severity.high} 个高风险问题，建议优先核查")
            if result.by_severity.medium > 0:
                recommendations.append(f"发现 {result.by_severity.medium} 个中风险问题，建议核查")
            if not recommendations:
                recommendations.append("标本数据一致性良好，建议定期复查")

            return {
                "total_specimens": result.total_specimens,
                "total_issues": result.total_issues,
                "critical_count": result.by_severity.critical,
                "high_count": result.by_severity.high,
                "medium_count": result.by_severity.medium,
                "low_count": result.by_severity.low,
                "issues": issues,
                "recommendations": recommendations,
                "execution_time_ms": result.execution_time_ms,
            }

        else:
            return {
                "total_specimens": 0,
                "total_issues": 0,
                "critical_count": 0,
                "high_count": 0,
                "medium_count": 0,
                "low_count": 0,
                "issues": [],
                "recommendations": ["无检测结果"],
                "execution_time_ms": 0,
            }

    def export_to_html(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Optional[Union[str, Path]] = None,
        title: Optional[str] = None,
    ) -> ExportResult:
        """导出为 HTML 格式（便捷方法）。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            title: 报告标题

        Returns:
            导出结果
        """
        options = ExportOptions(title=title or self.options.title)
        return self.export(result, ExportFormat.HTML, output_path, options)

    def export_to_markdown(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Optional[Union[str, Path]] = None,
        title: Optional[str] = None,
    ) -> ExportResult:
        """导出为 Markdown 格式（便捷方法）。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            title: 报告标题

        Returns:
            导出结果
        """
        options = ExportOptions(title=title or self.options.title)
        return self.export(result, ExportFormat.MARKDOWN, output_path, options)

    def export_to_excel(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Optional[Union[str, Path]] = None,
        title: Optional[str] = None,
        sheet_name: Optional[str] = None,
    ) -> ExportResult:
        """导出为 Excel 格式（便捷方法）。

        Args:
            result: 检测结果
            output_path: 输出文件路径
            title: 报告标题
            sheet_name: 工作表名称

        Returns:
            导出结果
        """
        options = ExportOptions(
            title=title or self.options.title,
            sheet_name=sheet_name or self.options.sheet_name,
        )
        return self.export(result, ExportFormat.EXCEL, output_path, options)

    def export_to_json(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Optional[Union[str, Path]] = None,
    ) -> ExportResult:
        """导出为 JSON 格式（便捷方法）。

        Args:
            result: 检测结果
            output_path: 输出文件路径

        Returns:
            导出结果
        """
        return self.export(result, ExportFormat.JSON, output_path)

    def export_to_csv(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        output_path: Optional[Union[str, Path]] = None,
    ) -> ExportResult:
        """导出为 CSV 格式（便捷方法）。

        Args:
            result: 检测结果
            output_path: 输出文件路径

        Returns:
            导出结果
        """
        return self.export(result, ExportFormat.CSV, output_path)
