# -*- coding: utf-8 -*-
"""CLI report 子命令测试。"""

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import click
import pytest

from src.cli.commands.report import (
    _create_summary_from_dict,
    _dict_to_consistency_result,
    _dict_to_summary_report,
    _display_report_summary,
    _generate_report,
    _is_consistency_result,
    _is_summary_report,
    _load_analysis_result,
    create_report_command,
    execute_report,
)
from src.engine.consistency_engine import ConsistencyResult, ConsistencySeverity, DetectionPhase
from src.models.result import DetectionResult, RuleType, Severity, SeverityStats, RuleTypeStats, SummaryReport


class TestLoadAnalysisResult:
    """测试加载分析结果。"""

    def test_load_json_file(self, tmp_path):
        """测试加载 JSON 文件。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "issues": [],
        }
        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        result = _load_analysis_result(str(json_file))
        # 结果会被自动转换为 ConsistencyResult 对象
        assert isinstance(result, ConsistencyResult)
        assert result.total_specimens == 100

    def test_file_not_exists(self):
        """测试文件不存在。"""
        with pytest.raises(click.ClickException) as exc_info:
            _load_analysis_result("nonexistent.json")
        assert "不存在" in str(exc_info.value)

    def test_invalid_json(self, tmp_path):
        """测试无效 JSON 文件。"""
        json_file = tmp_path / "invalid.json"
        json_file.write_text("not a json", encoding="utf-8")

        with pytest.raises(click.ClickException) as exc_info:
            _load_analysis_result(str(json_file))
        assert "解析失败" in str(exc_info.value)

    def test_non_json_file(self, tmp_path):
        """测试非 JSON 文件。"""
        csv_file = tmp_path / "results.csv"
        csv_file.write_text("a,b,c", encoding="utf-8")

        with pytest.raises(click.ClickException) as exc_info:
            _load_analysis_result(str(csv_file))
        assert "仅支持 JSON" in str(exc_info.value)


class TestResultTypeDetection:
    """测试结果类型检测。"""

    def test_is_consistency_result_true(self):
        """测试识别 ConsistencyResult 格式。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "issues": [],
            "critical_count": 1,
        }
        assert _is_consistency_result(data) is True

    def test_is_consistency_result_false(self):
        """测试非 ConsistencyResult 格式。"""
        data = {"total_specimens": 100}
        assert _is_consistency_result(data) is False

    def test_is_summary_report_true(self):
        """测试识别 SummaryReport 格式。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "by_severity": {},
            "results": [],
        }
        assert _is_summary_report(data) is True

    def test_is_summary_report_false(self):
        """测试非 SummaryReport 格式。"""
        data = {"total_specimens": 100, "issues": []}
        assert _is_summary_report(data) is False


class TestDictToConsistencyResult:
    """测试字典转换为 ConsistencyResult。"""

    def test_basic_conversion(self):
        """测试基本转换。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "critical_count": 1,
            "high_count": 2,
            "medium_count": 1,
            "low_count": 1,
            "execution_time_ms": 100,
            "issues": [
                {
                    "issue_id": "ISSUE-001",
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "phase": "set_operation",
                    "description": "测试问题",
                    "source_systems": ["LIS"],
                    "details": {},
                    "recommendations": ["核查"],
                }
            ],
        }

        result = _dict_to_consistency_result(data)

        assert isinstance(result, ConsistencyResult)
        assert result.total_specimens == 100
        assert result.total_issues == 5
        assert result.critical_count == 1
        assert result.high_count == 2
        assert len(result.issues) == 1
        assert result.issues[0].specimen_id == "SPC-001"

    def test_empty_issues(self):
        """测试空问题列表。"""
        data = {
            "total_specimens": 100,
            "total_issues": 0,
            "issues": [],
        }

        result = _dict_to_consistency_result(data)

        assert result.total_specimens == 100
        assert result.total_issues == 0
        assert len(result.issues) == 0


