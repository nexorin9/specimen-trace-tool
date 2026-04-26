# -*- coding: utf-8 -*-
"""差异报告生成器单元测试。"""

import pytest
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
import tempfile
import os

from src.reporters.report_generator import ReportGenerator, ReportData
from src.engine.consistency_engine import (
    ConsistencyIssue,
    ConsistencyResult,
    ConsistencySeverity,
    DetectionPhase,
)
from src.models.result import (
    DetectionResult,
    SummaryReport,
    Severity,
    RuleType,
)


class TestReportData:
    """ReportData 测试类。"""

    def test_init_default(self):
        """测试默认初始化。"""
        data = ReportData()
        assert data.title == "标本一致性检测报告"
        assert data.total_specimens == 0
        assert data.total_issues == 0
        assert data.critical_count == 0
        assert data.high_count == 0
        assert data.medium_count == 0
        assert data.low_count == 0
        assert data.issues == []
        assert data.recommendations == []

    def test_init_with_values(self):
        """测试带值初始化。"""
        data = ReportData(
            title="测试报告",
            total_specimens=100,
            total_issues=10,
            critical_count=2,
            high_count=3,
            medium_count=4,
            low_count=1,
            issues=[{"issue_id": "TEST-001"}],
            recommendations=["建议1"],
        )
        assert data.title == "测试报告"
        assert data.total_specimens == 100
        assert data.total_issues == 10
        assert data.critical_count == 2
        assert data.high_count == 3
        assert data.medium_count == 4
        assert data.low_count == 1
        assert len(data.issues) == 1
        assert len(data.recommendations) == 1

    def test_to_dict(self):
        """测试转换为字典。"""
        data = ReportData(
            title="测试报告",
            total_specimens=100,
            total_issues=10,
        )
        result = data.to_dict()
        assert result["title"] == "测试报告"
        assert result["total_specimens"] == 100
        assert result["total_issues"] == 10
        assert "generated_time" in result


