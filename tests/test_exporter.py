# -*- coding: utf-8 -*-
"""报告导出器单元测试。"""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest

from src.engine.consistency_engine import (
    ConsistencyIssue,
    ConsistencyResult,
    ConsistencySeverity,
    DetectionPhase,
)
from src.models.result import DetectionResult, RuleType, Severity, SummaryReport
from src.reporters.exporter import (
    ExportFormat,
    ExportOptions,
    ExportResult,
    ReportExporter,
)


# ============ 测试数据 ============


def create_sample_consistency_result() -> ConsistencyResult:
    """创建示例 ConsistencyResult。"""
    issues = [
        ConsistencyIssue(
            issue_id="ISSUE-001",
            specimen_id="SPEC-001",
            issue_type="生物库独有标本",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.SET_OPERATION,
            source_systems=["生物库"],
            description="标本在生物库中存在但 LIS 中不存在",
            details={"biobank_time": "2024-01-15"},
            recommendations=["核查标本来源", "确认知情同意情况"],
        ),
        ConsistencyIssue(
            issue_id="ISSUE-002",
            specimen_id="SPEC-002",
            issue_type="已销毁标本在生物库",
            severity=ConsistencySeverity.CRITICAL,
            phase=DetectionPhase.STATE_MACHINE,
            source_systems=["LIS", "生物库"],
            description="标本已销毁但在生物库中仍有记录",
            details={"destroyed_time": "2024-01-10"},
            recommendations=["立即核查", "更新生物库记录"],
        ),
        ConsistencyIssue(
            issue_id="ISSUE-003",
            specimen_id="SPEC-003",
            issue_type="入库时间早于采集时间",
            severity=ConsistencySeverity.MEDIUM,
            phase=DetectionPhase.TIME_SEQUENCE,
            source_systems=["LIS", "生物库"],
            description="入库时间早于采样时间",
            recommendations=["核查时间记录"],
        ),
    ]

    return ConsistencyResult(
        total_specimens=100,
        total_issues=3,
        critical_count=1,
        high_count=1,
        medium_count=1,
        low_count=0,
        issues=issues,
        detected_time=datetime.now(),
        execution_time_ms=1500,
    )


def create_sample_summary_report() -> SummaryReport:
    """创建示例 SummaryReport。"""
    results = [
        DetectionResult(
            rule_name="生物库独有标本检测",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC-001",
            severity=Severity.HIGH,
            description="标本在生物库中存在但 LIS 中不存在",
            source_systems=["生物库"],
            recommendations=["核查标本来源"],
        ),
        DetectionResult(
            rule_name="已销毁标本检测",
            rule_type=RuleType.STATUS,
            specimen_id="SPEC-002",
            severity=Severity.CRITICAL,
            description="标本已销毁但在生物库中仍有记录",
            source_systems=["LIS", "生物库"],
            recommendations=["立即核查"],
        ),
    ]

    return SummaryReport(
        total_specimens=50,
        total_issues=2,
        detected_time=datetime.now(),
        execution_time_ms=800,
        results=results,
    )


# ============ 枚举测试 ============


class TestExportFormat:
    """ExportFormat 枚举测试。"""

    def test_enum_values(self):
        """测试枚举值。"""
        assert ExportFormat.HTML.value == "html"
        assert ExportFormat.MARKDOWN.value == "md"
        assert ExportFormat.EXCEL.value == "xlsx"
        assert ExportFormat.JSON.value == "json"
        assert ExportFormat.CSV.value == "csv"

    def test_string_conversion(self):
        """测试字符串转换。"""
        assert ExportFormat("html") == ExportFormat.HTML
        assert ExportFormat("md") == ExportFormat.MARKDOWN
        assert ExportFormat("xlsx") == ExportFormat.EXCEL


# ============ 数据类测试 ============


