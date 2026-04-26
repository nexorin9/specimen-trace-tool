# -*- coding: utf-8 -*-
"""工作流管道模块。

实现从数据采集到报告生成的完整工作流管道。
"""

import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

from ..collectors.coordinator import CollectionSummary, DataCollectorCoordinator
from ..config.config_manager import ConfigManager
from ..engine.consistency_engine import ConsistencyEngine, ConsistencyResult
from ..models import AppConfig, BiobankSpecimen, LISSpecimen, ResearchProject
from ..processors.aligner import AlignmentStats, SpecimenAligner
from ..processors.cleaner import CleaningStats, DataCleaner
from ..reporters.report_generator import ReportGenerator
from ..reporters.visualizer import Visualizer
from ..utils.logger import setup_logger

logger = logging.getLogger(__name__)


class PipelineStage(str, Enum):
    """工作流阶段枚举。"""

    INIT = "init"  # 初始化
    COLLECT = "collect"  # 数据采集
    CLEAN = "clean"  # 数据清洗
    ALIGN = "align"  # 编码对齐
    DETECT = "detect"  # 一致性检测
    REPORT = "report"  # 报告生成
    COMPLETE = "complete"  # 完成
    ERROR = "error"  # 错误


@dataclass
class StageResult:
    """单个阶段的执行结果。

    Attributes:
        stage: 阶段名称
        success: 是否成功
        start_time: 开始时间
        end_time: 结束时间
        duration: 耗时（秒）
        message: 结果消息
        data: 阶段数据
        error: 错误信息
    """

    stage: PipelineStage
    success: bool = False
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    duration: float = 0.0
    message: str = ""
    data: Any = None
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含阶段结果的字典
        """
        return {
            "stage": self.stage.value,
            "success": self.success,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration": self.duration,
            "message": self.message,
            "error": self.error,
        }


@dataclass
class PipelineResult:
    """工作流管道执行结果。

    Attributes:
        success: 是否成功
        start_time: 开始时间
        end_time: 结束时间
        duration: 总耗时（秒）
        current_stage: 当前阶段
        stage_results: 各阶段结果
        collection_summary: 数据采集汇总
        cleaning_stats: 数据清洗统计
        alignment_stats: 编码对齐统计
        consistency_result: 一致性检测结果
        report_path: 报告文件路径
        error: 错误信息
        metadata: 元数据
    """

    success: bool = False
    start_time: datetime = field(default_factory=datetime.now)
    end_time: Optional[datetime] = None
    duration: float = 0.0
    current_stage: PipelineStage = PipelineStage.INIT
    stage_results: List[StageResult] = field(default_factory=list)
    collection_summary: Optional[CollectionSummary] = None
    cleaning_stats: Optional[CleaningStats] = None
    alignment_stats: Optional[AlignmentStats] = None
    consistency_result: Optional[ConsistencyResult] = None
    report_path: Optional[str] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含管道结果的字典
        """
        return {
            "success": self.success,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration": self.duration,
            "current_stage": self.current_stage.value,
            "stage_results": [r.to_dict() for r in self.stage_results],
            "collection_summary": (
                self.collection_summary.to_dict() if self.collection_summary else None
            ),
            "cleaning_stats": (self.cleaning_stats.to_dict() if self.cleaning_stats else None),
            "alignment_stats": (self.alignment_stats.to_dict() if self.alignment_stats else None),
            "consistency_result": (
                self.consistency_result.to_dict() if self.consistency_result else None
            ),
            "report_path": self.report_path,
            "error": self.error,
            "metadata": self.metadata,
        }

    def get_summary(self) -> str:
        """获取结果摘要。

        Returns:
            摘要文本
        """
        lines = [
            f"工作流执行{'成功' if self.success else '失败'}",
            f"总耗时: {self.duration:.2f} 秒",
            "",
            "各阶段耗时:",
        ]

        for stage_result in self.stage_results:
            status = "✓" if stage_result.success else "✗"
            lines.append(f"  {status} {stage_result.stage.value}: {stage_result.duration:.2f}s")

        if self.collection_summary:
            lines.extend(
                [
                    "",
                    "数据采集:",
                    f"  系统数: {self.collection_summary.total_systems}",
                    f"  标本总数: {self.collection_summary.total_specimens}",
                    f"  LIS 标本: {len(self.collection_summary.lis_specimens)}",
                    f"  生物库标本: {len(self.collection_summary.biobank_specimens)}",
                ]
            )

        if self.consistency_result:
            lines.extend(
                [
                    "",
                    "一致性检测:",
                    f"  标本总数: {self.consistency_result.total_specimens}",
                    f"  问题总数: {self.consistency_result.total_issues}",
                    f"  严重: {self.consistency_result.critical_count}",
                    f"  高风险: {self.consistency_result.high_count}",
                    f"  中风险: {self.consistency_result.medium_count}",
                    f"  低风险: {self.consistency_result.low_count}",
                ]
            )

        return "\n".join(lines)


