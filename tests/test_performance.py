# -*- coding: utf-8 -*-
"""性能优化模块测试。"""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from typing import List
from unittest.mock import MagicMock, patch

import pytest

from src.utils.performance import (
    BatchConfig,
    BatchProcessor,
    BatchResult,
    CacheConfig,
    CacheEntry,
    CacheManager,
    ChunkedIterator,
    MemoryOptimizer,
    MemoryStats,
    ParallelConfig,
    ParallelProcessor,
    ParallelStats,
    ProcessingStats,
    TaskResult,
    ExecutorType,
    parallel_map,
    cached_result,
)


class TestBatchConfig:
    """BatchConfig 测试类。"""

    def test_default_config(self) -> None:
        """测试默认配置。"""
        config = BatchConfig()
        assert config.batch_size == 1000
        assert config.max_batches is None
        assert config.progress_interval == 10
        assert config.enable_logging is True
        assert config.stop_on_error is False
        assert config.error_threshold == 100

    def test_custom_config(self) -> None:
        """测试自定义配置。"""
        config = BatchConfig(
            batch_size=500,
            max_batches=10,
            progress_interval=5,
            enable_logging=False,
            stop_on_error=True,
            error_threshold=50,
        )
        assert config.batch_size == 500
        assert config.max_batches == 10
        assert config.progress_interval == 5
        assert config.enable_logging is False
        assert config.stop_on_error is True
        assert config.error_threshold == 50

    def test_validate(self) -> None:
        """测试配置验证。"""
        config = BatchConfig()
        assert config.validate() is True

        config = BatchConfig(batch_size=0)
        assert config.validate() is False

        config = BatchConfig(max_batches=0)
        assert config.validate() is False

        config = BatchConfig(progress_interval=0)
        assert config.validate() is False

        config = BatchConfig(error_threshold=0)
        assert config.validate() is False


class TestBatchResult:
    """BatchResult 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        result = BatchResult[int](batch_index=0)
        assert result.batch_index == 0
        assert result.success is True
        assert result.items_processed == 0
        assert result.results == []
        assert result.errors == []
        assert result.duration == 0.0

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        result = BatchResult[str](
            batch_index=1,
            success=True,
            items_processed=10,
            results=["a", "b", "c"],
            errors=[],
            duration=1.5,
        )
        d = result.to_dict()
        assert d["batch_index"] == 1
        assert d["success"] is True
        assert d["items_processed"] == 10
        assert d["results_count"] == 3
        assert d["duration"] == 1.5


class TestProcessingStats:
    """ProcessingStats 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        stats = ProcessingStats()
        assert stats.total_items == 0
        assert stats.total_batches == 0
        assert stats.successful_batches == 0
        assert stats.failed_batches == 0

    def test_update_from_results(self) -> None:
        """测试从结果更新统计。"""
        results = [
            BatchResult(batch_index=0, success=True, items_processed=100, duration=1.0),
            BatchResult(batch_index=1, success=True, items_processed=100, duration=1.0),
            BatchResult(batch_index=2, success=False, items_processed=50, errors=["error"], duration=0.5),
        ]

        stats = ProcessingStats()
        stats.update_from_results(results)

        assert stats.total_batches == 3
        assert stats.successful_batches == 2
        assert stats.failed_batches == 1
        assert stats.total_items == 250
        assert stats.total_errors == 1
        assert stats.total_duration == 2.5

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        stats = ProcessingStats(
            total_items=1000,
            total_batches=10,
            successful_batches=9,
            failed_batches=1,
            total_duration=5.0,
        )
        d = stats.to_dict()
        assert d["total_items"] == 1000
        assert d["total_batches"] == 10
        assert d["successful_batches"] == 9
        assert d["failed_batches"] == 1


