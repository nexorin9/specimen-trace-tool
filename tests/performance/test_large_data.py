# -*- coding: utf-8 -*-
"""大数据集性能测试。"""

import time
from typing import List, Set
from unittest.mock import MagicMock

import pytest

from src.engine.set_detector import SetDetector, SetDetectionSummary
from src.engine.consistency_engine import ConsistencyEngine, ConsistencyResult
from src.models.specimen import LISSpecimen, BiobankSpecimen, SpecimenStatus, SpecimenType
from src.utils.performance import (
    BatchConfig,
    BatchProcessor,
    ParallelConfig,
    ParallelProcessor,
    MemoryOptimizer,
    ChunkedIterator,
)


class TestSetDetectorPerformance:
    """集合检测器性能测试。"""

    def test_small_dataset(self) -> None:
        """测试小数据集性能。"""
        detector = SetDetector()

        lis_ids = {f"LIS-{i:05d}" for i in range(1000)}
        biobank_ids = {f"BIO-{i:05d}" for i in range(800)}

        start_time = time.time()
        summary = detector.detect_all(lis_ids, biobank_ids)
        duration = time.time() - start_time

        assert summary.total_lis_specimens == 1000
        assert summary.total_biobank_specimens == 800
        assert duration < 1.0  # 应该在 1 秒内完成

    def test_medium_dataset(self) -> None:
        """测试中等数据集性能。"""
        detector = SetDetector()

        lis_ids = {f"LIS-{i:05d}" for i in range(10000)}
        biobank_ids = {f"BIO-{i:05d}" for i in range(8000)}

        start_time = time.time()
        summary = detector.detect_all(lis_ids, biobank_ids)
        duration = time.time() - start_time

        assert summary.total_lis_specimens == 10000
        assert summary.total_biobank_specimens == 8000
        assert duration < 5.0  # 应该在 5 秒内完成

    def test_large_dataset(self) -> None:
        """测试大数据集性能。"""
        detector = SetDetector()

        lis_ids = {f"LIS-{i:05d}" for i in range(100000)}
        biobank_ids = {f"BIO-{i:05d}" for i in range(80000)}

        start_time = time.time()
        summary = detector.detect_all(lis_ids, biobank_ids)
        duration = time.time() - start_time

        assert summary.total_lis_specimens == 100000
        assert summary.total_biobank_specimens == 80000
        assert duration < 30.0  # 应该在 30 秒内完成

    def test_overlapping_dataset(self) -> None:
        """测试有重叠的数据集性能。"""
        detector = SetDetector()

        # 创建有部分重叠的数据集
        lis_ids = {f"SPEC-{i:05d}" for i in range(10000)}
        biobank_ids = {f"SPEC-{i:05d}" for i in range(5000, 15000)}

        start_time = time.time()
        summary = detector.detect_all(lis_ids, biobank_ids)
        duration = time.time() - start_time

        # 交集应该是 5000 个标本
        assert summary.intersection_count == 5000
        assert summary.lis_only_count == 5000
        assert summary.biobank_only_count == 5000
        assert duration < 5.0

    def test_batch_detect_performance(self) -> None:
        """测试批量检测性能。"""
        detector = SetDetector(batch_size=10000)

        lis_ids = {f"LIS-{i:05d}" for i in range(50000)}
        biobank_ids = {f"BIO-{i:05d}" for i in range(40000)}

        start_time = time.time()
        summary = detector.batch_detect(lis_ids, biobank_ids)
        duration = time.time() - start_time

        assert summary.total_lis_specimens == 50000
        assert summary.total_biobank_specimens == 40000
        assert duration < 20.0


