# -*- coding: utf-8 -*-
"""集合运算检测器单元测试。"""

import pytest
from datetime import datetime
from typing import Set

import pandas as pd

from src.engine.set_detector import (
    SetDetector,
    SetDetectionSummary,
    SetOperationResult,
    SetOperationType,
    RiskLevel,
)


class TestSetOperationType:
    """测试集合运算类型枚举。"""

    def test_enum_values(self) -> None:
        """测试枚举值。"""
        assert SetOperationType.INTERSECTION.value == "intersection"
        assert SetOperationType.LIS_ONLY.value == "lis_only"
        assert SetOperationType.BIOBANK_ONLY.value == "biobank_only"
        assert SetOperationType.UNION.value == "union"

    def test_enum_count(self) -> None:
        """测试枚举数量。"""
        assert len(SetOperationType) == 4


class TestRiskLevel:
    """测试风险等级枚举。"""

    def test_enum_values(self) -> None:
        """测试枚举值。"""
        assert RiskLevel.HIGH.value == "high"
        assert RiskLevel.MEDIUM.value == "medium"
        assert RiskLevel.LOW.value == "low"
        assert RiskLevel.NONE.value == "none"

    def test_enum_count(self) -> None:
        """测试枚举数量。"""
        assert len(RiskLevel) == 4


class TestSetOperationResult:
    """测试集合运算结果类。"""

    def test_init_empty(self) -> None:
        """测试空初始化。"""
        result = SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
        )
        assert result.operation_type == SetOperationType.INTERSECTION
        assert len(result.specimen_ids) == 0
        assert result.count == 0
        assert result.risk_level == RiskLevel.NONE
        assert result.description == ""

    def test_init_with_ids(self) -> None:
        """测试带标本编号的初始化。"""
        ids: Set[str] = {"A001", "A002", "A003"}
        result = SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
            specimen_ids=ids,
            risk_level=RiskLevel.MEDIUM,
            description="测试描述",
        )
        assert result.operation_type == SetOperationType.INTERSECTION
        assert len(result.specimen_ids) == 3
        assert result.count == 3
        assert result.risk_level == RiskLevel.MEDIUM
        assert result.description == "测试描述"

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        ids: Set[str] = {"A001", "A002"}
        result = SetOperationResult(
            operation_type=SetOperationType.LIS_ONLY,
            specimen_ids=ids,
            risk_level=RiskLevel.MEDIUM,
            description="LIS 独有标本",
            details={"count": 2},
        )
        dict_result = result.to_dict()
        assert dict_result["operation_type"] == "lis_only"
        assert dict_result["count"] == 2
        assert dict_result["risk_level"] == "medium"
        assert dict_result["description"] == "LIS 独有标本"
        assert dict_result["details"]["count"] == 2
        assert "A001" in dict_result["specimen_ids"]
        assert "A002" in dict_result["specimen_ids"]

    def test_get_sample_ids(self) -> None:
        """测试获取样本编号。"""
        ids: Set[str] = {"A001", "A002", "A003", "A004", "A005"}
        result = SetOperationResult(
            operation_type=SetOperationType.UNION,
            specimen_ids=ids,
        )
        samples = result.get_sample_ids(limit=3)
        assert len(samples) == 3

    def test_get_sample_ids_all(self) -> None:
        """测试获取样本编号（全部）。"""
        ids: Set[str] = {"A001", "A002"}
        result = SetOperationResult(
            operation_type=SetOperationType.UNION,
            specimen_ids=ids,
        )
        samples = result.get_sample_ids(limit=10)
        assert len(samples) == 2

    def test_detected_time_auto(self) -> None:
        """测试自动设置检测时间。"""
        result = SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
        )
        assert result.detected_time is not None

    def test_detected_time_manual(self) -> None:
        """测试手动设置检测时间。"""
        time = datetime(2025, 1, 1, 12, 0, 0)
        result = SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
            detected_time=time,
        )
        assert result.detected_time == time


