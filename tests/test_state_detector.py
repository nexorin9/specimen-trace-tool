# -*- coding: utf-8 -*-
"""状态机检测器单元测试。"""

import pytest
from datetime import datetime

from src.engine.state_detector import (
    StateDetector,
    StateMachine,
    LISClinicalStateMachine,
    BiobankResearchStateMachine,
    CrossSystemStateMachine,
    StateMachineSummary,
    StateTransitionResult,
    StateTransition,
    StateMachineType,
    StateTransitionType,
    TransitionSeverity,
)
from src.models.specimen import (
    LISSpecimen,
    BiobankSpecimen,
    SpecimenStatus,
    SpecimenType,
)


# =============================================================================
# 枚举测试
# =============================================================================

class TestStateTransitionType:
    """状态流转类型枚举测试。"""

    def test_enum_values(self):
        """测试枚举值。"""
        assert StateTransitionType.VALID.value == "valid"
        assert StateTransitionType.INVALID.value == "invalid"
        assert StateTransitionType.SUSPICIOUS.value == "suspicious"
        assert StateTransitionType.MISSING.value == "missing"


class TestStateMachineType:
    """状态机类型枚举测试。"""

    def test_enum_values(self):
        """测试枚举值。"""
        assert StateMachineType.LIS_CLINICAL.value == "lis_clinical"
        assert StateMachineType.BIOBANK_RESEARCH.value == "biobank_research"
        assert StateMachineType.CROSS_SYSTEM.value == "cross_system"


class TestTransitionSeverity:
    """流转异常严重程度枚举测试。"""

    def test_enum_values(self):
        """测试枚举值。"""
        assert TransitionSeverity.CRITICAL.value == "critical"
        assert TransitionSeverity.HIGH.value == "high"
        assert TransitionSeverity.MEDIUM.value == "medium"
        assert TransitionSeverity.LOW.value == "low"
        assert TransitionSeverity.NONE.value == "none"


# =============================================================================
# StateTransition 测试
# =============================================================================

class TestStateTransition:
    """状态流转测试。"""

    def test_init(self):
        """测试初始化。"""
        transition = StateTransition(
            from_state=SpecimenStatus.COLLECTED,
            to_state=SpecimenStatus.TESTED,
        )
        assert transition.from_state == SpecimenStatus.COLLECTED
        assert transition.to_state == SpecimenStatus.TESTED
        assert transition.transition_type == StateTransitionType.VALID
        assert transition.is_valid is True

    def test_to_dict(self):
        """测试转换为字典。"""
        transition = StateTransition(
            from_state=SpecimenStatus.COLLECTED,
            to_state=SpecimenStatus.TESTED,
            transition_type=StateTransitionType.VALID,
            is_valid=True,
            description="合法流转",
        )
        result = transition.to_dict()
        assert result["from_state"] == "collected"
        assert result["to_state"] == "tested"
        assert result["transition_type"] == "valid"
        assert result["is_valid"] is True
        assert result["description"] == "合法流转"


# =============================================================================
# StateTransitionResult 测试
# =============================================================================

