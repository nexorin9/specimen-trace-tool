# -*- coding: utf-8 -*-
"""时间序检测规则单元测试。"""

import pytest
from datetime import datetime, timedelta

from src.models.specimen import (
    BiobankSpecimen,
    LISSpecimen,
    SpecimenStatus,
    SpecimenType,
)
from src.rules.time_rules import (
    TimeRuleType,
    TimeRuleResult,
    TimeRule,
    check_storage_before_collection,
    check_withdraw_before_storage,
    StorageBeforeCollectionRule,
    WithdrawBeforeStorageRule,
)


class TestTimeRuleResult:
    """TimeRuleResult 测试。"""

    def test_init(self):
        """测试初始化。"""
        result = TimeRuleResult(
            rule_type=TimeRuleType.STORAGE_BEFORE_COLLECTION,
            specimen_id="SPEC001",
            is_compliant=False,
            severity="high",
            description="测试描述",
            details={"key": "value"},
        )
        assert result.rule_type == TimeRuleType.STORAGE_BEFORE_COLLECTION
        assert result.specimen_id == "SPEC001"
        assert result.is_compliant is False
        assert result.severity == "high"
        assert result.description == "测试描述"
        assert result.details == {"key": "value"}
        assert result.detected_time is not None

    def test_to_dict(self):
        """测试转换为字典。"""
        result = TimeRuleResult(
            rule_type=TimeRuleType.WITHDRAW_BEFORE_STORAGE,
            specimen_id="SPEC002",
            is_compliant=True,
            severity="low",
            description="合规",
        )
        d = result.to_dict()
        assert d["rule_type"] == "withdraw_before_storage"
        assert d["specimen_id"] == "SPEC002"
        assert d["is_compliant"] is True
        assert d["severity"] == "low"


