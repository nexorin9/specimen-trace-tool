# -*- coding: utf-8 -*-
"""引擎模块初始化。

导出规则引擎、集合检测器、状态机检测器、时间序检测器、一致性检测引擎和检测结果类。
"""

from .consistency_engine import (
    ConsistencyEngine,
    ConsistencyIssue,
    ConsistencyResult,
    ConsistencySeverity,
    DetectionPhase,
)
from .rule_engine import RuleEngine, RuleExecutionResult, RuleExecutionSummary, RulePriority
from .set_detector import (
    RiskLevel,
    SetDetectionSummary,
    SetDetector,
    SetOperationResult,
    SetOperationType,
)
from .state_detector import (
    BiobankResearchStateMachine,
    CrossSystemStateMachine,
    LISClinicalStateMachine,
    StateDetector,
    StateMachine,
    StateMachineSummary,
    StateMachineType,
    StateTransition,
    StateTransitionResult,
    StateTransitionType,
    TransitionSeverity,
)
from .time_detector import (
    TimeAnomaly,
    TimeAnomalyType,
    TimeDetectionResult,
    TimeDetectionSummary,
    TimeDetector,
    TimeSeverity,
)

__all__ = [
    # 规则引擎
    "RuleEngine",
    "RuleExecutionResult",
    "RuleExecutionSummary",
    "RulePriority",
    # 集合检测器
    "SetDetector",
    "SetDetectionSummary",
    "SetOperationResult",
    "SetOperationType",
    "RiskLevel",
    # 状态机检测器
    "StateDetector",
    "StateMachineSummary",
    "StateTransitionResult",
    "StateTransition",
    "StateMachine",
    "LISClinicalStateMachine",
    "BiobankResearchStateMachine",
    "CrossSystemStateMachine",
    "StateMachineType",
    "StateTransitionType",
    "TransitionSeverity",
    # 时间序检测器
    "TimeDetector",
    "TimeDetectionSummary",
    "TimeDetectionResult",
    "TimeAnomaly",
    "TimeAnomalyType",
    "TimeSeverity",
    # 一致性检测引擎
    "ConsistencyEngine",
    "ConsistencyResult",
    "ConsistencyIssue",
    "ConsistencySeverity",
    "DetectionPhase",
]