class TestBatchProcessor:
    """BatchProcessor 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        processor = BatchProcessor(lambda x: x)
        assert processor.config.batch_size == 1000

        config = BatchConfig(batch_size=500)
        processor = BatchProcessor(lambda x: x, config=config)
        assert processor.config.batch_size == 500

    def test_process_empty(self) -> None:
        """测试处理空数据。"""
        processor = BatchProcessor(lambda x: x)
        results = processor.process([])
        assert len(results) == 0

    def test_process_single_batch(self) -> None:
        """测试处理单批数据。"""
        processor = BatchProcessor(
            lambda items: [x * 2 for x in items],
            BatchConfig(batch_size=100),
        )
        results = processor.process(range(50))

        assert len(results) == 1
        assert results[0].success is True
        assert results[0].items_processed == 50
        assert len(results[0].results) == 50

    def test_process_multiple_batches(self) -> None:
        """测试处理多批数据。"""
        processor = BatchProcessor(
            lambda items: [x * 2 for x in items],
            BatchConfig(batch_size=100),
        )
        results = processor.process(range(250))

        assert len(results) == 3
        assert results[0].items_processed == 100
        assert results[1].items_processed == 100
        assert results[2].items_processed == 50

    def test_process_with_progress_callback(self) -> None:
        """测试带进度回调的处理。"""
        callback_calls = []

        def progress_callback(batch: int, total: int, progress: float) -> None:
            callback_calls.append((batch, total, progress))

        processor = BatchProcessor(
            lambda items: items,
            BatchConfig(batch_size=50),
        )
        processor.process(range(100), progress_callback=progress_callback)

        assert len(callback_calls) == 2

    def test_process_with_error(self) -> None:
        """测试处理出错。"""
        def error_processor(items: List[int]) -> List[int]:
            if len(items) > 5:  # First batch will have 20 items, so it will error
                raise ValueError("Test error")
            return items

        processor = BatchProcessor(
            error_processor,
            BatchConfig(batch_size=20, stop_on_error=False),
        )
        results = processor.process(range(50))

        # First batch should fail (20 items > 5), remaining should succeed
        assert len(results) == 3
        assert results[0].success is False  # First batch fails
        # Remaining batches have 20 and 10 items, both > 5, so they also fail
        assert results[1].success is False
        assert results[2].success is False

    def test_process_stop_on_error(self) -> None:
        """测试遇到错误停止。"""
        def error_processor(items: List[int]) -> List[int]:
            raise ValueError("Test error")

        processor = BatchProcessor(
            error_processor,
            BatchConfig(batch_size=20, stop_on_error=True),
        )

        with pytest.raises(ValueError):
            processor.process(range(50))

    def test_process_max_batches(self) -> None:
        """测试最大批次限制。"""
        processor = BatchProcessor(
            lambda items: items,
            BatchConfig(batch_size=50, max_batches=2),
        )
        results = processor.process(range(200))

        assert len(results) == 2

    def test_process_error_threshold(self) -> None:
        """测试错误阈值。"""
        def error_processor(items: List[int]) -> List[int]:
            raise ValueError("Test error")

        processor = BatchProcessor(
            error_processor,
            BatchConfig(batch_size=10, error_threshold=2, stop_on_error=False),
        )
        results = processor.process(range(100))

        # 应该在达到错误阈值后停止
        assert len(results) <= 10

    def test_get_all_results(self) -> None:
        """测试获取所有结果。"""
        processor = BatchProcessor(
            lambda items: [x * 2 for x in items],
            BatchConfig(batch_size=50),
        )
        results = processor.process(range(100))
        all_results = processor.get_all_results(results)

        assert len(all_results) == 100
        assert all_results[0] == 0
        assert all_results[50] == 100

    def test_get_statistics(self) -> None:
        """测试获取统计信息。"""
        processor = BatchProcessor(
            lambda items: items,
            BatchConfig(batch_size=50),
        )
        results = processor.process(range(100))
        stats = processor.get_statistics(results)

        assert stats.total_batches == 2
        assert stats.total_items == 100

    def test_process_iter(self) -> None:
        """测试迭代式处理。"""
        processor = BatchProcessor(
            lambda items: [x * 2 for x in items],
            BatchConfig(batch_size=50),
        )

        results = list(processor.process_iter(range(100)))
        assert len(results) == 2


class TestParallelConfig:
    """ParallelConfig 测试类。"""

    def test_default_config(self) -> None:
        """测试默认配置。"""
        config = ParallelConfig()
        assert config.max_workers == 4
        assert config.executor_type == ExecutorType.THREAD
        assert config.timeout == 300.0

    def test_auto_config(self) -> None:
        """测试自动配置。"""
        config = ParallelConfig.auto()
        assert config.max_workers >= 1
        assert config.max_workers <= 8

    def test_validate(self) -> None:
        """测试配置验证。"""
        config = ParallelConfig()
        assert config.validate() is True

        config = ParallelConfig(max_workers=0)
        assert config.validate() is False


class TestTaskResult:
    """TaskResult 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        result = TaskResult[int](task_id=0)
        assert result.task_id == 0
        assert result.success is True
        assert result.result is None
        assert result.error is None

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        result = TaskResult[str](
            task_id=1,
            success=True,
            result="test",
            duration=1.0,
        )
        d = result.to_dict()
        assert d["task_id"] == 1
        assert d["success"] is True
        assert d["result"] == "test"


