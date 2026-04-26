# -*- coding: utf-8 -*-
"""标本编码对齐模块测试。"""

import pytest
from datetime import datetime

from src.models import BiobankSpecimen, LISSpecimen, SpecimenStatus, SpecimenType
from src.processors.aligner import (
    AlignmentMapping,
    AlignmentResult,
    AlignmentStats,
    SpecimenAligner,
)


class TestAlignmentResult:
    """AlignmentResult 测试类。"""

    def test_init(self):
        """测试初始化。"""
        result = AlignmentResult(
            specimen_id="SPC001",
            source_system="LIS",
            aligned_id="SPC001",
        )
        assert result.specimen_id == "SPC001"
        assert result.source_system == "LIS"
        assert result.aligned_id == "SPC001"
        assert result.matched_systems == []
        assert result.match_confidence == 0.0
        assert result.alignment_method == "none"
        assert result.is_aligned is False
        assert result.conflicts == []

    def test_to_dict(self):
        """测试转换为字典。"""
        result = AlignmentResult(
            specimen_id="SPC001",
            source_system="LIS",
            aligned_id="SPC001",
            matched_systems=["Biobank"],
            match_confidence=0.95,
            alignment_method="prefix_core",
            is_aligned=True,
            conflicts=[],
        )
        result_dict = result.to_dict()
        assert result_dict["specimen_id"] == "SPC001"
        assert result_dict["source_system"] == "LIS"
        assert result_dict["matched_systems"] == ["Biobank"]
        assert result_dict["match_confidence"] == 0.95
        assert result_dict["is_aligned"] is True


class TestAlignmentStats:
    """AlignmentStats 测试类。"""

    def test_init(self):
        """测试初始化。"""
        stats = AlignmentStats()
        assert stats.total_specimens == 0
        assert stats.aligned_specimens == 0
        assert stats.unaligned_specimens == 0
        assert stats.exact_matches == 0
        assert stats.prefix_matches == 0
        assert stats.fuzzy_matches == 0
        assert stats.rule_matches == 0
        assert stats.conflicts == 0

    def test_to_dict(self):
        """测试转换为字典。"""
        stats = AlignmentStats(
            total_specimens=100,
            aligned_specimens=80,
            unaligned_specimens=20,
            exact_matches=50,
            prefix_matches=20,
            fuzzy_matches=10,
            rule_matches=0,
            conflicts=5,
        )
        stats_dict = stats.to_dict()
        assert stats_dict["total_specimens"] == 100
        assert stats_dict["aligned_specimens"] == 80
        assert stats_dict["exact_matches"] == 50


class TestAlignmentMapping:
    """AlignmentMapping 测试类。"""

    def test_init(self):
        """测试初始化。"""
        mapping = AlignmentMapping(standard_id="001")
        assert mapping.standard_id == "001"
        assert mapping.system_ids == {}
        assert mapping.confidence == 1.0

    def test_to_dict(self):
        """测试转换为字典。"""
        mapping = AlignmentMapping(
            standard_id="001",
            system_ids={"LIS": "LIS-001", "Biobank": "BIO-001"},
            confidence=0.95,
        )
        mapping_dict = mapping.to_dict()
        assert mapping_dict["standard_id"] == "001"
        assert mapping_dict["system_ids"]["LIS"] == "LIS-001"
        assert mapping_dict["confidence"] == 0.95