class TestConsistencyEnginePerformance:
    """一致性检测引擎性能测试。"""

    def _create_lis_specimens(self, count: int) -> List[LISSpecimen]:
        """创建 LIS 标本列表。"""
        from datetime import datetime, timedelta

        specimens = []
        for i in range(count):
            specimens.append(LISSpecimen(
                specimen_id=f"LIS-{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED if i % 2 == 0 else SpecimenStatus.DESTROYED,
                collection_time=datetime.now() - timedelta(days=i % 30),
                process_time=datetime.now() - timedelta(days=i % 30 - 1),
                test_items=["血常规"],
                test_result="正常",
                destroy_time=datetime.now() - timedelta(days=i % 30 - 2) if i % 2 == 1 else None,
            ))
        return specimens

    def _create_biobank_specimens(self, count: int) -> List[BiobankSpecimen]:
        """创建生物库标本列表。"""
        from datetime import datetime, timedelta

        specimens = []
        for i in range(count):
            specimens.append(BiobankSpecimen(
                specimen_id=f"BIO-{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED if i % 3 == 0 else SpecimenStatus.WITHDRAWN,
                collection_time=datetime.now() - timedelta(days=i % 30),
                storage_time=datetime.now() - timedelta(days=i % 30 - 2),
                storage_location=f"冰箱A-{i % 100}",
                consent_form_signed=True,
                ethics_approval_id=f"ETH-{i % 10:03d}",
            ))
        return specimens

    def test_small_dataset_detection(self) -> None:
        """测试小数据集检测性能。"""
        engine = ConsistencyEngine()

        lis_specimens = self._create_lis_specimens(100)
        biobank_specimens = self._create_biobank_specimens(80)

        start_time = time.time()
        result = engine.detect(lis_specimens, biobank_specimens)
        duration = time.time() - start_time

        assert result.total_specimens == 180
        assert duration < 5.0  # 应该在 5 秒内完成

    def test_medium_dataset_detection(self) -> None:
        """测试中等数据集检测性能。"""
        engine = ConsistencyEngine()

        lis_specimens = self._create_lis_specimens(1000)
        biobank_specimens = self._create_biobank_specimens(800)

        start_time = time.time()
        result = engine.detect(lis_specimens, biobank_specimens)
        duration = time.time() - start_time

        assert result.total_specimens == 1800
        assert duration < 30.0  # 应该在 30 秒内完成

    def test_large_dataset_detection(self) -> None:
        """测试大数据集检测性能。"""
        engine = ConsistencyEngine()

        lis_specimens = self._create_lis_specimens(5000)
        biobank_specimens = self._create_biobank_specimens(4000)

        start_time = time.time()
        result = engine.detect(lis_specimens, biobank_specimens)
        duration = time.time() - start_time

        assert result.total_specimens == 9000
        assert duration < 120.0  # 应该在 2 分钟内完成


class TestBatchProcessorPerformance:
    """分批处理器性能测试。"""

    def test_small_batch_processing(self) -> None:
        """测试小批量处理性能。"""
        def processor(items: List[int]) -> List[int]:
            return [x * 2 for x in items]

        batch_processor = BatchProcessor(
            processor,
            BatchConfig(batch_size=100),
        )

        start_time = time.time()
        results = batch_processor.process(range(1000))
        duration = time.time() - start_time

        stats = batch_processor.get_statistics(results)
        assert stats.total_items == 1000
        assert duration < 1.0

    def test_large_batch_processing(self) -> None:
        """测试大批量处理性能。"""
        def processor(items: List[int]) -> List[int]:
            return [x * 2 for x in items]

        batch_processor = BatchProcessor(
            processor,
            BatchConfig(batch_size=1000),
        )

        start_time = time.time()
        results = batch_processor.process(range(100000))
        duration = time.time() - start_time

        stats = batch_processor.get_statistics(results)
        assert stats.total_items == 100000
        assert duration < 10.0

    def test_heavy_computation_batch(self) -> None:
        """测试重计算批量处理性能。"""
        def heavy_processor(items: List[int]) -> List[int]:
            results = []
            for x in items:
                # 模拟重计算
                result = sum(i * i for i in range(x % 100))
                results.append(result)
            return results

        batch_processor = BatchProcessor(
            heavy_processor,
            BatchConfig(batch_size=500),
        )

        start_time = time.time()
        results = batch_processor.process(range(5000))
        duration = time.time() - start_time

        stats = batch_processor.get_statistics(results)
        assert stats.total_items == 5000
        assert duration < 30.0


class TestParallelProcessorPerformance:
    """并行处理器性能测试。"""

    def test_parallel_vs_serial(self) -> None:
        """比较并行和串行处理性能。"""
        def slow_processor(x: int) -> int:
            time.sleep(0.001)  # 模拟耗时操作
            return x * 2

        # 串行处理
        start_time = time.time()
        serial_results = [slow_processor(i) for i in range(100)]
        serial_duration = time.time() - start_time

        # 并行处理
        parallel_processor = ParallelProcessor(
            slow_processor,
            ParallelConfig(max_workers=4),
        )

        start_time = time.time()
        results = parallel_processor.process(range(100))
        parallel_duration = time.time() - start_time

        parallel_results = parallel_processor.get_all_results(results)

        assert len(parallel_results) == 100
        # 并行应该更快
        assert parallel_duration < serial_duration

    def test_parallel_large_dataset(self) -> None:
        """测试并行处理大数据集。"""
        def processor(x: int) -> int:
            return x * 2

        parallel_processor = ParallelProcessor(
            processor,
            ParallelConfig(max_workers=4),
        )

        start_time = time.time()
        results = parallel_processor.process(range(10000))
        duration = time.time() - start_time

        stats = parallel_processor.get_statistics(results)
        assert stats.total_tasks == 10000
        assert duration < 10.0


class TestMemoryOptimizerPerformance:
    """内存优化器性能测试。"""

    def test_memory_stats_performance(self) -> None:
        """测试内存统计性能。"""
        optimizer = MemoryOptimizer()

        start_time = time.time()
        for _ in range(100):
            stats = optimizer.get_memory_stats()
        duration = time.time() - start_time

        assert duration < 5.0  # 100 次调用应该在 5 秒内完成

    def test_memory_optimization_performance(self) -> None:
        """测试内存优化性能。"""
        optimizer = MemoryOptimizer()

        start_time = time.time()
        for _ in range(10):
            stats = optimizer.optimize(force_gc=True)
        duration = time.time() - start_time

        assert duration < 10.0  # 10 次优化应该在 10 秒内完成


