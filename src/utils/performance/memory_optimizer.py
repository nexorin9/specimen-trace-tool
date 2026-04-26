# -*- coding: utf-8 -*-
"""内存优化模块。

实现大数据集处理的内存优化功能，包括：
- 内存使用监控
- 分块迭代器
- 内存优化建议
"""

import gc
import logging
import sys
import tracemalloc
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, Generic, Iterable, Iterator, List, Optional, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class MemoryStats:
    """内存统计信息。

    Attributes:
        current_memory: 当前内存使用（字节）
        peak_memory: 峰值内存使用（字节）
        available_memory: 可用内存（字节）
        total_memory: 总内存（字节）
        memory_percent: 内存使用百分比
        gc_collections: GC 收集次数
        timestamp: 时间戳
    """

    current_memory: int = 0
    peak_memory: int = 0
    available_memory: int = 0
    total_memory: int = 0
    memory_percent: float = 0.0
    gc_collections: int = 0
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含统计信息的字典
        """
        return {
            "current_memory": self.current_memory,
            "current_memory_mb": self.current_memory / 1024 / 1024,
            "peak_memory": self.peak_memory,
            "peak_memory_mb": self.peak_memory / 1024 / 1024,
            "available_memory": self.available_memory,
            "available_memory_mb": self.available_memory / 1024 / 1024,
            "total_memory": self.total_memory,
            "total_memory_mb": self.total_memory / 1024 / 1024,
            "memory_percent": self.memory_percent,
            "gc_collections": self.gc_collections,
            "timestamp": self.timestamp.isoformat(),
        }

    @property
    def current_memory_mb(self) -> float:
        """当前内存使用（MB）。"""
        return self.current_memory / 1024 / 1024

    @property
    def peak_memory_mb(self) -> float:
        """峰值内存使用（MB）。"""
        return self.peak_memory / 1024 / 1024


class MemoryOptimizer:
    """内存优化器。

    提供内存监控、优化建议和垃圾回收功能。

    Attributes:
        tracking_enabled: 是否启用内存跟踪
        gc_threshold: GC 触发阈值（字节）
    """

    def __init__(
        self,
        enable_tracking: bool = False,
        gc_threshold: int = 500 * 1024 * 1024,  # 500 MB
    ):
        """初始化内存优化器。

        Args:
            enable_tracking: 是否启用内存跟踪
            gc_threshold: GC 触发阈值
        """
        self.tracking_enabled = enable_tracking
        self.gc_threshold = gc_threshold
        self._peak_memory = 0

        if enable_tracking:
            tracemalloc.start()

    def get_memory_stats(self) -> MemoryStats:
        """获取当前内存统计信息。

        Returns:
            内存统计信息
        """
        stats = MemoryStats()

        # 获取当前进程内存使用
        if self.tracking_enabled:
            current, peak = tracemalloc.get_traced_memory()
            stats.current_memory = current
            stats.peak_memory = peak
            self._peak_memory = max(self._peak_memory, peak)
        else:
            # 使用 sys 模块估算
            stats.current_memory = self._get_process_memory()
            stats.peak_memory = self._peak_memory or stats.current_memory

        # 获取系统内存信息
        try:
            import psutil

            process = psutil.Process()
            stats.current_memory = process.memory_info().rss
            stats.available_memory = psutil.virtual_memory().available
            stats.total_memory = psutil.virtual_memory().total
            stats.memory_percent = process.memory_percent()
        except ImportError:
            # psutil 不可用时使用默认值
            stats.available_memory = 0
            stats.total_memory = 0
            stats.memory_percent = 0.0

        # GC 收集次数
        stats.gc_collections = sum(gc.get_count())

        return stats

    def _get_process_memory(self) -> int:
        """获取进程内存使用。

        Returns:
            内存使用（字节）
        """
        try:
            import psutil

            process = psutil.Process()
            return process.memory_info().rss
        except ImportError:
            # 估算值
            return sys.getsizeof(object()) * 1000

    def check_memory_pressure(self) -> bool:
        """检查是否存在内存压力。

        Returns:
            是否存在内存压力
        """
        stats = self.get_memory_stats()

        # 如果内存使用超过 80%，认为存在压力
        if stats.memory_percent > 80:
            return True

        # 如果可用内存小于 100 MB，认为存在压力
        if stats.available_memory < 100 * 1024 * 1024:
            return True

        return False

    def optimize(
        self,
        force_gc: bool = False,
        aggressive: bool = False,
    ) -> MemoryStats:
        """执行内存优化。

        Args:
            force_gc: 是否强制执行垃圾回收
            aggressive: 是否执行激进优化

        Returns:
            优化后的内存统计信息
        """
        before_stats = self.get_memory_stats()

        # 执行垃圾回收
        if force_gc or before_stats.current_memory > self.gc_threshold:
            if aggressive:
                # 激进回收：执行所有代
                gc.collect(0)
                gc.collect(1)
                gc.collect(2)
            else:
                # 普通回收
                gc.collect()

        after_stats = self.get_memory_stats()

        freed = before_stats.current_memory - after_stats.current_memory
        if freed > 0:
            logger.info(
                f"内存优化完成: 释放 {freed / 1024 / 1024:.1f} MB, "
                f"当前 {after_stats.current_memory_mb:.1f} MB"
            )

        return after_stats

    def suggest_chunk_size(
        self,
        item_size_estimate: int = 1000,
        target_memory_mb: int = 100,
    ) -> int:
        """建议的分块大小。

        根据目标内存使用量计算建议的分块大小。

        Args:
            item_size_estimate: 单项数据大小估算（字节）
            target_memory_mb: 目标内存使用量（MB）

        Returns:
            建议的分块大小
        """
        target_memory = target_memory_mb * 1024 * 1024
        chunk_size = target_memory // item_size_estimate

        # 限制范围
        return max(100, min(chunk_size, 100000))

    def start_tracking(self) -> None:
        """开始内存跟踪。"""
        if not self.tracking_enabled:
            tracemalloc.start()
            self.tracking_enabled = True

    def stop_tracking(self) -> None:
        """停止内存跟踪。"""
        if self.tracking_enabled:
            tracemalloc.stop()
            self.tracking_enabled = False

    def get_memory_snapshot(self) -> Any:
        """获取内存快照。

        Returns:
            内存快照对象
        """
        if not self.tracking_enabled:
            self.start_tracking()
        return tracemalloc.take_snapshot()

    def compare_snapshots(
        self,
        snapshot1: Any,
        snapshot2: Any,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """比较两个内存快照。

        Args:
            snapshot1: 第一个快照
            snapshot2: 第二个快照
            limit: 返回的最大差异数量

        Returns:
            内存差异列表
        """
        stats = snapshot2.compare_to(snapshot1, "lineno")

        result = []
        for stat in stats[:limit]:
            result.append(
                {
                    "file": str(stat.traceback),
                    "size_diff": stat.size,
                    "size_diff_mb": stat.size / 1024 / 1024,
                    "count_diff": stat.count,
                }
            )

        return result


class ChunkedIterator(Generic[T]):
    """分块迭代器。

    将大数据集分块迭代，避免一次性加载所有数据到内存。

    Attributes:
        data_source: 数据源（可迭代对象或生成器函数）
        chunk_size: 分块大小
    """

    def __init__(
        self,
        data_source: Iterable[T],
        chunk_size: int = 1000,
        memory_optimizer: Optional[MemoryOptimizer] = None,
    ):
        """初始化分块迭代器。

        Args:
            data_source: 数据源
            chunk_size: 分块大小
            memory_optimizer: 内存优化器（可选）
        """
        self.data_source = data_source
        self.chunk_size = chunk_size
        self.memory_optimizer = memory_optimizer or MemoryOptimizer()
        self._current_chunk: List[T] = []
        self._chunk_index = 0

    def __iter__(self) -> Iterator[List[T]]:
        """迭代分块。

        Yields:
            数据分块
        """
        self._current_chunk = []
        self._chunk_index = 0

        for item in self.data_source:
            self._current_chunk.append(item)

            if len(self._current_chunk) >= self.chunk_size:
                yield self._current_chunk
                self._chunk_index += 1
                self._current_chunk = []

                # 检查内存压力
                if self.memory_optimizer.check_memory_pressure():
                    self.memory_optimizer.optimize(force_gc=True)
                    logger.warning(f"内存压力检测，在批次 {self._chunk_index} 执行 GC")

        # 返回最后一块
        if self._current_chunk:
            yield self._current_chunk

    def iter_items(self) -> Iterator[T]:
        """逐项迭代（不分块）。

        Yields:
            单个数据项
        """
        for chunk in self:
            for item in chunk:
                yield item

    def get_chunk_count(self, total_items: Optional[int] = None) -> Optional[int]:
        """获取分块数量。

        Args:
            total_items: 总项目数（可选）

        Returns:
            分块数量（如果已知）
        """
        if total_items is None:
            return None
        return (total_items + self.chunk_size - 1) // self.chunk_size

    @property
    def chunk_index(self) -> int:
        """当前分块索引。"""
        return self._chunk_index

    @property
    def current_chunk_size(self) -> int:
        """当前分块大小。"""
        return len(self._current_chunk)


def read_csv_chunked(
    file_path: str,
    chunk_size: int = 1000,
    **kwargs,
) -> Iterator[List[Dict[str, Any]]]:
    """分块读取 CSV 文件。

    Args:
        file_path: CSV 文件路径
        chunk_size: 分块大小
        **kwargs: 传递给 csv.DictReader 的参数

    Yields:
        数据分块（字典列表）
    """
    import csv

    with open(file_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, **kwargs)
        chunk: List[Dict[str, Any]] = []

        for row in reader:
            chunk.append(row)

            if len(chunk) >= chunk_size:
                yield chunk
                chunk = []

        if chunk:
            yield chunk


def read_json_lines_chunked(
    file_path: str,
    chunk_size: int = 1000,
) -> Iterator[List[Dict[str, Any]]]:
    """分块读取 JSON Lines 文件。

    Args:
        file_path: JSON Lines 文件路径
        chunk_size: 分块大小

    Yields:
        数据分块（字典列表）
    """
    import json

    with open(file_path, "r", encoding="utf-8") as f:
        chunk: List[Dict[str, Any]] = []

        for line in f:
            line = line.strip()
            if line:
                chunk.append(json.loads(line))

                if len(chunk) >= chunk_size:
                    yield chunk
                    chunk = []

        if chunk:
            yield chunk