class TestCheckStorageBeforeCollection:
    """check_storage_before_collection 测试。"""

    @pytest.fixture
    def biobank_specimen(self):
        """创建生物库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 2, 10, 0),
        )

    @pytest.fixture
    def lis_specimen(self):
        """创建 LIS 标本。"""
        return LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
        )

    def test_storage_before_collection(self, biobank_specimen, lis_specimen):
        """测试入库时间早于采样时间。"""
        # 修改入库时间早于采样时间
        biobank_specimen.storage_time = datetime(2023, 12, 31, 10, 0)
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        assert result.is_compliant is False
        assert result.severity == "high"
        assert "入库时间早于 LIS 采样时间" in result.description
        assert "time_difference_seconds" in result.details

    def test_storage_after_collection(self, biobank_specimen, lis_specimen):
        """测试入库时间晚于采样时间（正常）。"""
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        assert result.is_compliant is True
        assert result.severity == "low"
        assert "入库时间正常" in result.description

    def test_no_storage_time(self, lis_specimen):
        """测试无入库时间。"""
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=None,
        )
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        assert result.is_compliant is True
        assert "无入库时间记录" in result.description

    def test_no_lis_specimen(self, biobank_specimen):
        """测试无 LIS 标本。"""
        result = check_storage_before_collection(biobank_specimen, None)

        assert result.is_compliant is True
        assert result.severity == "medium"
        assert "在 LIS 中无记录" in result.description

    def test_no_collection_time(self, biobank_specimen):
        """测试 LIS 标本无采样时间。"""
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=None,
        )
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        assert result.is_compliant is True
        assert result.severity == "medium"
        assert "无采样时间" in result.description

    def test_same_time(self, biobank_specimen, lis_specimen):
        """测试入库时间和采样时间相同。"""
        same_time = datetime(2024, 1, 1, 10, 0)
        biobank_specimen.storage_time = same_time
        lis_specimen.collection_time = same_time
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        # 相同时间不算早于，所以合规
        assert result.is_compliant is True


class TestCheckWithdrawBeforeStorage:
    """check_withdraw_before_storage 测试。"""

    @pytest.fixture
    def normal_biobank_specimen(self):
        """创建正常的生物库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.WITHDRAWN,
            storage_time=datetime(2024, 1, 2, 10, 0),
            withdraw_time=datetime(2024, 1, 5, 10, 0),
            withdraw_reason="科研使用",
        )

    @pytest.fixture
    def stored_specimen(self):
        """创建在库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC002",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 2, 10, 0),
        )

    def test_withdraw_before_storage(self, normal_biobank_specimen):
        """测试出库时间早于入库时间。"""
        # 修改出库时间早于入库时间
        normal_biobank_specimen.withdraw_time = datetime(2024, 1, 1, 10, 0)
        result = check_withdraw_before_storage(normal_biobank_specimen)

        assert result.is_compliant is False
        assert result.severity == "high"
        assert "出库时间早于入库时间" in result.description
        assert "time_difference_seconds" in result.details

    def test_withdraw_after_storage(self, normal_biobank_specimen):
        """测试出库时间晚于入库时间（正常）。"""
        result = check_withdraw_before_storage(normal_biobank_specimen)

        assert result.is_compliant is True
        assert result.severity == "low"
        assert "出库时间正常" in result.description

    def test_no_withdraw_time(self, stored_specimen):
        """测试无出库时间。"""
        result = check_withdraw_before_storage(stored_specimen)

        assert result.is_compliant is True
        assert "无出库记录" in result.description

    def test_withdraw_without_storage(self):
        """测试有出库时间但无入库时间。"""
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC003",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.WITHDRAWN,
            storage_time=None,
            withdraw_time=datetime(2024, 1, 5, 10, 0),
        )
        result = check_withdraw_before_storage(biobank_specimen)

        assert result.is_compliant is False
        assert result.severity == "high"
        assert "有出库记录但无入库记录" in result.description

    def test_consumed_specimen(self):
        """测试已使用标本。"""
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC004",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.CONSUMED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            withdraw_time=datetime(2024, 1, 5, 10, 0),
        )
        result = check_withdraw_before_storage(biobank_specimen)

        assert result.is_compliant is True

    def test_same_time(self):
        """测试出库时间和入库时间相同。"""
        same_time = datetime(2024, 1, 2, 10, 0)
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC005",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.WITHDRAWN,
            storage_time=same_time,
            withdraw_time=same_time,
        )
        result = check_withdraw_before_storage(biobank_specimen)

        # 相同时间不算早于，所以合规
        assert result.is_compliant is True


class TestStorageBeforeCollectionRule:
    """StorageBeforeCollectionRule 测试。"""

    def test_rule_init(self):
        """测试规则初始化。"""
        rule = StorageBeforeCollectionRule()
        assert rule.rule_name == "storage_before_collection"
        assert rule.rule_type == TimeRuleType.STORAGE_BEFORE_COLLECTION
        assert rule.severity == "high"

    def test_rule_check(self):
        """测试规则检测。"""
        rule = StorageBeforeCollectionRule()
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2023, 12, 31, 10, 0),
        )
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
        )
        result = rule.check(biobank_specimen, lis_specimen)
        assert result.is_compliant is False


class TestWithdrawBeforeStorageRule:
    """WithdrawBeforeStorageRule 测试。"""

    def test_rule_init(self):
        """测试规则初始化。"""
        rule = WithdrawBeforeStorageRule()
        assert rule.rule_name == "withdraw_before_storage"
        assert rule.rule_type == TimeRuleType.WITHDRAW_BEFORE_STORAGE
        assert rule.severity == "high"

    def test_rule_check(self):
        """测试规则检测。"""
        rule = WithdrawBeforeStorageRule()
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.WITHDRAWN,
            storage_time=datetime(2024, 1, 5, 10, 0),
            withdraw_time=datetime(2024, 1, 2, 10, 0),
        )
        result = rule.check(biobank_specimen)
        assert result.is_compliant is False


class TestTimeRule:
    """TimeRule 基类测试。"""

    def test_base_rule_check_not_implemented(self):
        """测试基类 check 方法未实现。"""
        rule = TimeRule(
            rule_name="test_rule",
            rule_type=TimeRuleType.STORAGE_BEFORE_COLLECTION,
            description="测试规则",
        )
        with pytest.raises(NotImplementedError):
            rule.check()


class TestEdgeCases:
    """边界情况测试。"""

    def test_large_time_difference(self):
        """测试大时间差。"""
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2023, 1, 1, 0, 0),
        )
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 0, 0),
        )
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        assert result.is_compliant is False
        # 时间差应该是一年左右
        time_diff = result.details["time_difference_seconds"]
        assert time_diff > 365 * 24 * 3600 * 0.9  # 约 1 年

    def test_very_close_times(self):
        """测试非常接近的时间。"""
        base_time = datetime(2024, 1, 1, 10, 0, 0)
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=base_time + timedelta(seconds=1),
        )
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=base_time,
        )
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        assert result.is_compliant is True

    def test_millisecond_precision(self):
        """测试毫秒级精度。"""
        base_time = datetime(2024, 1, 1, 10, 0, 0, 500000)  # 0.5 秒
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=base_time - timedelta(microseconds=100000),  # 早 0.1 秒
        )
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=base_time,
        )
        result = check_storage_before_collection(biobank_specimen, lis_specimen)

        assert result.is_compliant is False
        assert result.details["time_difference_seconds"] == 0.1