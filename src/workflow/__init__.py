# -*- coding: utf-8 -*-
"""工作流模块。

实现从数据采集到报告生成的完整工作流。
"""

from .pipeline import Pipeline, PipelineResult, PipelineStage

__all__ = [
    "Pipeline",
    "PipelineResult",
    "PipelineStage",
]