class TestSpecimenAligner:
    """SpecimenAligner 测试类。"""

    @pytest.fixture
    def aligner(self):
        """创建对齐器实例。"""
        return SpecimenAligner()

    @pytest.fixture
    def lis_specimens(self):
        """创建 LIS 标本列表。"""
        return [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 1, 10, 0),
            ),
            LISSpecimen(
                specimen_id="LIS-002",
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.DESTROYED,
                collection_time=datetime(2024, 1, 2, 10, 0),
                destroy_time=datetime(2024, 1, 3, 10, 0),
            ),
            LISSpecimen(
                specimen_id="SPC-003",
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.TESTED,
            ),
        ]

    @pytest.fixture
    def biobank_specimens(self):
        """创建生物库标本列表。"""
        return [
            BiobankSpecimen(
                specimen_id="BIO-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 1, 12, 0),
                consent_form_signed=True,
            ),
            BiobankSpecimen(
                specimen_id="BIO-002",
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.WITHDRAWN,
                storage_time=datetime(2024, 1, 2, 12, 0),
                withdraw_time=datetime(2024, 1, 5, 10, 0),
            ),
            BiobankSpecimen(
                specimen_id="BB-003",
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.STORED,
            ),
        ]

    def test_init_default(self, aligner):
        """测试默认初始化。"""
        assert aligner.fuzzy_threshold == 0.85
        assert aligner.enable_fuzzy is True
        assert "BIO-" in aligner.prefix_rules
        assert "LIS-" in aligner.prefix_rules

    def test_init_custom(self):
        """测试自定义初始化。"""
        aligner = SpecimenAligner(
            prefix_rules={"CUSTOM-": "STD-"},
            fuzzy_threshold=0.9,
            enable_fuzzy=False,
        )
        assert aligner.fuzzy_threshold == 0.9
        assert aligner.enable_fuzzy is False
        assert aligner.prefix_rules["CUSTOM-"] == "STD-"

    def test_normalize_id_basic(self, aligner):
        """测试基本编号标准化。"""
        assert aligner.normalize_id("SPC001") == "SPC001"
        assert aligner.normalize_id("spc001") == "SPC001"
        assert aligner.normalize_id(" SPC001 ") == "SPC001"

    def test_normalize_id_with_prefix(self, aligner):
        """测试带前缀的编号标准化。"""
        # BIO- 前缀被移除
        assert aligner.normalize_id("BIO-001") == "001"
        assert aligner.normalize_id("BIO_001") == "001"
        # LIS- 前缀被移除
        assert aligner.normalize_id("LIS-002") == "002"
        assert aligner.normalize_id("LIS_002") == "002"

    def test_normalize_id_with_suffix(self, aligner):
        """测试带后缀的编号标准化。"""
        assert aligner.normalize_id("001-BIO") == "001"
        assert aligner.normalize_id("001_LIS") == "001"

    def test_normalize_id_empty(self, aligner):
        """测试空编号标准化。"""
        assert aligner.normalize_id("") == ""
        assert aligner.normalize_id(None) is None

    def test_extract_core_id(self, aligner):
        """测试提取核心编号。"""
        assert aligner.extract_core_id("BIO-001") == "001"
        assert aligner.extract_core_id("LIS-ABC123") == "ABC123"
        assert aligner.extract_core_id("SPC-2024-001") == "2024"

    def test_exact_match(self, aligner, lis_specimens, biobank_specimens):
        """测试精确匹配。"""
        # 完全相同的编号
        result = aligner.exact_match("LIS-001", lis_specimens)
        assert result is not None
        specimen, method = result
        assert specimen.specimen_id == "LIS-001"
        assert method == "exact"

    def test_exact_match_core(self, aligner, lis_specimens, biobank_specimens):
        """测试核心编号匹配。"""
        # 核心编号相同但前缀不同
        result = aligner.exact_match("BIO-001", biobank_specimens)
        assert result is not None

    def test_exact_match_not_found(self, aligner, lis_specimens):
        """测试精确匹配未找到。"""
        result = aligner.exact_match("NOTEXIST", lis_specimens)
        assert result is None

    def test_prefix_match(self, aligner, lis_specimens, biobank_specimens):
        """测试前缀匹配。"""
        # 标准化后匹配
        result = aligner.prefix_match("001", lis_specimens)
        # 应该能匹配到 LIS-001（标准化后为 001）
        assert result is not None

    def test_fuzzy_match(self, aligner, lis_specimens):
        """测试模糊匹配。"""
        # 相似但不完全相同的编号
        result = aligner.fuzzy_match("LIS-001X", lis_specimens)
        # 可能匹配到 LIS-001
        if result:
            specimen, confidence, method = result
            assert method == "fuzzy"
            assert confidence >= aligner.fuzzy_threshold

    def test_fuzzy_match_disabled(self, lis_specimens):
        """测试禁用模糊匹配。"""
        aligner = SpecimenAligner(enable_fuzzy=False)
        result = aligner.fuzzy_match("LIS-001X", lis_specimens)
        assert result is None

    def test_rule_match(self, lis_specimens):
        """测试规则匹配。"""
        custom_rules = [
            {
                "name": "remove_year",
                "pattern": r"-\d{4}-",
                "replacement": "-",
            }
        ]
        aligner = SpecimenAligner(custom_rules=custom_rules)

        # 如果有匹配规则的编号
        result = aligner.rule_match("LIS-001", lis_specimens)
        # 测试规则执行不报错
        assert result is None or result[0] is not None

    def test_align_specimen_matched(self, aligner, lis_specimens, biobank_specimens):
        """测试标本对齐成功。"""
        specimen = lis_specimens[0]  # LIS-001
        result = aligner.align_specimen(specimen, biobank_specimens, "Biobank")

        assert result.specimen_id == "LIS-001"
        assert result.source_system == "LIS"
        # LIS-001 和 BIO-001 标准化后都是 001，应该能匹配
        assert result.is_aligned is True
        assert "Biobank" in result.matched_systems

    def test_align_specimen_not_matched(self, aligner, lis_specimens, biobank_specimens):
        """测试标本对齐失败。"""
        # 创建一个在另一个系统中不存在的标本
        new_specimen = LISSpecimen(
            specimen_id="UNIQUE-999",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        result = aligner.align_specimen(new_specimen, biobank_specimens, "Biobank")

        assert result.specimen_id == "UNIQUE-999"
        assert result.is_aligned is False
        assert len(result.conflicts) > 0

    def test_align_specimens(self, aligner, lis_specimens, biobank_specimens):
        """测试批量对齐标本。"""
        results, mappings, stats = aligner.align_specimens(
            lis_specimens, biobank_specimens
        )

        # 结果数量 = LIS 数量 + 生物库数量
        assert len(results) == len(lis_specimens) + len(biobank_specimens)
        assert stats.total_specimens == len(lis_specimens) + len(biobank_specimens)

        # 检查统计
        assert stats.aligned_specimens + stats.unaligned_specimens == stats.total_specimens

    def test_align_specimens_stats(self, aligner, lis_specimens, biobank_specimens):
        """测试对齐统计。"""
        _, _, stats = aligner.align_specimens(lis_specimens, biobank_specimens)

        stats_dict = stats.to_dict()
        assert "total_specimens" in stats_dict
        assert "aligned_specimens" in stats_dict
        assert "unaligned_specimens" in stats_dict

    def test_detect_conflicts(self, aligner, lis_specimens, biobank_specimens):
        """测试检测冲突。"""
        conflicts = aligner.detect_conflicts(lis_specimens, biobank_specimens)

        assert isinstance(conflicts, list)
        # 检查冲突格式
        for conflict in conflicts:
            assert "type" in conflict
            assert "specimen_id" in conflict
            assert "description" in conflict
            assert "severity" in conflict

    def test_detect_conflicts_lis_only(self, aligner):
        """测试检测 LIS 独有标本。"""
        lis = [
            LISSpecimen(
                specimen_id="LIS-UNIQUE",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            )
        ]
        biobank = []

        conflicts = aligner.detect_conflicts(lis, biobank)
        assert len(conflicts) == 1
        assert conflicts[0]["type"] == "lis_only"

    def test_detect_conflicts_biobank_only(self, aligner):
        """测试检测生物库独有标本。"""
        lis = []
        biobank = [
            BiobankSpecimen(
                specimen_id="BIO-UNIQUE",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
            )
        ]

        conflicts = aligner.detect_conflicts(lis, biobank)
        assert len(conflicts) == 1
        assert conflicts[0]["type"] == "biobank_only"
        assert conflicts[0]["severity"] == "high"

    def test_detect_conflicts_duplicate(self, aligner):
        """测试检测重复编号。"""
        lis = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
            LISSpecimen(
                specimen_id="LIS-001",  # 重复
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.TESTED,
            ),
        ]
        biobank = []

        conflicts = aligner.detect_conflicts(lis, biobank)
        # 应该有 LIS 独有 + 重复
        duplicate_conflicts = [c for c in conflicts if c["type"] == "duplicate"]
        assert len(duplicate_conflicts) >= 1

    def test_get_alignment_summary(self, aligner, lis_specimens, biobank_specimens):
        """测试获取对齐摘要。"""
        results, _, _ = aligner.align_specimens(lis_specimens, biobank_specimens)
        summary = aligner.get_alignment_summary(results)

        assert "total" in summary
        assert "aligned" in summary
        assert "unaligned" in summary
        assert "by_method" in summary
        assert "by_system" in summary
        assert "avg_confidence" in summary

        assert summary["total"] == len(lis_specimens) + len(biobank_specimens)
        assert summary["aligned"] + summary["unaligned"] == summary["total"]

    def test_build_index(self, aligner, lis_specimens, biobank_specimens):
        """测试构建索引。"""
        aligner.build_index(lis_specimens, biobank_specimens)

        assert "LIS" in aligner._id_index
        assert "Biobank" in aligner._id_index
        assert len(aligner._id_index["LIS"]) == len(lis_specimens)
        assert len(aligner._id_index["Biobank"]) == len(biobank_specimens)

    def test_quick_lookup(self, aligner, lis_specimens, biobank_specimens):
        """测试快速查找。"""
        aligner.build_index(lis_specimens, biobank_specimens)

        # 精确查找
        result = aligner.quick_lookup("LIS-001", "LIS")
        assert result is not None
        assert result.specimen_id == "LIS-001"

        # 标准化查找
        result = aligner.quick_lookup("lis-001", "LIS")
        assert result is not None

        # 不存在的编号
        result = aligner.quick_lookup("NOTEXIST", "LIS")
        assert result is None

        # 不存在的系统
        result = aligner.quick_lookup("LIS-001", "Unknown")
        assert result is None

    def test_cross_system_alignment(self, aligner):
        """测试跨系统对齐。"""
        # LIS 和生物库使用不同前缀但相同核心编号
        lis = [
            LISSpecimen(
                specimen_id="LIS-ABC123",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            )
        ]
        biobank = [
            BiobankSpecimen(
                specimen_id="BIO-ABC123",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
            )
        ]

        results, mappings, stats = aligner.align_specimens(lis, biobank)

        # 两个标本应该能对齐（标准化后都是 ABC123）
        assert stats.aligned_specimens >= 1

    def test_alignment_with_custom_threshold(self, lis_specimens, biobank_specimens):
        """测试自定义置信度阈值。"""
        # 高阈值
        aligner_high = SpecimenAligner(fuzzy_threshold=0.99)
        results_high, _, stats_high = aligner_high.align_specimens(
            lis_specimens, biobank_specimens
        )

        # 低阈值
        aligner_low = SpecimenAligner(fuzzy_threshold=0.5)
        results_low, _, stats_low = aligner_low.align_specimens(
            lis_specimens, biobank_specimens
        )

        # 低阈值应该能匹配更多
        assert stats_low.aligned_specimens >= stats_high.aligned_specimens

    def test_alignment_empty_lists(self, aligner):
        """测试空列表对齐。"""
        results, mappings, stats = aligner.align_specimens([], [])

        assert len(results) == 0
        assert len(mappings) == 0
        assert stats.total_specimens == 0
        assert stats.aligned_specimens == 0

    def test_alignment_single_system(self, aligner, lis_specimens):
        """测试单系统对齐。"""
        results, mappings, stats = aligner.align_specimens(lis_specimens, [])

        # 所有 LIS 标本都应该无法对齐（生物库为空）
        assert stats.unaligned_specimens == len(lis_specimens)

    def test_alignment_mapping_update(self, aligner):
        """测试映射更新。"""
        lis = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            )
        ]
        biobank = [
            BiobankSpecimen(
                specimen_id="BIO-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
            )
        ]

        _, mappings, _ = aligner.align_specimens(lis, biobank)

        # 应该有一个映射
        assert len(mappings) >= 1

        # 检查映射内容
        for mapping in mappings:
            assert mapping.standard_id is not None
            assert isinstance(mapping.system_ids, dict)
