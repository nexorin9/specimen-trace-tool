# -*- coding: utf-8 -*-
"""可视化报告生成器测试。"""

import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.reporters.visualizer import (
    ChartConfig,
    ChartType,
    OutputFormat,
    VisualizationResult,
    Visualizer,
)
from src.models.result import (
    DetectionResult,
    RuleType,
    Severity,
    SeverityStats,
    RuleTypeStats,
    SummaryReport,
)
from src.engine.consistency_engine import (
    ConsistencyResult,
    ConsistencyIssue,
    ConsistencySeverity,
)


# ============== 枚举测试 ==============


class TestChartType:
    """图表类型枚举测试。"""

    def test_chart_type_values(self):
        """测试图表类型枚举值。"""
        assert ChartType.BAR.value == "bar"
        assert ChartType.PIE.value == "pie"
        assert ChartType.LINE.value == "line"
        assert ChartType.SCATTER.value == "scatter"
        assert ChartType.HORIZONTAL_BAR.value == "horizontal_bar"
        assert ChartType.STACKED_BAR.value == "stacked_bar"

    def test_chart_type_from_string(self):
        """测试从字符串创建图表类型。"""
        assert ChartType("bar") == ChartType.BAR
        assert ChartType("pie") == ChartType.PIE


class TestOutputFormat:
    """输出格式枚举测试。"""

    def test_output_format_values(self):
        """测试输出格式枚举值。"""
        assert OutputFormat.PNG.value == "png"
        assert OutputFormat.HTML.value == "html"
        assert OutputFormat.SVG.value == "svg"
        assert OutputFormat.PDF.value == "pdf"

    def test_output_format_from_string(self):
        """测试从字符串创建输出格式。"""
        assert OutputFormat("png") == OutputFormat.PNG
        assert OutputFormat("svg") == OutputFormat.SVG


# ============== 数据类测试 ==============


class TestChartConfig:
    """图表配置测试。"""

    def test_default_config(self):
        """测试默认配置。"""
        config = ChartConfig()
        assert config.title == ""
        assert config.xlabel == ""
        assert config.ylabel == ""
        assert config.figsize == (10, 6)
        assert config.dpi == 100
        assert config.color_scheme == "default"
        assert config.show_legend is True
        assert config.show_grid is True
        assert config.font_family == "SimHei"

    def test_custom_config(self):
        """测试自定义配置。"""
        config = ChartConfig(
            title="测试图表",
            xlabel="X轴",
            ylabel="Y轴",
            figsize=(12, 8),
            dpi=150,
            color_scheme="pastel",
            show_legend=False,
            show_grid=False,
        )
        assert config.title == "测试图表"
        assert config.xlabel == "X轴"
        assert config.ylabel == "Y轴"
        assert config.figsize == (12, 8)
        assert config.dpi == 150
        assert config.color_scheme == "pastel"
        assert config.show_legend is False
        assert config.show_grid is False

    def test_to_dict(self):
        """测试转换为字典。"""
        config = ChartConfig(title="测试")
        result = config.to_dict()
        assert result["title"] == "测试"
        assert "figsize" in result
        assert "dpi" in result


class TestVisualizationResult:
    """可视化结果测试。"""

    def test_default_result(self):
        """测试默认结果。"""
        result = VisualizationResult(
            chart_type=ChartType.BAR,
            title="测试图表",
        )
        assert result.chart_type == ChartType.BAR
        assert result.title == "测试图表"
        assert result.output_path is None
        assert result.format == OutputFormat.PNG
        assert result.data_summary == {}
        assert isinstance(result.generated_time, datetime)

    def test_result_with_path(self):
        """测试带路径的结果。"""
        result = VisualizationResult(
            chart_type=ChartType.PIE,
            title="饼图",
            output_path=Path("/tmp/chart.png"),
            format=OutputFormat.SVG,
            data_summary={"total": 100},
        )
        assert result.chart_type == ChartType.PIE
        assert result.output_path == Path("/tmp/chart.png")
        assert result.format == OutputFormat.SVG
        assert result.data_summary == {"total": 100}

    def test_to_dict(self):
        """测试转换为字典。"""
        result = VisualizationResult(
            chart_type=ChartType.BAR,
            title="测试",
            output_path=Path("/tmp/test.png"),
            data_summary={"count": 10},
        )
        d = result.to_dict()
        assert d["chart_type"] == "bar"
        assert d["title"] == "测试"
        assert "test.png" in d["output_path"]  # 只检查文件名部分
        assert d["format"] == "png"
        assert d["data_summary"] == {"count": 10}