class TestExportResult:
    """ExportResult 测试。"""

    def test_init_success(self):
        """测试成功初始化。"""
        result = ExportResult(
            format=ExportFormat.HTML,
            output_path="/tmp/report.html",
            success=True,
            file_size=1024,
        )

        assert result.format == ExportFormat.HTML
        assert result.output_path == "/tmp/report.html"
        assert result.success is True
        assert result.file_size == 1024
        assert result.error_message == ""

    def test_init_failure(self):
        """测试失败初始化。"""
        result = ExportResult(
            format=ExportFormat.JSON,
            output_path="/tmp/report.json",
            success=False,
            error_message="写入失败",
        )

        assert result.success is False
        assert result.error_message == "写入失败"

    def test_to_dict(self):
        """测试转换为字典。"""
        result = ExportResult(
            format=ExportFormat.HTML,
            output_path="/tmp/report.html",
            success=True,
            file_size=2048,
        )

        data = result.to_dict()

        assert data["format"] == "html"
        assert data["output_path"] == "/tmp/report.html"
        assert data["success"] is True
        assert data["file_size"] == 2048
        assert "export_time" in data


class TestExportOptions:
    """ExportOptions 测试。"""

    def test_default_options(self):
        """测试默认选项。"""
        options = ExportOptions()

        assert options.include_summary is True
        assert options.include_details is True
        assert options.include_recommendations is True
        assert options.max_issues == 0
        assert options.sheet_name == "检测结果"
        assert options.title == "标本一致性检测报告"

    def test_custom_options(self):
        """测试自定义选项。"""
        options = ExportOptions(
            include_summary=False,
            include_details=False,
            max_issues=100,
            sheet_name="问题列表",
            title="自定义报告",
        )

        assert options.include_summary is False
        assert options.include_details is False
        assert options.max_issues == 100
        assert options.sheet_name == "问题列表"
        assert options.title == "自定义报告"


# ============ ReportExporter 测试 ============


