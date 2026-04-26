# -*- coding: utf-8 -*-
"""标本数据模型定义。

定义标本基类及其子类，用于表示不同系统中的标本数据。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class SpecimenStatus(str, Enum):
    """标本状态枚举。"""

    # LIS 系统状态
    COLLECTED = "collected"  # 已采集
    TESTED = "tested"  # 已检验
    DESTROYED = "destroyed"  # 已销毁

    # 生物库系统状态
    STORED = "stored"  # 已入库
    WITHDRAWN = "withdrawn"  # 已出库
    CONSUMED = "consumed"  # 已使用


class SpecimenType(str, Enum):
    """标本类型枚举。"""

    BLOOD = "blood"  # 血液
    URINE = "urine"  # 尿液
    TISSUE = "tissue"  # 组织
    SERUM = "serum"  # 血清
    PLASMA = "plasma"  # 血浆
    DNA = "dna"  # DNA
    RNA = "rna"  # RNA
    OTHER = "other"  # 其他


@dataclass
class Specimen:
    """标本基类。

    所有标本类型的基类，定义标本的公共属性。

    Attributes:
        specimen_id: 标本编号（唯一标识）
        source_system: 来源系统（LIS/Biobank）
        specimen_type: 标本类型
        status: 标本状态
        collection_time: 采集时间
        process_time: 处理时间
        related_project: 关联科研项目编号
        patient_id: 患者编号（脱敏后）
        remarks: 备注
    """

    specimen_id: str
    source_system: str
    specimen_type: SpecimenType
    status: SpecimenStatus
    collection_time: Optional[datetime] = None
    process_time: Optional[datetime] = None
    related_project: Optional[str] = None
    patient_id: Optional[str] = None
    remarks: Optional[str] = None

    def __post_init__(self) -> None:
        """初始化后处理，验证数据有效性。"""
        if not self.specimen_id:
            raise ValueError("标本编号不能为空")
        if not self.source_system:
            raise ValueError("来源系统不能为空")

    def to_dict(self) -> dict:
        """将标本对象转换为字典。

        Returns:
            包含标本信息的字典
        """
        return {
            "specimen_id": self.specimen_id,
            "source_system": self.source_system,
            "specimen_type": self.specimen_type.value,
            "status": self.status.value,
            "collection_time": (self.collection_time.isoformat() if self.collection_time else None),
            "process_time": (self.process_time.isoformat() if self.process_time else None),
            "related_project": self.related_project,
            "patient_id": self.patient_id,
            "remarks": self.remarks,
        }


@dataclass
class LISSpecimen(Specimen):
    """LIS 系统标本类。

    表示 LIS（检验信息系统）中的标本记录。

    Attributes:
        test_items: 检验项目列表
        test_result: 检验结果
        destroy_time: 销毁时间
        destroy_reason: 销毁原因
    """

    source_system: str = field(default="LIS", init=False)
    test_items: Optional[list[str]] = None
    test_result: Optional[str] = None
    destroy_time: Optional[datetime] = None
    destroy_reason: Optional[str] = None

    def to_dict(self) -> dict:
        """将 LIS 标本对象转换为字典。

        Returns:
            包含 LIS 标本信息的字典
        """
        base_dict = super().to_dict()
        base_dict.update(
            {
                "test_items": self.test_items,
                "test_result": self.test_result,
                "destroy_time": (self.destroy_time.isoformat() if self.destroy_time else None),
                "destroy_reason": self.destroy_reason,
            }
        )
        return base_dict

    def is_destroyed(self) -> bool:
        """检查标本是否已销毁。

        Returns:
            如果标本已销毁返回 True，否则返回 False
        """
        return self.status == SpecimenStatus.DESTROYED or self.destroy_time is not None


@dataclass
class BiobankSpecimen(Specimen):
    """生物库标本类。

    表示生物库管理系统中的标本记录。

    Attributes:
        storage_location: 存储位置
        storage_time: 入库时间
        withdraw_time: 出库时间
        withdraw_reason: 出库原因
        consent_form_signed: 是否签署知情同意书
        ethics_approval_id: 伦理审批编号
    """

    source_system: str = field(default="Biobank", init=False)
    storage_location: Optional[str] = None
    storage_time: Optional[datetime] = None
    withdraw_time: Optional[datetime] = None
    withdraw_reason: Optional[str] = None
    consent_form_signed: bool = False
    ethics_approval_id: Optional[str] = None

    def to_dict(self) -> dict:
        """将生物库标本对象转换为字典。

        Returns:
            包含生物库标本信息的字典
        """
        base_dict = super().to_dict()
        base_dict.update(
            {
                "storage_location": self.storage_location,
                "storage_time": (self.storage_time.isoformat() if self.storage_time else None),
                "withdraw_time": (self.withdraw_time.isoformat() if self.withdraw_time else None),
                "withdraw_reason": self.withdraw_reason,
                "consent_form_signed": self.consent_form_signed,
                "ethics_approval_id": self.ethics_approval_id,
            }
        )
        return base_dict

    def is_withdrawn(self) -> bool:
        """检查标本是否已出库。

        Returns:
            如果标本已出库返回 True，否则返回 False
        """
        return (
            self.status
            in (
                SpecimenStatus.WITHDRAWN,
                SpecimenStatus.CONSUMED,
            )
            or self.withdraw_time is not None
        )

    def has_valid_consent(self) -> bool:
        """检查标本是否有有效的知情同意。

        Returns:
            如果已签署知情同意书返回 True，否则返回 False
        """
        return self.consent_form_signed
