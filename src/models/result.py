# -*- coding: utf-8 -*-
"""检测结果数据模型定义。

定义检测结果的数据结构，用于表示规则检测结果和汇总报告。
"""

import csv
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional


class RuleType(str, Enum):
    """规则类型枚举。"""

    EXISTENCE = "existence"  # 存在性规则
    STATUS = "status"  # 状态规则
    TIME = "time"  # 时间规则
    CROSS_SYSTEM = "cross_system"  # 跨系统规则
    PROJECT = "project"  # 项目规则


class Severity(str, Enum):
    """严重程度枚举。"""

    CRITICAL = "critical"  # 严重：明确违规，需立即处理
    HIGH = "high"  # 高风险：可能违规，需优先核查
    MEDIUM = "medium"  # 中风险：需要核查
    LOW = "low"  # 低风险：轻微异常
    NONE = "none"  # 无异常


@dataclass
class DetectionResult:
    """检测结果类。

    表示单条规则的检测结果。

    Attributes:
        rule_name: 规则名称
        rule_type: 规则类型
        specimen_id: 标本编号
        severity: 严重程度
        description: 问题描述
        details: 详细信息
        source_systems: 来源系统列表
        recommendations: 建议处理措施
        detected_time: 检测时间
    """

    rule_name: str
    rule_type: RuleType
    specimen_id: str
    severity: Severity
    description: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    source_systems: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    detected_time: datetime = field(default_factory=datetime.now)

    def __post_init__(self) -> None:
        """初始化后处理，验证数据有效性。"""
        if not self.rule_name:
            raise ValueError("规则名称不能为空")
        if not self.specimen_id:
            raise ValueError("标本编号不能为空")

    def to_dict(self) -> Dict[str, Any]:
        """将检测结果转换为字典。

        Returns:
            包含检测结果信息的字典
        """
        return {
            "rule_name": self.rule_name,
            "rule_type": self.rule_type.value,
            "specimen_id": self.specimen_id,
            "severity": self.severity.value,
            "description": self.description,
            "details": self.details,
            "source_systems": self.source_systems,
            "recommendations": self.recommendations,
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DetectionResult":
        """从字典创建检测结果实例。

        Args:
            data: 包含检测结果的字典

        Returns:
            检测结果实例
        """
        # 解析检测时间
        detected_time = data.get("detected_time")
        if isinstance(detected_time, str):
            detected_time = datetime.fromisoformat(detected_time)
        elif detected_time is None:
            detected_time = datetime.now()

        return cls(
            rule_name=data["rule_name"],
            rule_type=RuleType(data["rule_type"]),
            specimen_id=data["specimen_id"],
            severity=Severity(data["severity"]),
            description=data.get("description", ""),
            details=data.get("details", {}),
            source_systems=data.get("source_systems", []),
            recommendations=data.get("recommendations", []),
            detected_time=detected_time,
        )

    def to_json(self) -> str:
        """将检测结果转换为 JSON 字符串。

        Returns:
            JSON 字符串
        """
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "DetectionResult":
        """从 JSON 字符串创建检测结果实例。

        Args:
            json_str: JSON 字符串

        Returns:
            检测结果实例
        """
        data = json.loads(json_str)
        return cls.from_dict(data)

    def is_critical(self) -> bool:
        """检查是否为严重问题。

        Returns:
            如果是严重问题返回 True
        """
        return self.severity == Severity.CRITICAL

    def is_high_risk(self) -> bool:
        """检查是否为高风险问题。

        Returns:
            如果是高风险问题返回 True
        """
        return self.severity in (Severity.CRITICAL, Severity.HIGH)


@dataclass
class SeverityStats:
    """严重程度统计类。

    按严重程度统计问题数量。

    Attributes:
        critical: 严重问题数量
        high: 高风险问题数量
        medium: 中风险问题数量
        low: 低风险问题数量
        none: 无异常数量
    """

    critical: int = 0
    high: int = 0
    medium: int = 0
    low: int = 0
    none: int = 0

    def to_dict(self) -> Dict[str, int]:
        """将统计信息转换为字典。

        Returns:
            包含统计信息的字典
        """
        return {
            "critical": self.critical,
            "high": self.high,
            "medium": self.medium,
            "low": self.low,
            "none": self.none,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> "SeverityStats":
        """从字典创建统计实例。

        Args:
            data: 包含统计信息的字典

        Returns:
            统计实例
        """
        return cls(
            critical=data.get("critical", 0),
            high=data.get("high", 0),
            medium=data.get("medium", 0),
            low=data.get("low", 0),
            none=data.get("none", 0),
        )

    def total_issues(self) -> int:
        """计算问题总数（不包括无异常）。

        Returns:
            问题总数
        """
        return self.critical + self.high + self.medium + self.low

    def add_severity(self, severity: Severity) -> None:
        """添加一个严重程度计数。

        Args:
            severity: 严重程度
        """
        if severity == Severity.CRITICAL:
            self.critical += 1
        elif severity == Severity.HIGH:
            self.high += 1
        elif severity == Severity.MEDIUM:
            self.medium += 1
        elif severity == Severity.LOW:
            self.low += 1
        else:
            self.none += 1


@dataclass
class RuleTypeStats:
    """规则类型统计类。

    按规则类型统计问题数量。

    Attributes:
        existence: 存在性规则问题数量
        status: 状态规则问题数量
        time: 时间规则问题数量
        cross_system: 跨系统规则问题数量
        project: 项目规则问题数量
    """

    existence: int = 0
    status: int = 0
    time: int = 0
    cross_system: int = 0
    project: int = 0

    def to_dict(self) -> Dict[str, int]:
        """将统计信息转换为字典。

        Returns:
            包含统计信息的字典
        """
        return {
            "existence": self.existence,
            "status": self.status,
            "time": self.time,
            "cross_system": self.cross_system,
            "project": self.project,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, int]) -> "RuleTypeStats":
        """从字典创建统计实例。

        Args:
            data: 包含统计信息的字典

        Returns:
            统计实例
        """
        return cls(
            existence=data.get("existence", 0),
            status=data.get("status", 0),
            time=data.get("time", 0),
            cross_system=data.get("cross_system", 0),
            project=data.get("project", 0),
        )

    def total_issues(self) -> int:
        """计算问题总数。

        Returns:
            问题总数
        """
        return self.existence + self.status + self.time + self.cross_system + self.project

    def add_rule_type(self, rule_type: RuleType) -> None:
        """添加一个规则类型计数。

        Args:
            rule_type: 规则类型
        """
        if rule_type == RuleType.EXISTENCE:
            self.existence += 1
        elif rule_type == RuleType.STATUS:
            self.status += 1
        elif rule_type == RuleType.TIME:
            self.time += 1
        elif rule_type == RuleType.CROSS_SYSTEM:
            self.cross_system += 1
        elif rule_type == RuleType.PROJECT:
            self.project += 1


@dataclass
class SummaryReport:
    """汇总报告类。

    表示检测结果的汇总报告。

    Attributes:
        total_specimens: 标本总数
        total_issues: 问题总数
        by_severity: 按严重程度统计
        by_rule_type: 按规则类型统计
        results: 检测结果列表
        detected_time: 检测时间
        execution_time_ms: 执行耗时（毫秒）
        metadata: 元数据
    """

    total_specimens: int = 0
    total_issues: int = 0
    by_severity: SeverityStats = field(default_factory=SeverityStats)
    by_rule_type: RuleTypeStats = field(default_factory=RuleTypeStats)
    results: List[DetectionResult] = field(default_factory=list)
    detected_time: datetime = field(default_factory=datetime.now)
    execution_time_ms: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """将汇总报告转换为字典。

        Returns:
            包含汇总报告信息的字典
        """
        return {
            "total_specimens": self.total_specimens,
            "total_issues": self.total_issues,
            "by_severity": self.by_severity.to_dict(),
            "by_rule_type": self.by_rule_type.to_dict(),
            "results": [r.to_dict() for r in self.results],
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
            "execution_time_ms": self.execution_time_ms,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SummaryReport":
        """从字典创建汇总报告实例。

        Args:
            data: 包含汇总报告信息的字典

        Returns:
            汇总报告实例
        """
        # 解析检测时间
        detected_time = data.get("detected_time")
        if isinstance(detected_time, str):
            detected_time = datetime.fromisoformat(detected_time)
        elif detected_time is None:
            detected_time = datetime.now()

        # 解析检测结果列表
        results = []
        for r in data.get("results", []):
            results.append(DetectionResult.from_dict(r))

        return cls(
            total_specimens=data.get("total_specimens", 0),
            total_issues=data.get("total_issues", 0),
            by_severity=SeverityStats.from_dict(data.get("by_severity", {})),
            by_rule_type=RuleTypeStats.from_dict(data.get("by_rule_type", {})),
            results=results,
            detected_time=detected_time,
            execution_time_ms=data.get("execution_time_ms", 0),
            metadata=data.get("metadata", {}),
        )

    def to_json(self) -> str:
        """将汇总报告转换为 JSON 字符串。

        Returns:
            JSON 字符串
        """
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "SummaryReport":
        """从 JSON 字符串创建汇总报告实例。

        Args:
            json_str: JSON 字符串

        Returns:
            汇总报告实例
        """
        data = json.loads(json_str)
        return cls.from_dict(data)

    def add_result(self, result: DetectionResult) -> None:
        """添加检测结果。

        Args:
            result: 检测结果
        """
        self.results.append(result)
        self.total_issues += 1
        self.by_severity.add_severity(result.severity)
        self.by_rule_type.add_rule_type(result.rule_type)

    def add_results(self, results: List[DetectionResult]) -> None:
        """批量添加检测结果。

        Args:
            results: 检测结果列表
        """
        for result in results:
            self.add_result(result)

    def get_results_by_severity(self, severity: Severity) -> List[DetectionResult]:
        """获取指定严重程度的检测结果列表。

        Args:
            severity: 严重程度

        Returns:
            检测结果列表
        """
        return [r for r in self.results if r.severity == severity]

    def get_results_by_rule_type(self, rule_type: RuleType) -> List[DetectionResult]:
        """获取指定规则类型的检测结果列表。

        Args:
            rule_type: 规则类型

        Returns:
            检测结果列表
        """
        return [r for r in self.results if r.rule_type == rule_type]

    def get_results_by_specimen(self, specimen_id: str) -> List[DetectionResult]:
        """获取指定标本的检测结果列表。

        Args:
            specimen_id: 标本编号

        Returns:
            检测结果列表
        """
        return [r for r in self.results if r.specimen_id == specimen_id]

    def has_critical_issues(self) -> bool:
        """检查是否有严重问题。

        Returns:
            如果有严重问题返回 True
        """
        return self.by_severity.critical > 0

    def has_high_risk_issues(self) -> bool:
        """检查是否有高风险问题。

        Returns:
            如果有高风险问题返回 True
        """
        return self.by_severity.critical > 0 or self.by_severity.high > 0

    def get_issue_ratio(self) -> float:
        """计算问题比例。

        Returns:
            问题比例
        """
        if self.total_specimens == 0:
            return 0.0
        return self.total_issues / self.total_specimens

    def to_csv(self, output_path: str) -> None:
        """将检测结果导出为 CSV 文件。

        Args:
            output_path: 输出文件路径
        """
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow(
                [
                    "规则名称",
                    "规则类型",
                    "标本编号",
                    "严重程度",
                    "问题描述",
                    "来源系统",
                    "建议处理措施",
                    "检测时间",
                ]
            )

            # 写入数据
            for result in self.results:
                writer.writerow(
                    [
                        result.rule_name,
                        result.rule_type.value,
                        result.specimen_id,
                        result.severity.value,
                        result.description,
                        ",".join(result.source_systems),
                        "; ".join(result.recommendations),
                        result.detected_time.isoformat() if result.detected_time else "",
                    ]
                )

    def get_summary_text(self) -> str:
        """生成摘要文本。

        Returns:
            摘要文本
        """
        lines = [
            f"标本总数: {self.total_specimens}",
            f"问题总数: {self.total_issues}",
            f"问题比例: {self.get_issue_ratio():.2%}",
            "",
            "按严重程度统计:",
            f"  严重: {self.by_severity.critical}",
            f"  高风险: {self.by_severity.high}",
            f"  中风险: {self.by_severity.medium}",
            f"  低风险: {self.by_severity.low}",
            "",
            "按规则类型统计:",
            f"  存在性规则: {self.by_rule_type.existence}",
            f"  状态规则: {self.by_rule_type.status}",
            f"  时间规则: {self.by_rule_type.time}",
            f"  跨系统规则: {self.by_rule_type.cross_system}",
            f"  项目规则: {self.by_rule_type.project}",
        ]

        if self.execution_time_ms > 0:
            lines.extend(
                [
                    "",
                    f"执行耗时: {self.execution_time_ms} ms",
                ]
            )

        return "\n".join(lines)

    def get_top_issues(self, n: int = 10) -> List[DetectionResult]:
        """获取最严重的 N 个问题。

        Args:
            n: 问题数量

        Returns:
            问题列表
        """
        severity_order = {
            Severity.CRITICAL: 0,
            Severity.HIGH: 1,
            Severity.MEDIUM: 2,
            Severity.LOW: 3,
            Severity.NONE: 4,
        }

        sorted_results = sorted(
            self.results,
            key=lambda r: (severity_order.get(r.severity, 5), r.detected_time),
        )

        return sorted_results[:n]

    def get_unique_specimen_ids(self) -> List[str]:
        """获取有问题的唯一标本编号列表。

        Returns:
            标本编号列表
        """
        return list(set(r.specimen_id for r in self.results))
