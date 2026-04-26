# -*- coding: utf-8 -*-
"""数据清洗模块。

实现标本数据的清洗和标准化功能，包括：
- 标本编号标准化（去除空格、统一大小写）
- 缺失值处理（填充或标记缺失字段）
- 数据类型转换（确保时间戳、状态等字段类型正确）
- 数据验证（检查数据完整性）
"""

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple, Union

from ..models import (
    BiobankSpecimen,
    LISSpecimen,
    ResearchProject,
    Specimen,
    SpecimenStatus,
    SpecimenType,
)

logger = logging.getLogger(__name__)


@dataclass
class CleaningResult:
    """单个标本的清洗结果。

    Attributes:
        original_id: 原始标本编号
        cleaned_id: 清洗后的标本编号
        is_valid: 是否有效
        changes: 变更记录列表
        warnings: 警告信息列表
        errors: 错误信息列表
    """

    original_id: str
    cleaned_id: str
    is_valid: bool = True
    changes: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含清洗结果的字典
        """
        return {
            "original_id": self.original_id,
            "cleaned_id": self.cleaned_id,
            "is_valid": self.is_valid,
            "changes": self.changes,
            "warnings": self.warnings,
            "errors": self.errors,
        }


@dataclass
class CleaningStats:
    """清洗统计信息。

    Attributes:
        total_specimens: 标本总数
        valid_specimens: 有效标本数
        invalid_specimens: 无效标本数
        total_changes: 总变更数
        specimens_with_changes: 有变更的标本数
        specimens_with_warnings: 有警告的标本数
        specimens_with_errors: 有错误的标本数
    """

    total_specimens: int = 0
    valid_specimens: int = 0
    invalid_specimens: int = 0
    total_changes: int = 0
    specimens_with_changes: int = 0
    specimens_with_warnings: int = 0
    specimens_with_errors: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含统计信息的字典
        """
        return {
            "total_specimens": self.total_specimens,
            "valid_specimens": self.valid_specimens,
            "invalid_specimens": self.invalid_specimens,
            "total_changes": self.total_changes,
            "specimens_with_changes": self.specimens_with_changes,
            "specimens_with_warnings": self.specimens_with_warnings,
            "specimens_with_errors": self.specimens_with_errors,
        }


