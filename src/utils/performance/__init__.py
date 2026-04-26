# -*- coding: utf-8 -*-
"""性能优化模块。

提供大数据集处理的性能优化功能，包括：
- 数据分批处理
- 并行处理
- 内存优化
- 缓存策略
"""

from .batch_processor import BatchConfig, BatchProcessor, BatchResult, ProcessingStats
from .cache_manager import CacheConfig, CacheEntry, CacheManager, cached_result
from .memory_optimizer import ChunkedIterator, MemoryOptimizer, MemoryStats
from .parallel_processor import (
    ExecutorType,
    ParallelConfig,
    ParallelProcessor,
    ParallelStats,
    TaskResult,
    parallel_map,
)

__all__ = [
    # Batch processing
    "BatchProcessor",
    "BatchConfig",
    "BatchResult",
    "ProcessingStats",
    # Parallel processing
    "ParallelProcessor",
    "ParallelConfig",
    "ParallelStats",
    "TaskResult",
    "ExecutorType",
    "parallel_map",
    # Memory optimization
    "MemoryOptimizer",
    "MemoryStats",
    "ChunkedIterator",
    # Cache management
    "CacheManager",
    "CacheConfig",
    "CacheEntry",
    "cached_result",
]
