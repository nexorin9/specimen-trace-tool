# -*- coding: utf-8 -*-
"""可视化报告生成器。

基于检测结果生成可视化图表，支持问题分布、标本来源对比、时间线等图表。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from ..engine.consistency_engine import ConsistencyResult, ConsistencySeverity
from ..models.result import DetectionResult, Severity, SummaryReport


class ChartType(str, Enum):
    """图表类型枚举。"""

    BAR = "bar"  # 柱状图
    PIE = "pie"  # 饼图
    LINE = "line"  # 折线图
    SCATTER = "scatter"  # 散点图
    HORIZONTAL_BAR = "horizontal_bar"  # 水平柱状图
    STACKED_BAR = "stacked_bar"  # 堆叠柱状图


class OutputFormat(str, Enum):
    """输出格式枚举。"""

    PNG = "png"
    HTML = "html"
    SVG = "svg"
    PDF = "pdf"


@dataclass
class ChartConfig:
    """图表配置类。

    Attributes:
        title: 图表标题
        xlabel: X 轴标签
        ylabel: Y 轴标签
        figsize: 图表尺寸
        dpi: 分辨率
        color_scheme: 颜色方案
        show_legend: 是否显示图例
        show_grid: 是否显示网格
        font_family: 字体
    """

    title: str = ""
    xlabel: str = ""
    ylabel: str = ""
    figsize: Tuple[int, int] = (10, 6)
    dpi: int = 100
    color_scheme: str = "default"
    show_legend: bool = True
    show_grid: bool = True
    font_family: str = "SimHei"  # 中文字体

    def to_dict(self) -> Dict[str, Any]:
        """将配置转换为字典。"""
        return {
            "title": self.title,
            "xlabel": self.xlabel,
            "ylabel": self.ylabel,
            "figsize": self.figsize,
            "dpi": self.dpi,
            "color_scheme": self.color_scheme,
            "show_legend": self.show_legend,
            "show_grid": self.show_grid,
            "font_family": self.font_family,
        }


@dataclass
class VisualizationResult:
    """可视化结果类。

    Attributes:
        chart_type: 图表类型
        title: 图表标题
        output_path: 输出路径
        format: 输出格式
        data_summary: 数据摘要
        generated_time: 生成时间
    """

    chart_type: ChartType
    title: str
    output_path: Optional[Path] = None
    format: OutputFormat = OutputFormat.PNG
    data_summary: Dict[str, Any] = field(default_factory=dict)
    generated_time: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """将结果转换为字典。"""
        return {
            "chart_type": self.chart_type.value,
            "title": self.title,
            "output_path": str(self.output_path) if self.output_path else None,
            "format": self.format.value,
            "data_summary": self.data_summary,
            "generated_time": self.generated_time.isoformat(),
        }


class Visualizer:
    """可视化报告生成器。

    基于检测结果生成可视化图表。

    Attributes:
        output_dir: 输出目录
        default_config: 默认图表配置
        color_schemes: 颜色方案映射
    """

    # 预定义颜色方案
    COLOR_SCHEMES = {
        "default": {
            "critical": "#dc3545",  # 红色
            "high": "#fd7e14",  # 橙色
            "medium": "#ffc107",  # 黄色
            "low": "#28a745",  # 绿色
            "none": "#6c757d",  # 灰色
        },
        "pastel": {
            "critical": "#f8d7da",
            "high": "#ffe5d0",
            "medium": "#fff3cd",
            "low": "#d4edda",
            "none": "#e2e3e5",
        },
        "dark": {
            "critical": "#721c24",
            "high": "#bd5600",
            "medium": "#856404",
            "low": "#155724",
            "none": "#383d41",
        },
        "ocean": {
            "critical": "#0077b6",
            "high": "#00b4d8",
            "medium": "#90e0ef",
            "low": "#caf0f8",
            "none": "#03045e",
        },
    }

    # 规则类型颜色
    RULE_TYPE_COLORS = {
        "existence": "#3498db",  # 蓝色
        "status": "#9b59b6",  # 紫色
        "time": "#e74c3c",  # 红色
        "cross_system": "#f39c12",  # 橙色
        "project": "#1abc9c",  # 青色
    }

    # 系统颜色
    SYSTEM_COLORS = {
        "lis": "#3498db",  # 蓝色
        "biobank": "#e74c3c",  # 红色
        "project": "#2ecc71",  # 绿色
        "intersection": "#f39c12",  # 橙色
        "lis_only": "#9b59b6",  # 紫色
        "biobank_only": "#e67e22",  # 深橙色
    }

    def __init__(
        self,
        output_dir: Optional[Union[str, Path]] = None,
        default_config: Optional[ChartConfig] = None,
    ):
        """初始化可视化生成器。

        Args:
            output_dir: 输出目录，默认为 reports/charts/
            default_config: 默认图表配置
        """
        self.output_dir = Path(output_dir or "reports/charts")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.default_config = default_config or ChartConfig()

        # 设置中文字体
        plt.rcParams["font.sans-serif"] = [self.default_config.font_family, "Arial"]
        plt.rcParams["axes.unicode_minus"] = False

    def _get_severity_color(self, severity: str, scheme: str = "default") -> str:
        """获取严重程度对应的颜色。

        Args:
            severity: 严重程度
            scheme: 颜色方案

        Returns:
            颜色代码
        """
        severity_lower = severity.lower()
        return self.COLOR_SCHEMES.get(scheme, self.COLOR_SCHEMES["default"]).get(
            severity_lower, "#6c757d"
        )

    def _get_rule_type_color(self, rule_type: str) -> str:
        """获取规则类型对应的颜色。

        Args:
            rule_type: 规则类型

        Returns:
            颜色代码
        """
        return self.RULE_TYPE_COLORS.get(rule_type.lower(), "#95a5a6")

    def _save_figure(
        self,
        fig: plt.Figure,
        filename: str,
        format: OutputFormat = OutputFormat.PNG,
        dpi: Optional[int] = None,
    ) -> Path:
        """保存图表到文件。

        Args:
            fig: 图表对象
            filename: 文件名
            format: 输出格式
            dpi: 分辨率

        Returns:
            保存的文件路径
        """
        output_path = self.output_dir / f"{filename}.{format.value}"
        fig.savefig(
            output_path,
            format=format.value,
            dpi=dpi or self.default_config.dpi,
            bbox_inches="tight",
            facecolor="white",
            edgecolor="none",
        )
        plt.close(fig)
        return output_path

    def _prepare_severity_data(
        self,
        result: Union[ConsistencyResult, SummaryReport],
    ) -> Dict[str, int]:
        """准备严重程度统计数据。

        Args:
            result: 检测结果

        Returns:
            严重程度统计字典
        """
        if isinstance(result, ConsistencyResult):
            return {
                "严重": result.critical_count,
                "高风险": result.high_count,
                "中风险": result.medium_count,
                "低风险": result.low_count,
            }
        elif isinstance(result, SummaryReport):
            return {
                "严重": result.by_severity.critical,
                "高风险": result.by_severity.high,
                "中风险": result.by_severity.medium,
                "低风险": result.by_severity.low,
            }
        return {}

    def _prepare_rule_type_data(
        self,
        result: Union[ConsistencyResult, SummaryReport],
    ) -> Dict[str, int]:
        """准备规则类型统计数据。

        Args:
            result: 检测结果

        Returns:
            规则类型统计字典
        """
        if isinstance(result, SummaryReport):
            return {
                "存在性规则": result.by_rule_type.existence,
                "状态规则": result.by_rule_type.status,
                "时间规则": result.by_rule_type.time,
                "跨系统规则": result.by_rule_type.cross_system,
                "项目规则": result.by_rule_type.project,
            }
        return {}

    def generate_severity_bar_chart(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        title: str = "问题严重程度分布",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
    ) -> VisualizationResult:
        """生成问题严重程度柱状图。

        Args:
            result: 检测结果
            title: 图表标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式

        Returns:
            可视化结果
        """
        config = config or self.default_config
        data = self._prepare_severity_data(result)

        if not data:
            return VisualizationResult(
                chart_type=ChartType.BAR,
                title=title,
                format=format,
                data_summary={"error": "无数据"},
            )

        # 创建图表
        fig, ax = plt.subplots(figsize=config.figsize)

        # 准备数据
        labels = list(data.keys())
        values = list(data.values())
        colors = [self._get_severity_color(label, config.color_scheme) for label in labels]

        # 绘制柱状图
        bars = ax.bar(labels, values, color=colors, edgecolor="white", linewidth=1.2)

        # 添加数值标签
        for bar, value in zip(bars, values):
            if value > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.5,
                    str(value),
                    ha="center",
                    va="bottom",
                    fontsize=12,
                    fontweight="bold",
                )

        # 设置样式
        ax.set_title(title, fontsize=16, fontweight="bold", pad=20)
        ax.set_xlabel(config.xlabel or "严重程度", fontsize=12)
        ax.set_ylabel(config.ylabel or "问题数量", fontsize=12)

        if config.show_grid:
            ax.yaxis.grid(True, linestyle="--", alpha=0.7)
            ax.set_axisbelow(True)

        # 设置背景
        ax.set_facecolor("#f8f9fa")
        fig.patch.set_facecolor("white")

        plt.tight_layout()

        # 保存图表
        output_path = self._save_figure(fig, filename or "severity_bar_chart", format, config.dpi)

        return VisualizationResult(
            chart_type=ChartType.BAR,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=data,
        )

    def generate_severity_pie_chart(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        title: str = "问题严重程度占比",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
    ) -> VisualizationResult:
        """生成问题严重程度饼图。

        Args:
            result: 检测结果
            title: 图表标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式

        Returns:
            可视化结果
        """
        config = config or self.default_config
        data = self._prepare_severity_data(result)

        # 过滤掉零值
        data = {k: v for k, v in data.items() if v > 0}

        if not data:
            return VisualizationResult(
                chart_type=ChartType.PIE,
                title=title,
                format=format,
                data_summary={"error": "无数据"},
            )

        # 创建图表
        fig, ax = plt.subplots(figsize=config.figsize)

        # 准备数据
        labels = list(data.keys())
        values = list(data.values())
        colors = [self._get_severity_color(label, config.color_scheme) for label in labels]

        # 计算百分比
        total = sum(values)
        percentages = [v / total * 100 for v in values]

        # 绘制饼图
        wedges, texts, autotexts = ax.pie(
            values,
            labels=labels,
            colors=colors,
            autopct=lambda pct: f"{pct:.1f}%\n({int(pct / 100 * total)})",
            startangle=90,
            explode=[0.02] * len(values),
            shadow=True,
            textprops={"fontsize": 11},
        )

        # 设置自动文本样式
        for autotext in autotexts:
            autotext.set_fontsize(10)
            autotext.set_fontweight("bold")

        ax.set_title(title, fontsize=16, fontweight="bold", pad=20)

        # 添加图例
        if config.show_legend:
            ax.legend(
                wedges,
                [f"{l}: {v}" for l, v in zip(labels, values)],
                title="问题数量",
                loc="center left",
                bbox_to_anchor=(1, 0, 0.5, 1),
            )

        plt.tight_layout()

        # 保存图表
        output_path = self._save_figure(fig, filename or "severity_pie_chart", format, config.dpi)

        return VisualizationResult(
            chart_type=ChartType.PIE,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=dict(zip(labels, values)),
        )

    def generate_rule_type_bar_chart(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        title: str = "规则类型问题分布",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
    ) -> VisualizationResult:
        """生成规则类型柱状图。

        Args:
            result: 检测结果
            title: 图表标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式

        Returns:
            可视化结果
        """
        config = config or self.default_config
        data = self._prepare_rule_type_data(result)

        if not data or all(v == 0 for v in data.values()):
            return VisualizationResult(
                chart_type=ChartType.BAR,
                title=title,
                format=format,
                data_summary={"error": "无数据"},
            )

        # 创建图表
        fig, ax = plt.subplots(figsize=config.figsize)

        # 准备数据
        labels = list(data.keys())
        values = list(data.values())
        colors = [
            self._get_rule_type_color(label.replace("规则", "").replace("性", "").lower())
            for label in labels
        ]

        # 绘制柱状图
        bars = ax.bar(labels, values, color=colors, edgecolor="white", linewidth=1.2)

        # 添加数值标签
        for bar, value in zip(bars, values):
            if value > 0:
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.5,
                    str(value),
                    ha="center",
                    va="bottom",
                    fontsize=12,
                    fontweight="bold",
                )

        # 设置样式
        ax.set_title(title, fontsize=16, fontweight="bold", pad=20)
        ax.set_xlabel(config.xlabel or "规则类型", fontsize=12)
        ax.set_ylabel(config.ylabel or "问题数量", fontsize=12)

        # 旋转 x 轴标签
        plt.xticks(rotation=15, ha="right")

        if config.show_grid:
            ax.yaxis.grid(True, linestyle="--", alpha=0.7)
            ax.set_axisbelow(True)

        ax.set_facecolor("#f8f9fa")
        fig.patch.set_facecolor("white")

        plt.tight_layout()

        # 保存图表
        output_path = self._save_figure(fig, filename or "rule_type_bar_chart", format, config.dpi)

        return VisualizationResult(
            chart_type=ChartType.BAR,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=data,
        )

    def generate_source_comparison_chart(
        self,
        lis_count: int,
        biobank_count: int,
        intersection_count: int = 0,
        lis_only_count: int = 0,
        biobank_only_count: int = 0,
        title: str = "标本来源对比",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
    ) -> VisualizationResult:
        """生成标本来源对比图表。

        Args:
            lis_count: LIS 标本总数
            biobank_count: 生物库标本总数
            intersection_count: 交集标本数
            lis_only_count: LIS 独有标本数
            biobank_only_count: 生物库独有标本数
            title: 图表标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式

        Returns:
            可视化结果
        """
        config = config or self.default_config

        # 创建图表
        fig, axes = plt.subplots(1, 2, figsize=(14, 6))

        # 左侧：总量对比柱状图
        ax1 = axes[0]
        categories = ["LIS 系统", "生物库系统"]
        values = [lis_count, biobank_count]
        colors = [self.SYSTEM_COLORS["lis"], self.SYSTEM_COLORS["biobank"]]

        bars = ax1.bar(categories, values, color=colors, edgecolor="white", linewidth=1.2)

        for bar, value in zip(bars, values):
            ax1.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + 0.5,
                str(value),
                ha="center",
                va="bottom",
                fontsize=14,
                fontweight="bold",
            )

        ax1.set_title("标本总量对比", fontsize=14, fontweight="bold", pad=15)
        ax1.set_ylabel("标本数量", fontsize=12)
        ax1.yaxis.grid(True, linestyle="--", alpha=0.7)
        ax1.set_axisbelow(True)
        ax1.set_facecolor("#f8f9fa")

        # 右侧：集合关系柱状图
        ax2 = axes[1]
        set_categories = ["交集标本", "LIS 独有", "生物库独有"]
        set_values = [intersection_count, lis_only_count, biobank_only_count]
        set_colors = [
            self.SYSTEM_COLORS["intersection"],
            self.SYSTEM_COLORS["lis_only"],
            self.SYSTEM_COLORS["biobank_only"],
        ]

        bars2 = ax2.bar(
            set_categories, set_values, color=set_colors, edgecolor="white", linewidth=1.2
        )

        for bar, value in zip(bars2, set_values):
            if value > 0:
                ax2.text(
                    bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.5,
                    str(value),
                    ha="center",
                    va="bottom",
                    fontsize=14,
                    fontweight="bold",
                )

        ax2.set_title("集合关系分布", fontsize=14, fontweight="bold", pad=15)
        ax2.set_ylabel("标本数量", fontsize=12)
        ax2.yaxis.grid(True, linestyle="--", alpha=0.7)
        ax2.set_axisbelow(True)
        ax2.set_facecolor("#f8f9fa")

        fig.suptitle(title, fontsize=16, fontweight="bold", y=1.02)
        fig.patch.set_facecolor("white")

        plt.tight_layout()

        # 保存图表
        output_path = self._save_figure(
            fig, filename or "source_comparison_chart", format, config.dpi
        )

        data_summary = {
            "lis_count": lis_count,
            "biobank_count": biobank_count,
            "intersection_count": intersection_count,
            "lis_only_count": lis_only_count,
            "biobank_only_count": biobank_only_count,
        }

        return VisualizationResult(
            chart_type=ChartType.BAR,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=data_summary,
        )

    def generate_timeline_chart(
        self,
        results: List[DetectionResult],
        title: str = "问题标本时间分布",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
        time_field: str = "detected_time",
    ) -> VisualizationResult:
        """生成问题标本时间线图表。

        Args:
            results: 检测结果列表
            title: 图表标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式
            time_field: 时间字段

        Returns:
            可视化结果
        """
        config = config or self.default_config

        if not results:
            return VisualizationResult(
                chart_type=ChartType.LINE,
                title=title,
                format=format,
                data_summary={"error": "无数据"},
            )

        # 提取时间数据
        time_data: Dict[str, Dict[str, int]] = {}

        for result in results:
            time_value = getattr(result, time_field, None)
            if time_value is None:
                continue

            if isinstance(time_value, str):
                time_value = datetime.fromisoformat(time_value)
            elif not isinstance(time_value, datetime):
                continue

            # 按日期分组
            date_key = time_value.strftime("%Y-%m-%d")
            severity = result.severity.value

            if date_key not in time_data:
                time_data[date_key] = {"critical": 0, "high": 0, "medium": 0, "low": 0}

            time_data[date_key][severity] = time_data[date_key].get(severity, 0) + 1

        if not time_data:
            return VisualizationResult(
                chart_type=ChartType.LINE,
                title=title,
                format=format,
                data_summary={"error": "无有效时间数据"},
            )

        # 创建图表
        fig, ax = plt.subplots(figsize=config.figsize)

        # 准备数据
        dates = sorted(time_data.keys())
        x = range(len(dates))

        severities = ["critical", "high", "medium", "low"]
        severity_labels = ["严重", "高风险", "中风险", "低风险"]
        colors = [
            self._get_severity_color("critical", config.color_scheme),
            self._get_severity_color("high", config.color_scheme),
            self._get_severity_color("medium", config.color_scheme),
            self._get_severity_color("low", config.color_scheme),
        ]

        # 绘制堆叠柱状图
        bottom = np.zeros(len(dates))
        for severity, label, color in zip(severities, severity_labels, colors):
            values = [time_data[d].get(severity, 0) for d in dates]
            ax.bar(x, values, bottom=bottom, label=label, color=color, edgecolor="white")
            bottom += np.array(values)

        # 设置样式
        ax.set_title(title, fontsize=16, fontweight="bold", pad=20)
        ax.set_xlabel(config.xlabel or "日期", fontsize=12)
        ax.set_ylabel(config.ylabel or "问题数量", fontsize=12)

        # 设置 x 轴标签
        ax.set_xticks(x)
        ax.set_xticklabels(dates, rotation=45, ha="right")

        if config.show_legend:
            ax.legend(title="严重程度", loc="upper right")

        if config.show_grid:
            ax.yaxis.grid(True, linestyle="--", alpha=0.7)
            ax.set_axisbelow(True)

        ax.set_facecolor("#f8f9fa")
        fig.patch.set_facecolor("white")

        plt.tight_layout()

        # 保存图表
        output_path = self._save_figure(fig, filename or "timeline_chart", format, config.dpi)

        # 计算数据摘要
        data_summary = {
            "total_dates": len(dates),
            "date_range": f"{dates[0]} ~ {dates[-1]}" if dates else "",
            "total_issues": sum(sum(v.values()) for v in time_data.values()),
        }

        return VisualizationResult(
            chart_type=ChartType.STACKED_BAR,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=data_summary,
        )

    def generate_severity_by_rule_type_chart(
        self,
        result: SummaryReport,
        title: str = "各规则类型问题严重程度分布",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
    ) -> VisualizationResult:
        """生成各规则类型问题严重程度分布图。

        Args:
            result: 检测结果
            title: 图表标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式

        Returns:
            可视化结果
        """
        config = config or self.default_config

        # 按规则类型和严重程度分组统计
        rule_severity_data: Dict[str, Dict[str, int]] = {}

        for r in result.results:
            rule_type = r.rule_type.value
            severity = r.severity.value

            if rule_type not in rule_severity_data:
                rule_severity_data[rule_type] = {
                    "critical": 0,
                    "high": 0,
                    "medium": 0,
                    "low": 0,
                }

            rule_severity_data[rule_type][severity] = (
                rule_severity_data[rule_type].get(severity, 0) + 1
            )

        if not rule_severity_data:
            return VisualizationResult(
                chart_type=ChartType.STACKED_BAR,
                title=title,
                format=format,
                data_summary={"error": "无数据"},
            )

        # 创建图表
        fig, ax = plt.subplots(figsize=config.figsize)

        # 准备数据
        rule_types = list(rule_severity_data.keys())
        x = np.arange(len(rule_types))
        width = 0.6

        severities = ["critical", "high", "medium", "low"]
        severity_labels = ["严重", "高风险", "中风险", "低风险"]
        colors = [
            self._get_severity_color("critical", config.color_scheme),
            self._get_severity_color("high", config.color_scheme),
            self._get_severity_color("medium", config.color_scheme),
            self._get_severity_color("low", config.color_scheme),
        ]

        # 绘制堆叠柱状图
        bottom = np.zeros(len(rule_types))
        for severity, label, color in zip(severities, severity_labels, colors):
            values = [rule_severity_data[rt].get(severity, 0) for rt in rule_types]
            ax.bar(x, values, width, bottom=bottom, label=label, color=color, edgecolor="white")
            bottom += np.array(values)

        # 设置样式
        ax.set_title(title, fontsize=16, fontweight="bold", pad=20)
        ax.set_xlabel(config.xlabel or "规则类型", fontsize=12)
        ax.set_ylabel(config.ylabel or "问题数量", fontsize=12)

        # 设置 x 轴标签
        rule_type_labels = {
            "existence": "存在性",
            "status": "状态",
            "time": "时间",
            "cross_system": "跨系统",
            "project": "项目",
        }
        ax.set_xticks(x)
        ax.set_xticklabels(
            [rule_type_labels.get(rt, rt) for rt in rule_types], rotation=15, ha="right"
        )

        if config.show_legend:
            ax.legend(title="严重程度", loc="upper right")

        if config.show_grid:
            ax.yaxis.grid(True, linestyle="--", alpha=0.7)
            ax.set_axisbelow(True)

        ax.set_facecolor("#f8f9fa")
        fig.patch.set_facecolor("white")

        plt.tight_layout()

        # 保存图表
        output_path = self._save_figure(
            fig, filename or "severity_by_rule_type_chart", format, config.dpi
        )

        return VisualizationResult(
            chart_type=ChartType.STACKED_BAR,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=rule_severity_data,
        )

    def generate_top_issues_chart(
        self,
        results: List[DetectionResult],
        n: int = 10,
        title: str = "问题最多的标本 TOP",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
    ) -> VisualizationResult:
        """生成问题最多的标本排行图。

        Args:
            results: 检测结果列表
            n: 显示数量
            title: 图表标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式

        Returns:
            可视化结果
        """
        config = config or self.default_config

        if not results:
            return VisualizationResult(
                chart_type=ChartType.HORIZONTAL_BAR,
                title=title,
                format=format,
                data_summary={"error": "无数据"},
            )

        # 统计每个标本的问题数量
        specimen_issue_count: Dict[str, int] = {}
        for r in results:
            specimen_id = r.specimen_id
            specimen_issue_count[specimen_id] = specimen_issue_count.get(specimen_id, 0) + 1

        # 排序并取前 N 个
        sorted_specimens = sorted(specimen_issue_count.items(), key=lambda x: x[1], reverse=True)[
            :n
        ]

        if not sorted_specimens:
            return VisualizationResult(
                chart_type=ChartType.HORIZONTAL_BAR,
                title=title,
                format=format,
                data_summary={"error": "无数据"},
            )

        # 创建图表
        fig, ax = plt.subplots(figsize=config.figsize)

        # 准备数据
        specimen_ids = [s[0] for s in sorted_specimens]
        counts = [s[1] for s in sorted_specimens]

        # 颜色渐变
        colors = plt.cm.RdYlGn_r(np.linspace(0.2, 0.8, len(specimen_ids)))

        # 绘制水平柱状图
        bars = ax.barh(range(len(specimen_ids)), counts, color=colors, edgecolor="white")

        # 添加数值标签
        for i, (bar, count) in enumerate(zip(bars, counts)):
            ax.text(
                bar.get_width() + 0.1,
                bar.get_y() + bar.get_height() / 2,
                str(count),
                ha="left",
                va="center",
                fontsize=11,
                fontweight="bold",
            )

        # 设置样式
        ax.set_title(f"{title} {n}", fontsize=16, fontweight="bold", pad=20)
        ax.set_xlabel(config.xlabel or "问题数量", fontsize=12)
        ax.set_ylabel(config.ylabel or "标本编号", fontsize=12)

        ax.set_yticks(range(len(specimen_ids)))
        ax.set_yticklabels(specimen_ids)

        if config.show_grid:
            ax.xaxis.grid(True, linestyle="--", alpha=0.7)
            ax.set_axisbelow(True)

        ax.invert_yaxis()  # 最多的在上面
        ax.set_facecolor("#f8f9fa")
        fig.patch.set_facecolor("white")

        plt.tight_layout()

        # 保存图表
        output_path = self._save_figure(fig, filename or "top_issues_chart", format, config.dpi)

        data_summary = dict(sorted_specimens)

        return VisualizationResult(
            chart_type=ChartType.HORIZONTAL_BAR,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=data_summary,
        )

    def generate_summary_dashboard(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        lis_count: int = 0,
        biobank_count: int = 0,
        intersection_count: int = 0,
        lis_only_count: int = 0,
        biobank_only_count: int = 0,
        title: str = "标本一致性检测概览",
        filename: Optional[str] = None,
        config: Optional[ChartConfig] = None,
        format: OutputFormat = OutputFormat.PNG,
    ) -> VisualizationResult:
        """生成综合概览仪表盘。

        Args:
            result: 检测结果
            lis_count: LIS 标本总数
            biobank_count: 生物库标本总数
            intersection_count: 交集标本数
            lis_only_count: LIS 独有标本数
            biobank_only_count: 生物库独有标本数
            title: 仪表盘标题
            filename: 输出文件名
            config: 图表配置
            format: 输出格式

        Returns:
            可视化结果
        """
        config = config or self.default_config

        # 创建 2x2 子图
        fig, axes = plt.subplots(2, 2, figsize=(16, 12))

        # 1. 严重程度饼图（左上）
        ax1 = axes[0, 0]
        severity_data = self._prepare_severity_data(result)
        severity_data = {k: v for k, v in severity_data.items() if v > 0}

        if severity_data:
            labels = list(severity_data.keys())
            values = list(severity_data.values())
            colors = [self._get_severity_color(label, config.color_scheme) for label in labels]
            ax1.pie(
                values,
                labels=labels,
                colors=colors,
                autopct="%1.1f%%",
                startangle=90,
                explode=[0.02] * len(values),
            )
            ax1.set_title("问题严重程度分布", fontsize=14, fontweight="bold")
        else:
            ax1.text(0.5, 0.5, "无问题数据", ha="center", va="center", fontsize=14)
            ax1.set_title("问题严重程度分布", fontsize=14, fontweight="bold")

        # 2. 规则类型柱状图（右上）
        ax2 = axes[0, 1]
        rule_type_data = self._prepare_rule_type_data(result)

        if rule_type_data and any(v > 0 for v in rule_type_data.values()):
            labels = list(rule_type_data.keys())
            values = list(rule_type_data.values())
            colors = [
                self._get_rule_type_color(label.replace("规则", "").replace("性", "").lower())
                for label in labels
            ]
            bars = ax2.bar(range(len(labels)), values, color=colors)
            ax2.set_xticks(range(len(labels)))
            ax2.set_xticklabels(labels, rotation=30, ha="right", fontsize=10)
            ax2.set_title("规则类型问题分布", fontsize=14, fontweight="bold")
            ax2.set_ylabel("问题数量")

            for bar, value in zip(bars, values):
                if value > 0:
                    ax2.text(
                        bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.2,
                        str(value),
                        ha="center",
                        va="bottom",
                        fontsize=10,
                    )
        else:
            ax2.text(0.5, 0.5, "无规则类型数据", ha="center", va="center", fontsize=14)
            ax2.set_title("规则类型问题分布", fontsize=14, fontweight="bold")

        # 3. 标本来源对比（左下）
        ax3 = axes[1, 0]
        if lis_count > 0 or biobank_count > 0:
            categories = ["LIS", "生物库", "交集", "LIS独有", "生物库独有"]
            values = [
                lis_count,
                biobank_count,
                intersection_count,
                lis_only_count,
                biobank_only_count,
            ]
            colors = [
                self.SYSTEM_COLORS["lis"],
                self.SYSTEM_COLORS["biobank"],
                self.SYSTEM_COLORS["intersection"],
                self.SYSTEM_COLORS["lis_only"],
                self.SYSTEM_COLORS["biobank_only"],
            ]
            bars = ax3.bar(categories, values, color=colors)
            ax3.set_title("标本来源对比", fontsize=14, fontweight="bold")
            ax3.set_ylabel("标本数量")
            plt.sca(ax3)
            plt.xticks(rotation=15, ha="right")

            for bar, value in zip(bars, values):
                if value > 0:
                    ax3.text(
                        bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.2,
                        str(value),
                        ha="center",
                        va="bottom",
                        fontsize=10,
                    )
        else:
            ax3.text(0.5, 0.5, "无来源数据", ha="center", va="center", fontsize=14)
            ax3.set_title("标本来源对比", fontsize=14, fontweight="bold")

        # 4. 统计摘要（右下）
        ax4 = axes[1, 1]
        ax4.axis("off")

        # 准备统计文本
        if isinstance(result, ConsistencyResult):
            stats_text = f"""