class DataCleaner:
    """数据清洗器。

    对标本数据进行清洗和标准化处理。

    Attributes:
        id_prefix_mapping: 标本编号前缀映射
        status_mapping: 状态映射（中英文）
        type_mapping: 标本类型映射
        strict_mode: 是否启用严格模式
    """

    # 标本编号前缀标准化映射
    ID_PREFIX_MAPPING = {
        "bio": "BIO",
        "lis": "LIS",
        "spc": "SPC",
        "smp": "SMP",
        "prj": "PRJ",
    }

    # 状态中英文映射
    STATUS_MAPPING = {
        # LIS 状态
        "collected": SpecimenStatus.COLLECTED,
        "已采集": SpecimenStatus.COLLECTED,
        "采集": SpecimenStatus.COLLECTED,
        "tested": SpecimenStatus.TESTED,
        "已检验": SpecimenStatus.TESTED,
        "检验": SpecimenStatus.TESTED,
        "destroyed": SpecimenStatus.DESTROYED,
        "已销毁": SpecimenStatus.DESTROYED,
        "销毁": SpecimenStatus.DESTROYED,
        # 生物库状态
        "stored": SpecimenStatus.STORED,
        "已入库": SpecimenStatus.STORED,
        "入库": SpecimenStatus.STORED,
        "withdrawn": SpecimenStatus.WITHDRAWN,
        "已出库": SpecimenStatus.WITHDRAWN,
        "出库": SpecimenStatus.WITHDRAWN,
        "consumed": SpecimenStatus.CONSUMED,
        "已使用": SpecimenStatus.CONSUMED,
        "使用": SpecimenStatus.CONSUMED,
    }

    # 标本类型中英文映射
    TYPE_MAPPING = {
        "blood": SpecimenType.BLOOD,
        "血液": SpecimenType.BLOOD,
        "全血": SpecimenType.BLOOD,
        "urine": SpecimenType.URINE,
        "尿液": SpecimenType.URINE,
        "尿": SpecimenType.URINE,
        "tissue": SpecimenType.TISSUE,
        "组织": SpecimenType.TISSUE,
        "serum": SpecimenType.SERUM,
        "血清": SpecimenType.SERUM,
        "plasma": SpecimenType.PLASMA,
        "血浆": SpecimenType.PLASMA,
        "dna": SpecimenType.DNA,
        "DNA": SpecimenType.DNA,
        "rna": SpecimenType.RNA,
        "RNA": SpecimenType.RNA,
        "other": SpecimenType.OTHER,
        "其他": SpecimenType.OTHER,
    }

    def __init__(
        self,
        id_prefix_mapping: Optional[Dict[str, str]] = None,
        status_mapping: Optional[Dict[str, SpecimenStatus]] = None,
        type_mapping: Optional[Dict[str, SpecimenType]] = None,
        strict_mode: bool = False,
    ) -> None:
        """初始化数据清洗器。

        Args:
            id_prefix_mapping: 自定义标本编号前缀映射
            status_mapping: 自定义状态映射
            type_mapping: 自定义标本类型映射
            strict_mode: 是否启用严格模式（严格模式下，无效数据会被拒绝）
        """
        self.id_prefix_mapping = {**self.ID_PREFIX_MAPPING, **(id_prefix_mapping or {})}
        self.status_mapping = {**self.STATUS_MAPPING, **(status_mapping or {})}
        self.type_mapping = {**self.TYPE_MAPPING, **(type_mapping or {})}
        self.strict_mode = strict_mode

    def clean_specimen_id(self, specimen_id: str) -> Tuple[str, List[str]]:
        """清洗标本编号。

        标准化标本编号格式：
        - 去除首尾空格
        - 去除内部多余空格
        - 统一大小写（保留数字部分）
        - 标准化前缀

        Args:
            specimen_id: 原始标本编号

        Returns:
            (清洗后的编号, 变更记录列表)
        """
        changes = []
        original = specimen_id

        if not specimen_id:
            return specimen_id, changes

        # 去除首尾空格
        cleaned = specimen_id.strip()
        if cleaned != specimen_id:
            changes.append(f"去除首尾空格: '{specimen_id}' -> '{cleaned}'")

        # 去除内部多余空格
        inner_cleaned = re.sub(r"\s+", "", cleaned)
        if inner_cleaned != cleaned:
            changes.append(f"去除内部空格: '{cleaned}' -> '{inner_cleaned}'")
            cleaned = inner_cleaned

        # 标准化前缀（如 bio- -> BIO-）
        prefix_match = re.match(r"^([a-zA-Z]+)[-_]?", cleaned)
        if prefix_match:
            prefix = prefix_match.group(1).lower()
            if prefix in self.id_prefix_mapping:
                new_prefix = self.id_prefix_mapping[prefix]
                new_id = re.sub(rf"^{prefix}[-_]?", f"{new_prefix}-", cleaned, flags=re.IGNORECASE)
                if new_id != cleaned:
                    changes.append(f"标准化前缀: '{cleaned}' -> '{new_id}'")
                    cleaned = new_id

        return cleaned, changes

    def normalize_status(
        self, status: Union[str, SpecimenStatus, None]
    ) -> Tuple[Optional[SpecimenStatus], List[str]]:
        """标准化标本状态。

        将各种状态表示转换为标准 SpecimenStatus 枚举值。

        Args:
            status: 原始状态值

        Returns:
            (标准化后的状态, 变更记录列表)
        """
        changes = []

        if status is None:
            return None, changes

        # 已经是枚举值
        if isinstance(status, SpecimenStatus):
            return status, changes

        # 字符串转换
        status_str = str(status).strip()
        normalized_str = status_str.lower()

        if status_str in self.status_mapping:
            return self.status_mapping[status_str], []
        elif normalized_str in self.status_mapping:
            result = self.status_mapping[normalized_str]
            changes.append(f"标准化状态: '{status}' -> '{result.value}'")
            return result, changes
        else:
            changes.append(f"未知状态: '{status}'")
            return None, changes

    def normalize_type(
        self, specimen_type: Union[str, SpecimenType, None]
    ) -> Tuple[Optional[SpecimenType], List[str]]:
        """标准化标本类型。

        将各种类型表示转换为标准 SpecimenType 枚举值。

        Args:
            specimen_type: 原始类型值

        Returns:
            (标准化后的类型, 变更记录列表)
        """
        changes = []

        if specimen_type is None:
            return None, changes

        # 已经是枚举值
        if isinstance(specimen_type, SpecimenType):
            return specimen_type, changes

        # 字符串转换
        type_str = str(specimen_type).strip()

        if type_str in self.type_mapping:
            return self.type_mapping[type_str], []
        elif type_str.lower() in self.type_mapping:
            result = self.type_mapping[type_str.lower()]
            changes.append(f"标准化类型: '{specimen_type}' -> '{result.value}'")
            return result, changes
        else:
            changes.append(f"未知类型: '{specimen_type}'，默认为 OTHER")
            return SpecimenType.OTHER, changes

    def parse_datetime(
        self, dt_value: Union[str, datetime, None]
    ) -> Tuple[Optional[datetime], List[str]]:
        """解析日期时间值。

        支持多种日期时间格式。

        Args:
            dt_value: 原始日期时间值

        Returns:
            (解析后的日期时间, 变更记录列表)
        """
        changes = []

        if dt_value is None:
            return None, changes

        # 已经是 datetime 对象
        if isinstance(dt_value, datetime):
            return dt_value, changes

        # 字符串解析
        dt_str = str(dt_value).strip()

        # 支持的日期时间格式
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%d",
            "%Y/%m/%d %H:%M:%S",
            "%Y/%m/%d",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y",
            "%Y年%m月%d日 %H:%M:%S",
            "%Y年%m月%d日",
        ]

        for fmt in formats:
            try:
                result = datetime.strptime(dt_str, fmt)
                if fmt != "%Y-%m-%d %H:%M:%S":
                    changes.append(f"解析日期时间: '{dt_str}' -> '{result}'")
                return result, changes
            except ValueError:
                continue

        # 尝试 ISO 格式
        try:
            result = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
            return result, changes
        except ValueError:
            pass

        changes.append(f"无法解析日期时间: '{dt_str}'")
        return None, changes

    def validate_specimen(self, specimen: Specimen) -> Tuple[bool, List[str], List[str]]:
        """验证标本数据完整性。

        检查标本数据的完整性和一致性。

        Args:
            specimen: 标本对象

        Returns:
            (是否有效, 警告列表, 错误列表)
        """
        warnings = []
        errors = []

        # 检查必填字段
        if not specimen.specimen_id:
            errors.append("标本编号为空")

        if not specimen.source_system:
            errors.append("来源系统为空")

        # 检查时间逻辑
        if specimen.collection_time and specimen.process_time:
            if specimen.process_time < specimen.collection_time:
                warnings.append(
                    f"处理时间早于采集时间: 采集 {specimen.collection_time}, "
                    f"处理 {specimen.process_time}"
                )

        # LIS 标本特有检查
        if isinstance(specimen, LISSpecimen):
            if specimen.is_destroyed() and specimen.destroy_time is None:
                warnings.append("标本已销毁但缺少销毁时间")

            if specimen.destroy_time and specimen.process_time:
                if specimen.destroy_time < specimen.process_time:
                    warnings.append("销毁时间早于处理时间")

        # 生物库标本特有检查
        if isinstance(specimen, BiobankSpecimen):
            if specimen.storage_time and specimen.collection_time:
                if specimen.storage_time < specimen.collection_time:
                    warnings.append("入库时间早于采集时间")

            if specimen.withdraw_time and specimen.storage_time:
                if specimen.withdraw_time < specimen.storage_time:
                    warnings.append("出库时间早于入库时间")

            if not specimen.consent_form_signed:
                warnings.append("未签署知情同意书")

        is_valid = len(errors) == 0
        if self.strict_mode:
            is_valid = len(warnings) == 0 and len(errors) == 0

        return is_valid, warnings, errors

    def clean_specimen(self, specimen: Specimen) -> Tuple[Specimen, CleaningResult]:
        """清洗单个标本数据。

        对标本数据进行清洗和标准化处理。

        Args:
            specimen: 原始标本对象

        Returns:
            (清洗后的标本对象, 清洗结果)
        """
        result = CleaningResult(
            original_id=specimen.specimen_id,
            cleaned_id=specimen.specimen_id,
        )

        # 清洗标本编号
        cleaned_id, id_changes = self.clean_specimen_id(specimen.specimen_id)
        result.cleaned_id = cleaned_id
        result.changes.extend(id_changes)

        # 创建清洗后的标本对象
        cleaned_specimen = self._create_cleaned_specimen(specimen, cleaned_id, result)

        # 验证数据
        is_valid, warnings, errors = self.validate_specimen(cleaned_specimen)
        result.is_valid = is_valid
        result.warnings.extend(warnings)
        result.errors.extend(errors)

        return cleaned_specimen, result

    def _create_cleaned_specimen(
        self, specimen: Specimen, cleaned_id: str, result: CleaningResult
    ) -> Specimen:
        """创建清洗后的标本对象。

        Args:
            specimen: 原始标本对象
            cleaned_id: 清洗后的编号
            result: 清洗结果（用于记录变更）

        Returns:
            清洗后的标本对象
        """
        # 标准化状态
        normalized_status, status_changes = self.normalize_status(specimen.status)
        result.changes.extend(status_changes)

        # 标准化类型
        normalized_type, type_changes = self.normalize_type(specimen.specimen_type)
        result.changes.extend(type_changes)

        # 解析时间
        collection_time, collection_changes = self.parse_datetime(specimen.collection_time)
        result.changes.extend(collection_changes)

        process_time, process_changes = self.parse_datetime(specimen.process_time)
        result.changes.extend(process_changes)

        if isinstance(specimen, LISSpecimen):
            destroy_time, destroy_changes = self.parse_datetime(specimen.destroy_time)
            result.changes.extend(destroy_changes)

            return LISSpecimen(
                specimen_id=cleaned_id,
                specimen_type=normalized_type or specimen.specimen_type,
                status=normalized_status or specimen.status,
                collection_time=collection_time,
                process_time=process_time,
                related_project=specimen.related_project,
                patient_id=specimen.patient_id,
                remarks=specimen.remarks,
                test_items=specimen.test_items,
                test_result=specimen.test_result,
                destroy_time=destroy_time,
                destroy_reason=specimen.destroy_reason,
            )

        elif isinstance(specimen, BiobankSpecimen):
            storage_time, storage_changes = self.parse_datetime(specimen.storage_time)
            result.changes.extend(storage_changes)

            withdraw_time, withdraw_changes = self.parse_datetime(specimen.withdraw_time)
            result.changes.extend(withdraw_changes)

            return BiobankSpecimen(
                specimen_id=cleaned_id,
                specimen_type=normalized_type or specimen.specimen_type,
                status=normalized_status or specimen.status,
                collection_time=collection_time,
                process_time=process_time,
                related_project=specimen.related_project,
                patient_id=specimen.patient_id,
                remarks=specimen.remarks,
                storage_location=specimen.storage_location,
                storage_time=storage_time,
                withdraw_time=withdraw_time,
                withdraw_reason=specimen.withdraw_reason,
                consent_form_signed=specimen.consent_form_signed,
                ethics_approval_id=specimen.ethics_approval_id,
            )

        else:
            return Specimen(
                specimen_id=cleaned_id,
                source_system=specimen.source_system,
                specimen_type=normalized_type or specimen.specimen_type,
                status=normalized_status or specimen.status,
                collection_time=collection_time,
                process_time=process_time,
                related_project=specimen.related_project,
                patient_id=specimen.patient_id,
                remarks=specimen.remarks,
            )

    def clean_specimens(
        self, specimens: List[Specimen]
    ) -> Tuple[List[Specimen], List[CleaningResult], CleaningStats]:
        """批量清洗标本数据。

        Args:
            specimens: 标本对象列表

        Returns:
            (清洗后的标本列表, 清洗结果列表, 清洗统计)
        """
        cleaned_specimens = []
        results = []
        stats = CleaningStats(total_specimens=len(specimens))

        for specimen in specimens:
            cleaned_specimen, result = self.clean_specimen(specimen)
            cleaned_specimens.append(cleaned_specimen)
            results.append(result)

            # 更新统计
            if result.is_valid:
                stats.valid_specimens += 1
            else:
                stats.invalid_specimens += 1

            if result.changes:
                stats.specimens_with_changes += 1
                stats.total_changes += len(result.changes)

            if result.warnings:
                stats.specimens_with_warnings += 1

            if result.errors:
                stats.specimens_with_errors += 1

        logger.info(
            f"数据清洗完成: {stats.valid_specimens}/{stats.total_specimens} 有效, "
            f"{stats.total_changes} 处变更"
        )

        return cleaned_specimens, results, stats

    def clean_project(self, project: ResearchProject) -> Tuple[ResearchProject, CleaningResult]:
        """清洗科研项目数据。

        Args:
            project: 原始科研项目对象

        Returns:
            (清洗后的项目对象, 清洗结果)
        """
        result = CleaningResult(
            original_id=project.project_id,
            cleaned_id=project.project_id,
        )

        # 清洗项目编号
        cleaned_id, id_changes = self.clean_specimen_id(project.project_id)
        result.cleaned_id = cleaned_id
        result.changes.extend(id_changes)

        # 清洗关联标本编号
        cleaned_specimen_ids = []
        for spec_id in project.specimen_list:
            cleaned_spec_id, spec_id_changes = self.clean_specimen_id(spec_id)
            cleaned_specimen_ids.append(cleaned_spec_id)
            result.changes.extend(spec_id_changes)

        # 创建清洗后的项目对象
        cleaned_project = ResearchProject(
            project_id=cleaned_id,
            project_name=project.project_name,
            project_status=project.project_status,
            principal_investigator=project.principal_investigator,
            department=project.department,
            specimen_list=cleaned_specimen_ids,
            start_date=project.start_date,
            end_date=project.end_date,
            ethics_approval_id=project.ethics_approval_id,
            remarks=project.remarks,
        )

        # 验证项目
        if not cleaned_project.project_id:
            result.errors.append("项目编号为空")
            result.is_valid = False

        if not cleaned_project.project_name:
            result.warnings.append("项目名称为空")

        return cleaned_project, result

    def clean_projects(
        self, projects: List[ResearchProject]
    ) -> Tuple[List[ResearchProject], List[CleaningResult], CleaningStats]:
        """批量清洗科研项目数据。

        Args:
            projects: 项目对象列表

        Returns:
            (清洗后的项目列表, 清洗结果列表, 清洗统计)
        """
        cleaned_projects = []
        results = []
        stats = CleaningStats(total_specimens=len(projects))

        for project in projects:
            cleaned_project, result = self.clean_project(project)
            cleaned_projects.append(cleaned_project)
            results.append(result)

            # 更新统计
            if result.is_valid:
                stats.valid_specimens += 1
            else:
                stats.invalid_specimens += 1

            if result.changes:
                stats.specimens_with_changes += 1
                stats.total_changes += len(result.changes)

            if result.warnings:
                stats.specimens_with_warnings += 1

            if result.errors:
                stats.specimens_with_errors += 1

        logger.info(
            f"项目数据清洗完成: {stats.valid_specimens}/{stats.total_specimens} 有效, "
            f"{stats.total_changes} 处变更"
        )

        return cleaned_projects, results, stats

    def get_duplicate_ids(self, specimens: List[Specimen]) -> Dict[str, int]:
        """检测重复的标本编号。

        Args:
            specimens: 标本对象列表

        Returns:
            重复编号及其出现次数的字典
        """
        id_counts: Dict[str, int] = {}

        for specimen in specimens:
            cleaned_id, _ = self.clean_specimen_id(specimen.specimen_id)
            id_counts[cleaned_id] = id_counts.get(cleaned_id, 0) + 1

        # 只返回重复的编号
        return {id_: count for id_, count in id_counts.items() if count > 1}

    def deduplicate_specimens(
        self, specimens: List[Specimen], keep: str = "first"
    ) -> Tuple[List[Specimen], List[str]]:
        """去除重复的标本记录。

        Args:
            specimens: 标本对象列表
            keep: 保留策略 ('first' 或 'last')

        Returns:
            (去重后的标本列表, 被移除的编号列表)
        """
        seen_ids: Dict[str, int] = {}
        unique_specimens = []
        removed_ids = []

        for i, specimen in enumerate(specimens):
            cleaned_id, _ = self.clean_specimen_id(specimen.specimen_id)

            if cleaned_id not in seen_ids:
                seen_ids[cleaned_id] = i
                unique_specimens.append(specimen)
            else:
                if keep == "last":
                    # 替换之前的记录
                    idx = seen_ids[cleaned_id]
                    removed_ids.append(unique_specimens[idx].specimen_id)
                    unique_specimens[idx] = specimen
                else:
                    # 保留第一个，跳过后续
                    removed_ids.append(specimen.specimen_id)

        if removed_ids:
            logger.info(f"去重完成: 移除 {len(removed_ids)} 条重复记录")

        return unique_specimens, removed_ids
