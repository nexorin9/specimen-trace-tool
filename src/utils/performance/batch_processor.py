# -*- coding: utf-8 -*-
"""数据分批处理模块。

实现大数据集的分批处理功能，避免内存溢出并提高处理效率。
"""

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, Generic, Iterable, Iterator, List, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")
R = TypeVar("R")


@dataclass
class BatchConfig:
    """分批处理配置。

    Attributes:
        batch_size: 每批处理的数据量
        max_batches: 最大批次数（None 表示无限制）
        progress_interval: 进度报告间隔（批次）
        enable_logging: 是否启用日志记录
        stop_on_error: 遇到错误是否停止
        error_threshold: 错误阈值（超过此数量停止处理）
    """

    batch_size: int = 1000
    max_batches: Optional[int] = None
    progress_interval: int = 10
    enable_logging: bool = True
    stop_on_error: bool = False
    error_threshold: int = 100

    def validate(self) -> bool:
        """验证配置有效性。

        Returns:
            配置是否有效
        """
        if self.batch_size <= 0:
            return False
        if self.max_batches is not None and self.max_batches <= 0:
            return False
        if self.progress_interval <= 0:
            return False
        if self.error_threshold <= 0:
            return False
        return True


@dataclass
class BatchResult(Generic[R]):
    """单批处理结果。

    Attributes:
        batch_index: 批次索引
        success: 是否成功
        items_processed: 处理的项目数
        results: 处理结果列表
        errors: 错误列表
        duration: 处理耗时（秒）
        timestamp: 处理时间戳
    """

    batch_index: int
    success: bool = True
    items_processed: int = 0
    results: List[R] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    duration: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含批次结果的字典
        """
        return {
            "batch_index": self.batch_index,
            "success": self.success,
            "items_processed": self.items_processed,
            "results_count": len(self.results),
            "errors": self.errors,
            "duration": self.duration,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class ProcessingStats:
    """处理统计信息。

    Attributes:
        total_items: 总项目数
        total_batches: 总批次数
        successful_batches: 成功批次
        failed_batches: 失败批次
        total_errors: 总错误数
        total_duration: 总耗时
        items_per_second: 每秒处理项目数
        avg_batch_duration: 平均批次耗时
    """

    total_items: int = 0
    total_batches: int = 0
    successful_batches: int = 0
    failed_batches: int = 0
    total_errors: int = 0
    total_duration: float = 0.0
    items_per_second: float = 0.0
    avg_batch_duration: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含统计信息的字典
        """
        return {
            "total_items": self.total_items,
            "total_batches": self.total_batches,
            "successful_batches": self.successful_batches,
            "failed_batches": self.failed_batches,
            "total_errors": self.total_errors,
            "total_duration": self.total_duration,
            "items_per_second": self.items_per_second,
            "avg_batch_duration": self.avg_batch_duration,
        }

    def update_from_results(self, results: List[BatchResult]) -> None:
        """从批次结果更新统计信息。

        Args:
            results: 批次结果列表
        """
        self.total_batches = len(results)
        self.successful_batches = sum(1 for r in results if r.success)
        self.failed_batches = self.total_batches - self.successful_batches
        self.total_items = sum(r.items_processed for r in results)
        self.total_errors = sum(len(r.errors) for r in results)
        self.total_duration = sum(r.duration for r in results)

        if self.total_duration > 0:
            self.items_per_second = self.total_items / self.total_duration

        if self.total_batches > 0:
            self.avg_batch_duration = self.total_duration / self.total_batches