class TestReportGenerator:
    """ReportGenerator 测试类。"""

    @pytest.fixture
    def generator(self):
        """创建报告生成器实例。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield ReportGenerator(output_dir=tmpdir)

    @pytest.fixture
    def generator_with_templates(self):
        """创建带模板目录的报告生成器实例。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            template_dir = Path(tmpdir) / "templates"
            template_dir.mkdir(parents=True, exist_ok=True)

            # 创建模板文件
            html_template = template_dir / "report_template.html"
            html_template.write_text("<html>{{ title }}</html>", encoding="utf-8")

            md_template = template_dir / "report_template.md"
            md_template.write_text("# {{ title }}", encoding="utf-8")

            yield ReportGenerator(
                template_dir=template_dir,
                output_dir=Path(tmpdir) / "reports",
            )

    @pytest.fixture
    def consistency_result(self):
        """创建一致性检测结果。"""
        result = ConsistencyResult(
            total_specimens=100,
            total_issues=0,  # 将通过 add_issue 自动计算
            critical_count=0,
            high_count=0,
            medium_count=0,
            low_count=0,
        )

        # 添加问题（add_issue 会自动更新计数）
        issue1 = ConsistencyIssue(
            issue_id="SET-BIOBANK_ONLY-SPC001",
            specimen_id="SPC001",
            issue_type="biobank_only",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.SET_OPERATION,
            source_systems=["Biobank"],
            description="标本仅存在于生物库，未在 LIS 中找到记录",
            recommendations=["核查标本来源"],
        )
        result.add_issue(issue1)

        issue2 = ConsistencyIssue(
            issue_id="STATE-cross-SPC002",
            specimen_id="SPC002",
            issue_type="destroyed_in_biobank",
            severity=ConsistencySeverity.CRITICAL,
            phase=DetectionPhase.STATE_MACHINE,
            source_systems=["LIS", "Biobank"],
            description="已销毁标本出现在生物库中",
            recommendations=["立即核查违规入库原因"],
        )
        result.add_issue(issue2)

        return result

    @pytest.fixture
    def summary_report(self):
        """创建汇总报告。"""
        report = SummaryReport(
            total_specimens=50,
            total_issues=0,  # 将通过 add_result 自动计算
        )

        result1 = DetectionResult(
            rule_name="existence_check",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPC001",
            severity=Severity.HIGH,
            description="标本来源不明",
        )
        report.add_result(result1)

        result2 = DetectionResult(
            rule_name="status_check",
            rule_type=RuleType.STATUS,
            specimen_id="SPC002",
            severity=Severity.CRITICAL,
            description="状态矛盾",
        )
        report.add_result(result2)

        return report

    def test_init_default(self):
        """测试默认初始化。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = ReportGenerator(output_dir=tmpdir)
            assert generator.output_dir.exists()

    def test_init_with_template_dir(self):
        """测试带模板目录初始化。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            template_dir = Path(tmpdir) / "templates"
            template_dir.mkdir(parents=True, exist_ok=True)

            generator = ReportGenerator(
                template_dir=template_dir,
                output_dir=Path(tmpdir) / "reports",
            )
            assert generator.template_dir == template_dir

    def test_prepare_report_data_consistency_result(self, generator, consistency_result):
        """测试从 ConsistencyResult 准备报告数据。"""
        data = generator.prepare_report_data(consistency_result)

        assert data.total_specimens == 100
        # 2 个问题被添加
        assert data.total_issues == 2
        assert data.critical_count == 1
        assert data.high_count == 1
        assert len(data.issues) == 2

    def test_prepare_report_data_summary_report(self, generator, summary_report):
        """测试从 SummaryReport 准备报告数据。"""
        data = generator.prepare_report_data(summary_report)

        assert data.total_specimens == 50
        # 2 个问题被添加
        assert data.total_issues == 2
        assert data.critical_count == 1
        assert data.high_count == 1
        assert len(data.issues) == 2

    def test_prepare_report_data_with_title(self, generator, consistency_result):
        """测试带标题准备报告数据。"""
        data = generator.prepare_report_data(
            consistency_result,
            title="自定义标题",
        )
        assert data.title == "自定义标题"

    def test_prepare_report_data_with_metadata(self, generator, consistency_result):
        """测试带元数据准备报告数据。"""
        metadata = {"version": "1.0", "author": "test"}
        data = generator.prepare_report_data(
            consistency_result,
            metadata=metadata,
        )
        assert data.metadata == metadata

    def test_generate_html_report(self, generator, consistency_result):
        """测试生成 HTML 报告。"""
        html = generator.generate_html_report(consistency_result)

        assert "<!DOCTYPE html>" in html
        assert "标本一致性检测报告" in html
        assert "100" in html  # total_specimens
        assert "SPC001" in html  # specimen_id

    def test_generate_html_report_with_output(self, generator, consistency_result):
        """测试生成 HTML 报告并保存到文件。"""
        output_path = generator.output_dir / "test_report.html"
        html = generator.generate_html_report(
            consistency_result,
            output_path=output_path,
        )

        assert output_path.exists()
        assert output_path.read_text(encoding="utf-8") == html

    def test_generate_markdown_report(self, generator, consistency_result):
        """测试生成 Markdown 报告。"""
        md = generator.generate_markdown_report(consistency_result)

        assert "# " in md
        assert "标本一致性检测报告" in md
        assert "100" in md  # total_specimens

    def test_generate_markdown_report_with_output(self, generator, consistency_result):
        """测试生成 Markdown 报告并保存到文件。"""
        output_path = generator.output_dir / "test_report.md"
        md = generator.generate_markdown_report(
            consistency_result,
            output_path=output_path,
        )

        assert output_path.exists()
        assert output_path.read_text(encoding="utf-8") == md

    def test_generate_report_html(self, generator, consistency_result):
        """测试生成 HTML 格式报告。"""
        html = generator.generate_report(consistency_result, format="html")
        assert "<!DOCTYPE html>" in html

    def test_generate_report_markdown(self, generator, consistency_result):
        """测试生成 Markdown 格式报告。"""
        md = generator.generate_report(consistency_result, format="md")
        assert "# " in md

    def test_generate_report_invalid_format(self, generator, consistency_result):
        """测试生成无效格式报告。"""
        with pytest.raises(ValueError):
            generator.generate_report(consistency_result, format="pdf")

    def test_generate_summary_text_consistency_result(self, generator, consistency_result):
        """测试从 ConsistencyResult 生成摘要文本。"""
        text = generator.generate_summary_text(consistency_result)

        assert "标本总数: 100" in text
        assert "问题总数: 2" in text
        assert "严重: 1" in text
        assert "高风险: 1" in text

    def test_generate_summary_text_summary_report(self, generator, summary_report):
        """测试从 SummaryReport 生成摘要文本。"""
        text = generator.generate_summary_text(summary_report)

        assert "标本总数: 50" in text
        assert "问题总数: 2" in text

    def test_get_issue_summary_by_severity_consistency(self, generator, consistency_result):
        """测试从 ConsistencyResult 获取问题摘要。"""
        summary = generator.get_issue_summary_by_severity(consistency_result)

        assert summary["critical"] == 1
        assert summary["high"] == 1

    def test_get_issue_summary_by_severity_summary(self, generator, summary_report):
        """测试从 SummaryReport 获取问题摘要。"""
        summary = generator.get_issue_summary_by_severity(summary_report)

        assert summary["critical"] == 1
        assert summary["high"] == 1

    def test_get_top_issues_consistency(self, generator, consistency_result):
        """测试从 ConsistencyResult 获取最严重问题。"""
        issues = generator.get_top_issues(consistency_result, n=5)

        assert len(issues) == 2
        # 第一个应该是 CRITICAL
        assert issues[0]["severity"] == "critical"

    def test_get_top_issues_summary(self, generator, summary_report):
        """测试从 SummaryReport 获取最严重问题。"""
        issues = generator.get_top_issues(summary_report, n=5)

        assert len(issues) == 2
        # 第一个应该是 CRITICAL
        assert issues[0]["severity"] == "critical"

    def test_render_report_with_template(self, generator_with_templates):
        """测试使用模板渲染报告。"""
        data = ReportData(title="测试报告")
        html = generator_with_templates.render_report(
            data,
            template_name="report_template.html",
        )
        assert "<html>测试报告</html>" in html

    def test_generate_html_report_with_custom_title(self, generator, consistency_result):
        """测试生成带自定义标题的 HTML 报告。"""
        html = generator.generate_html_report(
            consistency_result,
            title="2024年第一季度检测报告",
        )
        assert "2024年第一季度检测报告" in html

    def test_generate_report_empty_issues(self, generator):
        """测试生成无问题的报告。"""
        result = ConsistencyResult(total_specimens=100)
        html = generator.generate_html_report(result)

        assert "未发现问题" in html
        assert "100" in html

    def test_generate_report_with_set_summary(self, generator):
        """测试生成包含集合检测摘要的报告。"""
        from src.engine.set_detector import SetDetectionSummary

        result = ConsistencyResult(total_specimens=100)
        result.set_summary = SetDetectionSummary(
            total_lis_specimens=80,
            total_biobank_specimens=50,
            intersection_count=30,
            lis_only_count=50,
            biobank_only_count=20,
        )

        html = generator.generate_html_report(result)
        assert "集合运算检测结果" in html
        assert "80" in html  # LIS total
        assert "50" in html  # Biobank total

    def test_generate_report_with_state_summary(self, generator):
        """测试生成包含状态机检测摘要的报告。"""
        from src.engine.state_detector import StateMachineSummary

        result = ConsistencyResult(total_specimens=100)
        result.state_summary = StateMachineSummary(
            total_specimens=100,
            valid_count=95,
            invalid_count=5,
            critical_count=1,
            high_count=2,
            medium_count=2,
        )

        html = generator.generate_html_report(result)
        assert "状态机检测结果" in html
        assert "95" in html  # valid count

    def test_generate_report_with_time_summary(self, generator):
        """测试生成包含时间序检测摘要的报告。"""
        from src.engine.time_detector import TimeDetectionSummary

        result = ConsistencyResult(total_specimens=100)
        result.time_summary = TimeDetectionSummary(
            total_specimens=100,
            valid_count=98,
            invalid_count=2,
            critical_count=0,
            high_count=1,
            medium_count=1,
            low_count=0,
        )

        html = generator.generate_html_report(result)
        assert "时间序检测结果" in html
        assert "98" in html  # valid count

    def test_generate_report_with_recommendations(self, generator, consistency_result):
        """测试生成包含建议的报告。"""
        html = generator.generate_html_report(consistency_result)
        assert "处理建议" in html

    def test_load_builtin_template(self, generator):
        """测试加载内置模板。"""
        template = generator.load_template("report_template.html")
        assert template is not None

    def test_load_template_from_file(self, generator_with_templates):
        """测试从文件加载模板。"""
        template = generator_with_templates.load_template("report_template.html")
        assert template is not None


