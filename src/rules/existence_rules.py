# -*- coding: utf-8 -*-
"""存在性检测规则定义。

定义用于检测标本存在性一致性的规则。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional

from ..models.project import ResearchProject
from ..models.specimen import BiobankSpecimen, LISSpecimen, SpecimenStatus


class ExistenceRuleType(str, Enum):
    """存在性规则类型枚举。"""

    LIS_IN_BIOBANK = "lis_in_biobank"  # LIS 标本在生物库中是否存在
    BIOBANK_IN_LIS = "biobank_in_lis"  # 生物库标本在 LIS 中是否存在
    PROJECT_SPECIMENS = "project_specimens"  # 科研项目关联标本是否存在


class ExistenceRuleResult:
    """存在性规则检测结果。

    Attributes:
        rule_type: 规则类型
        specimen_id: 标本编号
        is_compliant: 是否合规
        severity: 严重程度（high/medium/low）
        description: 问题描述
        details: 详细信息
        detected_time: 检测时间
    """

    def __init__(
        self,
        rule_type: ExistenceRuleType,
        specimen_id: str,
        is_compliant: bool,
        severity: str,
        description: str,
        details: Optional[dict] = None,
        detected_time: Optional[datetime] = None,
    ):
        self.rule_type = rule_type
        self.specimen_id = specimen_id
        self.is_compliant = is_compliant
        self.severity = severity
        self.description = description
        self.details = details or {}
        self.detected_time = detected_time or datetime.now()

    def to_dict(self) -> dict:
        """将结果转换为字典。

        Returns:
            包含结果信息的字典
        """
        return {
            "rule_type": self.rule_type.value,
            "specimen_id": self.specimen_id,
            "is_compliant": self.is_compliant,
            "severity": self.severity,
            "description": self.description,
            "details": self.details,
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }


@dataclass
class ExistenceRule:
    """存在性规则基类。

    定义存在性检测规则的基本结构。

    Attributes:
        rule_name: 规则名称
        rule_type: 规则类型
        description: 规则描述
        severity: 严重程度
        enabled: 是否启用
    """

    rule_name: str
    rule_type: ExistenceRuleType
    description: str
    severity: str = "medium"
    enabled: bool = True

    def check(self, *args, **kwargs) -> ExistenceRuleResult:
        """执行规则检测。

        Returns:
            检测结果
        """
        raise NotImplementedError("子类必须实现 check 方法")


def check_lis_specimen_in_biobank(
    lis_specimen: LISSpecimen,
    biobank_specimens: dict[str, BiobankSpecimen],
) -> ExistenceRuleResult:
    """规则1：检测 LIS 标本是否存在于生物库中。

    检测「检验标本被带入科研库」的合规风险。
    如果 LIS 标本在生物库中存在记录，说明该标本可能被用于科研。

    Args:
        lis_specimen: LIS 标本
        biobank_specimens: 生物库标本字典（标本编号 -> 标本对象）

    Returns:
        检测结果
    """
    specimen_id = lis_specimen.specimen_id
    exists_in_biobank = specimen_id in biobank_specimens

    if exists_in_biobank:
        biobank_specimen = biobank_specimens[specimen_id]
        return ExistenceRuleResult(
            rule_type=ExistenceRuleType.LIS_IN_BIOBANK,
            specimen_id=specimen_id,
            is_compliant=False,
            severity="high",
            description=f"LIS 标本 {specimen_id} 在生物库中存在记录，可能被用于科研用途",
            details={
                "lis_status": lis_specimen.status.value,
                "lis_collection_time": (
                    lis_specimen.collection_time.isoformat()
                    if lis_specimen.collection_time
                    else None
                ),
                "lis_destroy_time": (
                    lis_specimen.destroy_time.isoformat() if lis_specimen.destroy_time else None
                ),
                "lis_destroy_reason": lis_specimen.destroy_reason,
                "biobank_status": biobank_specimen.status.value,
                "biobank_storage_time": (
                    biobank_specimen.storage_time.isoformat()
                    if biobank_specimen.storage_time
                    else None
                ),
                "biobank_related_project": biobank_specimen.related_project,
                "consent_form_signed": biobank_specimen.consent_form_signed,
            },
        )

    return ExistenceRuleResult(
        rule_type=ExistenceRuleType.LIS_IN_BIOBANK,
        specimen_id=specimen_id,
        is_compliant=True,
        severity="low",
        description=f"LIS 标本 {specimen_id} 未在生物库中发现，状态正常",
        details={
            "lis_status": lis_specimen.status.value,
        },
    )


def check_biobank_specimen_in_lis(
    biobank_specimen: BiobankSpecimen,
    lis_specimens: dict[str, LISSpecimen],
) -> ExistenceRuleResult:
    """规则2：检测生物库标本是否存在于 LIS 中。

    检测「科研标本来源不明」的合规风险。
    如果生物库标本在 LIS 中没有对应记录，说明该标本来源可能存在问题。

    Args:
        biobank_specimen: 生物库标本
        lis_specimens: LIS 标本字典（标本编号 -> 标本对象）

    Returns:
        检测结果
    """
    specimen_id = biobank_specimen.specimen_id
    exists_in_lis = specimen_id in lis_specimens

    if not exists_in_lis:
        return ExistenceRuleResult(
            rule_type=ExistenceRuleType.BIOBANK_IN_LIS,
            specimen_id=specimen_id,
            is_compliant=False,
            severity="high",
            description=f"生物库标本 {specimen_id} 在 LIS 中无对应记录，来源不明",
            details={
                "biobank_status": biobank_specimen.status.value,
                "biobank_storage_time": (
                    biobank_specimen.storage_time.isoformat()
                    if biobank_specimen.storage_time
                    else None
                ),
                "biobank_related_project": biobank_specimen.related_project,
                "consent_form_signed": biobank_specimen.consent_form_signed,
                "ethics_approval_id": biobank_specimen.ethics_approval_id,
            },
        )

    lis_specimen = lis_specimens[specimen_id]
    return ExistenceRuleResult(
        rule_type=ExistenceRuleType.BIOBANK_IN_LIS,
        specimen_id=specimen_id,
        is_compliant=True,
        severity="low",
        description=f"生物库标本 {specimen_id} 在 LIS 中有对应记录，来源清晰",
        details={
            "lis_status": lis_specimen.status.value,
            "lis_collection_time": (
                lis_specimen.collection_time.isoformat() if lis_specimen.collection_time else None
            ),
            "biobank_status": biobank_specimen.status.value,
        },
    )


def check_project_specimens_existence(
    project: ResearchProject,
    lis_specimens: dict[str, LISSpecimen],
    biobank_specimens: dict[str, BiobankSpecimen],
) -> list[ExistenceRuleResult]:
    """规则3：检测科研项目关联的标本是否都存在。

    检测科研项目关联的标本是否在 LIS 或生物库中有对应记录。

    Args:
        project: 科研项目
        lis_specimens: LIS 标本字典
        biobank_specimens: 生物库标本字典

    Returns:
        检测结果列表
    """
    results = []

    for specimen_id in project.specimen_list:
        in_lis = specimen_id in lis_specimens
        in_biobank = specimen_id in biobank_specimens

        if not in_lis and not in_biobank:
            results.append(
                ExistenceRuleResult(
                    rule_type=ExistenceRuleType.PROJECT_SPECIMENS,
                    specimen_id=specimen_id,
                    is_compliant=False,
                    severity="high",
                    description=(
                        f"项目 {project.project_name} 关联标本 {specimen_id} "
                        f"在 LIS 和生物库中均无记录"
                    ),
                    details={
                        "project_id": project.project_id,
                        "project_name": project.project_name,
                        "project_status": project.project_status.value,
                        "principal_investigator": project.principal_investigator,
                    },
                )
            )
        else:
            results.append(
                ExistenceRuleResult(
                    rule_type=ExistenceRuleType.PROJECT_SPECIMENS,
                    specimen_id=specimen_id,
                    is_compliant=True,
                    severity="low",
                    description=(
                        f"项目 {project.project_name} 关联标本 {specimen_id} " f"存在对应记录"
                    ),
                    details={
                        "project_id": project.project_id,
                        "project_name": project.project_name,
                        "in_lis": in_lis,
                        "in_biobank": in_biobank,
                    },
                )
            )

    return results


class LISInBiobankRule(ExistenceRule):
    """LIS 标本在生物库中存在性检测规则。"""

    def __init__(self):
        super().__init__(
            rule_name="lis_specimen_in_biobank",
            rule_type=ExistenceRuleType.LIS_IN_BIOBANK,
            description="检测 LIS 标本是否存在于生物库中（检验标本被带入科研库）",
            severity="high",
        )

    def check(
        self,
        lis_specimen: LISSpecimen,
        biobank_specimens: dict[str, BiobankSpecimen],
    ) -> ExistenceRuleResult:
        """执行检测。

        Args:
            lis_specimen: LIS 标本
            biobank_specimens: 生物库标本字典

        Returns:
            检测结果
        """
        return check_lis_specimen_in_biobank(lis_specimen, biobank_specimens)


class BiobankInLISRule(ExistenceRule):
    """生物库标本在 LIS 中存在性检测规则。"""

    def __init__(self):
        super().__init__(
            rule_name="biobank_specimen_in_lis",
            rule_type=ExistenceRuleType.BIOBANK_IN_LIS,
            description="检测生物库标本是否存在于 LIS 中（科研标本来源不明）",
            severity="high",
        )

    def check(
        self,
        biobank_specimen: BiobankSpecimen,
        lis_specimens: dict[str, LISSpecimen],
    ) -> ExistenceRuleResult:
        """执行检测。

        Args:
            biobank_specimen: 生物库标本
            lis_specimens: LIS 标本字典

        Returns:
            检测结果
        """
        return check_biobank_specimen_in_lis(biobank_specimen, lis_specimens)


class ProjectSpecimensRule(ExistenceRule):
    """科研项目标本存在性检测规则。"""

    def __init__(self):
        super().__init__(
            rule_name="project_specimens_existence",
            rule_type=ExistenceRuleType.PROJECT_SPECIMENS,
            description="检测科研项目关联的标本是否都存在",
            severity="high",
        )

    def check(
        self,
        project: ResearchProject,
        lis_specimens: dict[str, LISSpecimen],
        biobank_specimens: dict[str, BiobankSpecimen],
    ) -> list[ExistenceRuleResult]:
        """执行检测。

        Args:
            project: 科研项目
            lis_specimens: LIS 标本字典
            biobank_specimens: 生物库标本字典

        Returns:
            检测结果列表
        """
        return check_project_specimens_existence(project, lis_specimens, biobank_specimens)
