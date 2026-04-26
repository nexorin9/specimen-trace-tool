# -*- coding: utf-8 -*-
"""时间序检测规则定义。

定义用于检测标本时间序一致性的规则。
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from ..models.specimen import BiobankSpecimen, LISSpecimen


class TimeRuleType(str, Enum):
    """时间规则类型枚举。"""

    STORAGE_BEFORE_COLLECTION = "storage_before_collection"  # 入库时间早于采样时间
    WITHDRAW_BEFORE_STORAGE = "withdraw_before_storage"  # 出库时间早于入库时间


class TimeRuleResult:
    """时间规则检测结果。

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
        rule_type: TimeRuleType,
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
class TimeRule:
    """时间规则基类。

    定义时间检测规则的基本结构。

    Attributes:
        rule_name: 规则名称
        rule_type: 规则类型
        description: 规则描述
        severity: 严重程度
        enabled: 是否启用
    """

    rule_name: str
    rule_type: TimeRuleType
    description: str
    severity: str = "medium"
    enabled: bool = True

    def check(self, *args: Any, **kwargs: Any) -> TimeRuleResult:
        """执行规则检测。

        Returns:
            检测结果
        """
        raise NotImplementedError("子类必须实现 check 方法")


def check_storage_before_collection(
    biobank_specimen: BiobankSpecimen,
    lis_specimen: Optional[LISSpecimen],
) -> TimeRuleResult:
    """规则6：检测入库时间是否早于 LIS 采样时间。

    如果生物库标本的入库时间早于 LIS 中的采样时间，
    说明存在时间悖论，数据可能存在问题。

    Args:
        biobank_specimen: 生物库标本
        lis_specimen: LIS 标本（如果存在）

    Returns:
        检测结果
    """
    specimen_id = biobank_specimen.specimen_id
    storage_time = biobank_specimen.storage_time
    collection_time = None

    if lis_specimen:
        collection_time = lis_specimen.collection_time

    # 如果没有入库时间，无法检测
    if storage_time is None:
        return TimeRuleResult(
            rule_type=TimeRuleType.STORAGE_BEFORE_COLLECTION,
            specimen_id=specimen_id,
            is_compliant=True,
            severity="low",
            description=f"生物库标本 {specimen_id} 无入库时间记录，无法检测",
            details={
                "storage_time": None,
                "collection_time": (collection_time.isoformat() if collection_time else None),
            },
        )

    # 如果没有 LIS 标本，无法检测采样时间
    if lis_specimen is None or collection_time is None:
        return TimeRuleResult(
            rule_type=TimeRuleType.STORAGE_BEFORE_COLLECTION,
            specimen_id=specimen_id,
            is_compliant=True,
            severity="medium",
            description=(
                f"生物库标本 {specimen_id} 在 LIS 中无记录或无采样时间，" f"无法检测时间序"
            ),
            details={
                "storage_time": storage_time.isoformat(),
                "collection_time": None,
                "lis_exists": lis_specimen is not None,
            },
        )

    # 检测时间序
    if storage_time < collection_time:
        time_diff = collection_time - storage_time
        return TimeRuleResult(
            rule_type=TimeRuleType.STORAGE_BEFORE_COLLECTION,
            specimen_id=specimen_id,
            is_compliant=False,
            severity="high",
            description=(
                f"生物库标本 {specimen_id} 入库时间早于 LIS 采样时间，"
                f"存在时间悖论（入库早于采样 {time_diff}）"
            ),
            details={
                "storage_time": storage_time.isoformat(),
                "collection_time": collection_time.isoformat(),
                "time_difference_seconds": time_diff.total_seconds(),
                "lis_status": lis_specimen.status.value,
                "biobank_status": biobank_specimen.status.value,
            },
        )

    return TimeRuleResult(
        rule_type=TimeRuleType.STORAGE_BEFORE_COLLECTION,
        specimen_id=specimen_id,
        is_compliant=True,
        severity="low",
        description=f"生物库标本 {specimen_id} 入库时间正常（晚于采样时间）",
        details={
            "storage_time": storage_time.isoformat(),
            "collection_time": collection_time.isoformat(),
            "lis_status": lis_specimen.status.value,
            "biobank_status": biobank_specimen.status.value,
        },
    )