class TestDictToSummaryReport:
    """测试字典转换为 SummaryReport。"""

    def test_basic_conversion(self):
        """测试基本转换。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "by_severity": {
                "critical": 1,
                "high": 2,
                "medium": 1,
                "low": 1,
                "none": 0,
            },
            "by_rule_type": {
                "existence": 2,
                "status": 1,
                "time": 1,
                "cross_system": 1,
                "project": 0,
            },
            "results": [
                {
                    "rule_name": "rule_1",
                    "rule_type": "existence",
                    "specimen_id": "SPC-001",
                    "severity": "critical",
                    "description": "测试问题",
                    "details": {},
                    "source_systems": ["LIS"],
                    "recommendations": [],
                }
            ],
            "execution_time_ms": 100,
        }

        result = _dict_to_summary_report(data)

        assert isinstance(result, SummaryReport)
        assert result.total_specimens == 100
        assert result.total_issues == 5
        assert result.by_severity.critical == 1
        assert result.by_rule_type.existence == 2
        assert len(result.results) == 1


class TestCreateSummaryFromDict:
    """测试从字典创建 SummaryReport。"""

    def test_basic_creation(self):
        """测试基本创建。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "critical_count": 1,
            "high_count": 2,
            "medium_count": 1,
            "low_count": 1,
            "issues": [
                {
                    "specimen_id": "SPC-001",
                    "severity": "critical",
                    "description": "测试问题",
                    "source_systems": ["LIS"],
                }
            ],
        }

        result = _create_summary_from_dict(data)

        assert isinstance(result, SummaryReport)
        assert result.total_specimens == 100
        assert result.total_issues == 5
        assert result.by_severity.critical == 1
        assert len(result.results) == 1


class TestGenerateReport:
    """测试报告生成。"""

    def test_generate_html_report(self, tmp_path):
        """测试生成 HTML 报告。"""
        result = ConsistencyResult(total_specimens=100, total_issues=5)
        result.critical_count = 1
        result.high_count = 2
        result.medium_count = 1
        result.low_count = 1

        output_dir = str(tmp_path / "reports")
        files = _generate_report(result, "html", output_dir, None, False, False)

        assert len(files) >= 1
        assert any("report.html" in f for f in files)

    def test_generate_markdown_report(self, tmp_path):
        """测试生成 Markdown 报告。"""
        result = ConsistencyResult(total_specimens=100, total_issues=5)

        output_dir = str(tmp_path / "reports")
        files = _generate_report(result, "markdown", output_dir, None, False, False)

        assert len(files) >= 1
        assert any("report.md" in f for f in files)

    def test_generate_excel_report(self, tmp_path):
        """测试生成 Excel 报告。"""
        result = ConsistencyResult(total_specimens=100, total_issues=5)

        output_dir = str(tmp_path / "reports")
        files = _generate_report(result, "excel", output_dir, None, False, False)

        assert len(files) >= 1
        assert any("report.xlsx" in f for f in files)

    def test_generate_json_report(self, tmp_path):
        """测试生成 JSON 报告。"""
        result = ConsistencyResult(total_specimens=100, total_issues=5)

        output_dir = str(tmp_path / "reports")
        files = _generate_report(result, "json", output_dir, None, False, False)

        assert len(files) >= 1
        assert any("report.json" in f for f in files)

    def test_generate_with_charts(self, tmp_path):
        """测试生成图表。"""
        result = ConsistencyResult(total_specimens=100, total_issues=5)
        result.critical_count = 1
        result.high_count = 2

        output_dir = str(tmp_path / "reports")
        files = _generate_report(result, "html", output_dir, None, True, True)

        # 应该包含报告文件和图表文件
        assert len(files) >= 1

    def test_generate_with_summary_report(self, tmp_path):
        """测试使用 SummaryReport 生成报告。"""
        by_severity = SeverityStats(critical=1, high=2, medium=1, low=1)
        by_rule_type = RuleTypeStats(existence=2, status=1, time=1)
        result = SummaryReport(
            total_specimens=100,
            total_issues=5,
            by_severity=by_severity,
            by_rule_type=by_rule_type,
            results=[],
        )

        output_dir = str(tmp_path / "reports")
        files = _generate_report(result, "html", output_dir, None, False, False)

        assert len(files) >= 1


