# -*- coding: utf-8 -*-
"""数据采集协调器。

协调各采集模块的统一入口，支持并行采集、进度跟踪和错误汇总。
"""

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from ..models import AppConfig, BiobankSpecimen, DataSourceConfig, LISSpecimen, ResearchProject
from .biobank_collector import BiobankCollector
from .lis_collector import LISCollector
from .project_collector import ProjectCollector

logger = logging.getLogger(__name__)


@dataclass
class CollectionResult:
    """单个数据源的采集结果。

    Attributes:
        system_name: 系统名称
        success: 是否成功
        specimen_count: 采集到的标本数量
        specimens: 标本列表
        error_message: 错误信息
        duration: 采集耗时（秒）
        timestamp: 采集时间戳
    """

    system_name: str
    success: bool
    specimen_count: int = 0
    specimens: List[Any] = field(default_factory=list)
    error_message: Optional[str] = None
    duration: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含采集结果的字典
        """
        return {
            "system_name": self.system_name,
            "success": self.success,
            "specimen_count": self.specimen_count,
            "specimens": [s.to_dict() for s in self.specimens],
            "error_message": self.error_message,
            "duration": self.duration,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class CollectionSummary:
    """采集汇总结果。

    Attributes:
        total_systems: 系统总数
        successful_systems: 成功采集的系统数
        total_specimens: 标本总数
        lis_specimens: LIS 标本列表
        biobank_specimens: 生物库标本列表
        projects: 科研项目列表
        results: 各系统采集结果
        total_duration: 总耗时
        errors: 错误列表
    """

    total_systems: int = 0
    successful_systems: int = 0
    total_specimens: int = 0
    lis_specimens: List[LISSpecimen] = field(default_factory=list)
    biobank_specimens: List[BiobankSpecimen] = field(default_factory=list)
    projects: List[ResearchProject] = field(default_factory=list)
    results: List[CollectionResult] = field(default_factory=list)
    total_duration: float = 0.0
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含汇总结果的字典
        """
        return {
            "total_systems": self.total_systems,
            "successful_systems": self.successful_systems,
            "total_specimens": self.total_specimens,
            "lis_specimens": [s.to_dict() for s in self.lis_specimens],
            "biobank_specimens": [s.to_dict() for s in self.biobank_specimens],
            "projects": [p.to_dict() for p in self.projects],
            "results": [r.to_dict() for r in self.results],
            "total_duration": self.total_duration,
            "errors": self.errors,
        }