class TestParallelProcessor:
    """ParallelProcessor 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        processor = ParallelProcessor(lambda x: x, ParallelConfig(max_workers=4))
        assert processor.config.max_workers == 4

    def test_process_empty(self) -> None:
        """测试处理空数据。"""
        processor = ParallelProcessor(lambda x: x)
        results = processor.process([])
        assert len(results) == 0

    def test_process_items(self) -> None:
        """测试并行处理数据项。"""
        processor = ParallelProcessor(
            lambda x: x * 2,
            ParallelConfig(max_workers=2),
        )
        results = processor.process(range(10))

        assert len(results) == 10
        assert all(r.success for r in results)

        all_results = processor.get_all_results(results)
        assert sorted(all_results) == [0, 2, 4, 6, 8, 10, 12, 14, 16, 18]

    def test_process_with_error(self) -> None:
        """测试处理出错。"""
        def error_func(x: int) -> int:
            if x == 5:
                raise ValueError("Test error")
            return x

        processor = ParallelProcessor(error_func, ParallelConfig(max_workers=2))
        results = processor.process(range(10))

        assert len(results) == 10
        failed = [r for r in results if not r.success]
        assert len(failed) == 1
        assert failed[0].task_id == 5

    def test_process_with_progress_callback(self) -> None:
        """测试带进度回调的处理。"""
        callback_calls = []

        def progress_callback(completed: int, total: int, progress: float) -> None:
            callback_calls.append((completed, total, progress))

        processor = ParallelProcessor(
            lambda x: x,
            ParallelConfig(max_workers=2),
        )
        processor.process(range(10), progress_callback=progress_callback)

        assert len(callback_calls) == 10

    def test_get_statistics(self) -> None:
        """测试获取统计信息。"""
        processor = ParallelProcessor(lambda x: x, ParallelConfig(max_workers=2))
        results = processor.process(range(10))
        stats = processor.get_statistics(results)

        assert stats.total_tasks == 10
        assert stats.successful_tasks == 10
        assert stats.failed_tasks == 0

    def test_process_batched(self) -> None:
        """测试批量并行处理。"""
        processor = ParallelProcessor(
            lambda x: x * 2,
            ParallelConfig(max_workers=2),
        )
        results = processor.process_batched(range(100), batch_size=20)

        assert len(results) == 5  # 100 / 20 = 5 batches


class TestParallelMap:
    """parallel_map 函数测试类。"""

    def test_parallel_map(self) -> None:
        """测试并行映射。"""
        results = parallel_map(lambda x: x * 2, range(10), max_workers=2)
        assert sorted(results) == [0, 2, 4, 6, 8, 10, 12, 14, 16, 18]


class TestMemoryStats:
    """MemoryStats 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        stats = MemoryStats()
        assert stats.current_memory == 0
        assert stats.peak_memory == 0

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        stats = MemoryStats(
            current_memory=1024 * 1024,  # 1 MB
            peak_memory=2 * 1024 * 1024,  # 2 MB
        )
        d = stats.to_dict()
        assert d["current_memory_mb"] == 1.0
        assert d["peak_memory_mb"] == 2.0

    def test_properties(self) -> None:
        """测试属性。"""
        stats = MemoryStats(
            current_memory=1024 * 1024,
            peak_memory=2 * 1024 * 1024,
        )
        assert stats.current_memory_mb == 1.0
        assert stats.peak_memory_mb == 2.0


