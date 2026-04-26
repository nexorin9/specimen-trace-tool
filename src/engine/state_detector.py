# -*- coding: utf-8 -*-
"""状态机检测器。

实现基于状态机的状态流转检测，用于发现标本状态流转的异常情况。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

from ..models.specimen import BiobankSpecimen, LISSpecimen, SpecimenStatus


class StateTransitionType(str, Enum):
    """状态流转类型枚举。"""

    VALID = "valid"  # 合法流转
    INVALID = "invalid"  # 非法流转
    SUSPICIOUS = "suspicious"  # 可疑流转
    MISSING = "missing"  # 缺失流转


class StateMachineType(str, Enum):
    """状态机类型枚举。"""

    LIS_CLINICAL = "lis_clinical"  # LIS 临床标本状态机
    BIOBANK_RESEARCH = "biobank_research"  # 生物库科研标本状态机
    CROSS_SYSTEM = "cross_system"  # 跨系统状态机


class TransitionSeverity(str, Enum):
    """流转异常严重程度枚举。"""

    CRITICAL = "critical"  # 严重：明确违规
    HIGH = "high"  # 高风险：可能违规
    MEDIUM = "medium"  # 中风险：需要核查
    LOW = "low"  # 低风险：轻微异常
    NONE = "none"  # 无异常


@dataclass
class StateTransition:
    """状态流转。

    Attributes:
        from_state: 起始状态
        to_state: 目标状态
        transition_type: 流转类型
        is_valid: 是否合法
        description: 流转描述
    """

    from_state: SpecimenStatus
    to_state: SpecimenStatus
    transition_type: StateTransitionType = StateTransitionType.VALID
    is_valid: bool = True
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """将状态流转转换为字典。

        Returns:
            包含流转信息的字典
        """
        return {
            "from_state": self.from_state.value,
            "to_state": self.to_state.value,
            "transition_type": self.transition_type.value,
            "is_valid": self.is_valid,
            "description": self.description,
        }


@dataclass
class StateTransitionResult:
    """状态流转检测结果。

    Attributes:
        specimen_id: 标本编号
        source_system: 来源系统
        machine_type: 状态机类型
        transitions: 状态流转列表
        invalid_transitions: 非法流转列表
        missing_transitions: 缺失流转列表
        severity: 严重程度
        description: 问题描述
        details: 详细信息
        detected_time: 检测时间
    """

    specimen_id: str
    source_system: str
    machine_type: StateMachineType
    transitions: List[StateTransition] = field(default_factory=list)
    invalid_transitions: List[StateTransition] = field(default_factory=list)
    missing_transitions: List[StateTransition] = field(default_factory=list)
    severity: TransitionSeverity = TransitionSeverity.NONE
    description: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    detected_time: datetime = field(default_factory=datetime.now)

    def is_valid(self) -> bool:
        """检查状态流转是否全部合法。

        Returns:
            如果没有非法流转返回 True，否则返回 False
        """
        return len(self.invalid_transitions) == 0 and len(self.missing_transitions) == 0

    def to_dict(self) -> Dict[str, Any]:
        """将结果转换为字典。

        Returns:
            包含结果信息的字典
        """
        return {
            "specimen_id": self.specimen_id,
            "source_system": self.source_system,
            "machine_type": self.machine_type.value,
            "transitions": [t.to_dict() for t in self.transitions],
            "invalid_transitions": [t.to_dict() for t in self.invalid_transitions],
            "missing_transitions": [t.to_dict() for t in self.missing_transitions],
            "severity": self.severity.value,
            "description": self.description,
            "details": self.details,
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }


@dataclass
class StateMachineSummary:
    """状态机检测汇总结果。

    Attributes:
        total_specimens: 标本总数
        valid_count: 合法标本数量
        invalid_count: 非法标本数量
        suspicious_count: 可疑标本数量
        critical_count: 严重问题数量
        high_count: 高风险问题数量
        medium_count: 中风险问题数量
        results: 检测结果列表
        detected_time: 检测时间
    """

    total_specimens: int = 0
    valid_count: int = 0
    invalid_count: int = 0
    suspicious_count: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    results: List[StateTransitionResult] = field(default_factory=list)
    detected_time: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """将汇总结果转换为字典。

        Returns:
            包含汇总信息的字典
        """
        return {
            "total_specimens": self.total_specimens,
            "valid_count": self.valid_count,
            "invalid_count": self.invalid_count,
            "suspicious_count": self.suspicious_count,
            "critical_count": self.critical_count,
            "high_count": self.high_count,
            "medium_count": self.medium_count,
            "results": [r.to_dict() for r in self.results],
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }

    def add_result(self, result: StateTransitionResult) -> None:
        """添加检测结果。

        Args:
            result: 检测结果
        """
        self.results.append(result)
        self.total_specimens += 1

        if result.is_valid():
            self.valid_count += 1
        else:
            self.invalid_count += 1

        if result.severity == TransitionSeverity.CRITICAL:
            self.critical_count += 1
        elif result.severity == TransitionSeverity.HIGH:
            self.high_count += 1
        elif result.severity == TransitionSeverity.MEDIUM:
            self.medium_count += 1


class StateMachine:
    """状态机基类。

    定义标本状态流转的规则和验证逻辑。

    Attributes:
        machine_type: 状态机类型
        valid_transitions: 合法流转映射
        required_transitions: 必需流转列表
    """

    def __init__(
        self,
        machine_type: StateMachineType,
        valid_transitions: Optional[Dict[SpecimenStatus, Set[SpecimenStatus]]] = None,
        required_transitions: Optional[List[Tuple[SpecimenStatus, SpecimenStatus]]] = None,
    ):
        """初始化状态机。

        Args:
            machine_type: 状态机类型
            valid_transitions: 合法流转映射（从状态 -> 可流转到的状态集合）
            required_transitions: 必需流转列表
        """
        self.machine_type = machine_type
        self.valid_transitions = valid_transitions or {}
        self.required_transitions = required_transitions or []

    def is_valid_transition(
        self,
        from_state: SpecimenStatus,
        to_state: SpecimenStatus,
    ) -> bool:
        """检查状态流转是否合法。

        Args:
            from_state: 起始状态
            to_state: 目标状态

        Returns:
            如果流转合法返回 True，否则返回 False
        """
        if from_state not in self.valid_transitions:
            return False
        return to_state in self.valid_transitions[from_state]

    def get_valid_next_states(
        self,
        current_state: SpecimenStatus,
    ) -> Set[SpecimenStatus]:
        """获取当前状态的合法下一状态集合。

        Args:
            current_state: 当前状态

        Returns:
            合法下一状态集合
        """
        return self.valid_transitions.get(current_state, set())

    def validate_transition(
        self,
        from_state: SpecimenStatus,
        to_state: SpecimenStatus,
    ) -> StateTransition:
        """验证状态流转。

        Args:
            from_state: 起始状态
            to_state: 目标状态

        Returns:
            状态流转对象
        """
        is_valid = self.is_valid_transition(from_state, to_state)

        if is_valid:
            transition_type = StateTransitionType.VALID
            description = f"合法流转：{from_state.value} -> {to_state.value}"
        else:
            transition_type = StateTransitionType.INVALID
            valid_next = self.get_valid_next_states(from_state)
            if valid_next:
                description = (
                    f"非法流转：{from_state.value} -> {to_state.value}，"
                    f"合法目标状态：{', '.join(s.value for s in valid_next)}"
                )
            else:
                description = f"非法流转：{from_state.value} -> {to_state.value}，无合法后续状态"

        return StateTransition(
            from_state=from_state,
            to_state=to_state,
            transition_type=transition_type,
            is_valid=is_valid,
            description=description,
        )


class LISClinicalStateMachine(StateMachine):
    """LIS 临床标本状态机。

    定义临床检验标本的标准状态流转：
    采集 -> 检验 -> 销毁

    流转规则：
    - COLLECTED -> TESTED（采集后检验）
    - COLLECTED -> DESTROYED（采集后直接销毁，如标本不合格）
    - TESTED -> DESTROYED（检验后销毁）
    """

    def __init__(self):
        """初始化 LIS 临床标本状态机。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {
                SpecimenStatus.TESTED,
                SpecimenStatus.DESTROYED,
            },
            SpecimenStatus.TESTED: {
                SpecimenStatus.DESTROYED,
            },
            SpecimenStatus.DESTROYED: set(),  # 终态，无后续状态
        }

        super().__init__(
            machine_type=StateMachineType.LIS_CLINICAL,
            valid_transitions=valid_transitions,
        )


