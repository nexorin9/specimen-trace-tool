# -*- coding: utf-8 -*-
"""报告生成器模块。

提供差异报告生成功能，支持 HTML 和 Markdown 格式。
提供可视化图表生成功能，支持问题分布、标本来源对比、时间线等图表。
提供报告导出功能，支持 HTML、Markdown、Excel、JSON、CSV 格式。
"""

from .exporter import ExportFormat, ExportOptions, ExportResult, ReportExporter
from .report_generator import ReportGenerator
from .visualizer import ChartConfig, ChartType, OutputFormat, VisualizationResult, Visualizer

__all__ = [
    "ReportGenerator",
    "Visualizer",
    "ChartConfig",
    "ChartType",
    "OutputFormat",
    "VisualizationResult",
    "ReportExporter",
    "ExportFormat",
    "ExportOptions",
    "ExportResult",
]