# ============== Visualizer 测试 ==============


class TestVisualizer:
    """可视化生成器测试。"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def visualizer(self, temp_dir):
        """创建可视化生成器实例。"""
        return Visualizer(output_dir=temp_dir)

    @pytest.fixture
    def sample_summary_report(self):
        """创建示例汇总报告。"""
        results = [
            DetectionResult(
                rule_name="规则1",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPC001",
                severity=Severity.CRITICAL,
                description="测试问题1",
            ),
            DetectionResult(
                rule_name="规则2",
                rule_type=RuleType.STATUS,
                specimen_id="SPC002",
                severity=Severity.HIGH,
                description="测试问题2",
            ),
            DetectionResult(
                rule_name="规则3",
                rule_type=RuleType.TIME,
                specimen_id="SPC003",
                severity=Severity.MEDIUM,
                description="测试问题3",
            ),
            DetectionResult(
                rule_name="规则4",
                rule_type=RuleType.CROSS_SYSTEM,
                specimen_id="SPC001",
                severity=Severity.LOW,
                description="测试问题4",
            ),
            DetectionResult(
                rule_name="规则5",
                rule_type=RuleType.PROJECT,
                specimen_id="SPC004",
                severity=Severity.HIGH,
                description="测试问题5",
            ),
        ]

        return SummaryReport(
            total_specimens=100,
            total_issues=5,
            by_severity=SeverityStats(critical=1, high=2, medium=1, low=1),
            by_rule_type=RuleTypeStats(
                existence=1, status=1, time=1, cross_system=1, project=1
            ),
            results=results,
        )

    @pytest.fixture
    def sample_consistency_result(self):
        """创建示例一致性检测结果。"""
        issues = [
            ConsistencyIssue(
                issue_id="ISS001",
                specimen_id="SPC001",
                issue_type="存在性问题",
                severity=ConsistencySeverity.CRITICAL,
                phase="set_operation",
                description="测试问题",
                source_systems=["LIS", "Biobank"],
            ),
        ]

        result = ConsistencyResult(
            total_specimens=50,
            total_issues=3,
        )
        result.issues = issues
        result._critical_count = 1
        result._high_count = 1
        result._medium_count = 1
        return result

    def test_init(self, temp_dir):
        """测试初始化。"""
        visualizer = Visualizer(output_dir=temp_dir)
        assert visualizer.output_dir == Path(temp_dir)
        assert visualizer.default_config is not None

    def test_init_with_config(self, temp_dir):
        """测试带配置初始化。"""
        config = ChartConfig(title="自定义配置", dpi=200)
        visualizer = Visualizer(output_dir=temp_dir, default_config=config)
        assert visualizer.default_config.title == "自定义配置"
        assert visualizer.default_config.dpi == 200

    def test_get_severity_color(self, visualizer):
        """测试获取严重程度颜色。"""
        assert visualizer._get_severity_color("critical") == "#dc3545"
        assert visualizer._get_severity_color("high") == "#fd7e14"
        assert visualizer._get_severity_color("medium") == "#ffc107"
        assert visualizer._get_severity_color("low") == "#28a745"

    def test_get_severity_color_with_scheme(self, visualizer):
        """测试不同颜色方案。"""
        assert visualizer._get_severity_color("critical", "pastel") == "#f8d7da"
        assert visualizer._get_severity_color("high", "dark") == "#bd5600"
        assert visualizer._get_severity_color("medium", "ocean") == "#90e0ef"

    def test_get_rule_type_color(self, visualizer):
        """测试获取规则类型颜色。"""
        assert visualizer._get_rule_type_color("existence") == "#3498db"
        assert visualizer._get_rule_type_color("status") == "#9b59b6"
        assert visualizer._get_rule_type_color("time") == "#e74c3c"

    def test_prepare_severity_data_summary_report(self, visualizer, sample_summary_report):
        """测试准备严重程度数据（SummaryReport）。"""
        data = visualizer._prepare_severity_data(sample_summary_report)
        assert data["严重"] == 1
        assert data["高风险"] == 2
        assert data["中风险"] == 1
        assert data["低风险"] == 1

    def test_prepare_severity_data_consistency_result(
        self, visualizer, sample_consistency_result
    ):
        """测试准备严重程度数据（ConsistencyResult）。"""
        data = visualizer._prepare_severity_data(sample_consistency_result)
        # ConsistencyResult 使用属性访问
        assert data["严重"] == sample_consistency_result.critical_count
        assert data["高风险"] == sample_consistency_result.high_count
        assert data["中风险"] == sample_consistency_result.medium_count

    def test_prepare_rule_type_data(self, visualizer, sample_summary_report):
        """测试准备规则类型数据。"""
        data = visualizer._prepare_rule_type_data(sample_summary_report)
        assert data["存在性规则"] == 1
        assert data["状态规则"] == 1
        assert data["时间规则"] == 1
        assert data["跨系统规则"] == 1
        assert data["项目规则"] == 1

    def test_generate_severity_bar_chart(self, visualizer, sample_summary_report):
        """测试生成严重程度柱状图。"""
        result = visualizer.generate_severity_bar_chart(sample_summary_report)

        assert result.chart_type == ChartType.BAR
        assert result.title == "问题严重程度分布"
        assert result.output_path is not None
        assert result.output_path.exists()
        assert result.data_summary["严重"] == 1
        assert result.data_summary["高风险"] == 2

    def test_generate_severity_bar_chart_custom(self, visualizer, sample_summary_report):
        """测试自定义配置的严重程度柱状图。"""
        config = ChartConfig(
            title="自定义标题",
            figsize=(12, 8),
            dpi=150,
            color_scheme="pastel",
        )
        result = visualizer.generate_severity_bar_chart(
            sample_summary_report,
            title="自定义标题",
            filename="custom_severity",
            config=config,
            format=OutputFormat.SVG,
        )

        assert result.title == "自定义标题"
        assert result.format == OutputFormat.SVG
        assert result.output_path.suffix == ".svg"

    def test_generate_severity_bar_chart_empty(self, visualizer):
        """测试空数据的严重程度柱状图。"""
        empty_report = SummaryReport()
        result = visualizer.generate_severity_bar_chart(empty_report)

        # 空数据时返回包含零值的数据摘要
        assert result.data_summary["严重"] == 0
        assert result.data_summary["高风险"] == 0

    def test_generate_severity_pie_chart(self, visualizer, sample_summary_report):
        """测试生成严重程度饼图。"""
        result = visualizer.generate_severity_pie_chart(sample_summary_report)

        assert result.chart_type == ChartType.PIE
        assert result.title == "问题严重程度占比"
        assert result.output_path is not None
        assert result.output_path.exists()

    def test_generate_severity_pie_chart_empty(self, visualizer):
        """测试空数据的严重程度饼图。"""
        empty_report = SummaryReport()
        result = visualizer.generate_severity_pie_chart(empty_report)

        assert "error" in result.data_summary

    def test_generate_rule_type_bar_chart(self, visualizer, sample_summary_report):
        """测试生成规则类型柱状图。"""
        result = visualizer.generate_rule_type_bar_chart(sample_summary_report)

        assert result.chart_type == ChartType.BAR
        assert result.title == "规则类型问题分布"
        assert result.output_path is not None
        assert result.output_path.exists()

    def test_generate_rule_type_bar_chart_empty(self, visualizer):
        """测试空数据的规则类型柱状图。"""
        empty_report = SummaryReport()
        result = visualizer.generate_rule_type_bar_chart(empty_report)

        assert "error" in result.data_summary

    def test_generate_source_comparison_chart(self, visualizer):
        """测试生成标本来源对比图。"""
        result = visualizer.generate_source_comparison_chart(
            lis_count=100,
            biobank_count=80,
            intersection_count=50,
            lis_only_count=50,
            biobank_only_count=30,
        )

        assert result.title == "标本来源对比"
        assert result.output_path is not None
        assert result.output_path.exists()
        assert result.data_summary["lis_count"] == 100
        assert result.data_summary["biobank_count"] == 80

    def test_generate_source_comparison_chart_custom(self, visualizer):
        """测试自定义配置的标本来源对比图。"""
        result = visualizer.generate_source_comparison_chart(
            lis_count=50,
            biobank_count=30,
            intersection_count=20,
            lis_only_count=30,
            biobank_only_count=10,
            title="自定义标题",
            filename="custom_source",
            format=OutputFormat.PNG,
        )

        assert result.title == "自定义标题"
        assert result.output_path.name == "custom_source.png"

    def test_generate_timeline_chart(self, visualizer, sample_summary_report):
        """测试生成时间线图表。"""
        result = visualizer.generate_timeline_chart(sample_summary_report.results)

        assert result.chart_type == ChartType.STACKED_BAR
        assert result.title == "问题标本时间分布"
        assert result.output_path is not None

    def test_generate_timeline_chart_empty(self, visualizer):
        """测试空数据的时间线图表。"""
        result = visualizer.generate_timeline_chart([])

        assert "error" in result.data_summary

    def test_generate_severity_by_rule_type_chart(self, visualizer, sample_summary_report):
        """测试生成各规则类型问题严重程度分布图。"""
        result = visualizer.generate_severity_by_rule_type_chart(sample_summary_report)

        assert result.chart_type == ChartType.STACKED_BAR
        assert result.title == "各规则类型问题严重程度分布"
        assert result.output_path is not None

    def test_generate_severity_by_rule_type_chart_empty(self, visualizer):
        """测试空数据的各规则类型问题严重程度分布图。"""
        empty_report = SummaryReport()
        result = visualizer.generate_severity_by_rule_type_chart(empty_report)

        assert "error" in result.data_summary

    def test_generate_top_issues_chart(self, visualizer, sample_summary_report):
        """测试生成问题最多的标本排行图。"""
        result = visualizer.generate_top_issues_chart(sample_summary_report.results, n=5)

        assert result.chart_type == ChartType.HORIZONTAL_BAR
        assert result.title == "问题最多的标本 TOP"
        assert result.output_path is not None
        assert "SPC001" in result.data_summary  # SPC001 有 2 个问题

    def test_generate_top_issues_chart_empty(self, visualizer):
        """测试空数据的问题最多的标本排行图。"""
        result = visualizer.generate_top_issues_chart([])

        assert "error" in result.data_summary

    def test_generate_summary_dashboard(self, visualizer, sample_summary_report):
        """测试生成综合概览仪表盘。"""
        result = visualizer.generate_summary_dashboard(
            sample_summary_report,
            lis_count=100,
            biobank_count=80,
            intersection_count=50,
            lis_only_count=50,
            biobank_only_count=30,
        )

        assert result.title == "标本一致性检测概览"
        assert result.output_path is not None
        assert result.output_path.exists()
        assert "severity" in result.data_summary
        assert "rule_type" in result.data_summary
        assert "source" in result.data_summary

    def test_generate_summary_dashboard_consistency_result(
        self, visualizer, sample_consistency_result
    ):
        """测试生成综合概览仪表盘（ConsistencyResult）。"""
        result = visualizer.generate_summary_dashboard(
            sample_consistency_result,
            lis_count=50,
            biobank_count=40,
        )

        assert result.title == "标本一致性检测概览"
        assert result.output_path is not None

    def test_generate_all_charts(self, visualizer, sample_summary_report):
        """测试生成所有图表。"""
        results = visualizer.generate_all_charts(
            sample_summary_report,
            lis_count=100,
            biobank_count=80,
            intersection_count=50,
            lis_only_count=50,
            biobank_only_count=30,
        )

        # 应该生成多个图表
        assert len(results) >= 5

        # 检查所有图表都已保存
        for result in results:
            if result.output_path:
                assert result.output_path.exists()

    def test_generate_all_charts_minimal(self, visualizer):
        """测试生成所有图表（最小数据）。"""
        minimal_report = SummaryReport(
            total_specimens=10,
            total_issues=0,
        )
        results = visualizer.generate_all_charts(minimal_report)

        # 即使没有数据，也应该生成一些图表
        assert len(results) >= 1


# ============== 集成测试 ==============


class TestVisualizerIntegration:
    """可视化生成器集成测试。"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    def test_full_workflow(self, temp_dir):
        """测试完整工作流。"""
        # 创建可视化生成器
        visualizer = Visualizer(output_dir=temp_dir)

        # 创建测试数据
        results = [
            DetectionResult(
                rule_name="存在性检测",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPC001",
                severity=Severity.CRITICAL,
                description="LIS 标本在生物库中不存在",
                source_systems=["LIS"],
            ),
            DetectionResult(
                rule_name="状态检测",
                rule_type=RuleType.STATUS,
                specimen_id="SPC002",
                severity=Severity.HIGH,
                description="已销毁标本在生物库中存在",
                source_systems=["LIS", "Biobank"],
            ),
            DetectionResult(
                rule_name="时间检测",
                rule_type=RuleType.TIME,
                specimen_id="SPC003",
                severity=Severity.MEDIUM,
                description="入库时间早于采样时间",
                source_systems=["LIS", "Biobank"],
            ),
        ]

        report = SummaryReport(
            total_specimens=100,
            total_issues=3,
            by_severity=SeverityStats(critical=1, high=1, medium=1),
            by_rule_type=RuleTypeStats(existence=1, status=1, time=1),
            results=results,
        )

        # 生成所有图表
        chart_results = visualizer.generate_all_charts(
            report,
            lis_count=100,
            biobank_count=80,
            intersection_count=60,
            lis_only_count=40,
            biobank_only_count=20,
        )

        # 验证结果
        assert len(chart_results) >= 5

        # 验证所有图表文件存在
        for result in chart_results:
            if result.output_path and "error" not in result.data_summary:
                assert result.output_path.exists(), f"图表文件不存在: {result.output_path}"

    def test_different_output_formats(self, temp_dir):
        """测试不同输出格式。"""
        visualizer = Visualizer(output_dir=temp_dir)

        report = SummaryReport(
            total_specimens=50,
            total_issues=2,
            by_severity=SeverityStats(high=1, medium=1),
            by_rule_type=RuleTypeStats(existence=1, status=1),
            results=[
                DetectionResult(
                    rule_name="规则1",
                    rule_type=RuleType.EXISTENCE,
                    specimen_id="SPC001",
                    severity=Severity.HIGH,
                    description="测试",
                ),
                DetectionResult(
                    rule_name="规则2",
                    rule_type=RuleType.STATUS,
                    specimen_id="SPC002",
                    severity=Severity.MEDIUM,
                    description="测试",
                ),
            ],
        )

        # 测试 PNG 格式
        png_result = visualizer.generate_severity_bar_chart(
            report, format=OutputFormat.PNG
        )
        assert png_result.output_path.suffix == ".png"

        # 测试 SVG 格式
        svg_result = visualizer.generate_severity_bar_chart(
            report, format=OutputFormat.SVG
        )
        assert svg_result.output_path.suffix == ".svg"

    def test_color_schemes(self, temp_dir):
        """测试不同颜色方案。"""
        visualizer = Visualizer(output_dir=temp_dir)

        report = SummaryReport(
            total_specimens=50,
            total_issues=2,
            by_severity=SeverityStats(critical=1, high=1),
            results=[
                DetectionResult(
                    rule_name="规则1",
                    rule_type=RuleType.EXISTENCE,
                    specimen_id="SPC001",
                    severity=Severity.CRITICAL,
                    description="测试",
                ),
            ],
        )

        # 测试不同颜色方案
        for scheme in ["default", "pastel", "dark", "ocean"]:
            config = ChartConfig(color_scheme=scheme)
            result = visualizer.generate_severity_bar_chart(report, config=config)
            assert result.output_path.exists()