class BiobankResearchStateMachine(StateMachine):
    """生物库科研标本状态机。

    定义科研标本的标准状态流转：
    采集 -> 入库 -> 出库/使用

    流转规则：
    - COLLECTED -> STORED（采集后入库）
    - STORED -> WITHDRAWN（入库后出库）
    - STORED -> CONSUMED（入库后直接使用）
    - WITHDRAWN -> CONSUMED（出库后使用）
    """

    def __init__(self):
        """初始化生物库科研标本状态机。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {
                SpecimenStatus.STORED,
            },
            SpecimenStatus.STORED: {
                SpecimenStatus.WITHDRAWN,
                SpecimenStatus.CONSUMED,
            },
            SpecimenStatus.WITHDRAWN: {
                SpecimenStatus.CONSUMED,
            },
            SpecimenStatus.CONSUMED: set(),  # 终态，无后续状态
        }

        super().__init__(
            machine_type=StateMachineType.BIOBANK_RESEARCH,
            valid_transitions=valid_transitions,
        )


class CrossSystemStateMachine(StateMachine):
    """跨系统状态机。

    定义 LIS 标本与生物库标本之间的跨系统状态流转规则。

    流转规则：
    - LIS TESTED -> Biobank STORED（检验后入库，需知情同意）
    - LIS DESTROYED -> Biobank STORED（非法！销毁标本不能入库）
    - Biobank WITHDRAWN -> LIS DESTROYED（出库后销毁）
    """

    def __init__(self):
        """初始化跨系统状态机。"""
        valid_transitions = {
            # LIS 检验后可以入库
            SpecimenStatus.TESTED: {
                SpecimenStatus.STORED,
            },
            # 生物库出库后可以销毁
            SpecimenStatus.WITHDRAWN: {
                SpecimenStatus.DESTROYED,
            },
            # 生物库入库后可以出库
            SpecimenStatus.STORED: {
                SpecimenStatus.WITHDRAWN,
                SpecimenStatus.CONSUMED,
            },
        }

        super().__init__(
            machine_type=StateMachineType.CROSS_SYSTEM,
            valid_transitions=valid_transitions,
        )


class StateDetector:
    """状态机检测器。

    使用状态机检测标本状态流转的异常情况。

    Attributes:
        lis_machine: LIS 临床标本状态机
        biobank_machine: 生物库科研标本状态机
        cross_machine: 跨系统状态机
    """

    def __init__(self):
        """初始化状态机检测器。"""
        self.lis_machine = LISClinicalStateMachine()
        self.biobank_machine = BiobankResearchStateMachine()
        self.cross_machine = CrossSystemStateMachine()

    def validate_lis_specimen(
        self,
        specimen: LISSpecimen,
    ) -> StateTransitionResult:
        """验证 LIS 标本状态流转。

        Args:
            specimen: LIS 标本

        Returns:
            状态流转检测结果
        """
        specimen_id = specimen.specimen_id
        transitions: List[StateTransition] = []
        invalid_transitions: List[StateTransition] = []
        severity = TransitionSeverity.NONE
        description = "LIS 标本状态流转正常"

        # 根据当前状态和销毁时间推断流转
        current_status = specimen.status

        # 如果有销毁时间，说明发生了销毁流转
        if specimen.destroy_time:
            if current_status == SpecimenStatus.COLLECTED:
                # 采集 -> 销毁
                transition = self.lis_machine.validate_transition(
                    SpecimenStatus.COLLECTED,
                    SpecimenStatus.DESTROYED,
                )
                transitions.append(transition)
                if not transition.is_valid:
                    invalid_transitions.append(transition)

            elif current_status == SpecimenStatus.TESTED:
                # 检验 -> 销毁
                transition = self.lis_machine.validate_transition(
                    SpecimenStatus.TESTED,
                    SpecimenStatus.DESTROYED,
                )
                transitions.append(transition)
                if not transition.is_valid:
                    invalid_transitions.append(transition)

            elif current_status == SpecimenStatus.DESTROYED:
                # 已销毁状态，检查是否从合法状态流转而来
                # 假设从检验状态流转（最常见情况）
                transition = self.lis_machine.validate_transition(
                    SpecimenStatus.TESTED,
                    SpecimenStatus.DESTROYED,
                )
                transitions.append(transition)

        # 如果状态是检验，说明发生了采集 -> 检验流转
        if current_status == SpecimenStatus.TESTED:
            transition = self.lis_machine.validate_transition(
                SpecimenStatus.COLLECTED,
                SpecimenStatus.TESTED,
            )
            transitions.append(transition)
            if not transition.is_valid:
                invalid_transitions.append(transition)

        # 确定严重程度
        if invalid_transitions:
            severity = TransitionSeverity.HIGH
            description = f"LIS 标本 {specimen_id} 存在非法状态流转"

        return StateTransitionResult(
            specimen_id=specimen_id,
            source_system="LIS",
            machine_type=StateMachineType.LIS_CLINICAL,
            transitions=transitions,
            invalid_transitions=invalid_transitions,
            severity=severity,
            description=description,
            details={
                "current_status": current_status.value,
                "destroy_time": (
                    specimen.destroy_time.isoformat() if specimen.destroy_time else None
                ),
                "destroy_reason": specimen.destroy_reason,
            },
        )

    def validate_biobank_specimen(
        self,
        specimen: BiobankSpecimen,
    ) -> StateTransitionResult:
        """验证生物库标本状态流转。

        Args:
            specimen: 生物库标本

        Returns:
            状态流转检测结果
        """
        specimen_id = specimen.specimen_id
        transitions: List[StateTransition] = []
        invalid_transitions: List[StateTransition] = []
        missing_transitions: List[StateTransition] = []
        severity = TransitionSeverity.NONE
        description = "生物库标本状态流转正常"

        current_status = specimen.status

        # 检查入库流转：采集 -> 入库
        if specimen.storage_time:
            transition = self.biobank_machine.validate_transition(
                SpecimenStatus.COLLECTED,
                SpecimenStatus.STORED,
            )
            transitions.append(transition)
            if not transition.is_valid:
                invalid_transitions.append(transition)

        # 检查出库流转：入库 -> 出库
        if specimen.withdraw_time:
            transition = self.biobank_machine.validate_transition(
                SpecimenStatus.STORED,
                SpecimenStatus.WITHDRAWN,
            )
            transitions.append(transition)
            if not transition.is_valid:
                invalid_transitions.append(transition)

        # 根据当前状态验证流转
        if current_status == SpecimenStatus.STORED:
            # 已入库状态，需要检查是否有采集 -> 入库流转
            if not specimen.storage_time:
                missing = StateTransition(
                    from_state=SpecimenStatus.COLLECTED,
                    to_state=SpecimenStatus.STORED,
                    transition_type=StateTransitionType.MISSING,
                    is_valid=False,
                    description="缺失采集 -> 入库流转记录",
                )
                missing_transitions.append(missing)

        elif current_status == SpecimenStatus.WITHDRAWN:
            # 已出库状态，需要检查是否有入库 -> 出库流转
            if not specimen.withdraw_time:
                missing = StateTransition(
                    from_state=SpecimenStatus.STORED,
                    to_state=SpecimenStatus.WITHDRAWN,
                    transition_type=StateTransitionType.MISSING,
                    is_valid=False,
                    description="缺失入库 -> 出库流转记录",
                )
                missing_transitions.append(missing)

        elif current_status == SpecimenStatus.CONSUMED:
            # 已使用状态，检查流转路径
            if specimen.withdraw_time:
                # 入库 -> 出库 -> 使用
                transition1 = self.biobank_machine.validate_transition(
                    SpecimenStatus.STORED,
                    SpecimenStatus.WITHDRAWN,
                )
                transition2 = self.biobank_machine.validate_transition(
                    SpecimenStatus.WITHDRAWN,
                    SpecimenStatus.CONSUMED,
                )
                transitions.extend([transition1, transition2])
                if not transition1.is_valid:
                    invalid_transitions.append(transition1)
                if not transition2.is_valid:
                    invalid_transitions.append(transition2)
            else:
                # 入库 -> 使用（直接使用）
                transition = self.biobank_machine.validate_transition(
                    SpecimenStatus.STORED,
                    SpecimenStatus.CONSUMED,
                )
                transitions.append(transition)
                if not transition.is_valid:
                    invalid_transitions.append(transition)

        # 确定严重程度
        if invalid_transitions:
            severity = TransitionSeverity.HIGH
            description = f"生物库标本 {specimen_id} 存在非法状态流转"
        elif missing_transitions:
            severity = TransitionSeverity.MEDIUM
            description = f"生物库标本 {specimen_id} 存在缺失的状态流转记录"

        return StateTransitionResult(
            specimen_id=specimen_id,
            source_system="Biobank",
            machine_type=StateMachineType.BIOBANK_RESEARCH,
            transitions=transitions,
            invalid_transitions=invalid_transitions,
            missing_transitions=missing_transitions,
            severity=severity,
            description=description,
            details={
                "current_status": current_status.value,
                "storage_time": (
                    specimen.storage_time.isoformat() if specimen.storage_time else None
                ),
                "withdraw_time": (
                    specimen.withdraw_time.isoformat() if specimen.withdraw_time else None
                ),
                "consent_form_signed": specimen.consent_form_signed,
                "ethics_approval_id": specimen.ethics_approval_id,
            },
        )

    def validate_cross_system(
        self,
        lis_specimen: Optional[LISSpecimen],
        biobank_specimen: Optional[BiobankSpecimen],
    ) -> StateTransitionResult:
        """验证跨系统状态流转。

        检查 LIS 标本与生物库标本之间的状态流转是否合规。

        Args:
            lis_specimen: LIS 标本（如果存在）
            biobank_specimen: 生物库标本（如果存在）

        Returns:
            状态流转检测结果
        """
        specimen_id = (
            lis_specimen.specimen_id
            if lis_specimen
            else biobank_specimen.specimen_id if biobank_specimen else "unknown"
        )
        transitions: List[StateTransition] = []
        invalid_transitions: List[StateTransition] = []
        severity = TransitionSeverity.NONE
        description = "跨系统状态流转正常"
        details: Dict[str, Any] = {}

        # 情况1：LIS 标本已销毁，但生物库仍有记录
        if lis_specimen and biobank_specimen:
            lis_status = lis_specimen.status
            biobank_status = biobank_specimen.status

            details["lis_status"] = lis_status.value
            details["biobank_status"] = biobank_status.value

            # LIS 已销毁，生物库仍在库 -> 严重违规
            if lis_status == SpecimenStatus.DESTROYED:
                if biobank_status == SpecimenStatus.STORED:
                    transition = StateTransition(
                        from_state=lis_status,
                        to_state=biobank_status,
                        transition_type=StateTransitionType.INVALID,
                        is_valid=False,
                        description="LIS 标本已销毁，但生物库显示仍在库中（严重违规）",
                    )
                    transitions.append(transition)
                    invalid_transitions.append(transition)
                    severity = TransitionSeverity.CRITICAL
                    description = f"标本 {specimen_id}：LIS 已销毁但生物库仍在库"

                elif biobank_status in (
                    SpecimenStatus.WITHDRAWN,
                    SpecimenStatus.CONSUMED,
                ):
                    transition = StateTransition(
                        from_state=lis_status,
                        to_state=biobank_status,
                        transition_type=StateTransitionType.INVALID,
                        is_valid=False,
                        description="LIS 标本已销毁，但生物库显示已出库/使用（严重违规）",
                    )
                    transitions.append(transition)
                    invalid_transitions.append(transition)
                    severity = TransitionSeverity.CRITICAL
                    description = f"标本 {specimen_id}：LIS 已销毁但生物库已使用"

            # LIS 已检验，生物库已入库 -> 检查知情同意
            elif lis_status == SpecimenStatus.TESTED:
                if biobank_status == SpecimenStatus.STORED:
                    transition = self.cross_machine.validate_transition(
                        lis_status,
                        biobank_status,
                    )
                    transitions.append(transition)

                    if not biobank_specimen.consent_form_signed:
                        # 检验后入库但无知情同意 -> 高风险
                        transition = StateTransition(
                            from_state=lis_status,
                            to_state=biobank_status,
                            transition_type=StateTransitionType.SUSPICIOUS,
                            is_valid=False,
                            description="检验后入库但未签署知情同意书",
                        )
                        transitions.append(transition)
                        invalid_transitions.append(transition)
                        severity = TransitionSeverity.HIGH
                        description = f"标本 {specimen_id}：检验后入库但未签署知情同意书"
                        details["consent_issue"] = True

        # 情况2：仅有生物库标本，无 LIS 记录
        elif biobank_specimen and not lis_specimen:
            transition = StateTransition(
                from_state=SpecimenStatus.COLLECTED,
                to_state=biobank_specimen.status,
                transition_type=StateTransitionType.MISSING,
                is_valid=False,
                description="生物库标本无 LIS 来源记录",
            )
            transitions.append(transition)
            invalid_transitions.append(transition)
            severity = TransitionSeverity.HIGH
            description = f"标本 {specimen_id}：生物库标本无 LIS 来源记录"
            details["missing_lis_record"] = True

        # 情况3：仅有 LIS 标本，无生物库记录（正常情况）
        elif lis_specimen and not biobank_specimen:
            description = f"标本 {specimen_id}：仅存在于 LIS，未进入生物库"
            details["lis_only"] = True

        return StateTransitionResult(
            specimen_id=specimen_id,
            source_system="CrossSystem",
            machine_type=StateMachineType.CROSS_SYSTEM,
            transitions=transitions,
            invalid_transitions=invalid_transitions,
            severity=severity,
            description=description,
            details=details,
        )

    def detect_all(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
    ) -> StateMachineSummary:
        """执行所有状态机检测。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表

        Returns:
            状态机检测汇总结果
        """
        summary = StateMachineSummary(detected_time=datetime.now())

        # 构建生物库标本索引
        biobank_index: Dict[str, BiobankSpecimen] = {s.specimen_id: s for s in biobank_specimens}

        # 验证 LIS 标本
        for specimen in lis_specimens:
            # 验证 LIS 标本状态流转
            result = self.validate_lis_specimen(specimen)
            summary.add_result(result)

            # 验证跨系统状态流转
            biobank_specimen = biobank_index.get(specimen.specimen_id)
            cross_result = self.validate_cross_system(specimen, biobank_specimen)
            if not cross_result.is_valid():
                summary.add_result(cross_result)

        # 验证仅在生物库中的标本
        lis_ids = {s.specimen_id for s in lis_specimens}
        for specimen in biobank_specimens:
            if specimen.specimen_id not in lis_ids:
                # 验证生物库标本状态流转
                result = self.validate_biobank_specimen(specimen)
                summary.add_result(result)

                # 验证跨系统状态流转（无 LIS 记录）
                cross_result = self.validate_cross_system(None, specimen)
                if not cross_result.is_valid():
                    summary.add_result(cross_result)

        return summary

    def get_state_flow_diagram(
        self,
        machine_type: StateMachineType,
    ) -> Dict[str, Any]:
        """获取状态流转图。

        Args:
            machine_type: 状态机类型

        Returns:
            状态流转图字典
        """
        if machine_type == StateMachineType.LIS_CLINICAL:
            machine = self.lis_machine
        elif machine_type == StateMachineType.BIOBANK_RESEARCH:
            machine = self.biobank_machine
        elif machine_type == StateMachineType.CROSS_SYSTEM:
            machine = self.cross_machine
        else:
            return {}

        edges: List[Dict[str, str]] = []
        for from_state, to_states in machine.valid_transitions.items():
            for to_state in to_states:
                edges.append(
                    {
                        "from": from_state.value,
                        "to": to_state.value,
                    }
                )

        return {
            "machine_type": machine_type.value,
            "states": [s.value for s in SpecimenStatus],
            "edges": edges,
        }

    def get_invalid_transitions_report(
        self,
        summary: StateMachineSummary,
    ) -> Dict[str, Any]:
        """生成非法流转报告。

        Args:
            summary: 状态机检测汇总结果

        Returns:
            非法流转报告字典
        """
        invalid_results = [r for r in summary.results if not r.is_valid()]

        by_severity: Dict[str, List[Dict[str, Any]]] = {
            "critical": [],
            "high": [],
            "medium": [],
            "low": [],
        }

        for result in invalid_results:
            severity = result.severity.value
            if severity in by_severity:
                by_severity[severity].append(result.to_dict())

        return {
            "total_invalid": len(invalid_results),
            "by_severity": {k: len(v) for k, v in by_severity.items()},
            "details": by_severity,
            "summary": {
                "total_specimens": summary.total_specimens,
                "valid_count": summary.valid_count,
                "invalid_count": summary.invalid_count,
            },
        }