class TestSetDetectionSummary:
    """测试集合检测汇总结果类。"""

    def test_init_empty(self) -> None:
        """测试空初始化。"""
        summary = SetDetectionSummary()
        assert summary.total_lis_specimens == 0
        assert summary.total_biobank_specimens == 0
        assert summary.intersection_count == 0
        assert summary.lis_only_count == 0
        assert summary.biobank_only_count == 0
        assert summary.union_count == 0
        assert len(summary.results) == 0

    def test_add_result_intersection(self) -> None:
        """测试添加交集结果。"""
        summary = SetDetectionSummary()
        ids: Set[str] = {"A001", "A002"}
        result = SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
            specimen_ids=ids,
            risk_level=RiskLevel.MEDIUM,
        )
        summary.add_result(result)
        assert summary.intersection_count == 2

    def test_add_result_lis_only(self) -> None:
        """测试添加 LIS 独有结果。"""
        summary = SetDetectionSummary()
        ids: Set[str] = {"A001", "A002"}
        result = SetOperationResult(
            operation_type=SetOperationType.LIS_ONLY,
            specimen_ids=ids,
            risk_level=RiskLevel.MEDIUM,
        )
        summary.add_result(result)
        assert summary.lis_only_count == 2
        assert summary.medium_risk_count == 2

    def test_add_result_biobank_only(self) -> None:
        """测试添加生物库独有结果。"""
        summary = SetDetectionSummary()
        ids: Set[str] = {"A001", "A002"}
        result = SetOperationResult(
            operation_type=SetOperationType.BIOBANK_ONLY,
            specimen_ids=ids,
            risk_level=RiskLevel.HIGH,
        )
        summary.add_result(result)
        assert summary.biobank_only_count == 2
        assert summary.high_risk_count == 2

    def test_add_result_union(self) -> None:
        """测试添加并集结果。"""
        summary = SetDetectionSummary()
        ids: Set[str] = {"A001", "A002", "A003"}
        result = SetOperationResult(
            operation_type=SetOperationType.UNION,
            specimen_ids=ids,
        )
        summary.add_result(result)
        assert summary.union_count == 3

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        summary = SetDetectionSummary(
            total_lis_specimens=10,
            total_biobank_specimens=5,
        )
        ids: Set[str] = {"A001"}
        result = SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
            specimen_ids=ids,
        )
        summary.add_result(result)
        dict_summary = summary.to_dict()
        assert dict_summary["total_lis_specimens"] == 10
        assert dict_summary["total_biobank_specimens"] == 5
        assert dict_summary["intersection_count"] == 1
        assert len(dict_summary["results"]) == 1


