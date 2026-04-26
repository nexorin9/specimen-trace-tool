# -*- coding: utf-8 -*-
"""并行处理模块。

实现多进程/多线程并行处理功能，提高处理效率。
"""

import logging
import multiprocessing as mp
import time
from concurrent.futures import (
    Executor,
    Future,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    as_completed,
)
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, Generic, Iterable, List, Optional, Tuple, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")
R = TypeVar("R")


class ExecutorType(str, Enum):
    """执行器类型枚举。"""

    THREAD = "thread"  # 线程池
    PROCESS = "process"  # 进程池


@dataclass
class ParallelConfig:
    """并行处理配置。

    Attributes:
        max_workers: 最大工作线程/进程数
        executor_type: 执行器类型
        timeout: 单任务超时时间（秒）
        chunk_size: 任务分块大小
        enable_logging: 是否启用日志记录
        progress_interval: 进度报告间隔
    """

    max_workers: int = 4
    executor_type: ExecutorType = ExecutorType.THREAD
    timeout: float = 300.0
    chunk_size: int = 100
    enable_logging: bool = True
    progress_interval: int = 10

    def validate(self) -> bool:
        """验证配置有效性。

        Returns:
            配置是否有效
        """
        if self.max_workers <= 0:
            return False
        if self.timeout <= 0:
            return False
        if self.chunk_size <= 0:
            return False
        if self.progress_interval <= 0:
            return False
        return True

    @classmethod
    def auto(cls) -> "ParallelConfig":
        """自动配置（根据 CPU 核心数）。

        Returns:
            自动配置的 ParallelConfig
        """
        cpu_count = mp.cpu_count()
        return cls(
            max_workers=min(cpu_count, 8),
            executor_type=ExecutorType.THREAD,
        )


@dataclass
class TaskResult(Generic[R]):
    """任务执行结果。

    Attributes:
        task_id: 任务 ID
        success: 是否成功
        result: 执行结果
        error: 错误信息
        duration: 执行耗时
        worker_id: 执行工作线程/进程 ID
        timestamp: 执行时间戳
    """

    task_id: int
    success: bool = True
    result: Optional[R] = None
    error: Optional[str] = None
    duration: float = 0.0
    worker_id: Optional[int] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含任务结果的字典
        """
        return {
            "task_id": self.task_id,
            "success": self.success,
            "result": self.result,
            "error": self.error,
            "duration": self.duration,
            "worker_id": self.worker_id,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class ParallelStats:
    """并行处理统计信息。

    Attributes:
        total_tasks: 总任务数
        successful_tasks: 成功任务数
        failed_tasks: 失败任务数
        total_duration: 总耗时
        avg_task_duration: 平均任务耗时
        tasks_per_second: 每秒处理任务数
        max_worker_usage: 最大工作线程使用数
    """

    total_tasks: int = 0
    successful_tasks: int = 0
    failed_tasks: int = 0
    total_duration: float = 0.0
    avg_task_duration: float = 0.0
    tasks_per_second: float = 0.0
    max_worker_usage: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含统计信息的字典
        """
        return {
            "total_tasks": self.total_tasks,
            "successful_tasks": self.successful_tasks,
            "failed_tasks": self.failed_tasks,
            "total_duration": self.total_duration,
            "avg_task_duration": self.avg_task_duration,
            "tasks_per_second": self.tasks_per_second,
            "max_worker_usage": self.max_worker_usage,
        }