class TestStateTransitionResult:
    """状态流转检测结果测试。"""

    def test_init(self):
        """测试初始化。"""
        result = StateTransitionResult(
            specimen_id="SPEC001",
            source_system="LIS",
            machine_type=StateMachineType.LIS_CLINICAL,
        )
        assert result.specimen_id == "SPEC001"
        assert result.source_system == "LIS"
        assert result.machine_type == StateMachineType.LIS_CLINICAL
        assert result.transitions == []
        assert result.invalid_transitions == []
        assert result.severity == TransitionSeverity.NONE

    def test_is_valid_no_issues(self):
        """测试无问题时 is_valid 返回 True。"""
        result = StateTransitionResult(
            specimen_id="SPEC001",
            source_system="LIS",
            machine_type=StateMachineType.LIS_CLINICAL,
        )
        assert result.is_valid() is True

    def test_is_valid_with_invalid_transitions(self):
        """测试有非法流转时 is_valid 返回 False。"""
        transition = StateTransition(
            from_state=SpecimenStatus.DESTROYED,
            to_state=SpecimenStatus.STORED,
            transition_type=StateTransitionType.INVALID,
            is_valid=False,
        )
        result = StateTransitionResult(
            specimen_id="SPEC001",
            source_system="LIS",
            machine_type=StateMachineType.LIS_CLINICAL,
            invalid_transitions=[transition],
        )
        assert result.is_valid() is False

    def test_is_valid_with_missing_transitions(self):
        """测试有缺失流转时 is_valid 返回 False。"""
        transition = StateTransition(
            from_state=SpecimenStatus.COLLECTED,
            to_state=SpecimenStatus.STORED,
            transition_type=StateTransitionType.MISSING,
            is_valid=False,
        )
        result = StateTransitionResult(
            specimen_id="SPEC001",
            source_system="Biobank",
            machine_type=StateMachineType.BIOBANK_RESEARCH,
            missing_transitions=[transition],
        )
        assert result.is_valid() is False

    def test_to_dict(self):
        """测试转换为字典。"""
        result = StateTransitionResult(
            specimen_id="SPEC001",
            source_system="LIS",
            machine_type=StateMachineType.LIS_CLINICAL,
            severity=TransitionSeverity.HIGH,
            description="存在非法流转",
        )
        data = result.to_dict()
        assert data["specimen_id"] == "SPEC001"
        assert data["source_system"] == "LIS"
        assert data["machine_type"] == "lis_clinical"
        assert data["severity"] == "high"
        assert data["description"] == "存在非法流转"


# =============================================================================
# StateMachineSummary 测试
# =============================================================================

class TestStateMachineSummary:
    """状态机检测汇总结果测试。"""

    def test_init(self):
        """测试初始化。"""
        summary = StateMachineSummary()
        assert summary.total_specimens == 0
        assert summary.valid_count == 0
        assert summary.invalid_count == 0
        assert summary.results == []

    def test_add_result_valid(self):
        """测试添加有效结果。"""
        summary = StateMachineSummary()
        result = StateTransitionResult(
            specimen_id="SPEC001",
            source_system="LIS",
            machine_type=StateMachineType.LIS_CLINICAL,
            severity=TransitionSeverity.NONE,
        )
        summary.add_result(result)
        assert summary.total_specimens == 1
        assert summary.valid_count == 1
        assert summary.invalid_count == 0

    def test_add_result_invalid(self):
        """测试添加无效结果。"""
        summary = StateMachineSummary()
        transition = StateTransition(
            from_state=SpecimenStatus.DESTROYED,
            to_state=SpecimenStatus.STORED,
            transition_type=StateTransitionType.INVALID,
            is_valid=False,
        )
        result = StateTransitionResult(
            specimen_id="SPEC001",
            source_system="LIS",
            machine_type=StateMachineType.LIS_CLINICAL,
            invalid_transitions=[transition],
            severity=TransitionSeverity.HIGH,
        )
        summary.add_result(result)
        assert summary.total_specimens == 1
        assert summary.valid_count == 0
        assert summary.invalid_count == 1
        assert summary.high_count == 1

    def test_to_dict(self):
        """测试转换为字典。"""
        summary = StateMachineSummary(
            total_specimens=10,
            valid_count=8,
            invalid_count=2,
        )
        data = summary.to_dict()
        assert data["total_specimens"] == 10
        assert data["valid_count"] == 8
        assert data["invalid_count"] == 2


# =============================================================================
# StateMachine 测试
# =============================================================================