class BatchProcessor(Generic[T, R]):
    """分批处理器。

    将大数据集分批处理，避免内存溢出并支持进度跟踪。

    Attributes:
        config: 分批处理配置
        processor: 处理函数
    """

    def __init__(
        self,
        processor: Callable[[List[T]], List[R]],
        config: Optional[BatchConfig] = None,
    ):
        """初始化分批处理器。

        Args:
            processor: 处理函数，接收一批数据，返回处理结果
            config: 分批处理配置
        """
        self.processor = processor
        self.config = config or BatchConfig()

    def process(
        self,
        items: Iterable[T],
        progress_callback: Optional[Callable[[int, int, float], None]] = None,
    ) -> List[BatchResult[R]]:
        """分批处理数据。

        Args:
            items: 待处理的数据项
            progress_callback: 进度回调函数 (batch_index, total_batches, progress)

        Returns:
            批次处理结果列表
        """
        results: List[BatchResult[R]] = []
        batch_index = 0
        total_errors = 0
        start_time = time.time()

        # 转换为列表以支持分批
        items_list = list(items) if not isinstance(items, list) else items
        total_items = len(items_list)

        if total_items == 0:
            return results

        # 计算总批次数
        total_batches = (total_items + self.config.batch_size - 1) // self.config.batch_size
        if self.config.max_batches:
            total_batches = min(total_batches, self.config.max_batches)

        if self.config.enable_logging:
            logger.info(
                f"开始分批处理: {total_items} 项, {total_batches} 批次, "
                f"批次大小 {self.config.batch_size}"
            )

        # 分批处理
        for batch_index in range(total_batches):
            start_idx = batch_index * self.config.batch_size
            end_idx = min(start_idx + self.config.batch_size, total_items)
            batch_items = items_list[start_idx:end_idx]

            batch_result = self._process_batch(batch_index, batch_items)
            results.append(batch_result)

            # 累计错误
            total_errors += len(batch_result.errors)

            # 进度回调
            if progress_callback:
                progress = (batch_index + 1) / total_batches * 100
                progress_callback(batch_index + 1, total_batches, progress)

            # 日志记录
            if (
                self.config.enable_logging
                and (batch_index + 1) % self.config.progress_interval == 0
            ):
                elapsed = time.time() - start_time
                items_per_sec = (end_idx) / elapsed if elapsed > 0 else 0
                logger.info(
                    f"处理进度: {batch_index + 1}/{total_batches} 批次, "
                    f"{end_idx}/{total_items} 项, "
                    f"{items_per_sec:.1f} 项/秒"
                )

            # 错误阈值检查
            if total_errors >= self.config.error_threshold:
                if self.config.enable_logging:
                    logger.warning(
                        f"错误数量 {total_errors} 达到阈值 {self.config.error_threshold}，停止处理"
                    )
                break

            # 批次限制检查
            if self.config.max_batches and batch_index + 1 >= self.config.max_batches:
                if self.config.enable_logging:
                    logger.info(f"达到最大批次限制 {self.config.max_batches}，停止处理")
                break

        if self.config.enable_logging:
            total_duration = time.time() - start_time
            stats = ProcessingStats()
            stats.update_from_results(results)
            logger.info(
                f"分批处理完成: {stats.total_items} 项, "
                f"{stats.successful_batches}/{stats.total_batches} 批次成功, "
                f"耗时 {stats.total_duration:.2f} 秒, "
                f"{stats.items_per_second:.1f} 项/秒"
            )

        return results

    def _process_batch(self, batch_index: int, items: List[T]) -> BatchResult[R]:
        """处理单个批次。

        Args:
            batch_index: 批次索引
            items: 批次数据项

        Returns:
            批次处理结果
        """
        start_time = time.time()
        result = BatchResult[R](batch_index=batch_index)

        try:
            results = self.processor(items)
            result.results = results
            result.items_processed = len(items)
            result.success = True

        except Exception as e:
            result.success = False
            result.errors.append(str(e))
            result.items_processed = 0

            if self.config.stop_on_error:
                raise

        result.duration = time.time() - start_time
        return result

    def process_iter(
        self,
        items: Iterable[T],
    ) -> Iterator[BatchResult[R]]:
        """迭代式分批处理（生成器模式）。

        Args:
            items: 待处理的数据项

        Yields:
            批次处理结果
        """
        batch_index = 0
        current_batch: List[T] = []

        for item in items:
            current_batch.append(item)

            if len(current_batch) >= self.config.batch_size:
                yield self._process_batch(batch_index, current_batch)
                batch_index += 1
                current_batch = []

                if self.config.max_batches and batch_index >= self.config.max_batches:
                    break

        # 处理最后一批
        if current_batch:
            yield self._process_batch(batch_index, current_batch)

    def get_all_results(self, results: List[BatchResult[R]]) -> List[R]:
        """从批次结果中提取所有处理结果。

        Args:
            results: 批次结果列表

        Returns:
            所有处理结果列表
        """
        all_results: List[R] = []
        for result in results:
            all_results.extend(result.results)
        return all_results

    def get_statistics(self, results: List[BatchResult[R]]) -> ProcessingStats:
        """获取处理统计信息。

        Args:
            results: 批次结果列表

        Returns:
            处理统计信息
        """
        stats = ProcessingStats()
        stats.update_from_results(results)
        return stats