class TestReportExporter:
    """ReportExporter 测试。"""

    def test_init_default(self):
        """测试默认初始化。"""
        exporter = ReportExporter()

        assert exporter.output_dir == Path("reports")
        assert exporter.options is not None

    def test_init_custom(self):
        """测试自定义初始化。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            options = ExportOptions(title="测试报告")
            exporter = ReportExporter(output_dir=tmpdir, options=options)

            assert exporter.output_dir == Path(tmpdir)
            assert exporter.options.title == "测试报告"

    def test_get_extension(self):
        """测试获取文件扩展名。"""
        exporter = ReportExporter()

        assert exporter._get_extension(ExportFormat.HTML) == "html"
        assert exporter._get_extension(ExportFormat.MARKDOWN) == "md"
        assert exporter._get_extension(ExportFormat.EXCEL) == "xlsx"
        assert exporter._get_extension(ExportFormat.JSON) == "json"
        assert exporter._get_extension(ExportFormat.CSV) == "csv"


class TestExportHTML:
    """HTML 导出测试。"""

    def test_export_html_consistency_result(self):
        """测试导出 ConsistencyResult 为 HTML。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, ExportFormat.HTML)

            assert export_result.success is True
            assert export_result.format == ExportFormat.HTML
            assert export_result.output_path.endswith(".html")
            assert export_result.file_size > 0

            # 检查文件内容
            with open(export_result.output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "标本一致性检测报告" in content
                assert "SPEC-001" in content
                assert "生物库独有标本" in content

    def test_export_html_summary_report(self):
        """测试导出 SummaryReport 为 HTML。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_summary_report()

            export_result = exporter.export(result, ExportFormat.HTML)

            assert export_result.success is True
            assert export_result.file_size > 0

    def test_export_html_custom_options(self):
        """测试自定义选项导出 HTML。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()
            options = ExportOptions(
                include_summary=False,
                include_details=True,
                title="自定义报告",
            )

            export_result = exporter.export(result, ExportFormat.HTML, options=options)

            assert export_result.success is True

            with open(export_result.output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "自定义报告" in content

    def test_export_html_custom_output_path(self):
        """测试自定义输出路径。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()
            output_path = os.path.join(tmpdir, "custom_report.html")

            export_result = exporter.export(
                result, ExportFormat.HTML, output_path=output_path
            )

            assert export_result.success is True
            assert export_result.output_path == output_path


class TestExportMarkdown:
    """Markdown 导出测试。"""

    def test_export_markdown_consistency_result(self):
        """测试导出 ConsistencyResult 为 Markdown。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, ExportFormat.MARKDOWN)

            assert export_result.success is True
            assert export_result.format == ExportFormat.MARKDOWN
            assert export_result.output_path.endswith(".md")

            with open(export_result.output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "# 标本一致性检测报告" in content
                assert "检测概览" in content
                assert "问题列表" in content

    def test_export_markdown_summary_report(self):
        """测试导出 SummaryReport 为 Markdown。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_summary_report()

            export_result = exporter.export(result, ExportFormat.MARKDOWN)

            assert export_result.success is True

            with open(export_result.output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "检测概览" in content

    def test_export_markdown_no_issues(self):
        """测试无问题时的 Markdown 导出。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = ConsistencyResult(total_specimens=10, total_issues=0)

            export_result = exporter.export(result, ExportFormat.MARKDOWN)

            assert export_result.success is True


class TestExportExcel:
    """Excel 导出测试。"""

    def test_export_excel_consistency_result(self):
        """测试导出 ConsistencyResult 为 Excel。"""
        pytest.importorskip("openpyxl")

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, ExportFormat.EXCEL)

            assert export_result.success is True
            assert export_result.format == ExportFormat.EXCEL
            assert export_result.output_path.endswith(".xlsx")

    def test_export_excel_summary_report(self):
        """测试导出 SummaryReport 为 Excel。"""
        pytest.importorskip("openpyxl")

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_summary_report()

            export_result = exporter.export(result, ExportFormat.EXCEL)

            assert export_result.success is True

    def test_export_excel_custom_sheet_name(self):
        """测试自定义工作表名称。"""
        pytest.importorskip("openpyxl")

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()
            options = ExportOptions(sheet_name="自定义问题列表")

            export_result = exporter.export(result, ExportFormat.EXCEL, options=options)

            assert export_result.success is True

    def test_export_excel_no_openpyxl(self):
        """测试未安装 openpyxl 时的错误处理。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            with patch.dict("sys.modules", {"openpyxl": None}):
                export_result = exporter.export(result, ExportFormat.EXCEL)

                assert export_result.success is False
                assert "openpyxl" in export_result.error_message.lower()


class TestExportJSON:
    """JSON 导出测试。"""

    def test_export_json_consistency_result(self):
        """测试导出 ConsistencyResult 为 JSON。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, ExportFormat.JSON)

            assert export_result.success is True
            assert export_result.format == ExportFormat.JSON
            assert export_result.output_path.endswith(".json")

            with open(export_result.output_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                assert data["data"]["total_specimens"] == 100
                assert data["data"]["total_issues"] == 3
                assert len(data["data"]["issues"]) == 3

    def test_export_json_summary_report(self):
        """测试导出 SummaryReport 为 JSON。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_summary_report()

            export_result = exporter.export(result, ExportFormat.JSON)

            assert export_result.success is True

            with open(export_result.output_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                assert data["data"]["total_specimens"] == 50

    def test_export_json_structure(self):
        """测试 JSON 结构。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, ExportFormat.JSON)

            with open(export_result.output_path, "r", encoding="utf-8") as f:
                data = json.load(f)

                assert "title" in data
                assert "export_time" in data
                assert "options" in data
                assert "data" in data
                assert "issues" in data["data"]
                assert "recommendations" in data["data"]