def check_withdraw_before_storage(
    biobank_specimen: BiobankSpecimen,
) -> TimeRuleResult:
    """规则7：检测出库时间是否早于入库时间。

    如果生物库标本的出库时间早于入库时间，
    说明存在时间悖论，数据可能存在问题。

    Args:
        biobank_specimen: 生物库标本

    Returns:
        检测结果
    """
    specimen_id = biobank_specimen.specimen_id
    storage_time = biobank_specimen.storage_time
    withdraw_time = biobank_specimen.withdraw_time

    # 如果没有出库时间，无需检测
    if withdraw_time is None:
        return TimeRuleResult(
            rule_type=TimeRuleType.WITHDRAW_BEFORE_STORAGE,
            specimen_id=specimen_id,
            is_compliant=True,
            severity="low",
            description=f"生物库标本 {specimen_id} 无出库记录，状态正常",
            details={
                "storage_time": (storage_time.isoformat() if storage_time else None),
                "withdraw_time": None,
                "status": biobank_specimen.status.value,
            },
        )

    # 如果没有入库时间但有出库时间，异常
    if storage_time is None:
        return TimeRuleResult(
            rule_type=TimeRuleType.WITHDRAW_BEFORE_STORAGE,
            specimen_id=specimen_id,
            is_compliant=False,
            severity="high",
            description=(f"生物库标本 {specimen_id} 有出库记录但无入库记录，" f"数据不完整"),
            details={
                "storage_time": None,
                "withdraw_time": withdraw_time.isoformat(),
                "status": biobank_specimen.status.value,
                "withdraw_reason": biobank_specimen.withdraw_reason,
            },
        )

    # 检测时间序
    if withdraw_time < storage_time:
        time_diff = storage_time - withdraw_time
        return TimeRuleResult(
            rule_type=TimeRuleType.WITHDRAW_BEFORE_STORAGE,
            specimen_id=specimen_id,
            is_compliant=False,
            severity="high",
            description=(
                f"生物库标本 {specimen_id} 出库时间早于入库时间，"
                f"存在时间悖论（出库早于入库 {time_diff}）"
            ),
            details={
                "storage_time": storage_time.isoformat(),
                "withdraw_time": withdraw_time.isoformat(),
                "time_difference_seconds": time_diff.total_seconds(),
                "status": biobank_specimen.status.value,
                "withdraw_reason": biobank_specimen.withdraw_reason,
            },
        )

    return TimeRuleResult(
        rule_type=TimeRuleType.WITHDRAW_BEFORE_STORAGE,
        specimen_id=specimen_id,
        is_compliant=True,
        severity="low",
        description=f"生物库标本 {specimen_id} 出库时间正常（晚于入库时间）",
        details={
            "storage_time": storage_time.isoformat(),
            "withdraw_time": withdraw_time.isoformat(),
            "status": biobank_specimen.status.value,
            "withdraw_reason": biobank_specimen.withdraw_reason,
        },
    )


class StorageBeforeCollectionRule(TimeRule):
    """入库时间早于采样时间检测规则。"""

    def __init__(self) -> None:
        super().__init__(
            rule_name="storage_before_collection",
            rule_type=TimeRuleType.STORAGE_BEFORE_COLLECTION,
            description="检测入库时间是否早于 LIS 采样时间",
            severity="high",
        )

    def check(
        self,
        biobank_specimen: BiobankSpecimen,
        lis_specimen: Optional[LISSpecimen],
    ) -> TimeRuleResult:
        """执行检测。

        Args:
            biobank_specimen: 生物库标本
            lis_specimen: LIS 标本（如果存在）

        Returns:
            检测结果
        """
        return check_storage_before_collection(biobank_specimen, lis_specimen)


class WithdrawBeforeStorageRule(TimeRule):
    """出库时间早于入库时间检测规则。"""

    def __init__(self):
        super().__init__(
            rule_name="withdraw_before_storage",
            rule_type=TimeRuleType.WITHDRAW_BEFORE_STORAGE,
            description="检测出库时间是否早于入库时间",
            severity="high",
        )

    def check(self, biobank_specimen: BiobankSpecimen) -> TimeRuleResult:
        """执行检测。

        Args:
            biobank_specimen: 生物库标本

        Returns:
            检测结果
        """
        return check_withdraw_before_storage(biobank_specimen)
