# -*- coding: utf-8 -*-
"""CLI export 子命令测试。"""

import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch
from click.testing import CliRunner

from src.cli.commands.export import (
    _load_detection_result,
    _is_consistency_result,
    _is_summary_report,
    _dict_to_consistency_result,
    _dict_to_summary_report,
    _create_summary_from_dict,
    _get_export_format,
    _get_output_filename,
    _export_result,
    execute_export,
    create_export_command,
)
from src.reporters import ExportFormat
from src.engine.consistency_engine import ConsistencyResult, ConsistencySeverity, DetectionPhase
from src.models.result import SummaryReport, SeverityStats, RuleTypeStats


class TestLoadDetectionResult:
    """测试加载检测结果。"""

    def test_load_json_file(self, tmp_path: Path) -> None:
        """测试加载 JSON 文件。"""
        # 使用不匹配 ConsistencyResult 或 SummaryReport 的数据格式
        data = {
            "custom_field": 100,
            "another_field": "test",
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        result = _load_detection_result(str(json_file))
        assert isinstance(result, dict)
        assert result["custom_field"] == 100

    def test_file_not_exists(self) -> None:
        """测试文件不存在。"""
        import click
        with pytest.raises(click.ClickException) as exc_info:
            _load_detection_result("/nonexistent/path.json")
        assert "不存在" in str(exc_info.value)

    def test_invalid_json(self, tmp_path: Path) -> None:
        """测试无效 JSON 文件。"""
        json_file = tmp_path / "invalid.json"
        json_file.write_text("not valid json", encoding="utf-8")

        import click
        with pytest.raises(click.ClickException) as exc_info:
            _load_detection_result(str(json_file))
        assert "解析失败" in str(exc_info.value)

    def test_non_json_file(self, tmp_path: Path) -> None:
        """测试非 JSON 文件。"""
        csv_file = tmp_path / "result.csv"
        csv_file.write_text("a,b,c", encoding="utf-8")

        import click
        with pytest.raises(click.ClickException) as exc_info:
            _load_detection_result(str(csv_file))
        assert "仅支持 JSON" in str(exc_info.value)

    def test_load_consistency_result(self, tmp_path: Path) -> None:
        """测试加载 ConsistencyResult 格式。"""
        data = {
            "total_specimens": 100,
            "total_issues": 3,
            "critical_count": 1,
            "high_count": 1,
            "medium_count": 1,
            "low_count": 0,
            "issues": [
                {
                    "issue_id": "ISSUE-001",
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "phase": "set_operation",
                    "description": "标本不存在",
                    "source_systems": ["LIS"],
                    "details": {},
                    "recommendations": [],
                }
            ],
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        result = _load_detection_result(str(json_file))
        assert isinstance(result, ConsistencyResult)
        assert result.total_specimens == 100
        assert result.critical_count == 1

    def test_load_summary_report(self, tmp_path: Path) -> None:
        """测试加载 SummaryReport 格式。"""
        data = {
            "total_specimens": 100,
            "total_issues": 3,
            "by_severity": {"critical": 1, "high": 1, "medium": 1, "low": 0, "none": 0},
            "by_rule_type": {"existence": 2, "status": 1, "time": 0, "cross_system": 0, "project": 0},
            "results": [],
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        result = _load_detection_result(str(json_file))
        assert isinstance(result, SummaryReport)
        assert result.total_specimens == 100


class TestResultTypeDetection:
    """测试结果类型检测。"""

    def test_is_consistency_result_true(self) -> None:
        """测试识别 ConsistencyResult 格式。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "issues": [],
        }
        assert _is_consistency_result(data) is True

    def test_is_consistency_result_false(self) -> None:
        """测试非 ConsistencyResult 格式。"""
        data = {"total_specimens": 100}
        assert _is_consistency_result(data) is False

    def test_is_summary_report_true(self) -> None:
        """测试识别 SummaryReport 格式。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "by_severity": {},
            "results": [],
        }
        assert _is_summary_report(data) is True

    def test_is_summary_report_false(self) -> None:
        """测试非 SummaryReport 格式。"""
        data = {"total_specimens": 100}
        assert _is_summary_report(data) is False


class TestDictToConsistencyResult:
    """测试字典转换为 ConsistencyResult。"""

    def test_basic_conversion(self) -> None:
        """测试基本转换。"""
        data = {
            "total_specimens": 100,
            "total_issues": 3,
            "critical_count": 1,
            "high_count": 1,
            "medium_count": 1,
            "low_count": 0,
            "execution_time_ms": 1000,
            "issues": [],
        }

        result = _dict_to_consistency_result(data)
        assert isinstance(result, ConsistencyResult)
        assert result.total_specimens == 100
        assert result.total_issues == 3
        assert result.critical_count == 1

    def test_with_issues(self) -> None:
        """测试带问题列表的转换。"""
        data = {
            "total_specimens": 100,
            "total_issues": 1,
            "issues": [
                {
                    "issue_id": "ISSUE-001",
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "phase": "set_operation",
                    "description": "标本不存在",
                    "source_systems": ["LIS"],
                    "details": {"key": "value"},
                    "recommendations": ["核查标本"],
                }
            ],
        }

        result = _dict_to_consistency_result(data)
        assert len(result.issues) == 1
        assert result.issues[0].specimen_id == "SPC-001"
        assert result.issues[0].severity == ConsistencySeverity.CRITICAL


class TestDictToSummaryReport:
    """测试字典转换为 SummaryReport。"""

    def test_basic_conversion(self) -> None:
        """测试基本转换。"""
        data = {
            "total_specimens": 100,
            "total_issues": 3,
            "by_severity": {"critical": 1, "high": 1, "medium": 1, "low": 0, "none": 0},
            "by_rule_type": {"existence": 2, "status": 1, "time": 0, "cross_system": 0, "project": 0},
            "results": [],
            "execution_time_ms": 1000,
            "metadata": {"key": "value"},
        }

        result = _dict_to_summary_report(data)
        assert isinstance(result, SummaryReport)
        assert result.total_specimens == 100
        assert result.by_severity.critical == 1

    def test_with_results(self) -> None:
        """测试带结果列表的转换。"""
        data = {
            "total_specimens": 100,
            "total_issues": 1,
            "by_severity": {"critical": 1, "high": 0, "medium": 0, "low": 0, "none": 0},
            "by_rule_type": {"existence": 1, "status": 0, "time": 0, "cross_system": 0, "project": 0},
            "results": [
                {
                    "rule_name": "existence_rule",
                    "rule_type": "existence",
                    "specimen_id": "SPC-001",
                    "severity": "critical",
                    "description": "标本不存在",
                    "details": {},
                    "source_systems": ["LIS"],
                    "recommendations": [],
                }
            ],
        }

        result = _dict_to_summary_report(data)
        assert len(result.results) == 1
        assert result.results[0].specimen_id == "SPC-001"


class TestCreateSummaryFromDict:
    """测试从字典创建 SummaryReport。"""

    def test_basic_creation(self) -> None:
        """测试基本创建。"""
        data = {
            "total_specimens": 100,
            "total_issues": 3,
            "critical_count": 1,
            "high_count": 1,
            "medium_count": 1,
            "low_count": 0,
            "issues": [],
        }

        result = _create_summary_from_dict(data)
        assert isinstance(result, SummaryReport)
        assert result.total_specimens == 100
        assert result.by_severity.critical == 1

    def test_with_issues(self) -> None:
        """测试带问题列表的创建。"""
        data = {
            "total_specimens": 100,
            "total_issues": 1,
            "critical_count": 1,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [
                {
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "description": "标本不存在",
                    "source_systems": ["LIS"],
                    "recommendations": [],
                }
            ],
        }

        result = _create_summary_from_dict(data)
        assert len(result.results) == 1
        assert result.results[0].specimen_id == "SPC-001"


class TestGetExportFormat:
    """测试获取导出格式。"""

    def test_json_format(self) -> None:
        """测试 JSON 格式。"""
        assert _get_export_format("json") == ExportFormat.JSON

    def test_csv_format(self) -> None:
        """测试 CSV 格式。"""
        assert _get_export_format("csv") == ExportFormat.CSV

    def test_excel_format(self) -> None:
        """测试 Excel 格式。"""
        assert _get_export_format("excel") == ExportFormat.EXCEL
        assert _get_export_format("xlsx") == ExportFormat.EXCEL

    def test_invalid_format(self) -> None:
        """测试无效格式。"""
        import click
        with pytest.raises(click.ClickException) as exc_info:
            _get_export_format("invalid")
        assert "不支持的导出格式" in str(exc_info.value)


class TestGetOutputFilename:
    """测试获取输出文件名。"""

    def test_with_output_file(self) -> None:
        """测试指定输出文件。"""
        result = _get_output_filename(
            "input.json",
            ExportFormat.CSV,
            "/output/result.csv",
        )
        # Windows 路径可能使用反斜杠，检查文件名部分
        assert result.name == "result.csv"

    def test_without_output_file(self) -> None:
        """测试自动生成输出文件名。"""
        result = _get_output_filename(
            "/data/input.json",
            ExportFormat.CSV,
            None,
        )
        assert result.suffix == ".csv"
        assert "input" in result.stem

    def test_excel_extension(self) -> None:
        """测试 Excel 扩展名。"""
        result = _get_output_filename(
            "input.json",
            ExportFormat.EXCEL,
            None,
        )
        assert result.suffix == ".xlsx"


class TestExportResult:
    """测试执行导出。"""

    def test_export_csv(self, tmp_path: Path) -> None:
        """测试导出 CSV。"""
        result = ConsistencyResult(
            total_specimens=100,
            total_issues=1,
        )
        result.critical_count = 1

        output_path = tmp_path / "result.csv"
        export_result = _export_result(
            result,
            ExportFormat.CSV,
            output_path,
            include_summary=True,
            verbose=False,
        )

        assert export_result.success is True
        assert output_path.exists()

    def test_export_json(self, tmp_path: Path) -> None:
        """测试导出 JSON。"""
        result = ConsistencyResult(
            total_specimens=100,
            total_issues=1,
        )
        result.critical_count = 1

        output_path = tmp_path / "result.json"
        export_result = _export_result(
            result,
            ExportFormat.JSON,
            output_path,
            include_summary=True,
            verbose=False,
        )

        assert export_result.success is True
        assert output_path.exists()

    def test_export_excel(self, tmp_path: Path) -> None:
        """测试导出 Excel。"""
        result = ConsistencyResult(
            total_specimens=100,
            total_issues=1,
        )
        result.critical_count = 1

        output_path = tmp_path / "result.xlsx"
        export_result = _export_result(
            result,
            ExportFormat.EXCEL,
            output_path,
            include_summary=True,
            verbose=False,
        )

        assert export_result.success is True
        assert output_path.exists()

    def test_export_with_dict(self, tmp_path: Path) -> None:
        """测试导出字典数据。"""
        data = {
            "total_specimens": 100,
            "total_issues": 1,
            "critical_count": 1,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [
                {
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "description": "标本不存在",
                    "source_systems": ["LIS"],
                    "recommendations": [],
                }
            ],
        }

        output_path = tmp_path / "result.csv"
        export_result = _export_result(
            data,
            ExportFormat.CSV,
            output_path,
            include_summary=True,
            verbose=False,
        )

        assert export_result.success is True


class TestExecuteExport:
    """测试执行导出命令。"""

    def test_execute_export_csv(self, tmp_path: Path) -> None:
        """测试执行 CSV 导出。"""
        data = {
            "total_specimens": 100,
            "total_issues": 1,
            "critical_count": 1,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [],
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "output.csv"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="csv",
            output_file=str(output_file),
            include_summary=True,
            verbose=False,
        )

        assert exit_code == 0
        assert output_file.exists()

    def test_execute_export_excel(self, tmp_path: Path) -> None:
        """测试执行 Excel 导出。"""
        data = {
            "total_specimens": 100,
            "total_issues": 1,
            "critical_count": 1,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [],
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "output.xlsx"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="excel",
            output_file=str(output_file),
            include_summary=True,
            verbose=False,
        )

        assert exit_code == 0
        assert output_file.exists()

    def test_execute_export_file_not_found(self) -> None:
        """测试文件不存在。"""
        import click
        with pytest.raises(click.ClickException):
            execute_export(
                input_path="/nonexistent/result.json",
                export_format="csv",
                output_file=None,
                include_summary=True,
                verbose=False,
            )


class TestCreateExportCommand:
    """测试创建 export 命令。"""

    def test_create_command(self) -> None:
        """测试创建命令。"""
        command = create_export_command()
        assert command is not None
        assert command.name == "export"

    def test_help_info(self) -> None:
        """测试帮助信息。"""
        runner = CliRunner()
        command = create_export_command()
        result = runner.invoke(command, ["--help"])
        assert result.exit_code == 0
        assert "导出检测结果" in result.output or "export" in result.output.lower()

    def test_command_options(self) -> None:
        """测试命令选项。"""
        runner = CliRunner()
        command = create_export_command()
        result = runner.invoke(command, ["--help"])
        assert "--input" in result.output or "-i" in result.output
        assert "--format" in result.output or "-f" in result.output
        assert "--output" in result.output or "-o" in result.output


class TestExportIntegration:
    """集成测试。"""

    def test_full_workflow(self, tmp_path: Path) -> None:
        """测试完整工作流。"""
        # 创建测试数据
        data = {
            "total_specimens": 100,
            "total_issues": 3,
            "critical_count": 1,
            "high_count": 1,
            "medium_count": 1,
            "low_count": 0,
            "execution_time_ms": 1000,
            "issues": [
                {
                    "issue_id": "ISSUE-001",
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "phase": "set_operation",
                    "description": "标本在生物库中不存在",
                    "source_systems": ["LIS", "Biobank"],
                    "details": {},
                    "recommendations": ["核查标本来源"],
                },
                {
                    "issue_id": "ISSUE-002",
                    "specimen_id": "SPC-002",
                    "issue_type": "status",
                    "severity": "high",
                    "phase": "state_machine",
                    "description": "状态矛盾",
                    "source_systems": ["LIS"],
                    "details": {},
                    "recommendations": [],
                },
                {
                    "issue_id": "ISSUE-003",
                    "specimen_id": "SPC-003",
                    "issue_type": "time",
                    "severity": "medium",
                    "phase": "time_sequence",
                    "description": "入库时间早于采样时间",
                    "source_systems": ["Biobank"],
                    "details": {},
                    "recommendations": [],
                },
            ],
        }

        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        # 测试 CSV 导出
        csv_file = tmp_path / "result.csv"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="csv",
            output_file=str(csv_file),
            include_summary=True,
            verbose=False,
        )
        assert exit_code == 0
        assert csv_file.exists()

        # 测试 JSON 导出
        json_output = tmp_path / "result_export.json"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="json",
            output_file=str(json_output),
            include_summary=True,
            verbose=False,
        )
        assert exit_code == 0
        assert json_output.exists()

        # 测试 Excel 导出
        excel_file = tmp_path / "result.xlsx"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="excel",
            output_file=str(excel_file),
            include_summary=True,
            verbose=False,
        )
        assert exit_code == 0
        assert excel_file.exists()

    def test_cli_command(self, tmp_path: Path) -> None:
        """测试 CLI 命令调用。"""
        data = {
            "total_specimens": 50,
            "total_issues": 1,
            "critical_count": 1,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [],
        }

        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "output.csv"

        runner = CliRunner()
        command = create_export_command()
        result = runner.invoke(
            command,
            [
                "--input", str(json_file),
                "--format", "csv",
                "--output", str(output_file),
            ],
            obj={"verbose": False},  # 提供 context 对象
        )

        assert result.exit_code == 0
        assert output_file.exists()