class ParallelProcessor(Generic[T, R]):
    """并行处理器。

    使用多线程或多进程并行处理任务。

    Attributes:
        processor: 处理函数
        config: 并行处理配置
    """

    def __init__(
        self,
        processor: Callable[[T], R],
        config: Optional[ParallelConfig] = None,
    ):
        """初始化并行处理器。

        Args:
            processor: 处理函数，接收单个数据项，返回处理结果
            config: 并行处理配置
        """
        self.processor = processor
        self.config = config or ParallelConfig.auto()

    def process(
        self,
        items: Iterable[T],
        progress_callback: Optional[Callable[[int, int, float], None]] = None,
    ) -> List[TaskResult[R]]:
        """并行处理数据。

        Args:
            items: 待处理的数据项
            progress_callback: 进度回调函数 (completed, total, progress)

        Returns:
            任务结果列表
        """
        items_list = list(items) if not isinstance(items, list) else items
        total_items = len(items_list)

        if total_items == 0:
            return []

        start_time = time.time()
        results: List[TaskResult[R]] = []

        if self.config.enable_logging:
            logger.info(
                f"开始并行处理: {total_items} 项, " f"{self.config.max_workers} 工作线程/进程"
            )

        # 创建执行器
        executor = self._create_executor()

        try:
            # 提交任务
            futures: Dict[Future[R], int] = {}
            for task_id, item in enumerate(items_list):
                future = executor.submit(self._process_item, task_id, item)
                futures[future] = task_id

            # 收集结果
            completed = 0
            for future in as_completed(futures, timeout=self.config.timeout):
                task_id = futures[future]
                try:
                    result = future.result(timeout=self.config.timeout)
                    results.append(result)
                except Exception as e:
                    results.append(
                        TaskResult(
                            task_id=task_id,
                            success=False,
                            error=str(e),
                            duration=0.0,
                        )
                    )

                completed += 1

                # 进度回调
                if progress_callback:
                    progress = completed / total_items * 100
                    progress_callback(completed, total_items, progress)

                # 日志记录
                if self.config.enable_logging and completed % self.config.progress_interval == 0:
                    elapsed = time.time() - start_time
                    tasks_per_sec = completed / elapsed if elapsed > 0 else 0
                    logger.info(
                        f"处理进度: {completed}/{total_items} 项, " f"{tasks_per_sec:.1f} 项/秒"
                    )

        except TimeoutError:
            logger.error(f"并行处理超时: {self.config.timeout} 秒")

        finally:
            executor.shutdown(wait=True)

        if self.config.enable_logging:
            total_duration = time.time() - start_time
            stats = self._compute_stats(results, total_duration)
            logger.info(
                f"并行处理完成: {stats.successful_tasks}/{stats.total_tasks} 成功, "
                f"耗时 {stats.total_duration:.2f} 秒, "
                f"{stats.tasks_per_second:.1f} 项/秒"
            )

        return results

    def process_batched(
        self,
        items: Iterable[T],
        batch_size: int = 100,
        progress_callback: Optional[Callable[[int, int, float], None]] = None,
    ) -> List[TaskResult[List[R]]]:
        """批量并行处理数据。

        将数据分批后并行处理，减少任务调度开销。

        Args:
            items: 待处理的数据项
            batch_size: 批次大小
            progress_callback: 进度回调函数

        Returns:
            批次任务结果列表
        """
        items_list = list(items) if not isinstance(items, list) else items
        total_items = len(items_list)

        if total_items == 0:
            return []

        # 分批
        batches: List[List[T]] = []
        for i in range(0, total_items, batch_size):
            batches.append(items_list[i : i + batch_size])

        # 批量处理函数
        def process_batch(batch: List[T]) -> List[R]:
            return [self.processor(item) for item in batch]

        # 使用批量处理器
        batch_processor = ParallelProcessor(
            process_batch,
            ParallelConfig(
                max_workers=self.config.max_workers,
                executor_type=self.config.executor_type,
                timeout=self.config.timeout,
                enable_logging=self.config.enable_logging,
            ),
        )

        return batch_processor.process(batches, progress_callback)

    def _create_executor(self) -> Executor:
        """创建执行器。

        Returns:
            执行器实例
        """
        if self.config.executor_type == ExecutorType.PROCESS:
            return ProcessPoolExecutor(max_workers=self.config.max_workers)
        else:
            return ThreadPoolExecutor(max_workers=self.config.max_workers)

    def _process_item(self, task_id: int, item: T) -> TaskResult[R]:
        """处理单个数据项。

        Args:
            task_id: 任务 ID
            item: 数据项

        Returns:
            任务结果
        """
        start_time = time.time()

        try:
            result = self.processor(item)
            duration = time.time() - start_time

            return TaskResult(
                task_id=task_id,
                success=True,
                result=result,
                duration=duration,
            )

        except Exception as e:
            duration = time.time() - start_time

            return TaskResult(
                task_id=task_id,
                success=False,
                error=str(e),
                duration=duration,
            )

    def _compute_stats(
        self,
        results: List[TaskResult[R]],
        total_duration: float,
    ) -> ParallelStats:
        """计算统计信息。

        Args:
            results: 任务结果列表
            total_duration: 总耗时

        Returns:
            统计信息
        """
        stats = ParallelStats()
        stats.total_tasks = len(results)
        stats.successful_tasks = sum(1 for r in results if r.success)
        stats.failed_tasks = stats.total_tasks - stats.successful_tasks
        stats.total_duration = total_duration

        if stats.total_tasks > 0:
            total_task_duration = sum(r.duration for r in results)
            stats.avg_task_duration = total_task_duration / stats.total_tasks

        if total_duration > 0:
            stats.tasks_per_second = stats.total_tasks / total_duration

        return stats

    def get_all_results(self, results: List[TaskResult[R]]) -> List[R]:
        """从任务结果中提取所有处理结果。

        Args:
            results: 任务结果列表

        Returns:
            所有处理结果列表
        """
        all_results: List[R] = []
        for result in results:
            if result.success and result.result is not None:
                all_results.append(result.result)
        return all_results

    def get_statistics(
        self,
        results: List[TaskResult[R]],
        total_duration: Optional[float] = None,
    ) -> ParallelStats:
        """获取处理统计信息。

        Args:
            results: 任务结果列表
            total_duration: 总耗时（可选）

        Returns:
            处理统计信息
        """
        if total_duration is None:
            total_duration = sum(r.duration for r in results)
        return self._compute_stats(results, total_duration)


def parallel_map(
    func: Callable[[T], R],
    items: Iterable[T],
    max_workers: int = 4,
    use_processes: bool = False,
) -> List[R]:
    """并行映射函数。

    类似于内置的 map 函数，但使用并行处理。

    Args:
        func: 处理函数
        items: 待处理的数据项
        max_workers: 最大工作线程/进程数
        use_processes: 是否使用进程池

    Returns:
        处理结果列表
    """
    config = ParallelConfig(
        max_workers=max_workers,
        executor_type=ExecutorType.PROCESS if use_processes else ExecutorType.THREAD,
    )
    processor = ParallelProcessor(func, config)
    results = processor.process(items)
    return processor.get_all_results(results)