# ============== 边界情况测试 ==============


class TestVisualizerEdgeCases:
    """可视化生成器边界情况测试。"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def visualizer(self, temp_dir):
        """创建可视化生成器实例。"""
        return Visualizer(output_dir=temp_dir)

    def test_all_zero_severity(self, visualizer):
        """测试所有严重程度为零。"""
        report = SummaryReport(
            total_specimens=100,
            total_issues=0,
            by_severity=SeverityStats(),
            results=[],
        )

        result = visualizer.generate_severity_pie_chart(report)
        assert "error" in result.data_summary

    def test_single_severity(self, visualizer):
        """测试单一严重程度。"""
        report = SummaryReport(
            total_specimens=50,
            total_issues=1,
            by_severity=SeverityStats(critical=1),
            results=[
                DetectionResult(
                    rule_name="规则",
                    rule_type=RuleType.EXISTENCE,
                    specimen_id="SPC001",
                    severity=Severity.CRITICAL,
                    description="测试",
                ),
            ],
        )

        result = visualizer.generate_severity_pie_chart(report)
        assert result.output_path.exists()
        assert "严重" in result.data_summary

    def test_large_dataset(self, visualizer):
        """测试大数据集。"""
        # 创建大量检测结果
        results = []
        for i in range(1000):
            severity = [Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW][
                i % 4
            ]
            rule_type = [
                RuleType.EXISTENCE,
                RuleType.STATUS,
                RuleType.TIME,
                RuleType.CROSS_SYSTEM,
                RuleType.PROJECT,
            ][i % 5]

            results.append(
                DetectionResult(
                    rule_name=f"规则{i}",
                    rule_type=rule_type,
                    specimen_id=f"SPC{i:04d}",
                    severity=severity,
                    description=f"测试问题{i}",
                )
            )

        report = SummaryReport(
            total_specimens=1000,
            total_issues=1000,
            by_severity=SeverityStats(critical=250, high=250, medium=250, low=250),
            by_rule_type=RuleTypeStats(
                existence=200, status=200, time=200, cross_system=200, project=200
            ),
            results=results,
        )

        # 生成图表
        result = visualizer.generate_severity_bar_chart(report)
        assert result.output_path.exists()

        result = visualizer.generate_top_issues_chart(results, n=20)
        assert result.output_path.exists()

    def test_unicode_specimen_id(self, visualizer):
        """测试 Unicode 标本编号。"""
        report = SummaryReport(
            total_specimens=2,
            total_issues=2,
            by_severity=SeverityStats(high=2),
            results=[
                DetectionResult(
                    rule_name="规则",
                    rule_type=RuleType.EXISTENCE,
                    specimen_id="标本-001-测试",
                    severity=Severity.HIGH,
                    description="测试 Unicode 编号",
                ),
                DetectionResult(
                    rule_name="规则",
                    rule_type=RuleType.STATUS,
                    specimen_id="样本_αβγ",
                    severity=Severity.HIGH,
                    description="测试特殊字符",
                ),
            ],
        )

        result = visualizer.generate_top_issues_chart(report.results)
        assert result.output_path.exists()

    def test_special_characters_in_description(self, visualizer):
        """测试描述中的特殊字符。"""
        report = SummaryReport(
            total_specimens=1,
            total_issues=1,
            by_severity=SeverityStats(critical=1),
            results=[
                DetectionResult(
                    rule_name="规则<测试>",
                    rule_type=RuleType.EXISTENCE,
                    specimen_id="SPC001",
                    severity=Severity.CRITICAL,
                    description="描述包含<特殊>字符 & 符号 \"引号\"",
                ),
            ],
        )

        result = visualizer.generate_severity_bar_chart(report)
        assert result.output_path.exists()

    def test_long_specimen_id(self, visualizer):
        """测试长标本编号。"""
        long_id = "SPC" + "0" * 100
        report = SummaryReport(
            total_specimens=1,
            total_issues=1,
            by_severity=SeverityStats(high=1),
            results=[
                DetectionResult(
                    rule_name="规则",
                    rule_type=RuleType.EXISTENCE,
                    specimen_id=long_id,
                    severity=Severity.HIGH,
                    description="测试长编号",
                ),
            ],
        )

        result = visualizer.generate_top_issues_chart(report.results)
        assert result.output_path.exists()

    def test_no_intersection(self, visualizer):
        """测试无交集情况。"""
        result = visualizer.generate_source_comparison_chart(
            lis_count=100,
            biobank_count=80,
            intersection_count=0,
            lis_only_count=100,
            biobank_only_count=80,
        )

        assert result.output_path.exists()
        assert result.data_summary["intersection_count"] == 0

    def test_full_intersection(self, visualizer):
        """测试完全交集情况。"""
        result = visualizer.generate_source_comparison_chart(
            lis_count=100,
            biobank_count=100,
            intersection_count=100,
            lis_only_count=0,
            biobank_only_count=0,
        )

        assert result.output_path.exists()
        assert result.data_summary["intersection_count"] == 100
