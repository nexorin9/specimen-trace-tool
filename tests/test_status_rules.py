# -*- coding: utf-8 -*-
"""状态检测规则单元测试。"""

import pytest
from datetime import datetime

from src.models.specimen import (
    BiobankSpecimen,
    LISSpecimen,
    SpecimenStatus,
    SpecimenType,
)
from src.rules.status_rules import (
    StatusRuleType,
    StatusRuleResult,
    StatusRule,
    check_destroyed_specimen_in_biobank,
    check_status_conflict,
    DestroyedInBiobankRule,
    StatusConflictRule,
)


class TestStatusRuleResult:
    """StatusRuleResult 测试。"""

    def test_init(self):
        """测试初始化。"""
        result = StatusRuleResult(
            rule_type=StatusRuleType.DESTROYED_IN_BIOBANK,
            specimen_id="SPEC001",
            is_compliant=False,
            severity="high",
            description="测试描述",
            details={"key": "value"},
        )
        assert result.rule_type == StatusRuleType.DESTROYED_IN_BIOBANK
        assert result.specimen_id == "SPEC001"
        assert result.is_compliant is False
        assert result.severity == "high"
        assert result.description == "测试描述"
        assert result.details == {"key": "value"}
        assert result.detected_time is not None

    def test_to_dict(self):
        """测试转换为字典。"""
        result = StatusRuleResult(
            rule_type=StatusRuleType.STATUS_CONFLICT,
            specimen_id="SPEC002",
            is_compliant=True,
            severity="low",
            description="合规",
        )
        d = result.to_dict()
        assert d["rule_type"] == "status_conflict"
        assert d["specimen_id"] == "SPEC002"
        assert d["is_compliant"] is True
        assert d["severity"] == "low"