class Pipeline:
    """工作流管道。

    执行从数据采集到报告生成的完整工作流。

    Attributes:
        config: 应用配置
        config_manager: 配置管理器
        output_dir: 输出目录
        report_format: 报告格式
        enable_charts: 是否生成图表
        parallel_collect: 是否并行采集
        verbose: 是否详细输出
        _coordinator: 数据采集协调器
        _cleaner: 数据清洗器
        _aligner: 编码对齐器
        _engine: 一致性检测引擎
        _report_generator: 报告生成器
        _visualizer: 可视化生成器
        _progress_callback: 进度回调函数
    """

    def __init__(
        self,
        config: Optional[AppConfig] = None,
        config_path: Optional[Union[str, Path]] = None,
        output_dir: Optional[Union[str, Path]] = None,
        report_format: str = "html",
        enable_charts: bool = True,
        parallel_collect: bool = True,
        verbose: bool = False,
        log_level: str = "INFO",
        progress_callback: Optional[Callable[[PipelineStage, str, float], None]] = None,
    ):
        """初始化工作流管道。

        Args:
            config: 应用配置
            config_path: 配置文件路径
            output_dir: 输出目录
            report_format: 报告格式（html/markdown/json）
            enable_charts: 是否生成图表
            parallel_collect: 是否并行采集
            verbose: 是否详细输出
            log_level: 日志级别
            progress_callback: 进度回调函数 (stage, message, progress)
        """
        # 加载配置
        if config is not None:
            self.config = config
        elif config_path is not None:
            self.config_manager = ConfigManager.from_file(config_path)
            self.config = self.config_manager.config
        else:
            self.config_manager = ConfigManager.create_default()
            self.config = self.config_manager.config

        # 设置输出目录
        self.output_dir = Path(output_dir or self.config.output.output_dir or "output")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 设置报告格式
        self.report_format = report_format
        self.enable_charts = enable_charts
        self.parallel_collect = parallel_collect
        self.verbose = verbose
        self._progress_callback = progress_callback

        # 设置日志
        setup_logger(
            name="specimen_trace",
            level=log_level,
            log_dir=str(self.output_dir / "logs"),
        )

        # 初始化各组件
        self._coordinator: Optional[DataCollectorCoordinator] = None
        self._cleaner = DataCleaner()
        self._aligner = SpecimenAligner()
        self._engine = ConsistencyEngine()
        self._report_generator = ReportGenerator(output_dir=self.output_dir / "reports")
        self._visualizer: Optional[Visualizer] = None

        if self.enable_charts:
            self._visualizer = Visualizer(output_dir=self.output_dir / "charts")

    def _report_progress(
        self,
        stage: PipelineStage,
        message: str,
        progress: float = 0.0,
    ) -> None:
        """报告进度。

        Args:
            stage: 当前阶段
            message: 进度消息
            progress: 进度百分比（0-100）
        """
        logger.info(f"[{stage.value}] {message} ({progress:.0f}%)")
        if self._progress_callback:
            self._progress_callback(stage, message, progress)

    def run(
        self,
        skip_collect: bool = False,
        collected_data: Optional[CollectionSummary] = None,
    ) -> PipelineResult:
        """执行完整工作流。

        Args:
            skip_collect: 是否跳过数据采集（使用已有数据）
            collected_data: 已采集的数据（skip_collect=True 时使用）

        Returns:
            工作流执行结果
        """
        result = PipelineResult()
        start_time = datetime.now()

        try:
            # 阶段1：初始化
            result.current_stage = PipelineStage.INIT
            stage_result = self._run_init_stage()
            result.stage_results.append(stage_result)

            if not stage_result.success:
                result.error = stage_result.error
                result.current_stage = PipelineStage.ERROR
                return self._finalize_result(result, start_time)

            # 阶段2：数据采集
            result.current_stage = PipelineStage.COLLECT
            if skip_collect and collected_data is not None:
                result.collection_summary = collected_data
                stage_result = StageResult(
                    stage=PipelineStage.COLLECT,
                    success=True,
                    message="使用已采集的数据",
                )
            else:
                stage_result = self._run_collect_stage()
                result.collection_summary = stage_result.data

            result.stage_results.append(stage_result)

            if not stage_result.success:
                result.error = stage_result.error
                result.current_stage = PipelineStage.ERROR
                return self._finalize_result(result, start_time)

            # 阶段3：数据清洗
            result.current_stage = PipelineStage.CLEAN
            stage_result = self._run_clean_stage(result.collection_summary)
            result.stage_results.append(stage_result)
            result.cleaning_stats = stage_result.data.get("stats")

            if not stage_result.success:
                result.error = stage_result.error
                result.current_stage = PipelineStage.ERROR
                return self._finalize_result(result, start_time)

            # 更新清洗后的数据
            cleaned_data = stage_result.data

            # 阶段4：编码对齐
            result.current_stage = PipelineStage.ALIGN
            stage_result = self._run_align_stage(cleaned_data)
            result.stage_results.append(stage_result)
            result.alignment_stats = stage_result.data.get("stats")

            if not stage_result.success:
                result.error = stage_result.error
                result.current_stage = PipelineStage.ERROR
                return self._finalize_result(result, start_time)

            # 阶段5：一致性检测
            result.current_stage = PipelineStage.DETECT
            stage_result = self._run_detect_stage(cleaned_data)
            result.stage_results.append(stage_result)
            result.consistency_result = stage_result.data

            if not stage_result.success:
                result.error = stage_result.error
                result.current_stage = PipelineStage.ERROR
                return self._finalize_result(result, start_time)

            # 阶段6：报告生成
            result.current_stage = PipelineStage.REPORT
            stage_result = self._run_report_stage(result.consistency_result)
            result.stage_results.append(stage_result)
            result.report_path = stage_result.data

            if not stage_result.success:
                result.error = stage_result.error
                result.current_stage = PipelineStage.ERROR
                return self._finalize_result(result, start_time)

            # 完成
            result.current_stage = PipelineStage.COMPLETE
            result.success = True

        except Exception as e:
            logger.exception("工作流执行失败")
            result.error = str(e)
            result.current_stage = PipelineStage.ERROR

        return self._finalize_result(result, start_time)

    def _finalize_result(
        self,
        result: PipelineResult,
        start_time: datetime,
    ) -> PipelineResult:
        """完成结果并计算统计信息。

        Args:
            result: 管道结果
            start_time: 开始时间

        Returns:
            更新后的管道结果
        """
        end_time = datetime.now()
        result.end_time = end_time
        result.duration = (end_time - start_time).total_seconds()

        # 保存结果到文件
        result_path = self.output_dir / "pipeline_result.json"
        try:
            with open(result_path, "w", encoding="utf-8") as f:
                json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
            logger.info(f"工作流结果已保存到: {result_path}")
        except Exception as e:
            logger.warning(f"保存工作流结果失败: {e}")

        return result

    def _run_init_stage(self) -> StageResult:
        """执行初始化阶段。

        Returns:
            阶段结果
        """
        stage_start = datetime.now()
        self._report_progress(PipelineStage.INIT, "初始化工作流组件...", 0)

        try:
            # 初始化数据采集协调器
            self._coordinator = DataCollectorCoordinator(self.config)

            # 获取可用系统
            available_systems = self._coordinator.get_available_systems()

            if not available_systems:
                return StageResult(
                    stage=PipelineStage.INIT,
                    success=False,
                    end_time=datetime.now(),
                    duration=(datetime.now() - stage_start).total_seconds(),
                    error="没有可用的数据源，请检查配置",
                )

            self._report_progress(
                PipelineStage.INIT,
                f"已初始化 {len(available_systems)} 个数据源: {', '.join(available_systems)}",
                100,
            )

            return StageResult(
                stage=PipelineStage.INIT,
                success=True,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                message=f"初始化完成，可用数据源: {', '.join(available_systems)}",
                data={"available_systems": available_systems},
            )

        except Exception as e:
            return StageResult(
                stage=PipelineStage.INIT,
                success=False,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                error=f"初始化失败: {e}",
            )

    def _run_collect_stage(self) -> StageResult:
        """执行数据采集阶段。

        Returns:
            阶段结果
        """
        stage_start = datetime.now()
        self._report_progress(PipelineStage.COLLECT, "开始数据采集...", 0)

        try:
            if self._coordinator is None:
                return StageResult(
                    stage=PipelineStage.COLLECT,
                    success=False,
                    end_time=datetime.now(),
                    duration=(datetime.now() - stage_start).total_seconds(),
                    error="协调器未初始化",
                )

            # 执行数据采集
            self._report_progress(PipelineStage.COLLECT, "从各系统采集数据...", 30)

            summary = self._coordinator.collect_all(
                parallel=self.parallel_collect,
            )

            self._report_progress(
                PipelineStage.COLLECT,
                f"采集完成: {summary.total_specimens} 条记录",
                100,
            )

            # 保存采集结果
            collected_path = self.output_dir / "collected_data.json"
            with open(collected_path, "w", encoding="utf-8") as f:
                json.dump(summary.to_dict(), f, ensure_ascii=False, indent=2)

            return StageResult(
                stage=PipelineStage.COLLECT,
                success=True,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                message=f"采集完成: {summary.successful_systems}/{summary.total_systems} 系统成功, 共 {summary.total_specimens} 条记录",
                data=summary,
            )

        except Exception as e:
            return StageResult(
                stage=PipelineStage.COLLECT,
                success=False,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                error=f"数据采集失败: {e}",
            )

    def _run_clean_stage(
        self,
        collection_summary: CollectionSummary,
    ) -> StageResult:
        """执行数据清洗阶段。

        Args:
            collection_summary: 数据采集汇总

        Returns:
            阶段结果
        """
        stage_start = datetime.now()
        self._report_progress(PipelineStage.CLEAN, "开始数据清洗...", 0)

        try:
            # 清洗 LIS 标本
            self._report_progress(PipelineStage.CLEAN, "清洗 LIS 标本数据...", 30)
            cleaned_lis, lis_results, lis_stats = self._cleaner.clean_specimens(
                collection_summary.lis_specimens
            )

            # 清洗生物库标本
            self._report_progress(PipelineStage.CLEAN, "清洗生物库标本数据...", 60)
            cleaned_biobank, biobank_results, biobank_stats = self._cleaner.clean_specimens(
                collection_summary.biobank_specimens
            )

            # 清洗科研项目
            self._report_progress(PipelineStage.CLEAN, "清洗科研项目数据...", 80)
            cleaned_projects, project_results, project_stats = self._cleaner.clean_projects(
                collection_summary.projects
            )

            # 合并统计
            total_stats = CleaningStats(
                total_specimens=lis_stats.total_specimens
                + biobank_stats.total_specimens
                + project_stats.total_specimens,
                valid_specimens=lis_stats.valid_specimens
                + biobank_stats.valid_specimens
                + project_stats.valid_specimens,
                invalid_specimens=lis_stats.invalid_specimens
                + biobank_stats.invalid_specimens
                + project_stats.invalid_specimens,
                total_changes=lis_stats.total_changes
                + biobank_stats.total_changes
                + project_stats.total_changes,
                specimens_with_changes=lis_stats.specimens_with_changes
                + biobank_stats.specimens_with_changes
                + project_stats.specimens_with_changes,
                specimens_with_warnings=lis_stats.specimens_with_warnings
                + biobank_stats.specimens_with_warnings
                + project_stats.specimens_with_warnings,
                specimens_with_errors=lis_stats.specimens_with_errors
                + biobank_stats.specimens_with_errors
                + project_stats.specimens_with_errors,
            )

            self._report_progress(
                PipelineStage.CLEAN,
                f"清洗完成: {total_stats.valid_specimens}/{total_stats.total_specimens} 有效",
                100,
            )

            return StageResult(
                stage=PipelineStage.CLEAN,
                success=True,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                message=f"清洗完成: {total_stats.valid_specimens}/{total_stats.total_specimens} 有效, {total_stats.total_changes} 处变更",
                data={
                    "lis_specimens": cleaned_lis,
                    "biobank_specimens": cleaned_biobank,
                    "projects": cleaned_projects,
                    "stats": total_stats,
                },
            )

        except Exception as e:
            return StageResult(
                stage=PipelineStage.CLEAN,
                success=False,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                error=f"数据清洗失败: {e}",
            )

    def _run_align_stage(self, cleaned_data: Dict[str, Any]) -> StageResult:
        """执行编码对齐阶段。

        Args:
            cleaned_data: 清洗后的数据

        Returns:
            阶段结果
        """
        stage_start = datetime.now()
        self._report_progress(PipelineStage.ALIGN, "开始编码对齐...", 0)

        try:
            lis_specimens = cleaned_data.get("lis_specimens", [])
            biobank_specimens = cleaned_data.get("biobank_specimens", [])

            self._report_progress(PipelineStage.ALIGN, "对齐 LIS 和生物库标本编码...", 50)

            # 执行编码对齐
            results, mappings, stats = self._aligner.align_specimens(
                lis_specimens, biobank_specimens
            )

            self._report_progress(
                PipelineStage.ALIGN,
                f"对齐完成: {stats.aligned_specimens}/{stats.total_specimens} 成功",
                100,
            )

            return StageResult(
                stage=PipelineStage.ALIGN,
                success=True,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                message=f"对齐完成: {stats.aligned_specimens}/{stats.total_specimens} 成功, {stats.conflicts} 个冲突",
                data={
                    "results": results,
                    "mappings": mappings,
                    "stats": stats,
                },
            )

        except Exception as e:
            return StageResult(
                stage=PipelineStage.ALIGN,
                success=False,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                error=f"编码对齐失败: {e}",
            )

    def _run_detect_stage(self, cleaned_data: Dict[str, Any]) -> StageResult:
        """执行一致性检测阶段。

        Args:
            cleaned_data: 清洗后的数据

        Returns:
            阶段结果
        """
        stage_start = datetime.now()
        self._report_progress(PipelineStage.DETECT, "开始一致性检测...", 0)

        try:
            lis_specimens = cleaned_data.get("lis_specimens", [])
            biobank_specimens = cleaned_data.get("biobank_specimens", [])
            projects = cleaned_data.get("projects", [])

            # 集合运算检测
            self._report_progress(PipelineStage.DETECT, "执行集合运算检测...", 25)

            # 状态机检测
            self._report_progress(PipelineStage.DETECT, "执行状态机检测...", 50)

            # 时间序检测
            self._report_progress(PipelineStage.DETECT, "执行时间序检测...", 75)

            # 执行完整检测
            result = self._engine.detect(
                lis_specimens,
                biobank_specimens,
                projects if projects else None,
            )

            self._report_progress(
                PipelineStage.DETECT,
                f"检测完成: 发现 {result.total_issues} 个问题",
                100,
            )

            # 保存检测结果
            detect_path = self.output_dir / "detection_result.json"
            with open(detect_path, "w", encoding="utf-8") as f:
                json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)

            return StageResult(
                stage=PipelineStage.DETECT,
                success=True,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                message=f"检测完成: {result.total_specimens} 标本, {result.total_issues} 问题 (严重: {result.critical_count}, 高: {result.high_count}, 中: {result.medium_count}, 低: {result.low_count})",
                data=result,
            )

        except Exception as e:
            return StageResult(
                stage=PipelineStage.DETECT,
                success=False,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                error=f"一致性检测失败: {e}",
            )

    def _run_report_stage(
        self,
        consistency_result: ConsistencyResult,
    ) -> StageResult:
        """执行报告生成阶段。

        Args:
            consistency_result: 一致性检测结果

        Returns:
            阶段结果
        """
        stage_start = datetime.now()
        self._report_progress(PipelineStage.REPORT, "开始生成报告...", 0)

        try:
            report_paths = []

            # 生成主报告
            self._report_progress(
                PipelineStage.REPORT, f"生成 {self.report_format} 格式报告...", 30
            )

            if self.report_format.lower() in ("html", "htm"):
                report_path = self.output_dir / "reports" / "report.html"
                self._report_generator.generate_html_report(
                    consistency_result,
                    output_path=report_path,
                    title="标本一致性检测报告",
                )
                report_paths.append(str(report_path))

            elif self.report_format.lower() in ("md", "markdown"):
                report_path = self.output_dir / "reports" / "report.md"
                self._report_generator.generate_markdown_report(
                    consistency_result,
                    output_path=report_path,
                    title="标本一致性检测报告",
                )
                report_paths.append(str(report_path))

            elif self.report_format.lower() == "json":
                report_path = self.output_dir / "reports" / "report.json"
                with open(report_path, "w", encoding="utf-8") as f:
                    json.dump(
                        consistency_result.to_dict(),
                        f,
                        ensure_ascii=False,
                        indent=2,
                    )
                report_paths.append(str(report_path))

            # 生成图表
            if self.enable_charts and self._visualizer is not None:
                self._report_progress(PipelineStage.REPORT, "生成可视化图表...", 60)

                charts_dir = self.output_dir / "charts"
                charts_dir.mkdir(parents=True, exist_ok=True)

                # 生成所有图表
                chart_paths = self._visualizer.generate_all_charts(
                    consistency_result,
                    output_dir=charts_dir,
                )
                report_paths.extend(chart_paths)

            self._report_progress(
                PipelineStage.REPORT,
                f"报告生成完成: {len(report_paths)} 个文件",
                100,
            )

            return StageResult(
                stage=PipelineStage.REPORT,
                success=True,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                message=f"报告生成完成: {len(report_paths)} 个文件",
                data=report_paths[0] if report_paths else None,
            )

        except Exception as e:
            return StageResult(
                stage=PipelineStage.REPORT,
                success=False,
                end_time=datetime.now(),
                duration=(datetime.now() - stage_start).total_seconds(),
                error=f"报告生成失败: {e}",
            )

    def collect_only(self) -> CollectionSummary:
        """仅执行数据采集。

        Returns:
            数据采集汇总结果
        """
        self._report_progress(PipelineStage.INIT, "初始化...", 0)

        if self._coordinator is None:
            self._coordinator = DataCollectorCoordinator(self.config)

        self._report_progress(PipelineStage.COLLECT, "采集数据...", 50)

        summary = self._coordinator.collect_all(parallel=self.parallel_collect)

        self._report_progress(
            PipelineStage.COLLECT,
            f"采集完成: {summary.total_specimens} 条记录",
            100,
        )

        return summary

    def analyze_only(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
        projects: Optional[List[ResearchProject]] = None,
    ) -> ConsistencyResult:
        """仅执行一致性检测分析。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表
            projects: 科研项目列表

        Returns:
            一致性检测结果
        """
        self._report_progress(PipelineStage.DETECT, "执行一致性检测...", 0)

        result = self._engine.detect(
            lis_specimens,
            biobank_specimens,
            projects,
        )

        self._report_progress(
            PipelineStage.DETECT,
            f"检测完成: {result.total_issues} 个问题",
            100,
        )

        return result

    def report_only(
        self,
        consistency_result: ConsistencyResult,
        output_path: Optional[Union[str, Path]] = None,
    ) -> str:
        """仅生成报告。

        Args:
            consistency_result: 一致性检测结果
            output_path: 输出路径

        Returns:
            报告文件路径
        """
        self._report_progress(PipelineStage.REPORT, "生成报告...", 0)

        if output_path is None:
            output_path = self.output_dir / "reports" / f"report.{self.report_format.lower()}"

        if self.report_format.lower() in ("html", "htm"):
            self._report_generator.generate_html_report(
                consistency_result,
                output_path=output_path,
            )
        elif self.report_format.lower() in ("md", "markdown"):
            self._report_generator.generate_markdown_report(
                consistency_result,
                output_path=output_path,
            )
        else:
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(
                    consistency_result.to_dict(),
                    f,
                    ensure_ascii=False,
                    indent=2,
                )

        self._report_progress(
            PipelineStage.REPORT,
            f"报告已生成: {output_path}",
            100,
        )

        return str(output_path)

    def get_stage_info(self) -> Dict[str, Any]:
        """获取工作流阶段信息。

        Returns:
            阶段信息字典
        """
        return {
            "stages": [stage.value for stage in PipelineStage],
            "total_stages": len(PipelineStage),
            "description": {
                PipelineStage.INIT.value: "初始化工作流组件",
                PipelineStage.COLLECT.value: "从各系统采集数据",
                PipelineStage.CLEAN.value: "清洗和标准化数据",
                PipelineStage.ALIGN.value: "对齐跨系统编码",
                PipelineStage.DETECT.value: "执行一致性检测",
                PipelineStage.REPORT.value: "生成差异报告",
                PipelineStage.COMPLETE.value: "工作流完成",
                PipelineStage.ERROR.value: "工作流错误",
            },
        }
