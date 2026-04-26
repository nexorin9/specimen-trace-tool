# -*- coding: utf-8 -*-
"""科研项目数据模型定义。

定义科研项目类，用于表示科研项目管理系统中的项目数据。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class ProjectStatus(str, Enum):
    """项目状态枚举。"""

    PENDING = "pending"  # 待审批
    APPROVED = "approved"  # 已批准
    ONGOING = "ongoing"  # 进行中
    COMPLETED = "completed"  # 已完成
    TERMINATED = "terminated"  # 已终止
    SUSPENDED = "suspended"  # 已暂停


@dataclass
class ResearchProject:
    """科研项目类。

    表示科研项目管理系统中的项目记录。

    Attributes:
        project_id: 项目编号（唯一标识）
        project_name: 项目名称
        project_status: 项目状态
        principal_investigator: 项目负责人
        department: 所属科室
        start_date: 项目开始日期
        end_date: 项目结束日期
        ethics_approval_id: 伦理审批编号
        specimen_list: 关联标本编号列表
        specimen_count: 标本数量
        created_time: 创建时间
        updated_time: 更新时间
        remarks: 备注
    """

    project_id: str
    project_name: str
    project_status: ProjectStatus
    principal_investigator: Optional[str] = None
    department: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    ethics_approval_id: Optional[str] = None
    specimen_list: list[str] = field(default_factory=list)
    specimen_count: int = 0
    created_time: Optional[datetime] = None
    updated_time: Optional[datetime] = None
    remarks: Optional[str] = None

    def __post_init__(self) -> None:
        """初始化后处理，验证数据有效性。"""
        if not self.project_id:
            raise ValueError("项目编号不能为空")
        if not self.project_name:
            raise ValueError("项目名称不能为空")
        # 自动计算标本数量
        if self.specimen_list:
            self.specimen_count = len(self.specimen_list)

    def add_specimen(self, specimen_id: str) -> None:
        """添加关联标本。

        Args:
            specimen_id: 标本编号
        """
        if specimen_id not in self.specimen_list:
            self.specimen_list.append(specimen_id)
            self.specimen_count = len(self.specimen_list)

    def remove_specimen(self, specimen_id: str) -> bool:
        """移除关联标本。

        Args:
            specimen_id: 标本编号

        Returns:
            如果成功移除返回 True，否则返回 False
        """
        if specimen_id in self.specimen_list:
            self.specimen_list.remove(specimen_id)
            self.specimen_count = len(self.specimen_list)
            return True
        return False

    def has_specimen(self, specimen_id: str) -> bool:
        """检查是否包含指定标本。

        Args:
            specimen_id: 标本编号

        Returns:
            如果包含该标本返回 True，否则返回 False
        """
        return specimen_id in self.specimen_list

    def is_active(self) -> bool:
        """检查项目是否处于活动状态。

        Returns:
            如果项目正在进行中返回 True，否则返回 False
        """
        return self.project_status in (
            ProjectStatus.APPROVED,
            ProjectStatus.ONGOING,
        )

    def is_expired(self) -> bool:
        """检查项目是否已过期。

        Returns:
            如果项目已超过结束日期返回 True，否则返回 False
        """
        if self.end_date is None:
            return False
        return datetime.now() > self.end_date

    def to_dict(self) -> dict:
        """将项目对象转换为字典。

        Returns:
            包含项目信息的字典
        """
        return {
            "project_id": self.project_id,
            "project_name": self.project_name,
            "project_status": self.project_status.value,
            "principal_investigator": self.principal_investigator,
            "department": self.department,
            "start_date": (self.start_date.isoformat() if self.start_date else None),
            "end_date": self.end_date.isoformat() if self.end_date else None,
            "ethics_approval_id": self.ethics_approval_id,
            "specimen_list": self.specimen_list,
            "specimen_count": self.specimen_count,
            "created_time": (self.created_time.isoformat() if self.created_time else None),
            "updated_time": (self.updated_time.isoformat() if self.updated_time else None),
            "remarks": self.remarks,
        }