class TestSetDetector:
    """测试集合运算检测器类。"""

    def test_init_default(self) -> None:
        """测试默认初始化。"""
        detector = SetDetector()
        assert detector.use_pandas is True
        assert detector.batch_size == 10000

    def test_init_custom(self) -> None:
        """测试自定义初始化。"""
        detector = SetDetector(use_pandas=False, batch_size=5000)
        assert detector.use_pandas is False
        assert detector.batch_size == 5000

    def test_compute_intersection_empty(self) -> None:
        """测试计算空交集。"""
        detector = SetDetector()
        lis_ids: Set[str] = set()
        biobank_ids: Set[str] = set()
        result = detector.compute_intersection(lis_ids, biobank_ids)
        assert result.operation_type == SetOperationType.INTERSECTION
        assert result.count == 0
        assert result.risk_level == RiskLevel.NONE

    def test_compute_intersection_no_overlap(self) -> None:
        """测试计算无重叠交集。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"B001", "B002"}
        result = detector.compute_intersection(lis_ids, biobank_ids)
        assert result.count == 0
        assert result.risk_level == RiskLevel.NONE

    def test_compute_intersection_with_overlap(self) -> None:
        """测试计算有重叠交集。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002", "A003"}
        biobank_ids: Set[str] = {"A001", "A002", "B001"}
        result = detector.compute_intersection(lis_ids, biobank_ids)
        assert result.count == 2
        assert "A001" in result.specimen_ids
        assert "A002" in result.specimen_ids
        assert result.risk_level == RiskLevel.MEDIUM

    def test_compute_lis_only_empty(self) -> None:
        """测试计算空 LIS 独有。"""
        detector = SetDetector()
        lis_ids: Set[str] = set()
        biobank_ids: Set[str] = set()
        result = detector.compute_lis_only(lis_ids, biobank_ids)
        assert result.operation_type == SetOperationType.LIS_ONLY
        assert result.count == 0
        assert result.risk_level == RiskLevel.NONE

    def test_compute_lis_only_all_unique(self) -> None:
        """测试计算全部 LIS 独有。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"B001", "B002"}
        result = detector.compute_lis_only(lis_ids, biobank_ids)
        assert result.count == 2
        assert result.risk_level == RiskLevel.MEDIUM

    def test_compute_lis_only_partial(self) -> None:
        """测试计算部分 LIS 独有。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002", "A003"}
        biobank_ids: Set[str] = {"A001", "B001"}
        result = detector.compute_lis_only(lis_ids, biobank_ids)
        assert result.count == 2
        assert "A002" in result.specimen_ids
        assert "A003" in result.specimen_ids

    def test_compute_biobank_only_empty(self) -> None:
        """测试计算空生物库独有。"""
        detector = SetDetector()
        lis_ids: Set[str] = set()
        biobank_ids: Set[str] = set()
        result = detector.compute_biobank_only(lis_ids, biobank_ids)
        assert result.operation_type == SetOperationType.BIOBANK_ONLY
        assert result.count == 0
        assert result.risk_level == RiskLevel.NONE

    def test_compute_biobank_only_all_unique(self) -> None:
        """测试计算全部生物库独有。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"B001", "B002"}
        result = detector.compute_biobank_only(lis_ids, biobank_ids)
        assert result.count == 2
        assert result.risk_level == RiskLevel.HIGH

    def test_compute_biobank_only_partial(self) -> None:
        """测试计算部分生物库独有。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"A001", "B001", "B002"}
        result = detector.compute_biobank_only(lis_ids, biobank_ids)
        assert result.count == 2
        assert "B001" in result.specimen_ids
        assert "B002" in result.specimen_ids

    def test_compute_union(self) -> None:
        """测试计算并集。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"A001", "B001"}
        result = detector.compute_union(lis_ids, biobank_ids)
        assert result.operation_type == SetOperationType.UNION
        assert result.count == 3
        assert result.risk_level == RiskLevel.NONE

    def test_detect_all(self) -> None:
        """测试执行所有集合运算。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002", "A003"}
        biobank_ids: Set[str] = {"A001", "B001", "B002"}
        summary = detector.detect_all(lis_ids, biobank_ids)

        assert summary.total_lis_specimens == 3
        assert summary.total_biobank_specimens == 3
        assert summary.intersection_count == 1
        assert summary.lis_only_count == 2
        assert summary.biobank_only_count == 2
        assert summary.union_count == 5
        assert len(summary.results) == 4

    def test_detect_all_empty(self) -> None:
        """测试空集合检测。"""
        detector = SetDetector()
        lis_ids: Set[str] = set()
        biobank_ids: Set[str] = set()
        summary = detector.detect_all(lis_ids, biobank_ids)

        assert summary.total_lis_specimens == 0
        assert summary.total_biobank_specimens == 0
        assert summary.intersection_count == 0
        assert summary.lis_only_count == 0
        assert summary.biobank_only_count == 0
        assert summary.union_count == 0

    def test_detect_anomalies(self) -> None:
        """测试检测异常标本。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"A001", "B001"}
        biobank_only, lis_only = detector.detect_anomalies(lis_ids, biobank_ids)

        assert biobank_only.operation_type == SetOperationType.BIOBANK_ONLY
        assert biobank_only.count == 1
        assert biobank_only.risk_level == RiskLevel.HIGH

        assert lis_only.operation_type == SetOperationType.LIS_ONLY
        assert lis_only.count == 1
        assert lis_only.risk_level == RiskLevel.MEDIUM

    def test_get_statistics(self) -> None:
        """测试获取统计信息。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002", "A003"}
        biobank_ids: Set[str] = {"A001", "B001"}
        stats = detector.get_statistics(lis_ids, biobank_ids)

        assert stats["lis_total"] == 3
        assert stats["biobank_total"] == 2
        assert stats["intersection"] == 1
        assert stats["lis_only"] == 2
        assert stats["biobank_only"] == 1
        assert stats["union"] == 4

    def test_get_statistics_ratios(self) -> None:
        """测试获取统计信息比例。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"A001"}
        stats = detector.get_statistics(lis_ids, biobank_ids)

        assert stats["intersection_ratio"] == 0.5
        assert stats["lis_only_ratio"] == 0.5
        assert stats["biobank_only_ratio"] == 0.0

    def test_find_duplicate_ids(self) -> None:
        """测试查找重复编号。"""
        detector = SetDetector()
        ids = ["A001", "A002", "A001", "A003", "A002"]
        duplicates = detector.find_duplicate_ids(ids)

        assert len(duplicates) == 2
        assert "A001" in duplicates
        assert "A002" in duplicates

    def test_find_duplicate_ids_no_duplicates(self) -> None:
        """测试无重复编号。"""
        detector = SetDetector()
        ids = ["A001", "A002", "A003"]
        duplicates = detector.find_duplicate_ids(ids)

        assert len(duplicates) == 0

    def test_compare_with_tolerance_pass(self) -> None:
        """测试带容差比较（通过）。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002", "A003"}
        biobank_ids: Set[str] = {"A001", "A002", "A003"}
        result = detector.compare_with_tolerance(lis_ids, biobank_ids, tolerance=0.1)

        assert result["is_acceptable"] is True
        assert result["tolerance"] == 0.1

    def test_compare_with_tolerance_fail(self) -> None:
        """测试带容差比较（失败）。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"B001", "B002"}
        result = detector.compare_with_tolerance(lis_ids, biobank_ids, tolerance=0.1)

        assert result["is_acceptable"] is False

    def test_batch_detect_small(self) -> None:
        """测试批量检测（小数据集）。"""
        detector = SetDetector(batch_size=100)
        lis_ids: Set[str] = {"A001", "A002"}
        biobank_ids: Set[str] = {"A001", "B001"}
        summary = detector.batch_detect(lis_ids, biobank_ids)

        assert summary.intersection_count == 1
        assert summary.lis_only_count == 1
        assert summary.biobank_only_count == 1


class TestSetDetectorPandas:
    """测试集合运算检测器 Pandas 功能。"""

    def test_compute_intersection_with_pandas(self) -> None:
        """测试使用 Pandas 计算交集。"""
        detector = SetDetector()
        lis_df = pd.DataFrame({"specimen_id": ["A001", "A002", "A003"]})
        biobank_df = pd.DataFrame({"specimen_id": ["A001", "A002", "B001"]})
        result = detector.compute_intersection_with_pandas(lis_df, biobank_df)

        assert result.operation_type == SetOperationType.INTERSECTION
        assert result.count == 2
        assert "A001" in result.specimen_ids
        assert "A002" in result.specimen_ids

    def test_compute_intersection_with_pandas_empty(self) -> None:
        """测试使用 Pandas 计算空交集。"""
        detector = SetDetector()
        lis_df = pd.DataFrame({"specimen_id": []})
        biobank_df = pd.DataFrame({"specimen_id": []})
        result = detector.compute_intersection_with_pandas(lis_df, biobank_df)

        assert result.count == 0

    def test_compute_biobank_only_with_pandas(self) -> None:
        """测试使用 Pandas 计算生物库独有。"""
        detector = SetDetector()
        lis_df = pd.DataFrame({"specimen_id": ["A001", "A002"]})
        biobank_df = pd.DataFrame({"specimen_id": ["A001", "B001", "B002"]})
        result = detector.compute_biobank_only_with_pandas(lis_df, biobank_df)

        assert result.operation_type == SetOperationType.BIOBANK_ONLY
        assert result.count == 2
        assert "B001" in result.specimen_ids
        assert "B002" in result.specimen_ids

    def test_detect_all_with_pandas(self) -> None:
        """测试使用 Pandas 执行所有检测。"""
        detector = SetDetector()
        lis_df = pd.DataFrame({"specimen_id": ["A001", "A002", "A003"]})
        biobank_df = pd.DataFrame({"specimen_id": ["A001", "B001"]})
        summary = detector.detect_all_with_pandas(lis_df, biobank_df)

        assert summary.total_lis_specimens == 3
        assert summary.total_biobank_specimens == 2
        assert summary.intersection_count == 1
        assert summary.lis_only_count == 2
        assert summary.biobank_only_count == 1

    def test_detect_all_with_pandas_large(self) -> None:
        """测试使用 Pandas 处理大数据集。"""
        detector = SetDetector()
        # 创建大数据集
        lis_ids = [f"L{i:05d}" for i in range(1000)]
        biobank_ids = [f"B{i:05d}" for i in range(1000)]
        # 添加一些交集
        lis_ids[:100] = [f"S{i:05d}" for i in range(100)]
        biobank_ids[:100] = [f"S{i:05d}" for i in range(100)]

        lis_df = pd.DataFrame({"specimen_id": lis_ids})
        biobank_df = pd.DataFrame({"specimen_id": biobank_ids})
        summary = detector.detect_all_with_pandas(lis_df, biobank_df)

        assert summary.intersection_count == 100
        assert summary.lis_only_count == 900
        assert summary.biobank_only_count == 900


class TestSetDetectorIntegration:
    """测试集合运算检测器集成功能。"""

    def test_full_workflow(self) -> None:
        """测试完整工作流。"""
        detector = SetDetector()

        # 模拟 LIS 和生物库标本编号
        lis_ids: Set[str] = {
            "LIS-001",
            "LIS-002",
            "LIS-003",
            "LIS-004",
            "LIS-005",
        }
        biobank_ids: Set[str] = {
            "BIO-001",  # 来源不明
            "BIO-002",  # 来源不明
            "LIS-002",  # LIS 标本在生物库中
            "LIS-003",  # LIS 标本在生物库中
        }

        # 执行完整检测
        summary = detector.detect_all(lis_ids, biobank_ids)

        # 验证结果
        assert summary.total_lis_specimens == 5
        assert summary.total_biobank_specimens == 4
        assert summary.intersection_count == 2  # LIS-002, LIS-003
        assert summary.lis_only_count == 3  # LIS-001, LIS-004, LIS-005
        assert summary.biobank_only_count == 2  # BIO-001, BIO-002
        assert summary.high_risk_count == 2  # 生物库独有为高风险
        assert summary.medium_risk_count == 3  # LIS 独有为中风险

    def test_real_world_scenario(self) -> None:
        """测试真实场景。"""
        detector = SetDetector()

        # 模拟真实场景：
        # - LIS 有 100 个标本，其中 20 个进入生物库
        # - 生物库有 30 个标本，其中 10 个来源不明
        lis_ids: Set[str] = {f"L{i:03d}" for i in range(100)}
        # 20 个 LIS 标本进入生物库
        biobank_ids: Set[str] = {f"L{i:03d}" for i in range(20)}
        # 10 个来源不明的标本
        biobank_ids.update({f"X{i:03d}" for i in range(10)})

        summary = detector.detect_all(lis_ids, biobank_ids)

        assert summary.total_lis_specimens == 100
        assert summary.total_biobank_specimens == 30
        assert summary.intersection_count == 20
        assert summary.lis_only_count == 80
        assert summary.biobank_only_count == 10
        assert summary.high_risk_count == 10

        # 验证统计信息
        stats = detector.get_statistics(lis_ids, biobank_ids)
        assert stats["intersection_ratio"] == 0.2
        assert stats["biobank_only_ratio"] == 10 / 30

    def test_empty_lis(self) -> None:
        """测试 LIS 为空的情况。"""
        detector = SetDetector()
        lis_ids: Set[str] = set()
        biobank_ids: Set[str] = {"B001", "B002"}

        summary = detector.detect_all(lis_ids, biobank_ids)

        assert summary.total_lis_specimens == 0
        assert summary.total_biobank_specimens == 2
        assert summary.intersection_count == 0
        assert summary.lis_only_count == 0
        assert summary.biobank_only_count == 2
        assert summary.high_risk_count == 2

    def test_empty_biobank(self) -> None:
        """测试生物库为空的情况。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"L001", "L002"}
        biobank_ids: Set[str] = set()

        summary = detector.detect_all(lis_ids, biobank_ids)

        assert summary.total_lis_specimens == 2
        assert summary.total_biobank_specimens == 0
        assert summary.intersection_count == 0
        assert summary.lis_only_count == 2
        assert summary.biobank_only_count == 0
        assert summary.medium_risk_count == 2

    def test_identical_sets(self) -> None:
        """测试完全相同的集合。"""
        detector = SetDetector()
        ids: Set[str] = {"A001", "A002", "A003"}
        summary = detector.detect_all(ids, ids)

        assert summary.intersection_count == 3
        assert summary.lis_only_count == 0
        assert summary.biobank_only_count == 0
        assert summary.high_risk_count == 0
        assert summary.medium_risk_count == 0