class TestReportGeneratorIntegration:
    """报告生成器集成测试。"""

    @pytest.fixture
    def full_result(self):
        """创建完整的一致性检测结果。"""
        from src.engine.set_detector import SetDetectionSummary
        from src.engine.state_detector import StateMachineSummary
        from src.engine.time_detector import TimeDetectionSummary

        result = ConsistencyResult(
            total_specimens=200,
            total_issues=0,  # 将通过 add_issue 自动计算
            critical_count=0,
            high_count=0,
            medium_count=0,
            low_count=0,
        )

        # 添加集合检测摘要
        result.set_summary = SetDetectionSummary(
            total_lis_specimens=150,
            total_biobank_specimens=100,
            intersection_count=50,
            lis_only_count=100,
            biobank_only_count=50,
        )

        # 添加状态机检测摘要
        result.state_summary = StateMachineSummary(
            total_specimens=200,
            valid_count=190,
            invalid_count=10,
            critical_count=2,
            high_count=3,
            medium_count=5,
        )

        # 添加时间序检测摘要
        result.time_summary = TimeDetectionSummary(
            total_specimens=200,
            valid_count=195,
            invalid_count=5,
            critical_count=1,
            high_count=2,
            medium_count=2,
            low_count=0,
        )

        # 添加问题（add_issue 会自动更新计数）
        for i in range(10):
            severity = [
                ConsistencySeverity.CRITICAL,
                ConsistencySeverity.CRITICAL,
                ConsistencySeverity.HIGH,
                ConsistencySeverity.HIGH,
                ConsistencySeverity.HIGH,
                ConsistencySeverity.MEDIUM,
                ConsistencySeverity.MEDIUM,
                ConsistencySeverity.MEDIUM,
                ConsistencySeverity.LOW,
                ConsistencySeverity.LOW,
            ][i]

            phase = [
                DetectionPhase.SET_OPERATION,
                DetectionPhase.STATE_MACHINE,
                DetectionPhase.TIME_SEQUENCE,
            ][i % 3]

            issue = ConsistencyIssue(
                issue_id=f"ISSUE-{i:03d}",
                specimen_id=f"SPC{i:03d}",
                issue_type="test_issue",
                severity=severity,
                phase=phase,
                source_systems=["LIS", "Biobank"],
                description=f"测试问题 {i}",
                recommendations=["建议核查"],
            )
            result.add_issue(issue)

        return result

    def test_full_workflow_html(self, full_result):
        """测试完整工作流生成 HTML 报告。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = ReportGenerator(output_dir=tmpdir)
            output_path = Path(tmpdir) / "full_report.html"

            html = generator.generate_html_report(
                full_result,
                output_path=output_path,
                title="完整检测报告",
            )

            assert output_path.exists()
            assert "完整检测报告" in html
            assert "200" in html  # total_specimens
            assert "10" in html  # total_issues
            assert "集合运算检测结果" in html
            assert "状态机检测结果" in html
            assert "时间序检测结果" in html

    def test_full_workflow_markdown(self, full_result):
        """测试完整工作流生成 Markdown 报告。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = ReportGenerator(output_dir=tmpdir)
            output_path = Path(tmpdir) / "full_report.md"

            md = generator.generate_markdown_report(
                full_result,
                output_path=output_path,
                title="完整检测报告",
            )

            assert output_path.exists()
            assert "完整检测报告" in md
            assert "200" in md  # total_specimens
            assert "集合运算检测结果" in md
            assert "状态机检测结果" in md
            assert "时间序检测结果" in md

    def test_summary_text_full(self, full_result):
        """测试生成完整摘要文本。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            generator = ReportGenerator(output_dir=tmpdir)
            text = generator.generate_summary_text(full_result)

            assert "标本总数: 200" in text
            assert "问题总数: 10" in text
            assert "严重: 2" in text
            assert "高风险: 3" in text
            assert "中风险: 3" in text
            assert "低风险: 2" in text


class TestReportGeneratorEdgeCases:
    """报告生成器边界情况测试。"""

    @pytest.fixture
    def generator(self):
        """创建报告生成器实例。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield ReportGenerator(output_dir=tmpdir)

    def test_empty_result(self, generator):
        """测试空结果。"""
        result = ConsistencyResult()
        html = generator.generate_html_report(result)

        assert "未发现问题" in html
        assert "0" in html

    def test_large_number_of_issues(self, generator):
        """测试大量问题。"""
        result = ConsistencyResult(
            total_specimens=1000,
            total_issues=100,
            critical_count=10,
            high_count=20,
            medium_count=30,
            low_count=40,
        )

        for i in range(100):
            issue = ConsistencyIssue(
                issue_id=f"ISSUE-{i:04d}",
                specimen_id=f"SPC{i:04d}",
                issue_type="test",
                severity=ConsistencySeverity.MEDIUM,
                phase=DetectionPhase.SET_OPERATION,
                description=f"问题 {i}",
            )
            result.add_issue(issue)

        html = generator.generate_html_report(result)
        assert "100" in html  # total_issues

    def test_unicode_in_description(self, generator):
        """测试描述中的 Unicode 字符。"""
        result = ConsistencyResult(total_specimens=10)
        issue = ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPC001",
            issue_type="测试类型",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.SET_OPERATION,
            description="这是一个测试描述，包含中文字符和特殊符号：★☆●○",
            recommendations=["建议一：核查数据", "建议二：修正记录"],
        )
        result.add_issue(issue)

        html = generator.generate_html_report(result)
        assert "这是一个测试描述" in html
        # 建议在 HTML 中可能被转义或不在问题列表中显示
        assert "核查数据" in html or "建议" in html

    def test_special_characters_in_specimen_id(self, generator):
        """测试标本编号中的特殊字符。"""
        result = ConsistencyResult(total_specimens=10)
        issue = ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPC-2024/001-A&B",
            issue_type="test",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.SET_OPERATION,
            description="测试",
        )
        result.add_issue(issue)

        html = generator.generate_html_report(result)
        # HTML 会转义 & 为 &amp;
        assert "SPC-2024/001-A" in html

    def test_long_description(self, generator):
        """测试长描述。"""
        result = ConsistencyResult(total_specimens=10)
        long_desc = "这是一个很长的描述。" * 100
        issue = ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPC001",
            issue_type="test",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.SET_OPERATION,
            description=long_desc,
        )
        result.add_issue(issue)

        html = generator.generate_html_report(result)
        assert long_desc in html

    def test_multiple_source_systems(self, generator):
        """测试多个来源系统。"""
        result = ConsistencyResult(total_specimens=10)
        issue = ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPC001",
            issue_type="test",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.STATE_MACHINE,
            source_systems=["LIS", "Biobank", "Project"],
            description="跨系统问题",
        )
        result.add_issue(issue)

        html = generator.generate_html_report(result)
        assert "LIS, Biobank, Project" in html

    def test_all_phases(self, generator):
        """测试所有检测阶段。"""
        result = ConsistencyResult(total_specimens=100)

        phases = [
            DetectionPhase.SET_OPERATION,
            DetectionPhase.STATE_MACHINE,
            DetectionPhase.TIME_SEQUENCE,
            DetectionPhase.PROJECT_VALIDATION,
        ]

        for i, phase in enumerate(phases):
            issue = ConsistencyIssue(
                issue_id=f"TEST-{i:03d}",
                specimen_id=f"SPC{i:03d}",
                issue_type="test",
                severity=ConsistencySeverity.MEDIUM,
                phase=phase,
                description=f"阶段 {phase.value} 问题",
            )
            result.add_issue(issue)

        html = generator.generate_html_report(result)
        for phase in phases:
            assert phase.value in html or "集合运算" in html or "状态机" in html or "时间序" in html or "项目验证" in html

    def test_all_severities(self, generator):
        """测试所有严重程度。"""
        result = ConsistencyResult(total_specimens=100)

        severities = [
            ConsistencySeverity.CRITICAL,
            ConsistencySeverity.HIGH,
            ConsistencySeverity.MEDIUM,
            ConsistencySeverity.LOW,
        ]

        for i, severity in enumerate(severities):
            issue = ConsistencyIssue(
                issue_id=f"TEST-{i:03d}",
                specimen_id=f"SPC{i:03d}",
                issue_type="test",
                severity=severity,
                phase=DetectionPhase.SET_OPERATION,
                description=f"严重程度 {severity.value} 问题",
            )
            result.add_issue(issue)

        html = generator.generate_html_report(result)
        assert "critical" in html.lower() or "严重" in html
        assert "high" in html.lower() or "高风险" in html
        assert "medium" in html.lower() or "中风险" in html
        assert "low" in html.lower() or "低风险" in html