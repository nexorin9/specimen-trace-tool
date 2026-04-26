# -*- coding: utf-8 -*-
"""状态检测规则定义。

定义用于检测标本状态一致性的规则。
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional

from ..models.specimen import BiobankSpecimen, LISSpecimen, SpecimenStatus


class StatusRuleType(str, Enum):
    """状态规则类型枚举。"""

    DESTROYED_IN_BIOBANK = "destroyed_in_biobank"  # LIS 已销毁标本在生物库中仍有记录
    STATUS_CONFLICT = "status_conflict"  # 生物库标本状态与 LIS 标本状态矛盾


class StatusRuleResult:
    """状态规则检测结果。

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
        rule_type: StatusRuleType,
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
class StatusRule:
    """状态规则基类。

    定义状态检测规则的基本结构。

    Attributes:
        rule_name: 规则名称
        rule_type: 规则类型
        description: 规则描述
        severity: 严重程度
        enabled: 是否启用
    """

    rule_name: str
    rule_type: StatusRuleType
    description: str
    severity: str = "medium"
    enabled: bool = True

    def check(self, *args, **kwargs) -> StatusRuleResult:
        """执行规则检测。

        Returns:
            检测结果
        """
        raise NotImplementedError("子类必须实现 check 方法")


def check_destroyed_specimen_in_biobank(
    lis_specimen: LISSpecimen,
    biobank_specimen: Optional[BiobankSpecimen],
) -> StatusRuleResult:
    """规则4：检测 LIS 已销毁标本是否仍在生物库中有记录。

    如果 LIS 标本已标记为销毁，但在生物库中仍有入库记录，
    说明存在「销毁标本被私存」的合规风险。

    Args:
        lis_specimen: LIS 标本
        biobank_specimen: 生物库标本（如果存在）

    Returns:
        检测结果
    """
    specimen_id = lis_specimen.specimen_id
    is_destroyed = lis_specimen.is_destroyed()

    if is_destroyed and biobank_specimen is not None:
        return StatusRuleResult(
            rule_type=StatusRuleType.DESTROYED_IN_BIOBANK,
            specimen_id=specimen_id,
            is_compliant=False,
            severity="high",
            description=(
                f"LIS 标本 {specimen_id} 已销毁，但在生物库中仍有记录，"
                f"可能存在销毁标本被私存的风险"
            ),
            details={
                "lis_status": lis_specimen.status.value,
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
            },
        )

    return StatusRuleResult(
        rule_type=StatusRuleType.DESTROYED_IN_BIOBANK,
        specimen_id=specimen_id,
        is_compliant=True,
        severity="low",
        description=f"LIS 标本 {specimen_id} 状态正常",
        details={
            "lis_status": lis_specimen.status.value,
            "is_destroyed": is_destroyed,
            "in_biobank": biobank_specimen is not None,
        },
    )