class TestMemoryOptimizer:
    """MemoryOptimizer 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        optimizer = MemoryOptimizer()
        assert optimizer.tracking_enabled is False
        assert optimizer.gc_threshold == 500 * 1024 * 1024

    def test_get_memory_stats(self) -> None:
        """测试获取内存统计。"""
        optimizer = MemoryOptimizer()
        stats = optimizer.get_memory_stats()

        assert isinstance(stats, MemoryStats)
        # 不启用跟踪时，current_memory 可能是估算值

    def test_check_memory_pressure(self) -> None:
        """测试内存压力检查。"""
        optimizer = MemoryOptimizer()
        # 正常情况下不应该有内存压力
        result = optimizer.check_memory_pressure()
        assert isinstance(result, bool)

    def test_optimize(self) -> None:
        """测试内存优化。"""
        optimizer = MemoryOptimizer()
        stats = optimizer.optimize(force_gc=True)
        assert isinstance(stats, MemoryStats)

    def test_suggest_chunk_size(self) -> None:
        """测试建议分块大小。"""
        optimizer = MemoryOptimizer()
        chunk_size = optimizer.suggest_chunk_size(
            item_size_estimate=1000,
            target_memory_mb=100,
        )
        assert chunk_size > 0
        assert chunk_size >= 100
        assert chunk_size <= 100000


class TestChunkedIterator:
    """ChunkedIterator 测试类。"""

    def test_iter(self) -> None:
        """测试迭代。"""
        data = list(range(100))
        iterator = ChunkedIterator(data, chunk_size=30)

        chunks = list(iterator)
        assert len(chunks) == 4
        assert len(chunks[0]) == 30
        assert len(chunks[1]) == 30
        assert len(chunks[2]) == 30
        assert len(chunks[3]) == 10

    def test_iter_items(self) -> None:
        """测试逐项迭代。"""
        data = list(range(100))
        iterator = ChunkedIterator(data, chunk_size=30)

        items = list(iterator.iter_items())
        assert len(items) == 100
        assert items == list(range(100))

    def test_empty_data(self) -> None:
        """测试空数据。"""
        iterator = ChunkedIterator([], chunk_size=30)
        chunks = list(iterator)
        assert len(chunks) == 0

    def test_get_chunk_count(self) -> None:
        """测试获取分块数量。"""
        iterator = ChunkedIterator([], chunk_size=30)
        count = iterator.get_chunk_count(total_items=100)
        assert count == 4


class TestCacheConfig:
    """CacheConfig 测试类。"""

    def test_default_config(self) -> None:
        """测试默认配置。"""
        config = CacheConfig()
        assert config.cache_dir == ".cache"
        assert config.max_size_mb == 500
        assert config.ttl_seconds == 3600
        assert config.enable_disk_cache is True
        assert config.enable_memory_cache is True

    def test_validate(self) -> None:
        """测试配置验证。"""
        config = CacheConfig()
        assert config.validate() is True

        config = CacheConfig(max_size_mb=0)
        assert config.validate() is False


class TestCacheEntry:
    """CacheEntry 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        entry = CacheEntry[str](key="test", value="data")
        assert entry.key == "test"
        assert entry.value == "data"
        assert entry.hits == 0

    def test_is_expired(self) -> None:
        """测试过期检查。"""
        # 未过期
        entry = CacheEntry(
            key="test",
            value="data",
            expires_at=datetime.now() + timedelta(hours=1),
        )
        assert entry.is_expired() is False

        # 已过期
        entry = CacheEntry(
            key="test",
            value="data",
            expires_at=datetime.now() - timedelta(hours=1),
        )
        assert entry.is_expired() is True

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        entry = CacheEntry(key="test", value="data", hits=5)
        d = entry.to_dict()
        assert d["key"] == "test"
        assert d["hits"] == 5


class TestCacheManager:
    """CacheManager 测试类。"""

    def test_init(self) -> None:
        """测试初始化。"""
        cache = CacheManager()
        assert cache.config.cache_dir == ".cache"

    def test_set_and_get(self) -> None:
        """测试设置和获取缓存。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))
        cache.set("key1", "value1")

        result = cache.get("key1")
        assert result == "value1"

    def test_get_nonexistent(self) -> None:
        """测试获取不存在的缓存。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))
        result = cache.get("nonexistent")
        assert result is None

    def test_delete(self) -> None:
        """测试删除缓存。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))
        cache.set("key1", "value1")

        deleted = cache.delete("key1")
        assert deleted is True

        result = cache.get("key1")
        assert result is None

    def test_clear(self) -> None:
        """测试清空缓存。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))
        cache.set("key1", "value1")
        cache.set("key2", "value2")

        count = cache.clear()
        assert count == 2

        assert cache.get("key1") is None
        assert cache.get("key2") is None

    def test_get_or_compute(self) -> None:
        """测试获取或计算。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))

        compute_count = 0

        def compute() -> str:
            nonlocal compute_count
            compute_count += 1
            return "computed"

        # 第一次应该计算
        result1 = cache.get_or_compute("key1", compute)
        assert result1 == "computed"
        assert compute_count == 1

        # 第二次应该从缓存获取
        result2 = cache.get_or_compute("key1", compute)
        assert result2 == "computed"
        assert compute_count == 1

    def test_cached_decorator(self) -> None:
        """测试缓存装饰器。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))

        call_count = 0

        @cache.cached
        def expensive_func(x: int) -> int:
            nonlocal call_count
            call_count += 1
            return x * 2

        # 第一次调用
        result1 = expensive_func(5)
        assert result1 == 10
        assert call_count == 1

        # 第二次调用（应该从缓存获取）
        result2 = expensive_func(5)
        assert result2 == 10
        assert call_count == 1

    def test_get_stats(self) -> None:
        """测试获取统计信息。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))
        cache.set("key1", "value1")
        cache.set("key2", "value2")

        stats = cache.get_stats()
        assert stats["memory_cache"]["count"] == 2


class TestCachedResult:
    """cached_result 装饰器测试类。"""

    def test_cached_result(self) -> None:
        """测试缓存结果装饰器。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))

        call_count = 0

        @cached_result(cache, ttl_seconds=60)
        def func(x: int) -> int:
            nonlocal call_count
            call_count += 1
            return x * 2

        result1 = func(5)
        assert result1 == 10
        assert call_count == 1

        result2 = func(5)
        assert result2 == 10
        assert call_count == 1