class DataCollectorCoordinator:
    """数据采集协调器。

    协调 LIS、生物库、科研项目三个采集模块的统一入口。
    支持并行采集、进度跟踪和错误汇总。

    Attributes:
        config: 应用配置
        _collectors: 采集器实例字典
    """

    def __init__(self, config: AppConfig) -> None:
        """初始化协调器。

        Args:
            config: 应用配置
        """
        self.config = config
        self._collectors: Dict[str, Any] = {}
        self._initialize_collectors()

    def _initialize_collectors(self) -> None:
        """初始化各系统采集器。"""
        for ds_config in self.config.get_enabled_data_sources():
            system_name = ds_config.system_name.upper()
            try:
                collector = self._create_collector(ds_config)
                if collector is not None:
                    self._collectors[system_name] = collector
                    logger.info(f"已初始化 {system_name} 采集器")
            except Exception as e:
                logger.error(f"初始化 {system_name} 采集器失败: {e}")

    def _create_collector(
        self, config: DataSourceConfig
    ) -> Optional[Union[LISCollector, BiobankCollector, ProjectCollector]]:
        """根据配置创建采集器。

        Args:
            config: 数据源配置

        Returns:
            采集器实例，创建失败返回 None
        """
        system_name = config.system_name.upper()

        if system_name == "LIS":
            return LISCollector(config)
        elif system_name == "BIOBANK":
            return BiobankCollector(config)
        elif system_name in ("PROJECT", "PROJECTS", "RESEARCH", "科研"):
            return ProjectCollector(config)
        else:
            logger.warning(f"未知的系统类型: {system_name}")
            return None

    def collect_from_system(
        self, system_name: str, query: Optional[str] = None
    ) -> CollectionResult:
        """从单个系统采集数据。

        Args:
            system_name: 系统名称
            query: 查询条件

        Returns:
            采集结果
        """
        system_key = system_name.upper()
        collector = self._collectors.get(system_key)

        if collector is None:
            error_msg = f"未找到 {system_name} 的采集器"
            logger.error(error_msg)
            return CollectionResult(
                system_name=system_name,
                success=False,
                error_message=error_msg,
            )

        start_time = time.time()
        try:
            logger.info(f"开始从 {system_name} 采集数据...")
            specimens = collector.collect(query)
            duration = time.time() - start_time

            logger.info(f"从 {system_name} 采集到 {len(specimens)} 条记录，耗时 {duration:.2f} 秒")

            return CollectionResult(
                system_name=system_name,
                success=True,
                specimen_count=len(specimens),
                specimens=specimens,
                duration=duration,
            )
        except Exception as e:
            duration = time.time() - start_time
            error_msg = f"从 {system_name} 采集数据失败: {e}"
            logger.error(error_msg)

            return CollectionResult(
                system_name=system_name,
                success=False,
                error_message=error_msg,
                duration=duration,
            )

    def collect_all(
        self,
        parallel: bool = True,
        max_workers: int = 3,
        queries: Optional[Dict[str, str]] = None,
    ) -> CollectionSummary:
        """从所有系统采集数据。

        Args:
            parallel: 是否并行采集
            max_workers: 最大并行工作线程数
            queries: 各系统的查询条件字典

        Returns:
            采集汇总结果
        """
        logger.info("开始采集所有系统数据...")
        start_time = time.time()
        queries = queries or {}

        summary = CollectionSummary(
            total_systems=len(self._collectors),
        )

        if parallel and len(self._collectors) > 1:
            # 并行采集
            results = self._collect_parallel(max_workers, queries)
        else:
            # 串行采集
            results = self._collect_serial(queries)

        # 汇总结果
        for result in results:
            summary.results.append(result)

            if result.success:
                summary.successful_systems += 1
                summary.total_specimens += result.specimen_count

                # 按类型分类标本
                for specimen in result.specimens:
                    if isinstance(specimen, LISSpecimen):
                        summary.lis_specimens.append(specimen)
                    elif isinstance(specimen, BiobankSpecimen):
                        summary.biobank_specimens.append(specimen)
                    elif isinstance(specimen, ResearchProject):
                        summary.projects.append(specimen)
            else:
                summary.errors.append(result.error_message or f"{result.system_name} 采集失败")

        summary.total_duration = time.time() - start_time

        logger.info(
            f"采集完成: {summary.successful_systems}/{summary.total_systems} 系统成功, "
            f"共 {summary.total_specimens} 条记录, "
            f"耗时 {summary.total_duration:.2f} 秒"
        )

        return summary

    def _collect_parallel(
        self, max_workers: int, queries: Dict[str, str]
    ) -> List[CollectionResult]:
        """并行采集数据。

        Args:
            max_workers: 最大工作线程数
            queries: 各系统的查询条件

        Returns:
            采集结果列表
        """
        results: List[CollectionResult] = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {}
            for system_name in self._collectors.keys():
                query = queries.get(system_name) or queries.get(system_name.lower())
                future = executor.submit(self.collect_from_system, system_name, query)
                futures[future] = system_name

            for future in as_completed(futures):
                system_name = futures[future]
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    logger.error(f"{system_name} 采集异常: {e}")
                    results.append(
                        CollectionResult(
                            system_name=system_name,
                            success=False,
                            error_message=str(e),
                        )
                    )

        return results

    def _collect_serial(self, queries: Dict[str, str]) -> List[CollectionResult]:
        """串行采集数据。

        Args:
            queries: 各系统的查询条件

        Returns:
            采集结果列表
        """
        results: List[CollectionResult] = []

        for system_name in self._collectors.keys():
            query = queries.get(system_name) or queries.get(system_name.lower())
            result = self.collect_from_system(system_name, query)
            results.append(result)

        return results

    def get_available_systems(self) -> List[str]:
        """获取可用的系统列表。

        Returns:
            系统名称列表
        """
        return list(self._collectors.keys())

    def has_system(self, system_name: str) -> bool:
        """检查是否有指定系统的采集器。

        Args:
            system_name: 系统名称

        Returns:
            存在返回 True，否则返回 False
        """
        return system_name.upper() in self._collectors

    def get_collector(
        self, system_name: str
    ) -> Optional[Union[LISCollector, BiobankCollector, ProjectCollector]]:
        """获取指定系统的采集器。

        Args:
            system_name: 系统名称

        Returns:
            采集器实例，不存在返回 None
        """
        return self._collectors.get(system_name.upper())

    def merge_specimen_ids(self, summary: CollectionSummary) -> Dict[str, List[str]]:
        """合并所有标本编号，按来源系统分组。

        Args:
            summary: 采集汇总结果

        Returns:
            按系统分组的标本编号字典
        """
        specimen_ids: Dict[str, List[str]] = {
            "LIS": [],
            "Biobank": [],
        }

        for specimen in summary.lis_specimens:
            specimen_ids["LIS"].append(specimen.specimen_id)

        for specimen in summary.biobank_specimens:
            specimen_ids["Biobank"].append(specimen.specimen_id)

        return specimen_ids

    def get_progress_info(self, summary: CollectionSummary) -> Dict[str, Any]:
        """获取采集进度信息。

        Args:
            summary: 采集汇总结果

        Returns:
            进度信息字典
        """
        return {
            "total_systems": summary.total_systems,
            "successful_systems": summary.successful_systems,
            "failed_systems": summary.total_systems - summary.successful_systems,
            "total_specimens": summary.total_specimens,
            "lis_count": len(summary.lis_specimens),
            "biobank_count": len(summary.biobank_specimens),
            "project_count": len(summary.projects),
            "duration": summary.total_duration,
            "success_rate": (
                summary.successful_systems / summary.total_systems * 100
                if summary.total_systems > 0
                else 0
            ),
        }
