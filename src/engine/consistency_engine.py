# -*- coding: utf-8 -*-
"""一致性检测引擎。

整合集合检测、状态检测和时间检测的统一引擎，协调各检测器执行完整的标本一致性检测流程。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

from ..models.project import ResearchProject
from ..models.specimen import BiobankSpecimen, LISSpecimen
from .set_detector import (
    RiskLevel,
    SetDetectionSummary,
    SetDetector,
    SetOperationResult,
    SetOperationType,
)
from .state_detector import (
    StateDetector,
    StateMachineSummary,
    StateTransitionResult,
    TransitionSeverity,
)
from .time_detector import TimeDetectionResult, TimeDetectionSummary, TimeDetector, TimeSeverity


class ConsistencySeverity(str, Enum):
    """一致性检测严重程度枚举。"""

    CRITICAL = "critical"  # 严重：明确违规，需立即处理
    HIGH = "high"  # 高风险：可能违规，需优先核查
    MEDIUM = "medium"  # 中风险：需要核查
    LOW = "low"  # 低风险：轻微异常
    NONE = "none"  # 无异常


class DetectionPhase(str, Enum):
    """检测阶段枚举。"""

    SET_OPERATION = "set_operation"  # 集合运算阶段
    STATE_MACHINE = "state_machine"  # 状态机检测阶段
    TIME_SEQUENCE = "time_sequence"  # 时间序检测阶段
    PROJECT_VALIDATION = "project_validation"  # 项目验证阶段
    SUMMARY = "summary"  # 汇总阶段


@dataclass
class ConsistencyIssue:
    """一致性检测问题记录。

    Attributes:
        issue_id: 问题编号
        specimen_id: 标本编号
        issue_type: 问题类型
        severity: 严重程度
        phase: 检测阶段
        source_systems: 来源系统列表
        description: 问题描述
        details: 详细信息
        recommendations: 建议处理措施
        detected_time: 检测时间
    """

    issue_id: str
    specimen_id: str
    issue_type: str
    severity: ConsistencySeverity
    phase: DetectionPhase
    source_systems: List[str] = field(default_factory=list)
    description: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)
    detected_time: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """将问题记录转换为字典。

        Returns:
            包含问题信息的字典
        """
        return {
            "issue_id": self.issue_id,
            "specimen_id": self.specimen_id,
            "issue_type": self.issue_type,
            "severity": self.severity.value,
            "phase": self.phase.value,
            "source_systems": self.source_systems,
            "description": self.description,
            "details": self.details,
            "recommendations": self.recommendations,
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }


@dataclass
class ConsistencyResult:
    """一致性检测结果汇总。

    Attributes:
        total_specimens: 标本总数
        total_issues: 问题总数
        critical_count: 严重问题数量
        high_count: 高风险问题数量
        medium_count: 中风险问题数量
        low_count: 低风险问题数量
        issues: 问题列表
        set_summary: 集合检测结果
        state_summary: 状态机检测结果
        time_summary: 时间序检测结果
        project_issues: 项目相关问题列表
        detected_time: 检测时间
        execution_time_ms: 执行耗时（毫秒）
    """

    total_specimens: int = 0
    total_issues: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    issues: List[ConsistencyIssue] = field(default_factory=list)
    set_summary: Optional[SetDetectionSummary] = None
    state_summary: Optional[StateMachineSummary] = None
    time_summary: Optional[TimeDetectionSummary] = None
    project_issues: List[ConsistencyIssue] = field(default_factory=list)
    detected_time: datetime = field(default_factory=datetime.now)
    execution_time_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """将结果转换为字典。

        Returns:
            包含结果信息的字典
        """
        return {
            "total_specimens": self.total_specimens,
            "total_issues": self.total_issues,
            "critical_count": self.critical_count,
            "high_count": self.high_count,
            "medium_count": self.medium_count,
            "low_count": self.low_count,
            "issues": [i.to_dict() for i in self.issues],
            "set_summary": self.set_summary.to_dict() if self.set_summary else None,
            "state_summary": self.state_summary.to_dict() if self.state_summary else None,
            "time_summary": self.time_summary.to_dict() if self.time_summary else None,
            "project_issues": [i.to_dict() for i in self.project_issues],
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
            "execution_time_ms": self.execution_time_ms,
        }

    def add_issue(self, issue: ConsistencyIssue) -> None:
        """添加问题记录。

        Args:
            issue: 问题记录
        """
        self.issues.append(issue)
        self.total_issues += 1

        if issue.severity == ConsistencySeverity.CRITICAL:
            self.critical_count += 1
        elif issue.severity == ConsistencySeverity.HIGH:
            self.high_count += 1
        elif issue.severity == ConsistencySeverity.MEDIUM:
            self.medium_count += 1
        elif issue.severity == ConsistencySeverity.LOW:
            self.low_count += 1

    def get_issues_by_severity(
        self,
        severity: ConsistencySeverity,
    ) -> List[ConsistencyIssue]:
        """获取指定严重程度的问题列表。

        Args:
            severity: 严重程度

        Returns:
            问题列表
        """
        return [i for i in self.issues if i.severity == severity]

    def get_issues_by_specimen(
        self,
        specimen_id: str,
    ) -> List[ConsistencyIssue]:
        """获取指定标本的问题列表。

        Args:
            specimen_id: 标本编号

        Returns:
            问题列表
        """
        return [i for i in self.issues if i.specimen_id == specimen_id]

    def get_issues_by_phase(
        self,
        phase: DetectionPhase,
    ) -> List[ConsistencyIssue]:
        """获取指定检测阶段的问题列表。

        Args:
            phase: 检测阶段

        Returns:
            问题列表
        """
        return [i for i in self.issues if i.phase == phase]

    def has_critical_issues(self) -> bool:
        """检查是否有严重问题。

        Returns:
            如果有严重问题返回 True
        """
        return self.critical_count > 0

    def get_summary_report(self) -> Dict[str, Any]:
        """生成摘要报告。

        Returns:
            摘要报告字典
        """
        return {
            "overview": {
                "total_specimens": self.total_specimens,
                "total_issues": self.total_issues,
                "issue_ratio": (
                    self.total_issues / self.total_specimens if self.total_specimens > 0 else 0
                ),
                "critical_count": self.critical_count,
                "high_count": self.high_count,
                "medium_count": self.medium_count,
                "low_count": self.low_count,
            },
            "by_phase": {
                phase.value: len(self.get_issues_by_phase(phase)) for phase in DetectionPhase
            },
            "top_issues": [
                i.to_dict()
                for i in sorted(
                    self.issues,
                    key=lambda x: (
                        x.severity.value,
                        x.detected_time,
                    ),
                )[:10]
            ],
            "recommendations": self._generate_recommendations(),
        }

    def _generate_recommendations(self) -> List[str]:
        """生成处理建议。

        Returns:
            处理建议列表
        """
        recommendations = []

        if self.critical_count > 0:
            recommendations.append(f"发现 {self.critical_count} 个严重问题，需立即核查处理")

        if self.high_count > 0:
            recommendations.append(f"发现 {self.high_count} 个高风险问题，建议优先核查")

        # 根据问题类型生成具体建议
        issue_types = set(i.issue_type for i in self.issues)

        if "biobank_only" in issue_types:
            recommendations.append("生物库独有标本需核查来源、知情同意和伦理审批情况")

        if "destroyed_in_biobank" in issue_types:
            recommendations.append("已销毁标本出现在生物库中，需核查是否存在违规入库")

        if "missing_consent" in issue_types:
            recommendations.append("缺失知情同意书的标本需补充签署或从科研库中移除")

        if "time_paradox" in issue_types:
            recommendations.append("时间序异常标本需核查数据录入准确性")

        if "invalid_state_transition" in issue_types:
            recommendations.append("状态流转异常标本需核查业务流程合规性")

        if not recommendations:
            recommendations.append("标本数据一致性良好，建议定期复查")

        return recommendations


class ConsistencyEngine:
    """一致性检测引擎。

    整合集合检测、状态检测和时间检测，执行完整的标本一致性检测流程。

    Attributes:
        set_detector: 集合运算检测器
        state_detector: 状态机检测器
        time_detector: 时间序检测器
        enable_set_detection: 是否启用集合检测
        enable_state_detection: 是否启用状态检测
        enable_time_detection: 是否启用时间检测
        enable_project_validation: 是否启用项目验证
    """

    def __init__(
        self,
        enable_set_detection: bool = True,
        enable_state_detection: bool = True,
        enable_time_detection: bool = True,
        enable_project_validation: bool = True,
        max_storage_gap_days: int = 7,
        max_withdraw_gap_years: int = 10,
        use_pandas: bool = True,
    ):
        """初始化一致性检测引擎。

        Args:
            enable_set_detection: 是否启用集合检测
            enable_state_detection: 是否启用状态检测
            enable_time_detection: 是否启用时间检测
            enable_project_validation: 是否启用项目验证
            max_storage_gap_days: 入库与采集最大间隔天数
            max_withdraw_gap_years: 出库与入库最大间隔年数
            use_pandas: 是否使用 Pandas 进行大数据集优化
        """
        self.set_detector = SetDetector(use_pandas=use_pandas)
        self.state_detector = StateDetector()
        self.time_detector = TimeDetector(
            max_storage_gap_days=max_storage_gap_days,
            max_withdraw_gap_years=max_withdraw_gap_years,
        )
        self.enable_set_detection = enable_set_detection
        self.enable_state_detection = enable_state_detection
        self.enable_time_detection = enable_time_detection
        self.enable_project_validation = enable_project_validation

    def detect(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
        projects: Optional[List[ResearchProject]] = None,
    ) -> ConsistencyResult:
        """执行完整的一致性检测。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表
            projects: 科研项目列表（可选）

        Returns:
            一致性检测结果
        """
        start_time = datetime.now()
        result = ConsistencyResult()

        # 计算标本总数
        lis_ids = {s.specimen_id for s in lis_specimens}
        biobank_ids = {s.specimen_id for s in biobank_specimens}
        result.total_specimens = len(lis_ids | biobank_ids)

        # 阶段1：集合运算检测
        if self.enable_set_detection:
            self._run_set_detection(
                lis_specimens,
                biobank_specimens,
                result,
            )

        # 阶段2：状态机检测
        if self.enable_state_detection:
            self._run_state_detection(
                lis_specimens,
                biobank_specimens,
                result,
            )

        # 阶段3：时间序检测
        if self.enable_time_detection:
            self._run_time_detection(
                lis_specimens,
                biobank_specimens,
                result,
            )

        # 阶段4：项目验证
        if self.enable_project_validation and projects:
            self._run_project_validation(
                lis_specimens,
                biobank_specimens,
                projects,
                result,
            )

        # 计算执行耗时
        end_time = datetime.now()
        result.execution_time_ms = int((end_time - start_time).total_seconds() * 1000)

        return result

    def _run_set_detection(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
        result: ConsistencyResult,
    ) -> None:
        """执行集合运算检测。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表
            result: 检测结果
        """
        lis_ids = {s.specimen_id for s in lis_specimens}
        biobank_ids = {s.specimen_id for s in biobank_specimens}

        # 执行集合检测
        set_summary = self.set_detector.detect_all(lis_ids, biobank_ids)
        result.set_summary = set_summary

        # 将集合检测结果转换为问题记录
        for set_result in set_summary.results:
            if set_result.risk_level == RiskLevel.NONE:
                continue

            # 确定严重程度
            if set_result.risk_level == RiskLevel.HIGH:
                severity = ConsistencySeverity.HIGH
            elif set_result.risk_level == RiskLevel.MEDIUM:
                severity = ConsistencySeverity.MEDIUM
            else:
                severity = ConsistencySeverity.LOW

            # 为每个异常标本创建问题记录
            for specimen_id in set_result.specimen_ids:
                issue = ConsistencyIssue(
                    issue_id=f"SET-{set_result.operation_type.value}-{specimen_id}",
                    specimen_id=specimen_id,
                    issue_type=set_result.operation_type.value,
                    severity=severity,
                    phase=DetectionPhase.SET_OPERATION,
                    source_systems=self._get_source_systems(
                        specimen_id,
                        lis_ids,
                        biobank_ids,
                    ),
                    description=set_result.description,
                    details=set_result.details,
                    recommendations=self._get_set_recommendations(
                        set_result.operation_type,
                    ),
                )
                result.add_issue(issue)

    def _run_state_detection(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
        result: ConsistencyResult,
    ) -> None:
        """执行状态机检测。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表
            result: 检测结果
        """
        # 执行状态检测
        state_summary = self.state_detector.detect_all(
            lis_specimens,
            biobank_specimens,
        )
        result.state_summary = state_summary

        # 将状态检测结果转换为问题记录
        for state_result in state_summary.results:
            if state_result.is_valid():
                continue

            # 确定严重程度
            if state_result.severity == TransitionSeverity.CRITICAL:
                severity = ConsistencySeverity.CRITICAL
            elif state_result.severity == TransitionSeverity.HIGH:
                severity = ConsistencySeverity.HIGH
            elif state_result.severity == TransitionSeverity.MEDIUM:
                severity = ConsistencySeverity.MEDIUM
            else:
                severity = ConsistencySeverity.LOW

            # 确定问题类型
            issue_type = "invalid_state_transition"
            if state_result.machine_type.value == "cross_system":
                if state_result.details.get("missing_lis_record"):
                    issue_type = "missing_lis_record"
                elif state_result.details.get("consent_issue"):
                    issue_type = "missing_consent"
                elif state_result.details.get("destroyed_in_biobank"):
                    issue_type = "destroyed_in_biobank"

            issue = ConsistencyIssue(
                issue_id=f"STATE-{state_result.machine_type.value}-{state_result.specimen_id}",
                specimen_id=state_result.specimen_id,
                issue_type=issue_type,
                severity=severity,
                phase=DetectionPhase.STATE_MACHINE,
                source_systems=[state_result.source_system],
                description=state_result.description,
                details=state_result.details,
                recommendations=self._get_state_recommendations(
                    state_result.machine_type.value,
                    state_result.details,
                ),
            )
            result.add_issue(issue)

    def _run_time_detection(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
        result: ConsistencyResult,
    ) -> None:
        """执行时间序检测。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表
            result: 检测结果
        """
        # 执行时间检测
        time_summary = self.time_detector.detect_all(
            lis_specimens,
            biobank_specimens,
        )
        result.time_summary = time_summary

        # 将时间检测结果转换为问题记录
        for time_result in time_summary.results:
            if time_result.is_valid():
                continue

            # 为每个时间异常创建问题记录
            for anomaly in time_result.anomalies:
                # 确定严重程度
                if anomaly.severity == TimeSeverity.CRITICAL:
                    severity = ConsistencySeverity.CRITICAL
                elif anomaly.severity == TimeSeverity.HIGH:
                    severity = ConsistencySeverity.HIGH
                elif anomaly.severity == TimeSeverity.MEDIUM:
                    severity = ConsistencySeverity.MEDIUM
                else:
                    severity = ConsistencySeverity.LOW

                issue = ConsistencyIssue(
                    issue_id=f"TIME-{anomaly.anomaly_type.value}-{anomaly.specimen_id}",
                    specimen_id=anomaly.specimen_id,
                    issue_type="time_paradox",
                    severity=severity,
                    phase=DetectionPhase.TIME_SEQUENCE,
                    source_systems=[anomaly.source_system],
                    description=anomaly.description,
                    details={
                        "anomaly_type": anomaly.anomaly_type.value,
                        "time_field": anomaly.time_field,
                        "expected_time": anomaly.expected_time,
                        "actual_time": (
                            anomaly.actual_time.isoformat() if anomaly.actual_time else None
                        ),
                        "reference_time": (
                            anomaly.reference_time.isoformat() if anomaly.reference_time else None
                        ),
                    },
                    recommendations=self._get_time_recommendations(
                        anomaly.anomaly_type.value,
                    ),
                )
                result.add_issue(issue)

    def _run_project_validation(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
        projects: List[ResearchProject],
        result: ConsistencyResult,
    ) -> None:
        """执行项目验证。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表
            projects: 科研项目列表
            result: 检测结果
        """
        # 构建标本索引
        lis_index: Dict[str, LISSpecimen] = {s.specimen_id: s for s in lis_specimens}
        biobank_index: Dict[str, BiobankSpecimen] = {s.specimen_id: s for s in biobank_specimens}
        all_ids = set(lis_index.keys()) | set(biobank_index.keys())

        for project in projects:
            # 检查项目关联标本是否存在
            missing_specimens = []
            for specimen_id in project.specimen_list:
                if specimen_id not in all_ids:
                    missing_specimens.append(specimen_id)

            if missing_specimens:
                issue = ConsistencyIssue(
                    issue_id=f"PROJECT-{project.project_id}-missing",
                    specimen_id=project.project_id,  # 使用项目编号作为标识
                    issue_type="project_missing_specimens",
                    severity=ConsistencySeverity.MEDIUM,
                    phase=DetectionPhase.PROJECT_VALIDATION,
                    source_systems=["Project"],
                    description=(
                        f"科研项目 {project.project_name} 关联的 "
                        f"{len(missing_specimens)} 个标本不存在"
                    ),
                    details={
                        "project_id": project.project_id,
                        "project_name": project.project_name,
                        "missing_specimens": missing_specimens,
                    },
                    recommendations=[
                        "核查项目标本清单准确性",
                        "补充缺失标本的采集记录",
                    ],
                )
                result.project_issues.append(issue)
                result.add_issue(issue)

            # 检查项目关联标本的知情同意情况
            consent_issues = []
            for specimen_id in project.specimen_list:
                biobank_spec = biobank_index.get(specimen_id)
                if biobank_spec and not biobank_spec.consent_form_signed:
                    consent_issues.append(specimen_id)

            if consent_issues:
                issue = ConsistencyIssue(
                    issue_id=f"PROJECT-{project.project_id}-consent",
                    specimen_id=project.project_id,
                    issue_type="project_consent_issues",
                    severity=ConsistencySeverity.HIGH,
                    phase=DetectionPhase.PROJECT_VALIDATION,
                    source_systems=["Project", "Biobank"],
                    description=(
                        f"科研项目 {project.project_name} 关联的 "
                        f"{len(consent_issues)} 个标本未签署知情同意书"
                    ),
                    details={
                        "project_id": project.project_id,
                        "project_name": project.project_name,
                        "consent_issues": consent_issues,
                    },
                    recommendations=[
                        "补充签署知情同意书",
                        "或从项目中移除未签署知情同意的标本",
                    ],
                )
                result.project_issues.append(issue)
                result.add_issue(issue)

            # 检查项目伦理审批情况
            if not project.ethics_approval_id:
                issue = ConsistencyIssue(
                    issue_id=f"PROJECT-{project.project_id}-ethics",
                    specimen_id=project.project_id,
                    issue_type="project_missing_ethics",
                    severity=ConsistencySeverity.HIGH,
                    phase=DetectionPhase.PROJECT_VALIDATION,
                    source_systems=["Project"],
                    description=(f"科研项目 {project.project_name} 缺失伦理审批编号"),
                    details={
                        "project_id": project.project_id,
                        "project_name": project.project_name,
                    },
                    recommendations=[
                        "补充伦理审批编号",
                        "暂停使用项目标本直至伦理审批完成",
                    ],
                )
                result.project_issues.append(issue)
                result.add_issue(issue)

    def _get_source_systems(
        self,
        specimen_id: str,
        lis_ids: Set[str],
        biobank_ids: Set[str],
    ) -> List[str]:
        """获取标本的来源系统列表。

        Args:
            specimen_id: 标本编号
            lis_ids: LIS 标本编号集合
            biobank_ids: 生物库标本编号集合

        Returns:
            来源系统列表
        """
        systems = []
        if specimen_id in lis_ids:
            systems.append("LIS")
        if specimen_id in biobank_ids:
            systems.append("Biobank")
        return systems

    def _get_set_recommendations(
        self,
        operation_type: SetOperationType,
    ) -> List[str]:
        """获取集合运算问题的建议。

        Args:
            operation_type: 集合运算类型

        Returns:
            建议列表
        """
        if operation_type == SetOperationType.BIOBANK_ONLY:
            return [
                "核查标本来源记录",
                "检查知情同意书签署情况",
                "核实伦理审批编号",
                "确认标本采集渠道合规性",
            ]
        elif operation_type == SetOperationType.LIS_ONLY:
            return [
                "确认标本是否已按规定销毁",
                "核查销毁记录完整性",
                "检查是否有遗漏的入库记录",
            ]
        elif operation_type == SetOperationType.INTERSECTION:
            return [
                "核查知情同意书签署情况",
                "核实伦理审批编号",
                "确认标本流转合规性",
            ]
        else:
            return ["核查数据准确性"]

    def _get_state_recommendations(
        self,
        machine_type: str,
        details: Dict[str, Any],
    ) -> List[str]:
        """获取状态机问题的建议。

        Args:
            machine_type: 状态机类型
            details: 详细信息

        Returns:
            建议列表
        """
        if machine_type == "cross_system":
            if details.get("missing_lis_record"):
                return [
                    "补充 LIS 采集记录",
                    "核查标本来源合规性",
                ]
            elif details.get("consent_issue"):
                return [
                    "补充签署知情同意书",
                    "暂停使用标本直至知情同意完成",
                ]
            elif details.get("destroyed_in_biobank"):
                return [
                    "立即核查违规入库原因",
                    "移除已销毁标本的入库记录",
                    "追究相关人员责任",
                ]
            else:
                return ["核查状态流转合规性"]
        elif machine_type == "lis_clinical":
            return [
                "核查标本状态记录准确性",
                "确认销毁流程合规性",
            ]
        elif machine_type == "biobank_research":
            return [
                "核查入库/出库记录准确性",
                "确认标本流转流程合规性",
            ]
        else:
            return ["核查状态流转合规性"]

    def _get_time_recommendations(
        self,
        anomaly_type: str,
    ) -> List[str]:
        """获取时间序问题的建议。

        Args:
            anomaly_type: 时间异常类型

        Returns:
            建议列表
        """
        if anomaly_type == "storage_before_collection":
            return [
                "核查入库时间录入准确性",
                "确认采集时间记录完整性",
                "修正时间记录错误",
            ]
        elif anomaly_type == "withdraw_before_storage":
            return [
                "核查出库时间录入准确性",
                "确认入库时间记录完整性",
                "修正时间记录错误",
            ]
        elif anomaly_type == "destroy_before_collection":
            return [
                "核查销毁时间录入准确性",
                "确认采集时间记录完整性",
                "修正时间记录错误",
            ]
        elif anomaly_type == "test_before_collection":
            return [
                "核查检验时间录入准确性",
                "确认采集时间记录完整性",
                "修正时间记录错误",
            ]
        elif anomaly_type == "future_time":
            return [
                "核查时间录入准确性",
                "修正未来时间错误",
            ]
        elif anomaly_type == "missing_collection_time":
            return [
                "补充采集时间记录",
                "核查标本采集流程完整性",
            ]
        elif anomaly_type == "missing_storage_time":
            return [
                "补充入库时间记录",
                "核查标本入库流程完整性",
            ]
        elif anomaly_type == "long_storage_gap":
            return [
                "核查入库延迟原因",
                "确认标本保存条件合规性",
            ]
        elif anomaly_type == "long_withdraw_gap":
            return [
                "核查长期存储原因",
                "确认标本质量状态",
            ]
        else:
            return ["核查时间记录准确性"]

    def detect_by_specimen(
        self,
        specimen_id: str,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
    ) -> List[ConsistencyIssue]:
        """检测单个标本的一致性。

        Args:
            specimen_id: 标本编号
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表

        Returns:
            该标本的问题列表
        """
        issues: List[ConsistencyIssue] = []

        # 查找标本
        lis_spec = None
        biobank_spec = None

        for spec in lis_specimens:
            if spec.specimen_id == specimen_id:
                lis_spec = spec
                break

        for spec in biobank_specimens:
            if spec.specimen_id == specimen_id:
                biobank_spec = spec
                break

        # 检查标本是否存在
        if lis_spec is None and biobank_spec is None:
            issues.append(
                ConsistencyIssue(
                    issue_id=f"SET-not_found-{specimen_id}",
                    specimen_id=specimen_id,
                    issue_type="not_found",
                    severity=ConsistencySeverity.HIGH,
                    phase=DetectionPhase.SET_OPERATION,
                    description=f"标本 {specimen_id} 在所有系统中均不存在",
                    recommendations=["核查标本编号准确性"],
                )
            )
            return issues

        # 检查跨系统状态
        if self.enable_state_detection:
            cross_result = self.state_detector.validate_cross_system(
                lis_spec,
                biobank_spec,
            )
            if not cross_result.is_valid():
                severity = self._map_transition_severity(cross_result.severity)
                issues.append(
                    ConsistencyIssue(
                        issue_id=f"STATE-cross-{specimen_id}",
                        specimen_id=specimen_id,
                        issue_type="cross_system_issue",
                        severity=severity,
                        phase=DetectionPhase.STATE_MACHINE,
                        source_systems=["LIS", "Biobank"],
                        description=cross_result.description,
                        details=cross_result.details,
                        recommendations=self._get_state_recommendations(
                            "cross_system",
                            cross_result.details,
                        ),
                    )
                )

        # 检查时间序
        if self.enable_time_detection:
            if lis_spec:
                time_result = self.time_detector.validate_lis_specimen(lis_spec)
                for anomaly in time_result.anomalies:
                    severity = self._map_time_severity(anomaly.severity)
                    issues.append(
                        ConsistencyIssue(
                            issue_id=f"TIME-{anomaly.anomaly_type.value}-{specimen_id}",
                            specimen_id=specimen_id,
                            issue_type="time_paradox",
                            severity=severity,
                            phase=DetectionPhase.TIME_SEQUENCE,
                            source_systems=["LIS"],
                            description=anomaly.description,
                            details={
                                "anomaly_type": anomaly.anomaly_type.value,
                                "time_field": anomaly.time_field,
                            },
                            recommendations=self._get_time_recommendations(
                                anomaly.anomaly_type.value,
                            ),
                        )
                    )

            if biobank_spec:
                time_result = self.time_detector.validate_biobank_specimen(biobank_spec)
                for anomaly in time_result.anomalies:
                    severity = self._map_time_severity(anomaly.severity)
                    issues.append(
                        ConsistencyIssue(
                            issue_id=f"TIME-{anomaly.anomaly_type.value}-{specimen_id}",
                            specimen_id=specimen_id,
                            issue_type="time_paradox",
                            severity=severity,
                            phase=DetectionPhase.TIME_SEQUENCE,
                            source_systems=["Biobank"],
                            description=anomaly.description,
                            details={
                                "anomaly_type": anomaly.anomaly_type.value,
                                "time_field": anomaly.time_field,
                            },
                            recommendations=self._get_time_recommendations(
                                anomaly.anomaly_type.value,
                            ),
                        )
                    )

            if lis_spec and biobank_spec:
                cross_time_result = self.time_detector.validate_cross_system(
                    lis_spec,
                    biobank_spec,
                )
                for anomaly in cross_time_result.anomalies:
                    severity = self._map_time_severity(anomaly.severity)
                    issues.append(
                        ConsistencyIssue(
                            issue_id=f"TIME-{anomaly.anomaly_type.value}-{specimen_id}",
                            specimen_id=specimen_id,
                            issue_type="time_paradox",
                            severity=severity,
                            phase=DetectionPhase.TIME_SEQUENCE,
                            source_systems=["LIS", "Biobank"],
                            description=anomaly.description,
                            details={
                                "anomaly_type": anomaly.anomaly_type.value,
                                "time_field": anomaly.time_field,
                            },
                            recommendations=self._get_time_recommendations(
                                anomaly.anomaly_type.value,
                            ),
                        )
                    )

        return issues

    def _map_transition_severity(
        self,
        severity: TransitionSeverity,
    ) -> ConsistencySeverity:
        """将状态机严重程度映射到一致性严重程度。

        Args:
            severity: 状态机严重程度

        Returns:
            一致性严重程度
        """
        mapping = {
            TransitionSeverity.CRITICAL: ConsistencySeverity.CRITICAL,
            TransitionSeverity.HIGH: ConsistencySeverity.HIGH,
            TransitionSeverity.MEDIUM: ConsistencySeverity.MEDIUM,
            TransitionSeverity.LOW: ConsistencySeverity.LOW,
            TransitionSeverity.NONE: ConsistencySeverity.NONE,
        }
        return mapping.get(severity, ConsistencySeverity.NONE)

    def _map_time_severity(
        self,
        severity: TimeSeverity,
    ) -> ConsistencySeverity:
        """将时间序严重程度映射到一致性严重程度。

        Args:
            severity: 时间序严重程度

        Returns:
            一致性严重程度
        """
        mapping = {
            TimeSeverity.CRITICAL: ConsistencySeverity.CRITICAL,
            TimeSeverity.HIGH: ConsistencySeverity.HIGH,
            TimeSeverity.MEDIUM: ConsistencySeverity.MEDIUM,
            TimeSeverity.LOW: ConsistencySeverity.LOW,
            TimeSeverity.NONE: ConsistencySeverity.NONE,
        }
        return mapping.get(severity, ConsistencySeverity.NONE)

    def get_detection_statistics(
        self,
        result: ConsistencyResult,
    ) -> Dict[str, Any]:
        """获取检测统计信息。

        Args:
            result: 检测结果

        Returns:
            统计信息字典
        """
        return {
            "total_specimens": result.total_specimens,
            "total_issues": result.total_issues,
            "issue_ratio": (
                result.total_issues / result.total_specimens if result.total_specimens > 0 else 0
            ),
            "by_severity": {
                "critical": result.critical_count,
                "high": result.high_count,
                "medium": result.medium_count,
                "low": result.low_count,
            },
            "by_phase": {
                phase.value: len(result.get_issues_by_phase(phase)) for phase in DetectionPhase
            },
            "execution_time_ms": result.execution_time_ms,
            "set_summary": (
                {
                    "lis_total": result.set_summary.total_lis_specimens,
                    "biobank_total": result.set_summary.total_biobank_specimens,
                    "intersection": result.set_summary.intersection_count,
                    "lis_only": result.set_summary.lis_only_count,
                    "biobank_only": result.set_summary.biobank_only_count,
                    "high_risk": result.set_summary.high_risk_count,
                    "medium_risk": result.set_summary.medium_risk_count,
                }
                if result.set_summary
                else None
            ),
            "state_summary": (
                {
                    "total": result.state_summary.total_specimens,
                    "valid": result.state_summary.valid_count,
                    "invalid": result.state_summary.invalid_count,
                    "critical": result.state_summary.critical_count,
                    "high": result.state_summary.high_count,
                    "medium": result.state_summary.medium_count,
                }
                if result.state_summary
                else None
            ),
            "time_summary": (
                {
                    "total": result.time_summary.total_specimens,
                    "valid": result.time_summary.valid_count,
                    "invalid": result.time_summary.invalid_count,
                    "critical": result.time_summary.critical_count,
                    "high": result.time_summary.high_count,
                    "medium": result.time_summary.medium_count,
                    "low": result.time_summary.low_count,
                }
                if result.time_summary
                else None
            ),
        }

    def export_issues_to_csv(
        self,
        result: ConsistencyResult,
        output_path: str,
    ) -> None:
        """将问题列表导出为 CSV 文件。

        Args:
            result: 检测结果
            output_path: 输出文件路径
        """
        import csv

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow(
                [
                    "问题编号",
                    "标本编号",
                    "问题类型",
                    "严重程度",
                    "检测阶段",
                    "来源系统",
                    "问题描述",
                    "建议处理措施",
                    "检测时间",
                ]
            )

            # 写入数据
            for issue in result.issues:
                writer.writerow(
                    [
                        issue.issue_id,
                        issue.specimen_id,
                        issue.issue_type,
                        issue.severity.value,
                        issue.phase.value,
                        ",".join(issue.source_systems),
                        issue.description,
                        "; ".join(issue.recommendations),
                        issue.detected_time.isoformat() if issue.detected_time else "",
                    ]
                )