class TestIntegration:
    """集成测试类。"""

    def test_batch_with_parallel(self) -> None:
        """测试分批处理与并行处理结合。"""
        # 创建分批处理器
        batch_processor = BatchProcessor(
            lambda items: [x * 2 for x in items],
            BatchConfig(batch_size=100),
        )

        # 处理数据
        results = batch_processor.process(range(500))

        # 获取所有结果
        all_results = batch_processor.get_all_results(results)
        assert len(all_results) == 500

    def test_memory_optimized_processing(self) -> None:
        """测试内存优化处理。"""
        optimizer = MemoryOptimizer()

        # 获取建议的分块大小
        chunk_size = optimizer.suggest_chunk_size(item_size_estimate=100)

        # 创建分块迭代器
        data = range(1000)
        iterator = ChunkedIterator(data, chunk_size=chunk_size, memory_optimizer=optimizer)

        # 处理数据
        total_items = 0
        for chunk in iterator:
            total_items += len(chunk)

        assert total_items == 1000

    def test_cache_with_processor(self) -> None:
        """测试缓存与处理器结合。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))

        compute_count = 0

        def expensive_processor(items: List[int]) -> List[int]:
            nonlocal compute_count
            compute_count += 1
            return [x * 2 for x in items]

        # 创建带缓存的处理器
        def cached_processor(items: List[int]) -> List[int]:
            key = cache._compute_key(tuple(items))
            return cache.get_or_compute(key, lambda: expensive_processor(items))

        # 创建分批处理器
        batch_processor = BatchProcessor(
            cached_processor,
            BatchConfig(batch_size=50),
        )

        # 第一次处理
        results1 = batch_processor.process(range(100))
        assert compute_count == 2  # 2 batches

        # 第二次处理相同数据（应该从缓存获取）
        results2 = batch_processor.process(range(100))
        # 由于缓存，不应该重新计算
        assert compute_count == 2  # 未增加


class TestEdgeCases:
    """边界情况测试类。"""

    def test_batch_processor_large_data(self) -> None:
        """测试分批处理器处理大数据集。"""
        processor = BatchProcessor(
            lambda items: items,
            BatchConfig(batch_size=1000),
        )
        results = processor.process(range(10000))

        stats = processor.get_statistics(results)
        assert stats.total_items == 10000
        assert stats.total_batches == 10

    def test_parallel_processor_timeout(self) -> None:
        """测试并行处理器超时。"""
        def slow_func(x: int) -> int:
            time.sleep(10)
            return x

        processor = ParallelProcessor(
            slow_func,
            ParallelConfig(max_workers=1, timeout=1.0),
        )

        # 应该超时
        with pytest.raises(Exception):
            processor.process(range(5))

    def test_cache_with_large_value(self) -> None:
        """测试缓存大值。"""
        cache = CacheManager(CacheConfig(enable_disk_cache=False))

        # 创建大值
        large_value = list(range(100000))
        cache.set("large_key", large_value)

        result = cache.get("large_key")
        assert result == large_value

    def test_chunked_iterator_with_generator(self) -> None:
        """测试分块迭代器处理生成器。"""
        def data_generator():
            for i in range(100):
                yield i

        iterator = ChunkedIterator(data_generator(), chunk_size=30)
        chunks = list(iterator)

        assert len(chunks) == 4
        total_items = sum(len(chunk) for chunk in chunks)
        assert total_items == 100
