# -*- coding: utf-8 -*-
"""集合运算检测器。

实现基于集合运算的存在性检测，用于快速发现 LIS 标本集合与生物库标本集合之间的差异。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd


class SetOperationType(str, Enum):
    """集合运算类型枚举。"""

    INTERSECTION = "intersection"  # 交集：两系统共有标本
    LIS_ONLY = "lis_only"  # LIS 独有标本
    BIOBANK_ONLY = "biobank_only"  # 生物库独有标本
    UNION = "union"  # 并集：所有标本


class RiskLevel(str, Enum):
    """风险等级枚举。"""

    HIGH = "high"  # 高风险：可能存在合规问题
    MEDIUM = "medium"  # 中风险：需要进一步核查
    LOW = "low"  # 低风险：正常情况
    NONE = "none"  # 无风险


@dataclass
class SetOperationResult:
    """集合运算结果。

    Attributes:
        operation_type: 运算类型
        specimen_ids: 标本编号集合
        count: 标本数量
        risk_level: 风险等级
        description: 结果描述
        details: 详细信息
        detected_time: 检测时间
    """

    operation_type: SetOperationType
    specimen_ids: Set[str] = field(default_factory=set)
    count: int = 0
    risk_level: RiskLevel = RiskLevel.NONE
    description: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    detected_time: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        """初始化后处理，自动计算数量。"""
        self.count = len(self.specimen_ids)

    def to_dict(self) -> Dict[str, Any]:
        """将结果转换为字典。

        Returns:
            包含结果信息的字典
        """
        return {
            "operation_type": self.operation_type.value,
            "specimen_ids": list(self.specimen_ids),
            "count": self.count,
            "risk_level": self.risk_level.value,
            "description": self.description,
            "details": self.details,
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }

    def get_sample_ids(self, limit: int = 10) -> List[str]:
        """获取样本编号列表（用于展示）。

        Args:
            limit: 最大返回数量

        Returns:
            样本编号列表
        """
        return list(self.specimen_ids)[:limit]


@dataclass
class SetDetectionSummary:
    """集合检测汇总结果。

    Attributes:
        total_lis_specimens: LIS 标本总数
        total_biobank_specimens: 生物库标本总数
        intersection_count: 交集数量
        lis_only_count: LIS 独有数量
        biobank_only_count: 生物库独有数量
        union_count: 并集数量
        high_risk_count: 高风险标本数量
        medium_risk_count: 中风险标本数量
        results: 各集合运算结果
        detected_time: 检测时间
    """

    total_lis_specimens: int = 0
    total_biobank_specimens: int = 0
    intersection_count: int = 0
    lis_only_count: int = 0
    biobank_only_count: int = 0
    union_count: int = 0
    high_risk_count: int = 0
    medium_risk_count: int = 0
    results: List[SetOperationResult] = field(default_factory=list)
    detected_time: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """将汇总结果转换为字典。

        Returns:
            包含汇总信息的字典
        """
        return {
            "total_lis_specimens": self.total_lis_specimens,
            "total_biobank_specimens": self.total_biobank_specimens,
            "intersection_count": self.intersection_count,
            "lis_only_count": self.lis_only_count,
            "biobank_only_count": self.biobank_only_count,
            "union_count": self.union_count,
            "high_risk_count": self.high_risk_count,
            "medium_risk_count": self.medium_risk_count,
            "results": [r.to_dict() for r in self.results],
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }

    def add_result(self, result: SetOperationResult) -> None:
        """添加集合运算结果。

        Args:
            result: 集合运算结果
        """
        self.results.append(result)

        # 更新统计
        if result.operation_type == SetOperationType.INTERSECTION:
            self.intersection_count = result.count
        elif result.operation_type == SetOperationType.LIS_ONLY:
            self.lis_only_count = result.count
            if result.risk_level == RiskLevel.MEDIUM:
                self.medium_risk_count += result.count
        elif result.operation_type == SetOperationType.BIOBANK_ONLY:
            self.biobank_only_count = result.count
            if result.risk_level == RiskLevel.HIGH:
                self.high_risk_count += result.count
        elif result.operation_type == SetOperationType.UNION:
            self.union_count = result.count


class SetDetector:
    """集合运算检测器。

    使用集合运算快速检测 LIS 标本集合与生物库标本集合之间的差异，
    发现「检验标本被带入科研库」或「科研标本来源不明」等合规风险。

    Attributes:
        use_pandas: 是否使用 Pandas 进行大数据集优化
        batch_size: 批处理大小（用于大数据集）
    """

    def __init__(
        self,
        use_pandas: bool = True,
        batch_size: int = 10000,
    ):
        """初始化集合运算检测器。

        Args:
            use_pandas: 是否使用 Pandas 进行大数据集优化
            batch_size: 批处理大小
        """
        self.use_pandas = use_pandas
        self.batch_size = batch_size

    def compute_intersection(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> SetOperationResult:
        """计算 LIS 标本集合与生物库标本集合的交集。

        交集表示两系统共有的标本，这些标本可能存在合规风险：
        - LIS 标本出现在生物库中，说明可能被用于科研用途
        - 需要进一步核查是否有知情同意和伦理审批

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            交集运算结果
        """
        intersection = lis_ids & biobank_ids

        # 交集标本存在合规风险，需要进一步核查
        risk_level = RiskLevel.MEDIUM if intersection else RiskLevel.NONE

        description = (
            f"发现 {len(intersection)} 个标本同时存在于 LIS 和生物库中"
            if intersection
            else "未发现两系统共有的标本"
        )

        return SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
            specimen_ids=intersection,
            risk_level=risk_level,
            description=description,
            details={
                "lis_total": len(lis_ids),
                "biobank_total": len(biobank_ids),
                "intersection_ratio": (len(intersection) / len(lis_ids) if lis_ids else 0),
            },
        )

    def compute_lis_only(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> SetOperationResult:
        """计算 LIS 独有标本集合。

        LIS 独有标本表示仅在检验系统中存在的标本，这些标本：
        - 正常情况：仅用于临床检验，未进入科研库
        - 需确认是否已按规定销毁

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            LIS 独有标本运算结果
        """
        lis_only = lis_ids - biobank_ids

        # LIS 独有标本为中风险，需要确认销毁状态
        risk_level = RiskLevel.MEDIUM if lis_only else RiskLevel.NONE

        description = (
            f"发现 {len(lis_only)} 个标本仅存在于 LIS 中（未进入生物库）"
            if lis_only
            else "所有 LIS 标本都在生物库中有对应记录"
        )

        return SetOperationResult(
            operation_type=SetOperationType.LIS_ONLY,
            specimen_ids=lis_only,
            risk_level=risk_level,
            description=description,
            details={
                "lis_total": len(lis_ids),
                "lis_only_ratio": (len(lis_only) / len(lis_ids) if lis_ids else 0),
            },
        )

    def compute_biobank_only(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> SetOperationResult:
        """计算生物库独有标本集合。

        生物库独有标本表示仅在生物库中存在的标本，这些标本：
        - 高风险：来源不明，可能存在合规问题
        - 需要核查标本来源和知情同意情况

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            生物库独有标本运算结果
        """
        biobank_only = biobank_ids - lis_ids

        # 生物库独有标本为高风险，来源不明
        risk_level = RiskLevel.HIGH if biobank_only else RiskLevel.NONE

        description = (
            f"发现 {len(biobank_only)} 个标本仅存在于生物库中（来源不明，需核查）"
            if biobank_only
            else "所有生物库标本在 LIS 中都有对应记录"
        )

        return SetOperationResult(
            operation_type=SetOperationType.BIOBANK_ONLY,
            specimen_ids=biobank_only,
            risk_level=risk_level,
            description=description,
            details={
                "biobank_total": len(biobank_ids),
                "biobank_only_ratio": (len(biobank_only) / len(biobank_ids) if biobank_ids else 0),
            },
        )

    def compute_union(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> SetOperationResult:
        """计算 LIS 标本集合与生物库标本集合的并集。

        并集表示所有标本的总集合。

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            并集运算结果
        """
        union = lis_ids | biobank_ids

        return SetOperationResult(
            operation_type=SetOperationType.UNION,
            specimen_ids=union,
            risk_level=RiskLevel.NONE,
            description=f"共发现 {len(union)} 个标本记录",
            details={
                "lis_total": len(lis_ids),
                "biobank_total": len(biobank_ids),
                "union_total": len(union),
            },
        )

    def detect_all(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> SetDetectionSummary:
        """执行所有集合运算检测。

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            集合检测汇总结果
        """
        summary = SetDetectionSummary(
            total_lis_specimens=len(lis_ids),
            total_biobank_specimens=len(biobank_ids),
            detected_time=datetime.now(),
        )

        # 计算各集合运算
        intersection_result = self.compute_intersection(lis_ids, biobank_ids)
        summary.add_result(intersection_result)

        lis_only_result = self.compute_lis_only(lis_ids, biobank_ids)
        summary.add_result(lis_only_result)

        biobank_only_result = self.compute_biobank_only(lis_ids, biobank_ids)
        summary.add_result(biobank_only_result)

        union_result = self.compute_union(lis_ids, biobank_ids)
        summary.add_result(union_result)

        return summary

    def detect_anomalies(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> Tuple[SetOperationResult, SetOperationResult]:
        """检测异常标本（高风险和中风险）。

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            (生物库独有标本结果, LIS 独有标本结果)
        """
        biobank_only_result = self.compute_biobank_only(lis_ids, biobank_ids)
        lis_only_result = self.compute_lis_only(lis_ids, biobank_ids)

        return biobank_only_result, lis_only_result

    def compute_intersection_with_pandas(
        self,
        lis_df: pd.DataFrame,
        biobank_df: pd.DataFrame,
        id_column: str = "specimen_id",
    ) -> SetOperationResult:
        """使用 Pandas 计算交集（大数据集优化）。

        Args:
            lis_df: LIS 标本 DataFrame
            biobank_df: 生物库标本 DataFrame
            id_column: 标本编号列名

        Returns:
            交集运算结果
        """
        # 使用 Pandas 的 merge 操作计算交集
        intersection_df = pd.merge(
            lis_df[[id_column]],
            biobank_df[[id_column]],
            on=id_column,
            how="inner",
        )

        intersection_ids = set(intersection_df[id_column].tolist())

        lis_ids = set(lis_df[id_column].tolist())
        biobank_ids = set(biobank_df[id_column].tolist())

        risk_level = RiskLevel.MEDIUM if intersection_ids else RiskLevel.NONE

        description = (
            f"发现 {len(intersection_ids)} 个标本同时存在于 LIS 和生物库中"
            if intersection_ids
            else "未发现两系统共有的标本"
        )

        return SetOperationResult(
            operation_type=SetOperationType.INTERSECTION,
            specimen_ids=intersection_ids,
            risk_level=risk_level,
            description=description,
            details={
                "lis_total": len(lis_ids),
                "biobank_total": len(biobank_ids),
                "intersection_ratio": (len(intersection_ids) / len(lis_ids) if lis_ids else 0),
            },
        )

    def compute_biobank_only_with_pandas(
        self,
        lis_df: pd.DataFrame,
        biobank_df: pd.DataFrame,
        id_column: str = "specimen_id",
    ) -> SetOperationResult:
        """使用 Pandas 计算生物库独有标本（大数据集优化）。

        Args:
            lis_df: LIS 标本 DataFrame
            biobank_df: 生物库标本 DataFrame
            id_column: 标本编号列名

        Returns:
            生物库独有标本运算结果
        """
        # 使用 Pandas 的 merge 操作计算差集
        biobank_only_df = pd.merge(
            biobank_df[[id_column]],
            lis_df[[id_column]],
            on=id_column,
            how="left",
            indicator=True,
        )
        biobank_only_df = biobank_only_df[biobank_only_df["_merge"] == "left_only"]

        biobank_only_ids = set(biobank_only_df[id_column].tolist())

        lis_ids = set(lis_df[id_column].tolist())
        biobank_ids = set(biobank_df[id_column].tolist())

        risk_level = RiskLevel.HIGH if biobank_only_ids else RiskLevel.NONE

        description = (
            f"发现 {len(biobank_only_ids)} 个标本仅存在于生物库中（来源不明，需核查）"
            if biobank_only_ids
            else "所有生物库标本在 LIS 中都有对应记录"
        )

        return SetOperationResult(
            operation_type=SetOperationType.BIOBANK_ONLY,
            specimen_ids=biobank_only_ids,
            risk_level=risk_level,
            description=description,
            details={
                "biobank_total": len(biobank_ids),
                "biobank_only_ratio": (
                    len(biobank_only_ids) / len(biobank_ids) if biobank_ids else 0
                ),
            },
        )

    def detect_all_with_pandas(
        self,
        lis_df: pd.DataFrame,
        biobank_df: pd.DataFrame,
        id_column: str = "specimen_id",
    ) -> SetDetectionSummary:
        """使用 Pandas 执行所有集合运算检测（大数据集优化）。

        Args:
            lis_df: LIS 标本 DataFrame
            biobank_df: 生物库标本 DataFrame
            id_column: 标本编号列名

        Returns:
            集合检测汇总结果
        """
        lis_ids = set(lis_df[id_column].tolist())
        biobank_ids = set(biobank_df[id_column].tolist())

        summary = SetDetectionSummary(
            total_lis_specimens=len(lis_ids),
            total_biobank_specimens=len(biobank_ids),
            detected_time=datetime.now(),
        )

        # 使用 Pandas 计算交集
        intersection_result = self.compute_intersection_with_pandas(lis_df, biobank_df, id_column)
        summary.add_result(intersection_result)

        # 使用 Pandas 计算生物库独有
        biobank_only_result = self.compute_biobank_only_with_pandas(lis_df, biobank_df, id_column)
        summary.add_result(biobank_only_result)

        # 计算 LIS 独有（使用集合运算）
        lis_only_ids = lis_ids - biobank_ids
        lis_only_result = SetOperationResult(
            operation_type=SetOperationType.LIS_ONLY,
            specimen_ids=lis_only_ids,
            risk_level=RiskLevel.MEDIUM if lis_only_ids else RiskLevel.NONE,
            description=(
                f"发现 {len(lis_only_ids)} 个标本仅存在于 LIS 中"
                if lis_only_ids
                else "所有 LIS 标本都在生物库中有对应记录"
            ),
            details={
                "lis_total": len(lis_ids),
                "lis_only_ratio": (len(lis_only_ids) / len(lis_ids) if lis_ids else 0),
            },
        )
        summary.add_result(lis_only_result)

        # 计算并集
        union_ids = lis_ids | biobank_ids
        union_result = SetOperationResult(
            operation_type=SetOperationType.UNION,
            specimen_ids=union_ids,
            risk_level=RiskLevel.NONE,
            description=f"共发现 {len(union_ids)} 个标本记录",
            details={
                "lis_total": len(lis_ids),
                "biobank_total": len(biobank_ids),
            },
        )
        summary.add_result(union_result)

        return summary

    def get_statistics(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> Dict[str, Any]:
        """获取集合统计信息。

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            统计信息字典
        """
        intersection = lis_ids & biobank_ids
        lis_only = lis_ids - biobank_ids
        biobank_only = biobank_ids - lis_ids
        union = lis_ids | biobank_ids

        return {
            "lis_total": len(lis_ids),
            "biobank_total": len(biobank_ids),
            "intersection": len(intersection),
            "lis_only": len(lis_only),
            "biobank_only": len(biobank_only),
            "union": len(union),
            "intersection_ratio": (len(intersection) / len(lis_ids) if lis_ids else 0),
            "lis_only_ratio": (len(lis_only) / len(lis_ids) if lis_ids else 0),
            "biobank_only_ratio": (len(biobank_only) / len(biobank_ids) if biobank_ids else 0),
            "overlap_ratio": (len(intersection) / len(union) if union else 0),
        }

    def batch_detect(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> SetDetectionSummary:
        """批量检测（用于大数据集）。

        将大数据集分批处理，避免内存溢出。

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            集合检测汇总结果
        """
        # 对于大数据集，使用分批处理
        if len(lis_ids) > self.batch_size or len(biobank_ids) > self.batch_size:
            # 转换为 DataFrame 进行优化处理
            lis_df = pd.DataFrame({"specimen_id": list(lis_ids)})
            biobank_df = pd.DataFrame({"specimen_id": list(biobank_ids)})
            return self.detect_all_with_pandas(lis_df, biobank_df)

        # 小数据集直接使用集合运算
        return self.detect_all(lis_ids, biobank_ids)

    def find_duplicate_ids(
        self,
        specimen_ids: List[str],
    ) -> Set[str]:
        """查找重复的标本编号。

        Args:
            specimen_ids: 标本编号列表

        Returns:
            重复的标本编号集合
        """
        seen: Set[str] = set()
        duplicates: Set[str] = set()

        for id_ in specimen_ids:
            if id_ in seen:
                duplicates.add(id_)
            else:
                seen.add(id_)

        return duplicates

    def compare_with_tolerance(
        self,
        lis_ids: Set[str],
        biobank_ids: Set[str],
        tolerance: float = 0.0,
    ) -> Dict[str, Any]:
        """带容差的集合比较。

        允许一定比例的差异，用于评估整体一致性。

        Args:
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合
            tolerance: 容差比例（0.0-1.0）

        Returns:
            比较结果字典
        """
        stats = self.get_statistics(lis_ids, biobank_ids)

        # 计算差异比例
        biobank_only_ratio = stats["biobank_only_ratio"]
        lis_only_ratio = stats["lis_only_ratio"]

        # 判断是否在容差范围内
        is_acceptable = biobank_only_ratio <= tolerance and lis_only_ratio <= tolerance

        return {
            "is_acceptable": is_acceptable,
            "tolerance": tolerance,
            "biobank_only_ratio": biobank_only_ratio,
            "lis_only_ratio": lis_only_ratio,
            "statistics": stats,
            "assessment": (
                "数据一致性在容差范围内"
                if is_acceptable
                else f"数据一致性超出容差范围（生物库独有 {biobank_only_ratio:.2%}，LIS 独有 {lis_only_ratio:.2%}）"
            ),
        }