def check_status_conflict(
    lis_specimen: LISSpecimen,
    biobank_specimen: BiobankSpecimen,
) -> StatusRuleResult:
    """规则5：检测生物库标本状态与 LIS 标本状态是否矛盾。

    检测状态矛盾情况：
    - LIS 已销毁，生物库仍在库
    - LIS 未检验，生物库已出库使用
    - LIS 已检验，生物库状态异常

    Args:
        lis_specimen: LIS 标本
        biobank_specimen: 生物库标本

    Returns:
        检测结果
    """
    specimen_id = lis_specimen.specimen_id
    lis_status = lis_specimen.status
    biobank_status = biobank_specimen.status

    conflict_type = None
    conflict_description = None

    # 检测状态矛盾
    if lis_status == SpecimenStatus.DESTROYED:
        if biobank_status == SpecimenStatus.STORED:
            conflict_type = "destroyed_but_stored"
            conflict_description = f"LIS 标本 {specimen_id} 已销毁，但生物库显示仍在库中"
        elif biobank_status == SpecimenStatus.WITHDRAWN:
            conflict_type = "destroyed_but_withdrawn"
            conflict_description = f"LIS 标本 {specimen_id} 已销毁，但生物库显示已出库"

    elif lis_status == SpecimenStatus.COLLECTED:
        if biobank_status in (SpecimenStatus.WITHDRAWN, SpecimenStatus.CONSUMED):
            conflict_type = "collected_but_used"
            conflict_description = f"LIS 标本 {specimen_id} 仅采集未检验，但生物库显示已使用"

    elif lis_status == SpecimenStatus.TESTED:
        if biobank_status == SpecimenStatus.STORED:
            # 这种情况可能是正常的：检验后剩余标本入库
            pass
        elif biobank_status == SpecimenStatus.CONSUMED:
            # 检验后标本被科研使用，需要检查是否有合规流程
            if not biobank_specimen.consent_form_signed:
                conflict_type = "tested_but_used_without_consent"
                conflict_description = (
                    f"LIS 标本 {specimen_id} 已检验，生物库显示已使用，" f"但未签署知情同意书"
                )

    if conflict_type:
        return StatusRuleResult(
            rule_type=StatusRuleType.STATUS_CONFLICT,
            specimen_id=specimen_id,
            is_compliant=False,
            severity="high",
            description=conflict_description,
            details={
                "conflict_type": conflict_type,
                "lis_status": lis_status.value,
                "biobank_status": biobank_status.value,
                "lis_destroy_time": (
                    lis_specimen.destroy_time.isoformat() if lis_specimen.destroy_time else None
                ),
                "biobank_storage_time": (
                    biobank_specimen.storage_time.isoformat()
                    if biobank_specimen.storage_time
                    else None
                ),
                "biobank_withdraw_time": (
                    biobank_specimen.withdraw_time.isoformat()
                    if biobank_specimen.withdraw_time
                    else None
                ),
                "consent_form_signed": biobank_specimen.consent_form_signed,
                "related_project": biobank_specimen.related_project,
            },
        )

    return StatusRuleResult(
        rule_type=StatusRuleType.STATUS_CONFLICT,
        specimen_id=specimen_id,
        is_compliant=True,
        severity="low",
        description=f"标本 {specimen_id} 状态一致",
        details={
            "lis_status": lis_status.value,
            "biobank_status": biobank_status.value,
        },
    )


class DestroyedInBiobankRule(StatusRule):
    """LIS 已销毁标本在生物库中存在检测规则。"""

    def __init__(self):
        super().__init__(
            rule_name="destroyed_specimen_in_biobank",
            rule_type=StatusRuleType.DESTROYED_IN_BIOBANK,
            description="检测 LIS 已销毁标本是否仍在生物库中有记录",
            severity="high",
        )

    def check(
        self,
        lis_specimen: LISSpecimen,
        biobank_specimen: Optional[BiobankSpecimen],
    ) -> StatusRuleResult:
        """执行检测。

        Args:
            lis_specimen: LIS 标本
            biobank_specimen: 生物库标本（如果存在）

        Returns:
            检测结果
        """
        return check_destroyed_specimen_in_biobank(lis_specimen, biobank_specimen)


class StatusConflictRule(StatusRule):
    """状态矛盾检测规则。"""

    def __init__(self):
        super().__init__(
            rule_name="status_conflict",
            rule_type=StatusRuleType.STATUS_CONFLICT,
            description="检测生物库标本状态与 LIS 标本状态是否矛盾",
            severity="high",
        )

    def check(
        self,
        lis_specimen: LISSpecimen,
        biobank_specimen: BiobankSpecimen,
    ) -> StatusRuleResult:
        """执行检测。

        Args:
            lis_specimen: LIS 标本
            biobank_specimen: 生物库标本

        Returns:
            检测结果
        """
        return check_status_conflict(lis_specimen, biobank_specimen)