class TestCheckDestroyedSpecimenInBiobank:
    """check_destroyed_specimen_in_biobank 测试。"""

    @pytest.fixture
    def destroyed_lis_specimen(self):
        """创建已销毁的 LIS 标本。"""
        return LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            destroy_time=datetime(2024, 1, 3, 10, 0),
            destroy_reason="检验完成销毁",
        )

    @pytest.fixture
    def normal_lis_specimen(self):
        """创建正常的 LIS 标本。"""
        return LISSpecimen(
            specimen_id="SPEC002",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
        )

    @pytest.fixture
    def biobank_specimen(self):
        """创建生物库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            related_project="PRJ001",
        )

    def test_destroyed_specimen_in_biobank(
        self, destroyed_lis_specimen, biobank_specimen
    ):
        """测试已销毁标本在生物库中存在。"""
        result = check_destroyed_specimen_in_biobank(
            destroyed_lis_specimen, biobank_specimen
        )

        assert result.is_compliant is False
        assert result.severity == "high"
        assert "已销毁" in result.description
        assert "在生物库中仍有记录" in result.description
        assert result.details["lis_destroy_reason"] == "检验完成销毁"

    def test_destroyed_specimen_not_in_biobank(self, destroyed_lis_specimen):
        """测试已销毁标本不在生物库中。"""
        result = check_destroyed_specimen_in_biobank(destroyed_lis_specimen, None)

        assert result.is_compliant is True
        assert result.severity == "low"
        assert "状态正常" in result.description

    def test_normal_specimen_in_biobank(self, normal_lis_specimen, biobank_specimen):
        """测试正常标本在生物库中存在（可能合规）。"""
        # 修改生物库标本编号以匹配
        biobank_specimen.specimen_id = "SPEC002"
        result = check_destroyed_specimen_in_biobank(
            normal_lis_specimen, biobank_specimen
        )

        assert result.is_compliant is True
        assert result.details["is_destroyed"] is False

    def test_normal_specimen_not_in_biobank(self, normal_lis_specimen):
        """测试正常标本不在生物库中。"""
        result = check_destroyed_specimen_in_biobank(normal_lis_specimen, None)

        assert result.is_compliant is True
        assert result.details["in_biobank"] is False


class TestCheckStatusConflict:
    """check_status_conflict 测试。"""

    @pytest.fixture
    def lis_specimen(self):
        """创建 LIS 标本。"""
        return LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
        )

    @pytest.fixture
    def destroyed_lis_specimen(self):
        """创建已销毁的 LIS 标本。"""
        return LISSpecimen(
            specimen_id="SPEC002",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            destroy_time=datetime(2024, 1, 3, 10, 0),
        )

    @pytest.fixture
    def collected_lis_specimen(self):
        """创建仅采集的 LIS 标本。"""
        return LISSpecimen(
            specimen_id="SPEC003",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.COLLECTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
        )

    @pytest.fixture
    def stored_biobank_specimen(self):
        """创建在库的生物库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            consent_form_signed=True,
        )

    @pytest.fixture
    def consumed_biobank_specimen(self):
        """创建已使用的生物库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.CONSUMED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            withdraw_time=datetime(2024, 1, 5, 10, 0),
            consent_form_signed=True,
        )

    def test_destroyed_but_stored(self, destroyed_lis_specimen, stored_biobank_specimen):
        """测试 LIS 已销毁但生物库仍在库。"""
        stored_biobank_specimen.specimen_id = "SPEC002"
        result = check_status_conflict(destroyed_lis_specimen, stored_biobank_specimen)

        assert result.is_compliant is False
        assert result.severity == "high"
        assert result.details["conflict_type"] == "destroyed_but_stored"

    def test_destroyed_but_withdrawn(
        self, destroyed_lis_specimen, consumed_biobank_specimen
    ):
        """测试 LIS 已销毁但生物库已出库。"""
        consumed_biobank_specimen.specimen_id = "SPEC002"
        consumed_biobank_specimen.status = SpecimenStatus.WITHDRAWN
        result = check_status_conflict(destroyed_lis_specimen, consumed_biobank_specimen)

        assert result.is_compliant is False
        assert result.details["conflict_type"] == "destroyed_but_withdrawn"

    def test_collected_but_used(self, collected_lis_specimen, consumed_biobank_specimen):
        """测试 LIS 仅采集但生物库已使用。"""
        consumed_biobank_specimen.specimen_id = "SPEC003"
        result = check_status_conflict(collected_lis_specimen, consumed_biobank_specimen)

        assert result.is_compliant is False
        assert result.details["conflict_type"] == "collected_but_used"

    def test_tested_but_used_without_consent(self, lis_specimen):
        """测试 LIS 已检验但生物库已使用且无知情同意。"""
        consumed_biobank = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.CONSUMED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            withdraw_time=datetime(2024, 1, 5, 10, 0),
            consent_form_signed=False,
        )
        result = check_status_conflict(lis_specimen, consumed_biobank)

        assert result.is_compliant is False
        assert result.details["conflict_type"] == "tested_but_used_without_consent"

    def test_status_consistent(self, lis_specimen, stored_biobank_specimen):
        """测试状态一致。"""
        result = check_status_conflict(lis_specimen, stored_biobank_specimen)

        assert result.is_compliant is True
        assert result.severity == "low"
        assert "状态一致" in result.description

    def test_tested_and_consumed_with_consent(self, lis_specimen, consumed_biobank_specimen):
        """测试 LIS 已检验且生物库已使用（有知情同意）。"""
        result = check_status_conflict(lis_specimen, consumed_biobank_specimen)

        # 有知情同意书，视为合规
        assert result.is_compliant is True


class TestDestroyedInBiobankRule:
    """DestroyedInBiobankRule 测试。"""

    def test_rule_init(self):
        """测试规则初始化。"""
        rule = DestroyedInBiobankRule()
        assert rule.rule_name == "destroyed_specimen_in_biobank"
        assert rule.rule_type == StatusRuleType.DESTROYED_IN_BIOBANK
        assert rule.severity == "high"

    def test_rule_check(self):
        """测试规则检测。"""
        rule = DestroyedInBiobankRule()
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            destroy_time=datetime(2024, 1, 3, 10, 0),
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
        )
        result = rule.check(lis_specimen, biobank_specimen)
        assert result.is_compliant is False


class TestStatusConflictRule:
    """StatusConflictRule 测试。"""

    def test_rule_init(self):
        """测试规则初始化。"""
        rule = StatusConflictRule()
        assert rule.rule_name == "status_conflict"
        assert rule.rule_type == StatusRuleType.STATUS_CONFLICT

    def test_rule_check(self):
        """测试规则检测。"""
        rule = StatusConflictRule()
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
        )
        result = rule.check(lis_specimen, biobank_specimen)
        assert result.is_compliant is False


class TestStatusRule:
    """StatusRule 基类测试。"""

    def test_base_rule_check_not_implemented(self):
        """测试基类 check 方法未实现。"""
        rule = StatusRule(
            rule_name="test_rule",
            rule_type=StatusRuleType.DESTROYED_IN_BIOBANK,
            description="测试规则",
        )
        with pytest.raises(NotImplementedError):
            rule.check()