class TestExportCSV:
    """CSV 导出测试。"""

    def test_export_csv_consistency_result(self):
        """测试导出 ConsistencyResult 为 CSV。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, ExportFormat.CSV)

            assert export_result.success is True
            assert export_result.format == ExportFormat.CSV
            assert export_result.output_path.endswith(".csv")

            with open(export_result.output_path, "r", encoding="utf-8-sig") as f:
                content = f.read()
                assert "编号" in content
                assert "标本编号" in content
                assert "SPEC-001" in content

    def test_export_csv_summary_report(self):
        """测试导出 SummaryReport 为 CSV。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_summary_report()

            export_result = exporter.export(result, ExportFormat.CSV)

            assert export_result.success is True

    def test_export_csv_encoding(self):
        """测试 CSV 编码。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, ExportFormat.CSV)

            # 确保文件可以用 utf-8-sig 正确读取
            with open(export_result.output_path, "r", encoding="utf-8-sig") as f:
                content = f.read()
                assert "严重程度" in content


class TestExportAll:
    """导出所有格式测试。"""

    def test_export_all_formats(self):
        """测试导出所有格式。"""
        pytest.importorskip("openpyxl")

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_results = exporter.export_all(result)

            assert len(export_results) == 5
            assert all(r.success for r in export_results)

            formats = [r.format for r in export_results]
            assert ExportFormat.HTML in formats
            assert ExportFormat.MARKDOWN in formats
            assert ExportFormat.EXCEL in formats
            assert ExportFormat.JSON in formats
            assert ExportFormat.CSV in formats

    def test_export_selected_formats(self):
        """测试导出指定格式。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_results = exporter.export_all(
                result, formats=[ExportFormat.HTML, ExportFormat.JSON]
            )

            assert len(export_results) == 2
            assert all(r.success for r in export_results)


class TestConvenienceMethods:
    """便捷方法测试。"""

    def test_export_to_html(self):
        """测试 export_to_html 方法。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export_to_html(result, title="HTML报告")

            assert export_result.success is True
            assert export_result.format == ExportFormat.HTML

    def test_export_to_markdown(self):
        """测试 export_to_markdown 方法。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export_to_markdown(result, title="MD报告")

            assert export_result.success is True
            assert export_result.format == ExportFormat.MARKDOWN

    def test_export_to_excel(self):
        """测试 export_to_excel 方法。"""
        pytest.importorskip("openpyxl")

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export_to_excel(
                result, title="Excel报告", sheet_name="问题"
            )

            assert export_result.success is True
            assert export_result.format == ExportFormat.EXCEL

    def test_export_to_json(self):
        """测试 export_to_json 方法。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export_to_json(result)

            assert export_result.success is True
            assert export_result.format == ExportFormat.JSON

    def test_export_to_csv(self):
        """测试 export_to_csv 方法。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export_to_csv(result)

            assert export_result.success is True
            assert export_result.format == ExportFormat.CSV


class TestExtractData:
    """数据提取测试。"""

    def test_extract_data_consistency_result(self):
        """测试从 ConsistencyResult 提取数据。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()
            options = ExportOptions()

            data = exporter._extract_data(result, options)

            assert data["total_specimens"] == 100
            assert data["total_issues"] == 3
            assert data["critical_count"] == 1
            assert data["high_count"] == 1
            assert data["medium_count"] == 1
            assert len(data["issues"]) == 3
            assert len(data["recommendations"]) > 0

    def test_extract_data_summary_report(self):
        """测试从 SummaryReport 提取数据。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_summary_report()
            options = ExportOptions()

            data = exporter._extract_data(result, options)

            assert data["total_specimens"] == 50
            assert data["total_issues"] == 2
            assert len(data["issues"]) == 2

    def test_extract_data_max_issues(self):
        """测试限制问题数量。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()
            options = ExportOptions(max_issues=2)

            data = exporter._extract_data(result, options)

            assert len(data["issues"]) == 2

    def test_extract_data_no_issues(self):
        """测试无问题时的数据提取。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = ConsistencyResult(total_specimens=10, total_issues=0)
            options = ExportOptions()

            data = exporter._extract_data(result, options)

            assert data["total_issues"] == 0
            assert len(data["issues"]) == 0
            assert "良好" in data["recommendations"][0]