检测统计摘要
{'=' * 30}

标本总数: {result.total_specimens}
问题总数: {result.total_issues}

严重程度统计:
  - 严重: {result.critical_count}
  - 高风险: {result.high_count}
  - 中风险: {result.medium_count}
  - 低风险: {result.low_count}

执行耗时: {result.execution_time_ms} ms
"""
        else:
            stats_text = f"""
检测统计摘要
{'=' * 30}

标本总数: {result.total_specimens}
问题总数: {result.total_issues}
问题比例: {result.get_issue_ratio():.2%}

严重程度统计:
  - 严重: {result.by_severity.critical}
  - 高风险: {result.by_severity.high}
  - 中风险: {result.by_severity.medium}
  - 低风险: {result.by_severity.low}

执行耗时: {result.execution_time_ms} ms
"""

        ax4.text(
            0.1,
            0.9,
            stats_text,
            transform=ax4.transAxes,
            fontsize=12,
            verticalalignment="top",
            fontfamily="monospace",
            bbox=dict(boxstyle="round", facecolor="#f8f9fa", edgecolor="#dee2e6"),
        )
        ax4.set_title("统计摘要", fontsize=14, fontweight="bold")

        fig.suptitle(title, fontsize=18, fontweight="bold", y=0.98)
        fig.patch.set_facecolor("white")

        plt.tight_layout(rect=[0, 0, 1, 0.96])

        # 保存图表
        output_path = self._save_figure(fig, filename or "summary_dashboard", format, config.dpi)

        data_summary = {
            "severity": severity_data,
            "rule_type": rule_type_data,
            "source": {
                "lis_count": lis_count,
                "biobank_count": biobank_count,
                "intersection_count": intersection_count,
                "lis_only_count": lis_only_count,
                "biobank_only_count": biobank_only_count,
            },
        }

        return VisualizationResult(
            chart_type=ChartType.BAR,
            title=title,
            output_path=output_path,
            format=format,
            data_summary=data_summary,
        )

    def generate_all_charts(
        self,
        result: Union[ConsistencyResult, SummaryReport],
        lis_count: int = 0,
        biobank_count: int = 0,
        intersection_count: int = 0,
        lis_only_count: int = 0,
        biobank_only_count: int = 0,
        format: OutputFormat = OutputFormat.PNG,
    ) -> List[VisualizationResult]:
        """生成所有图表。

        Args:
            result: 检测结果
            lis_count: LIS 标本总数
            biobank_count: 生物库标本总数
            intersection_count: 交集标本数
            lis_only_count: LIS 独有标本数
            biobank_only_count: 生物库独有标本数
            format: 输出格式

        Returns:
            可视化结果列表
        """
        results = []

        # 1. 严重程度柱状图
        results.append(self.generate_severity_bar_chart(result, format=format))

        # 2. 严重程度饼图
        results.append(self.generate_severity_pie_chart(result, format=format))

        # 3. 规则类型柱状图（仅 SummaryReport）
        if isinstance(result, SummaryReport):
            results.append(self.generate_rule_type_bar_chart(result, format=format))
            results.append(self.generate_severity_by_rule_type_chart(result, format=format))

        # 4. 标本来源对比图
        if lis_count > 0 or biobank_count > 0:
            results.append(
                self.generate_source_comparison_chart(
                    lis_count,
                    biobank_count,
                    intersection_count,
                    lis_only_count,
                    biobank_only_count,
                    format=format,
                )
            )

        # 5. 时间线图（仅 SummaryReport）
        if isinstance(result, SummaryReport) and result.results:
            results.append(self.generate_timeline_chart(result.results, format=format))
            results.append(self.generate_top_issues_chart(result.results, format=format))

        # 6. 综合概览仪表盘
        results.append(
            self.generate_summary_dashboard(
                result,
                lis_count,
                biobank_count,
                intersection_count,
                lis_only_count,
                biobank_only_count,
                format=format,
            )
        )

        return results
