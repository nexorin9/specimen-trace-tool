# -*- coding: utf-8 -*-
"""存在性检测规则单元测试。"""

import pytest
from datetime import datetime

from src.models.specimen import (
    BiobankSpecimen,
    LISSpecimen,
    SpecimenStatus,
    SpecimenType,
)
from src.models.project import ResearchProject, ProjectStatus
from src.rules.existence_rules import (
    ExistenceRuleType,
    ExistenceRuleResult,
    ExistenceRule,
    check_lis_specimen_in_biobank,
    check_biobank_specimen_in_lis,
    check_project_specimens_existence,
    LISInBiobankRule,
    BiobankInLISRule,
    ProjectSpecimensRule,
)


class TestExistenceRuleResult:
    """ExistenceRuleResult 测试。"""

    def test_init(self):
        """测试初始化。"""
        result = ExistenceRuleResult(
            rule_type=ExistenceRuleType.LIS_IN_BIOBANK,
            specimen_id="SPEC001",
            is_compliant=False,
            severity="high",
            description="测试描述",
            details={"key": "value"},
        )
        assert result.rule_type == ExistenceRuleType.LIS_IN_BIOBANK
        assert result.specimen_id == "SPEC001"
        assert result.is_compliant is False
        assert result.severity == "high"
        assert result.description == "测试描述"
        assert result.details == {"key": "value"}
        assert result.detected_time is not None

    def test_to_dict(self):
        """测试转换为字典。"""
        result = ExistenceRuleResult(
            rule_type=ExistenceRuleType.BIOBANK_IN_LIS,
            specimen_id="SPEC002",
            is_compliant=True,
            severity="low",
            description="合规",
        )
        d = result.to_dict()
        assert d["rule_type"] == "biobank_in_lis"
        assert d["specimen_id"] == "SPEC002"
        assert d["is_compliant"] is True
        assert d["severity"] == "low"
        assert "detected_time" in d