class TestEdgeCases:
    """边界情况测试。"""

    def test_empty_result(self):
        """测试空结果。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = ConsistencyResult()

            export_result = exporter.export(result, ExportFormat.HTML)

            assert export_result.success is True

    def test_large_issue_count(self):
        """测试大量问题。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)

            # 创建大量问题
            issues = [
                ConsistencyIssue(
                    issue_id=f"ISSUE-{i:04d}",
                    specimen_id=f"SPEC-{i:04d}",
                    issue_type="测试问题",
                    severity=ConsistencySeverity.MEDIUM,
                    phase=DetectionPhase.SET_OPERATION,
                    description=f"测试问题描述 {i}",
                )
                for i in range(100)
            ]

            result = ConsistencyResult(
                total_specimens=1000,
                total_issues=100,
                medium_count=100,
                issues=issues,
            )

            export_result = exporter.export(result, ExportFormat.HTML)

            assert export_result.success is True

    def test_unicode_content(self):
        """测试 Unicode 内容。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)

            issue = ConsistencyIssue(
                issue_id="ISSUE-001",
                specimen_id="标本-001",
                issue_type="问题类型测试",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.SET_OPERATION,
                description="这是一个包含中文的描述，测试 Unicode 编码",
                recommendations=["建议一：核查", "建议二：确认"],
            )

            result = ConsistencyResult(
                total_specimens=10,
                total_issues=1,
                high_count=1,
                issues=[issue],
            )

            export_result = exporter.export(result, ExportFormat.HTML)

            assert export_result.success is True

            with open(export_result.output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "标本-001" in content
                assert "问题类型测试" in content

    def test_special_characters(self):
        """测试特殊字符。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)

            issue = ConsistencyIssue(
                issue_id="ISSUE-001",
                specimen_id="SPEC-001",
                issue_type="特殊字符测试",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.SET_OPERATION,
                description="包含特殊字符: <>&\"'",
            )

            result = ConsistencyResult(
                total_specimens=10,
                total_issues=1,
                high_count=1,
                issues=[issue],
            )

            export_result = exporter.export(result, ExportFormat.HTML)

            assert export_result.success is True

    def test_invalid_format(self):
        """测试无效格式。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            export_result = exporter.export(result, "invalid_format")

            assert export_result.success is False
            assert "不支持" in export_result.error_message


class TestIntegration:
    """集成测试。"""

    def test_full_workflow_consistency_result(self):
        """测试 ConsistencyResult 完整工作流。"""
        pytest.importorskip("openpyxl")

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            # 导出所有格式
            export_results = exporter.export_all(result)

            assert len(export_results) == 5
            assert all(r.success for r in export_results)

            # 验证文件都存在
            for export_result in export_results:
                assert os.path.exists(export_result.output_path)
                assert export_result.file_size > 0

    def test_full_workflow_summary_report(self):
        """测试 SummaryReport 完整工作流。"""
        pytest.importorskip("openpyxl")

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_summary_report()

            export_results = exporter.export_all(result)

            assert len(export_results) == 5
            assert all(r.success for r in export_results)

    def test_export_with_different_options(self):
        """测试不同选项的导出。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = ReportExporter(output_dir=tmpdir)
            result = create_sample_consistency_result()

            # 不包含摘要
            options = ExportOptions(include_summary=False)
            export_result = exporter.export(result, ExportFormat.HTML, options=options)
            assert export_result.success is True

            # 不包含详细信息
            options = ExportOptions(include_details=False)
            export_result = exporter.export(result, ExportFormat.HTML, options=options)
            assert export_result.success is True

            # 不包含建议
            options = ExportOptions(include_recommendations=False)
            export_result = exporter.export(result, ExportFormat.HTML, options=options)
            assert export_result.success is True