class TestStateMachine:
    """状态机基类测试。"""

    def test_init(self):
        """测试初始化。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {SpecimenStatus.TESTED},
        }
        machine = StateMachine(
            machine_type=StateMachineType.LIS_CLINICAL,
            valid_transitions=valid_transitions,
        )
        assert machine.machine_type == StateMachineType.LIS_CLINICAL
        assert machine.valid_transitions == valid_transitions

    def test_is_valid_transition_true(self):
        """测试合法流转返回 True。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {SpecimenStatus.TESTED, SpecimenStatus.DESTROYED},
        }
        machine = StateMachine(
            machine_type=StateMachineType.LIS_CLINICAL,
            valid_transitions=valid_transitions,
        )
        assert machine.is_valid_transition(
            SpecimenStatus.COLLECTED, SpecimenStatus.TESTED
        ) is True

    def test_is_valid_transition_false(self):
        """测试非法流转返回 False。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {SpecimenStatus.TESTED},
        }
        machine = StateMachine(
            machine_type=StateMachineType.LIS_CLINICAL,
            valid_transitions=valid_transitions,
        )
        assert machine.is_valid_transition(
            SpecimenStatus.COLLECTED, SpecimenStatus.DESTROYED
        ) is False

    def test_get_valid_next_states(self):
        """测试获取合法下一状态。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {SpecimenStatus.TESTED, SpecimenStatus.DESTROYED},
        }
        machine = StateMachine(
            machine_type=StateMachineType.LIS_CLINICAL,
            valid_transitions=valid_transitions,
        )
        next_states = machine.get_valid_next_states(SpecimenStatus.COLLECTED)
        assert SpecimenStatus.TESTED in next_states
        assert SpecimenStatus.DESTROYED in next_states

    def test_validate_transition_valid(self):
        """测试验证合法流转。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {SpecimenStatus.TESTED},
        }
        machine = StateMachine(
            machine_type=StateMachineType.LIS_CLINICAL,
            valid_transitions=valid_transitions,
        )
        transition = machine.validate_transition(
            SpecimenStatus.COLLECTED, SpecimenStatus.TESTED
        )
        assert transition.is_valid is True
        assert transition.transition_type == StateTransitionType.VALID

    def test_validate_transition_invalid(self):
        """测试验证非法流转。"""
        valid_transitions = {
            SpecimenStatus.COLLECTED: {SpecimenStatus.TESTED},
        }
        machine = StateMachine(
            machine_type=StateMachineType.LIS_CLINICAL,
            valid_transitions=valid_transitions,
        )
        transition = machine.validate_transition(
            SpecimenStatus.COLLECTED, SpecimenStatus.DESTROYED
        )
        assert transition.is_valid is False
        assert transition.transition_type == StateTransitionType.INVALID


# =============================================================================
# LISClinicalStateMachine 测试
# =============================================================================

class TestLISClinicalStateMachine:
    """LIS 临床标本状态机测试。"""

    def test_init(self):
        """测试初始化。"""
        machine = LISClinicalStateMachine()
        assert machine.machine_type == StateMachineType.LIS_CLINICAL

    def test_collected_to_tested(self):
        """测试采集 -> 检验流转。"""
        machine = LISClinicalStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.COLLECTED, SpecimenStatus.TESTED
        ) is True

    def test_collected_to_destroyed(self):
        """测试采集 -> 销毁流转。"""
        machine = LISClinicalStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.COLLECTED, SpecimenStatus.DESTROYED
        ) is True

    def test_tested_to_destroyed(self):
        """测试检验 -> 销毁流转。"""
        machine = LISClinicalStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.TESTED, SpecimenStatus.DESTROYED
        ) is True

    def test_destroyed_has_no_next_state(self):
        """测试销毁状态无后续状态。"""
        machine = LISClinicalStateMachine()
        next_states = machine.get_valid_next_states(SpecimenStatus.DESTROYED)
        assert len(next_states) == 0

    def test_invalid_transition_tested_to_collected(self):
        """测试非法流转：检验 -> 采集。"""
        machine = LISClinicalStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.TESTED, SpecimenStatus.COLLECTED
        ) is False


# =============================================================================
# BiobankResearchStateMachine 测试
# =============================================================================

class TestBiobankResearchStateMachine:
    """生物库科研标本状态机测试。"""

    def test_init(self):
        """测试初始化。"""
        machine = BiobankResearchStateMachine()
        assert machine.machine_type == StateMachineType.BIOBANK_RESEARCH

    def test_collected_to_stored(self):
        """测试采集 -> 入库流转。"""
        machine = BiobankResearchStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.COLLECTED, SpecimenStatus.STORED
        ) is True

    def test_stored_to_withdrawn(self):
        """测试入库 -> 出库流转。"""
        machine = BiobankResearchStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.STORED, SpecimenStatus.WITHDRAWN
        ) is True

    def test_stored_to_consumed(self):
        """测试入库 -> 使用流转。"""
        machine = BiobankResearchStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.STORED, SpecimenStatus.CONSUMED
        ) is True

    def test_withdrawn_to_consumed(self):
        """测试出库 -> 使用流转。"""
        machine = BiobankResearchStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.WITHDRAWN, SpecimenStatus.CONSUMED
        ) is True

    def test_consumed_has_no_next_state(self):
        """测试使用状态无后续状态。"""
        machine = BiobankResearchStateMachine()
        next_states = machine.get_valid_next_states(SpecimenStatus.CONSUMED)
        assert len(next_states) == 0


# =============================================================================
# CrossSystemStateMachine 测试
# =============================================================================

class TestCrossSystemStateMachine:
    """跨系统状态机测试。"""

    def test_init(self):
        """测试初始化。"""
        machine = CrossSystemStateMachine()
        assert machine.machine_type == StateMachineType.CROSS_SYSTEM

    def test_tested_to_stored(self):
        """测试检验 -> 入库流转。"""
        machine = CrossSystemStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.TESTED, SpecimenStatus.STORED
        ) is True

    def test_withdrawn_to_destroyed(self):
        """测试出库 -> 销毁流转。"""
        machine = CrossSystemStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.WITHDRAWN, SpecimenStatus.DESTROYED
        ) is True

    def test_invalid_destroyed_to_stored(self):
        """测试非法流转：销毁 -> 入库。"""
        machine = CrossSystemStateMachine()
        assert machine.is_valid_transition(
            SpecimenStatus.DESTROYED, SpecimenStatus.STORED
        ) is False


# =============================================================================
# StateDetector 测试
# =============================================================================

class TestStateDetector:
    """状态机检测器测试。"""

    @pytest.fixture
    def detector(self):
        """创建检测器实例。"""
        return StateDetector()

    # -------------------------------------------------------------------------
    # 初始化测试
    # -------------------------------------------------------------------------

    def test_init(self, detector):
        """测试初始化。"""
        assert detector.lis_machine is not None
        assert detector.biobank_machine is not None
        assert detector.cross_machine is not None

    # -------------------------------------------------------------------------
    # LIS 标本验证测试
    # -------------------------------------------------------------------------

    def test_validate_lis_specimen_collected(self, detector):
        """测试验证采集状态的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.COLLECTED,
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.specimen_id == "LIS001"
        assert result.source_system == "LIS"
        assert result.is_valid() is True

    def test_validate_lis_specimen_tested(self, detector):
        """测试验证检验状态的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.specimen_id == "LIS001"
        # 检验状态意味着发生了采集 -> 检验流转
        assert len(result.transitions) > 0

    def test_validate_lis_specimen_destroyed(self, detector):
        """测试验证销毁状态的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            destroy_time=datetime(2024, 1, 15, 10, 0),
            destroy_reason="检验完成",
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.specimen_id == "LIS001"
        assert result.details["current_status"] == "destroyed"

    # -------------------------------------------------------------------------
    # 生物库标本验证测试
    # -------------------------------------------------------------------------

    def test_validate_biobank_specimen_stored(self, detector):
        """测试验证入库状态的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 10, 10, 0),
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.specimen_id == "BIO001"
        assert result.source_system == "Biobank"
        assert result.is_valid() is True

    def test_validate_biobank_specimen_withdrawn(self, detector):
        """测试验证出库状态的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.WITHDRAWN,
            storage_time=datetime(2024, 1, 10, 10, 0),
            withdraw_time=datetime(2024, 1, 15, 10, 0),
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.specimen_id == "BIO001"
        # 出库状态意味着发生了入库 -> 出库流转
        assert len(result.transitions) > 0

    def test_validate_biobank_specimen_consumed(self, detector):
        """测试验证使用状态的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.CONSUMED,
            storage_time=datetime(2024, 1, 10, 10, 0),
            withdraw_time=datetime(2024, 1, 15, 10, 0),
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.specimen_id == "BIO001"

    def test_validate_biobank_specimen_missing_storage_time(self, detector):
        """测试验证缺失入库时间的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            # 没有 storage_time
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.specimen_id == "BIO001"
        # 缺失流转记录
        assert len(result.missing_transitions) > 0
        assert result.severity == TransitionSeverity.MEDIUM

    # -------------------------------------------------------------------------
    # 跨系统验证测试
    # -------------------------------------------------------------------------

    def test_validate_cross_system_both_exist(self, detector):
        """测试验证同时存在于两个系统的标本。"""
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 10, 10, 0),
            consent_form_signed=True,
        )
        result = detector.validate_cross_system(lis_specimen, biobank_specimen)
        assert result.specimen_id == "SPEC001"
        assert result.machine_type == StateMachineType.CROSS_SYSTEM

    def test_validate_cross_system_destroyed_but_stored(self, detector):
        """测试验证 LIS 已销毁但生物库仍在库的情况。"""
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            destroy_time=datetime(2024, 1, 15, 10, 0),
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 10, 10, 0),
        )
        result = detector.validate_cross_system(lis_specimen, biobank_specimen)
        assert result.is_valid() is False
        assert result.severity == TransitionSeverity.CRITICAL
        assert "LIS 已销毁但生物库仍在库" in result.description

    def test_validate_cross_system_no_consent(self, detector):
        """测试验证检验后入库但无知情同意的情况。"""
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 10, 10, 0),
            consent_form_signed=False,  # 无知情同意
        )
        result = detector.validate_cross_system(lis_specimen, biobank_specimen)
        assert result.severity == TransitionSeverity.HIGH
        assert "知情同意" in result.description

    def test_validate_cross_system_biobank_only(self, detector):
        """测试验证仅在生物库存在的标本。"""
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 10, 10, 0),
        )
        result = detector.validate_cross_system(None, biobank_specimen)
        assert result.is_valid() is False
        assert result.severity == TransitionSeverity.HIGH
        assert "无 LIS 来源记录" in result.description

    def test_validate_cross_system_lis_only(self, detector):
        """测试验证仅在 LIS 存在的标本。"""
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        result = detector.validate_cross_system(lis_specimen, None)
        assert result.is_valid() is True
        assert "仅存在于 LIS" in result.description

    # -------------------------------------------------------------------------
    # 完整检测测试
    # -------------------------------------------------------------------------

    def test_detect_all_empty(self, detector):
        """测试空数据检测。"""
        summary = detector.detect_all([], [])
        assert summary.total_specimens == 0
        assert summary.valid_count == 0

    def test_detect_all_lis_only(self, detector):
        """测试仅 LIS 标本检测。"""
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
        ]
        summary = detector.detect_all(lis_specimens, [])
        assert summary.total_specimens >= 1

    def test_detect_all_biobank_only(self, detector):
        """测试仅生物库标本检测。"""
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="BIO001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
            ),
        ]
        summary = detector.detect_all([], biobank_specimens)
        assert summary.total_specimens >= 1

    def test_detect_all_cross_system(self, detector):
        """测试跨系统标本检测。"""
        lis_specimens = [
            LISSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                destroy_time=datetime(2024, 1, 15, 10, 0),
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
            ),
        ]
        summary = detector.detect_all(lis_specimens, biobank_specimens)
        # 应该检测到严重问题
        assert summary.critical_count >= 1

    # -------------------------------------------------------------------------
    # 状态流转图测试
    # -------------------------------------------------------------------------

    def test_get_state_flow_diagram_lis(self, detector):
        """测试获取 LIS 状态流转图。"""
        diagram = detector.get_state_flow_diagram(StateMachineType.LIS_CLINICAL)
        assert diagram["machine_type"] == "lis_clinical"
        assert "states" in diagram
        assert "edges" in diagram

    def test_get_state_flow_diagram_biobank(self, detector):
        """测试获取生物库状态流转图。"""
        diagram = detector.get_state_flow_diagram(StateMachineType.BIOBANK_RESEARCH)
        assert diagram["machine_type"] == "biobank_research"
        assert "states" in diagram
        assert "edges" in diagram

    def test_get_state_flow_diagram_cross(self, detector):
        """测试获取跨系统状态流转图。"""
        diagram = detector.get_state_flow_diagram(StateMachineType.CROSS_SYSTEM)
        assert diagram["machine_type"] == "cross_system"

    # -------------------------------------------------------------------------
    # 报告生成测试
    # -------------------------------------------------------------------------

    def test_get_invalid_transitions_report(self, detector):
        """测试生成非法流转报告。"""
        lis_specimens = [
            LISSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                destroy_time=datetime(2024, 1, 15, 10, 0),
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
            ),
        ]
        summary = detector.detect_all(lis_specimens, biobank_specimens)
        report = detector.get_invalid_transitions_report(summary)
        assert "total_invalid" in report
        assert "by_severity" in report
        assert "details" in report