class TestDisplayReportSummary:
    """测试显示报告摘要。"""

    def test_display_consistency_result(self, capsys):
        """测试显示 ConsistencyResult 摘要。"""
        result = ConsistencyResult(total_specimens=100, total_issues=5)
        result.critical_count = 1
        result.high_count = 2
        result.medium_count = 1
        result.low_count = 1

        _display_report_summary(result, ["report.html"])

        captured = capsys.readouterr()
        assert "标本总数: 100" in captured.out
        assert "问题总数: 5" in captured.out

    def test_display_summary_report(self, capsys):
        """测试显示 SummaryReport 摘要。"""
        by_severity = SeverityStats(critical=1, high=2, medium=1, low=1)
        result = SummaryReport(
            total_specimens=100,
            total_issues=5,
            by_severity=by_severity,
            by_rule_type=RuleTypeStats(),
            results=[],
        )

        _display_report_summary(result, ["report.html"])

        captured = capsys.readouterr()
        assert "标本总数: 100" in captured.out

    def test_display_dict(self, capsys):
        """测试显示字典摘要。"""
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "critical_count": 1,
        }

        _display_report_summary(data, ["report.html"])

        captured = capsys.readouterr()
        assert "标本总数: 100" in captured.out


class TestExecuteReport:
    """测试执行报告生成。"""

    def test_execute_with_valid_input(self, tmp_path):
        """测试有效输入执行报告生成。"""
        # 创建测试数据
        data = {
            "total_specimens": 100,
            "total_issues": 5,
            "critical_count": 1,
            "high_count": 2,
            "medium_count": 1,
            "low_count": 1,
            "issues": [],
        }
        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "reports"

        exit_code = execute_report(
            input_path=str(json_file),
            report_format="html",
            output_dir=str(output_dir),
            template_path=None,
            generate_charts=False,
            verbose=True,
        )

        assert exit_code == 0
        assert output_dir.exists()
        assert (output_dir / "report.html").exists()

    def test_execute_with_invalid_input(self):
        """测试无效输入执行报告生成。"""
        with pytest.raises(click.ClickException):
            execute_report(
                input_path="nonexistent.json",
                report_format="html",
                output_dir="reports",
                template_path=None,
                generate_charts=False,
                verbose=False,
            )


class TestCreateReportCommand:
    """测试创建 report 命令。"""

    def test_create_command(self):
        """测试创建命令。"""
        cmd = create_report_command()
        assert cmd is not None
        assert cmd.name == "report"

    def test_command_help(self):
        """测试命令帮助信息。"""
        cmd = create_report_command()
        assert cmd.help is not None
        assert "差异报告" in cmd.help

    def test_command_options(self):
        """测试命令选项。"""
        cmd = create_report_command()
        param_names = [p.name for p in cmd.params]
        assert "input_path" in param_names
        assert "report_format" in param_names
        assert "output_dir" in param_names