class TestChunkedIteratorPerformance:
    """分块迭代器性能测试。"""

    def test_chunked_iteration_performance(self) -> None:
        """测试分块迭代性能。"""
        data = range(100000)
        iterator = ChunkedIterator(data, chunk_size=1000)

        start_time = time.time()
        total_items = 0
        for chunk in iterator:
            total_items += len(chunk)
        duration = time.time() - start_time

        assert total_items == 100000
        assert duration < 5.0

    def test_chunked_processing_performance(self) -> None:
        """测试分块处理性能。"""
        data = range(50000)
        iterator = ChunkedIterator(data, chunk_size=500)

        def process_chunk(chunk: List[int]) -> List[int]:
            return [x * 2 for x in chunk]

        start_time = time.time()
        total_results = 0
        for chunk in iterator:
            results = process_chunk(chunk)
            total_results += len(results)
        duration = time.time() - start_time

        assert total_results == 50000
        assert duration < 5.0


class TestEndToEndPerformance:
    """端到端性能测试。"""

    def test_full_workflow_performance(self) -> None:
        """测试完整工作流性能。"""
        from datetime import datetime, timedelta

        # 创建测试数据
        lis_specimens = []
        for i in range(2000):
            lis_specimens.append(LISSpecimen(
                specimen_id=f"SPEC-{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime.now() - timedelta(days=i % 30),
                process_time=datetime.now() - timedelta(days=i % 30 - 1),
                test_items=["血常规"],
                test_result="正常",
            ))

        biobank_specimens = []
        for i in range(1500):
            biobank_specimens.append(BiobankSpecimen(
                specimen_id=f"BIO-{i:05d}",  # 使用不同前缀，确保不重叠
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime.now() - timedelta(days=i % 30),
                storage_time=datetime.now() - timedelta(days=i % 30 - 2),
                storage_location=f"冰箱A-{i % 100}",
                consent_form_signed=True,
                ethics_approval_id=f"ETH-{i % 10:03d}",
            ))

        # 执行检测
        engine = ConsistencyEngine()

        start_time = time.time()
        result = engine.detect(lis_specimens, biobank_specimens)
        duration = time.time() - start_time

        # 验证结果 - total_specimens 是去重后的并集大小
        # LIS: 2000 (SPEC-00000 to SPEC-01999)
        # Biobank: 1500 (BIO-00000 to BIO-01499)
        # 并集: 3500 (无重叠)
        assert result.total_specimens == 3500
        assert result.execution_time_ms > 0

        # 性能要求
        assert duration < 60.0  # 应该在 1 分钟内完成

        print(f"\n端到端性能测试结果:")
        print(f"  LIS 标本: {len(lis_specimens)}")
        print(f"  生物库标本: {len(biobank_specimens)}")
        print(f"  总标本数: {result.total_specimens}")
        print(f"  问题总数: {result.total_issues}")
        print(f"  执行时间: {duration:.2f} 秒")
        print(f"  引擎执行时间: {result.execution_time_ms} 毫秒")


class TestStressTest:
    """压力测试。"""

    @pytest.mark.slow
    def test_large_dataset_stress(self) -> None:
        """大数据集压力测试。"""
        detector = SetDetector()

        # 创建大数据集
        lis_ids = {f"LIS-{i:08d}" for i in range(500000)}
        biobank_ids = {f"BIO-{i:08d}" for i in range(400000)}

        start_time = time.time()
        summary = detector.detect_all(lis_ids, biobank_ids)
        duration = time.time() - start_time

        assert summary.total_lis_specimens == 500000
        assert summary.total_biobank_specimens == 400000

        print(f"\n大数据集压力测试结果:")
        print(f"  LIS 标本: {summary.total_lis_specimens}")
        print(f"  生物库标本: {summary.total_biobank_specimens}")
        print(f"  执行时间: {duration:.2f} 秒")

    @pytest.mark.slow
    def test_parallel_stress(self) -> None:
        """并行处理压力测试。"""
        def processor(x: int) -> int:
            return sum(i * i for i in range(x % 100))

        parallel_processor = ParallelProcessor(
            processor,
            ParallelConfig(max_workers=8),
        )

        start_time = time.time()
        results = parallel_processor.process(range(50000))
        duration = time.time() - start_time

        stats = parallel_processor.get_statistics(results)
        assert stats.total_tasks == 50000

        print(f"\n并行压力测试结果:")
        print(f"  任务数: {stats.total_tasks}")
        print(f"  成功数: {stats.successful_tasks}")
        print(f"  执行时间: {duration:.2f} 秒")
        print(f"  吞吐量: {stats.tasks_per_second:.1f} 任务/秒")