class TestCheckLisSpecimenInBiobank:
    """check_lis_specimen_in_biobank 测试。"""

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
    def biobank_specimen(self):
        """创建生物库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            related_project="PRJ001",
            consent_form_signed=True,
        )

    def test_lis_specimen_in_biobank(self, lis_specimen, biobank_specimen):
        """测试 LIS 标本在生物库中存在。"""
        biobank_dict = {"SPEC001": biobank_specimen}
        result = check_lis_specimen_in_biobank(lis_specimen, biobank_dict)

        assert result.is_compliant is False
        assert result.severity == "high"
        assert "在生物库中存在记录" in result.description
        assert result.details["biobank_related_project"] == "PRJ001"

    def test_lis_specimen_not_in_biobank(self, lis_specimen):
        """测试 LIS 标本不在生物库中。"""
        result = check_lis_specimen_in_biobank(lis_specimen, {})

        assert result.is_compliant is True
        assert result.severity == "low"
        assert "未在生物库中发现" in result.description

    def test_lis_specimen_with_destroy_time(self, biobank_specimen):
        """测试 LIS 标本已销毁但在生物库中存在。"""
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            destroy_time=datetime(2024, 1, 3, 10, 0),
            destroy_reason="检验完成销毁",
        )
        biobank_dict = {"SPEC001": biobank_specimen}
        result = check_lis_specimen_in_biobank(lis_specimen, biobank_dict)

        assert result.is_compliant is False
        assert result.details["lis_destroy_time"] is not None
        assert result.details["lis_destroy_reason"] == "检验完成销毁"


class TestCheckBiobankSpecimenInLis:
    """check_biobank_specimen_in_lis 测试。"""

    @pytest.fixture
    def biobank_specimen(self):
        """创建生物库标本。"""
        return BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            related_project="PRJ001",
            consent_form_signed=True,
            ethics_approval_id="ETH001",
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

    def test_biobank_specimen_not_in_lis(self, biobank_specimen):
        """测试生物库标本不在 LIS 中。"""
        result = check_biobank_specimen_in_lis(biobank_specimen, {})

        assert result.is_compliant is False
        assert result.severity == "high"
        assert "在 LIS 中无对应记录" in result.description
        assert result.details["ethics_approval_id"] == "ETH001"

    def test_biobank_specimen_in_lis(self, biobank_specimen, lis_specimen):
        """测试生物库标本在 LIS 中存在。"""
        lis_dict = {"SPEC001": lis_specimen}
        result = check_biobank_specimen_in_lis(biobank_specimen, lis_dict)

        assert result.is_compliant is True
        assert result.severity == "low"
        assert "在 LIS 中有对应记录" in result.description

    def test_biobank_specimen_without_consent(self):
        """测试生物库标本未签署知情同意书。"""
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC002",
            specimen_type=SpecimenType.TISSUE,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 2, 10, 0),
            consent_form_signed=False,
        )
        result = check_biobank_specimen_in_lis(biobank_specimen, {})

        assert result.is_compliant is False
        assert result.details["consent_form_signed"] is False


class TestCheckProjectSpecimensExistence:
    """check_project_specimens_existence 测试。"""

    @pytest.fixture
    def project(self):
        """创建科研项目。"""
        return ResearchProject(
            project_id="PRJ001",
            project_name="测试项目",
            project_status=ProjectStatus.ONGOING,
            principal_investigator="张医生",
            specimen_list=["SPEC001", "SPEC002", "SPEC003"],
        )

    @pytest.fixture
    def lis_specimens(self):
        """创建 LIS 标本字典。"""
        return {
            "SPEC001": LISSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
            "SPEC002": LISSpecimen(
                specimen_id="SPEC002",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
        }

    @pytest.fixture
    def biobank_specimens(self):
        """创建生物库标本字典。"""
        return {
            "SPEC001": BiobankSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
            ),
        }

    def test_all_specimens_exist(self, project, lis_specimens, biobank_specimens):
        """测试所有标本都存在。"""
        # 添加 SPEC003 到 LIS
        lis_specimens["SPEC003"] = LISSpecimen(
            specimen_id="SPEC003",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        results = check_project_specimens_existence(
            project, lis_specimens, biobank_specimens
        )

        assert len(results) == 3
        assert all(r.is_compliant for r in results)

    def test_some_specimens_missing(self, project, lis_specimens, biobank_specimens):
        """测试部分标本缺失。"""
        results = check_project_specimens_existence(
            project, lis_specimens, biobank_specimens
        )

        assert len(results) == 3
        # SPEC001 和 SPEC002 存在，SPEC003 缺失
        compliant_count = sum(1 for r in results if r.is_compliant)
        non_compliant_count = sum(1 for r in results if not r.is_compliant)
        assert compliant_count == 2
        assert non_compliant_count == 1

        # 找到缺失的标本结果
        missing_result = next(r for r in results if not r.is_compliant)
        assert missing_result.specimen_id == "SPEC003"
        assert "均无记录" in missing_result.description

    def test_empty_project(self, lis_specimens, biobank_specimens):
        """测试空项目。"""
        project = ResearchProject(
            project_id="PRJ002",
            project_name="空项目",
            project_status=ProjectStatus.APPROVED,
            specimen_list=[],
        )
        results = check_project_specimens_existence(
            project, lis_specimens, biobank_specimens
        )

        assert len(results) == 0


class TestLISInBiobankRule:
    """LISInBiobankRule 测试。"""

    def test_rule_init(self):
        """测试规则初始化。"""
        rule = LISInBiobankRule()
        assert rule.rule_name == "lis_specimen_in_biobank"
        assert rule.rule_type == ExistenceRuleType.LIS_IN_BIOBANK
        assert rule.severity == "high"
        assert rule.enabled is True

    def test_rule_check(self):
        """测试规则检测。"""
        rule = LISInBiobankRule()
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
        )
        result = rule.check(lis_specimen, {"SPEC001": biobank_specimen})
        assert result.is_compliant is False


class TestBiobankInLISRule:
    """BiobankInLISRule 测试。"""

    def test_rule_init(self):
        """测试规则初始化。"""
        rule = BiobankInLISRule()
        assert rule.rule_name == "biobank_specimen_in_lis"
        assert rule.rule_type == ExistenceRuleType.BIOBANK_IN_LIS

    def test_rule_check(self):
        """测试规则检测。"""
        rule = BiobankInLISRule()
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
        )
        result = rule.check(biobank_specimen, {})
        assert result.is_compliant is False


class TestProjectSpecimensRule:
    """ProjectSpecimensRule 测试。"""

    def test_rule_init(self):
        """测试规则初始化。"""
        rule = ProjectSpecimensRule()
        assert rule.rule_name == "project_specimens_existence"
        assert rule.rule_type == ExistenceRuleType.PROJECT_SPECIMENS

    def test_rule_check(self):
        """测试规则检测。"""
        rule = ProjectSpecimensRule()
        project = ResearchProject(
            project_id="PRJ001",
            project_name="测试项目",
            project_status=ProjectStatus.ONGOING,
            specimen_list=["SPEC001"],
        )
        results = rule.check(project, {}, {})
        assert len(results) == 1
        assert results[0].is_compliant is False


class TestExistenceRule:
    """ExistenceRule 基类测试。"""

    def test_base_rule_check_not_implemented(self):
        """测试基类 check 方法未实现。"""
        rule = ExistenceRule(
            rule_name="test_rule",
            rule_type=ExistenceRuleType.LIS_IN_BIOBANK,
            description="测试规则",
        )
        with pytest.raises(NotImplementedError):
            rule.check()