class TestEdgeCases:
    """边界情况测试。"""

    def test_empty_issues(self, tmp_path: Path) -> None:
        """测试空问题列表。"""
        data = {
            "total_specimens": 100,
            "total_issues": 0,
            "critical_count": 0,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [],
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "output.csv"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="csv",
            output_file=str(output_file),
            include_summary=True,
            verbose=False,
        )

        assert exit_code == 0

    def test_unicode_specimen_id(self, tmp_path: Path) -> None:
        """测试 Unicode 标本编号。"""
        data = {
            "total_specimens": 1,
            "total_issues": 1,
            "critical_count": 1,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [
                {
                    "specimen_id": "标本-编号-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "description": "标本不存在",
                    "source_systems": ["LIS"],
                    "recommendations": [],
                }
            ],
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "output.csv"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="csv",
            output_file=str(output_file),
            include_summary=True,
            verbose=False,
        )

        assert exit_code == 0

    def test_large_dataset(self, tmp_path: Path) -> None:
        """测试大数据集。"""
        issues = []
        for i in range(1000):
            issues.append({
                "specimen_id": f"SPC-{i:05d}",
                "issue_type": "existence",
                "severity": "medium",
                "description": f"问题 {i}",
                "source_systems": ["LIS"],
                "recommendations": [],
            })

        data = {
            "total_specimens": 10000,
            "total_issues": len(issues),
            "critical_count": 0,
            "high_count": 0,
            "medium_count": len(issues),
            "low_count": 0,
            "issues": issues,
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "output.csv"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="csv",
            output_file=str(output_file),
            include_summary=True,
            verbose=False,
        )

        assert exit_code == 0

    def test_special_characters(self, tmp_path: Path) -> None:
        """测试特殊字符。"""
        data = {
            "total_specimens": 1,
            "total_issues": 1,
            "critical_count": 1,
            "high_count": 0,
            "medium_count": 0,
            "low_count": 0,
            "issues": [
                {
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "description": "包含特殊字符: <>&\"'\\n\\t",
                    "source_systems": ["LIS"],
                    "recommendations": ["处理建议: <test>"],
                }
            ],
        }
        json_file = tmp_path / "result.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_file = tmp_path / "output.csv"
        exit_code = execute_export(
            input_path=str(json_file),
            export_format="csv",
            output_file=str(output_file),
            include_summary=True,
            verbose=False,
        )

        assert exit_code == 0