class TestSetDetectorEdgeCases:
    """测试集合运算检测器边界情况。"""

    def test_single_element(self) -> None:
        """测试单个元素。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001"}
        biobank_ids: Set[str] = {"A001"}

        summary = detector.detect_all(lis_ids, biobank_ids)
        assert summary.intersection_count == 1

    def test_single_element_different(self) -> None:
        """测试单个不同元素。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001"}
        biobank_ids: Set[str] = {"B001"}

        summary = detector.detect_all(lis_ids, biobank_ids)
        assert summary.intersection_count == 0
        assert summary.lis_only_count == 1
        assert summary.biobank_only_count == 1

    def test_large_intersection_ratio(self) -> None:
        """测试大交集比例。"""
        detector = SetDetector()
        lis_ids: Set[str] = {f"A{i:03d}" for i in range(100)}
        biobank_ids: Set[str] = {f"A{i:03d}" for i in range(95)}

        summary = detector.detect_all(lis_ids, biobank_ids)
        assert summary.intersection_count == 95
        assert summary.lis_only_count == 5
        assert summary.biobank_only_count == 0

    def test_large_biobank_only_ratio(self) -> None:
        """测试大生物库独有比例。"""
        detector = SetDetector()
        lis_ids: Set[str] = {f"A{i:03d}" for i in range(10)}
        biobank_ids: Set[str] = {f"B{i:03d}" for i in range(100)}

        summary = detector.detect_all(lis_ids, biobank_ids)
        assert summary.intersection_count == 0
        assert summary.lis_only_count == 10
        assert summary.biobank_only_count == 100
        assert summary.high_risk_count == 100

    def test_tolerance_boundary(self) -> None:
        """测试容差边界。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A001", "A002", "A003", "A004", "A005"}
        biobank_ids: Set[str] = {"A001", "A002", "A003", "A004", "A005"}

        # 完全匹配，容差为 0
        result = detector.compare_with_tolerance(lis_ids, biobank_ids, tolerance=0.0)
        assert result["is_acceptable"] is True

        # 添加一个差异
        biobank_ids.add("B001")
        result = detector.compare_with_tolerance(lis_ids, biobank_ids, tolerance=0.1)
        # biobank_only_ratio = 1/6 ≈ 0.167 > 0.1
        assert result["is_acceptable"] is False

    def test_unicode_ids(self) -> None:
        """测试 Unicode 编号。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"标本001", "标本002"}
        biobank_ids: Set[str] = {"标本001", "样本001"}

        summary = detector.detect_all(lis_ids, biobank_ids)
        assert summary.intersection_count == 1
        assert "标本001" in summary.results[0].specimen_ids

    def test_special_characters(self) -> None:
        """测试特殊字符编号。"""
        detector = SetDetector()
        lis_ids: Set[str] = {"A-001", "A_002", "A.003"}
        biobank_ids: Set[str] = {"A-001", "B_001"}

        summary = detector.detect_all(lis_ids, biobank_ids)
        assert summary.intersection_count == 1
        assert "A-001" in summary.results[0].specimen_ids