# =============================================================================
# 集成测试
# =============================================================================

class TestStateDetectorIntegration:
    """状态机检测器集成测试。"""

    @pytest.fixture
    def detector(self):
        """创建检测器实例。"""
        return StateDetector()

    def test_full_workflow(self, detector):
        """测试完整工作流。"""
        # 创建测试数据
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
            LISSpecimen(
                specimen_id="LIS002",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                destroy_time=datetime(2024, 1, 15, 10, 0),
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="BIO001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
                consent_form_signed=True,
            ),
        ]

        # 执行检测
        summary = detector.detect_all(lis_specimens, biobank_specimens)

        # 验证结果
        assert summary.total_specimens >= 3  # LIS 2 + Biobank 1
        assert len(summary.results) >= 3

    def test_real_scenario(self, detector):
        """测试真实场景。"""
        # 模拟真实场景：同一标本在 LIS 和生物库中
        lis_specimens = [
            LISSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 5, 8, 0),
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
                consent_form_signed=True,
                ethics_approval_id="ETH-2024-001",
            ),
        ]

        summary = detector.detect_all(lis_specimens, biobank_specimens)

        # 检验后入库且有知情同意，应该是合法的
        assert summary.valid_count >= 1

    def test_multiple_issues(self, detector):
        """测试多个问题场景。"""
        # 场景1：LIS 已销毁但生物库仍在库
        # 场景2：生物库标本无 LIS 记录
        # 场景3：检验后入库但无知情同意
        lis_specimens = [
            LISSpecimen(
                specimen_id="SPEC001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                destroy_time=datetime(2024, 1, 15, 10, 0),
            ),
            LISSpecimen(
                specimen_id="SPEC003",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="SPEC001",  # LIS 已销毁
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
            ),
            BiobankSpecimen(
                specimen_id="SPEC002",  # 无 LIS 记录
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
            ),
            BiobankSpecimen(
                specimen_id="SPEC003",  # 无知情同意
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
                consent_form_signed=False,
            ),
        ]

        summary = detector.detect_all(lis_specimens, biobank_specimens)

        # 应该检测到多个问题
        assert summary.invalid_count >= 2
        assert summary.critical_count >= 1  # SPEC001