class TestReportIntegration:
    """集成测试。"""

    def test_full_workflow(self, tmp_path):
        """测试完整工作流。"""
        # 创建测试数据
        data = {
            "total_specimens": 100,
            "total_issues": 10,
            "critical_count": 2,
            "high_count": 3,
            "medium_count": 3,
            "low_count": 2,
            "issues": [
                {
                    "issue_id": "ISSUE-001",
                    "specimen_id": "SPC-001",
                    "issue_type": "existence",
                    "severity": "critical",
                    "phase": "set_operation",
                    "description": "生物库独有标本",
                    "source_systems": ["Biobank"],
                    "details": {},
                    "recommendations": ["核查标本来源"],
                },
                {
                    "issue_id": "ISSUE-002",
                    "specimen_id": "SPC-002",
                    "issue_type": "status",
                    "severity": "high",
                    "phase": "state_machine",
                    "description": "状态流转异常",
                    "source_systems": ["LIS", "Biobank"],
                    "details": {},
                    "recommendations": ["核查状态记录"],
                },
            ],
            "execution_time_ms": 150,
        }

        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "reports"

        # 生成 HTML 报告
        exit_code = execute_report(
            input_path=str(json_file),
            report_format="html",
            output_dir=str(output_dir),
            template_path=None,
            generate_charts=False,
            verbose=True,
        )

        assert exit_code == 0
        assert (output_dir / "report.html").exists()

        # 生成 Markdown 报告
        exit_code = execute_report(
            input_path=str(json_file),
            report_format="markdown",
            output_dir=str(output_dir),
            template_path=None,
            generate_charts=False,
            verbose=False,
        )

        assert exit_code == 0
        assert (output_dir / "report.md").exists()

    def test_all_formats(self, tmp_path):
        """测试所有格式。"""
        data = {
            "total_specimens": 50,
            "total_issues": 3,
            "critical_count": 1,
            "high_count": 1,
            "medium_count": 1,
            "low_count": 0,
            "issues": [],
        }

        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        formats = ["html", "markdown", "excel", "json"]

        for fmt in formats:
            output_dir = tmp_path / f"reports_{fmt}"

            exit_code = execute_report(
                input_path=str(json_file),
                report_format=fmt,
                output_dir=str(output_dir),
                template_path=None,
                generate_charts=False,
                verbose=False,
            )

            assert exit_code == 0, f"格式 {fmt} 生成失败"


class TestEdgeCases:
    """边界情况测试。"""

    def test_empty_issues(self, tmp_path):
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

        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "reports"

        exit_code = execute_report(
            input_path=str(json_file),
            report_format="html",
            output_dir=str(output_dir),
            template_path=None,
            generate_charts=False,
            verbose=False,
        )

        assert exit_code == 0

    def test_unicode_specimen_id(self, tmp_path):
        """测试 Unicode 标本编号。"""
        data = {
            "total_specimens": 1,
            "total_issues": 1,
            "critical_count": 1,
            "issues": [
                {
                    "specimen_id": "标本-001-测试",
                    "severity": "critical",
                    "description": "测试中文描述",
                    "source_systems": ["检验科"],
                }
            ],
        }

        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        output_dir = tmp_path / "reports"

        exit_code = execute_report(
            input_path=str(json_file),
            report_format="html",
            output_dir=str(output_dir),
            template_path=None,
            generate_charts=False,
            verbose=False,
        )

        assert exit_code == 0

    def test_large_issue_count(self, tmp_path):
        """测试大量问题。"""
        issues = []
        for i in range(100):
            issues.append({
                "issue_id": f"ISSUE-{i:04d}",
                "specimen_id": f"SPC-{i:04d}",
                "issue_type": "existence",
                "severity": "medium",
                "phase": "set_operation",
                "description": f"测试问题 {i}",
                "source_systems": ["LIS"],
            })

        data = {
            "total_specimens": 100,
            "total_issues": 100,
            "medium_count": 100,
            "issues": issues,
        }

        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "reports"

        exit_code = execute_report(
            input_path=str(json_file),
            report_format="html",
            output_dir=str(output_dir),
            template_path=None,
            generate_charts=False,
            verbose=False,
        )

        assert exit_code == 0

    def test_special_characters_in_description(self, tmp_path):
        """测试描述中的特殊字符。"""
        data = {
            "total_specimens": 1,
            "total_issues": 1,
            "critical_count": 1,
            "issues": [
                {
                    "specimen_id": "SPC-001",
                    "severity": "critical",
                    "description": "包含特殊字符: <>&\"'测试",
                    "source_systems": ["LIS"],
                }
            ],
        }

        json_file = tmp_path / "results.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "reports"

        exit_code = execute_report(
            input_path=str(json_file),
            report_format="html",
            output_dir=str(output_dir),
            template_path=None,
            generate_charts=False,
            verbose=False,
        )

        assert exit_code == 0