# =============================================================================
# 边界情况测试
# =============================================================================

class TestStateDetectorEdgeCases:
    """状态机检测器边界情况测试。"""

    @pytest.fixture
    def detector(self):
        """创建检测器实例。"""
        return StateDetector()

    def test_empty_specimen_id(self, detector):
        """测试空标本编号（应该抛出异常）。"""
        with pytest.raises(ValueError):
            LISSpecimen(
                specimen_id="",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            )

    def test_same_specimen_in_both_systems_valid(self, detector):
        """测试同一标本在两个系统中且状态合法。"""
        lis_specimen = LISSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="SPEC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            storage_time=datetime(2024, 1, 10, 10, 0),
            consent_form_signed=True,
        )

        result = detector.validate_cross_system(lis_specimen, biobank_specimen)
        # 检验后入库且有知情同意，合法
        assert result.severity != TransitionSeverity.CRITICAL

    def test_large_dataset(self, detector):
        """测试大数据集。"""
        # 创建大量测试数据
        lis_specimens = [
            LISSpecimen(
                specimen_id=f"LIS{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            )
            for i in range(100)
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id=f"BIO{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                storage_time=datetime(2024, 1, 10, 10, 0),
            )
            for i in range(100)
        ]

        summary = detector.detect_all(lis_specimens, biobank_specimens)
        assert summary.total_specimens >= 200

    def test_all_states(self, detector):
        """测试所有状态。"""
        # 测试 LIS 所有状态
        for status in [SpecimenStatus.COLLECTED, SpecimenStatus.TESTED, SpecimenStatus.DESTROYED]:
            specimen = LISSpecimen(
                specimen_id=f"TEST_{status.value}",
                specimen_type=SpecimenType.BLOOD,
                status=status,
            )
            result = detector.validate_lis_specimen(specimen)
            assert result.specimen_id == f"TEST_{status.value}"

        # 测试生物库所有状态
        for status in [SpecimenStatus.STORED, SpecimenStatus.WITHDRAWN, SpecimenStatus.CONSUMED]:
            specimen = BiobankSpecimen(
                specimen_id=f"TEST_{status.value}",
                specimen_type=SpecimenType.BLOOD,
                status=status,
                storage_time=datetime(2024, 1, 10, 10, 0),
            )
            result = detector.validate_biobank_specimen(specimen)
            assert result.specimen_id == f"TEST_{status.value}"
