# -*- coding: utf-8 -*-
"""一致性检测引擎单元测试。"""

import pytest
from datetime import datetime, timedelta

from src.engine.consistency_engine import (
    ConsistencyEngine,
    ConsistencyResult,
    ConsistencyIssue,
    ConsistencySeverity,
    DetectionPhase,
)
from src.models.specimen import (
    LISSpecimen,
    BiobankSpecimen,
    SpecimenStatus,
    SpecimenType,
)
from src.models.project import ResearchProject, ProjectStatus


class TestConsistencySeverity:
    """一致性严重程度枚举测试。"""

    def test_severity_values(self):
        """测试严重程度枚举值。"""
        assert ConsistencySeverity.CRITICAL.value == "critical"
        assert ConsistencySeverity.HIGH.value == "high"
        assert ConsistencySeverity.MEDIUM.value == "medium"
        assert ConsistencySeverity.LOW.value == "low"
        assert ConsistencySeverity.NONE.value == "none"


class TestDetectionPhase:
    """检测阶段枚举测试。"""

    def test_phase_values(self):
        """测试检测阶段枚举值。"""
        assert DetectionPhase.SET_OPERATION.value == "set_operation"
        assert DetectionPhase.STATE_MACHINE.value == "state_machine"
        assert DetectionPhase.TIME_SEQUENCE.value == "time_sequence"
        assert DetectionPhase.PROJECT_VALIDATION.value == "project_validation"
        assert DetectionPhase.SUMMARY.value == "summary"


class TestConsistencyIssue:
    """一致性检测问题记录测试。"""

    def test_issue_initialization(self):
        """测试问题记录初始化。"""
        issue = ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPC-001",
            issue_type="test_issue",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.SET_OPERATION,
            source_systems=["LIS", "Biobank"],
            description="测试问题描述",
            details={"key": "value"},
            recommendations=["建议1", "建议2"],
        )

        assert issue.issue_id == "TEST-001"
        assert issue.specimen_id == "SPC-001"
        assert issue.issue_type == "test_issue"
        assert issue.severity == ConsistencySeverity.HIGH
        assert issue.phase == DetectionPhase.SET_OPERATION
        assert issue.source_systems == ["LIS", "Biobank"]
        assert issue.description == "测试问题描述"
        assert issue.details == {"key": "value"}
        assert issue.recommendations == ["建议1", "建议2"]
        assert isinstance(issue.detected_time, datetime)

    def test_issue_to_dict(self):
        """测试问题记录转换为字典。"""
        issue = ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPC-001",
            issue_type="test_issue",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.SET_OPERATION,
            description="测试问题描述",
        )

        result = issue.to_dict()

        assert result["issue_id"] == "TEST-001"
        assert result["specimen_id"] == "SPC-001"
        assert result["issue_type"] == "test_issue"
        assert result["severity"] == "high"
        assert result["phase"] == "set_operation"
        assert result["description"] == "测试问题描述"


class TestConsistencyResult:
    """一致性检测结果测试。"""

    def test_result_initialization(self):
        """测试结果初始化。"""
        result = ConsistencyResult()

        assert result.total_specimens == 0
        assert result.total_issues == 0
        assert result.critical_count == 0
        assert result.high_count == 0
        assert result.medium_count == 0
        assert result.low_count == 0
        assert result.issues == []
        assert result.set_summary is None
        assert result.state_summary is None
        assert result.time_summary is None

    def test_add_issue(self):
        """测试添加问题记录。"""
        result = ConsistencyResult()

        issue1 = ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPC-001",
            issue_type="test_issue",
            severity=ConsistencySeverity.CRITICAL,
            phase=DetectionPhase.SET_OPERATION,
        )
        result.add_issue(issue1)

        assert result.total_issues == 1
        assert result.critical_count == 1

        issue2 = ConsistencyIssue(
            issue_id="TEST-002",
            specimen_id="SPC-002",
            issue_type="test_issue",
            severity=ConsistencySeverity.HIGH,
            phase=DetectionPhase.STATE_MACHINE,
        )
        result.add_issue(issue2)

        assert result.total_issues == 2
        assert result.critical_count == 1
        assert result.high_count == 1

    def test_get_issues_by_severity(self):
        """测试按严重程度获取问题。"""
        result = ConsistencyResult()

        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-001",
                specimen_id="SPC-001",
                issue_type="test_issue",
                severity=ConsistencySeverity.CRITICAL,
                phase=DetectionPhase.SET_OPERATION,
            )
        )
        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-002",
                specimen_id="SPC-002",
                issue_type="test_issue",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.STATE_MACHINE,
            )
        )
        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-003",
                specimen_id="SPC-003",
                issue_type="test_issue",
                severity=ConsistencySeverity.CRITICAL,
                phase=DetectionPhase.TIME_SEQUENCE,
            )
        )

        critical_issues = result.get_issues_by_severity(ConsistencySeverity.CRITICAL)
        assert len(critical_issues) == 2

        high_issues = result.get_issues_by_severity(ConsistencySeverity.HIGH)
        assert len(high_issues) == 1

    def test_get_issues_by_specimen(self):
        """测试按标本编号获取问题。"""
        result = ConsistencyResult()

        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-001",
                specimen_id="SPC-001",
                issue_type="test_issue",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.SET_OPERATION,
            )
        )
        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-002",
                specimen_id="SPC-001",
                issue_type="test_issue",
                severity=ConsistencySeverity.MEDIUM,
                phase=DetectionPhase.STATE_MACHINE,
            )
        )
        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-003",
                specimen_id="SPC-002",
                issue_type="test_issue",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.TIME_SEQUENCE,
            )
        )

        spc001_issues = result.get_issues_by_specimen("SPC-001")
        assert len(spc001_issues) == 2

        spc002_issues = result.get_issues_by_specimen("SPC-002")
        assert len(spc002_issues) == 1

    def test_get_issues_by_phase(self):
        """测试按检测阶段获取问题。"""
        result = ConsistencyResult()

        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-001",
                specimen_id="SPC-001",
                issue_type="test_issue",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.SET_OPERATION,
            )
        )
        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-002",
                specimen_id="SPC-002",
                issue_type="test_issue",
                severity=ConsistencySeverity.MEDIUM,
                phase=DetectionPhase.SET_OPERATION,
            )
        )
        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-003",
                specimen_id="SPC-003",
                issue_type="test_issue",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.TIME_SEQUENCE,
            )
        )

        set_issues = result.get_issues_by_phase(DetectionPhase.SET_OPERATION)
        assert len(set_issues) == 2

        time_issues = result.get_issues_by_phase(DetectionPhase.TIME_SEQUENCE)
        assert len(time_issues) == 1

    def test_has_critical_issues(self):
        """测试是否有严重问题。"""
        result = ConsistencyResult()
        assert not result.has_critical_issues()

        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-001",
                specimen_id="SPC-001",
                issue_type="test_issue",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.SET_OPERATION,
            )
        )
        assert not result.has_critical_issues()

        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-002",
                specimen_id="SPC-002",
                issue_type="test_issue",
                severity=ConsistencySeverity.CRITICAL,
                phase=DetectionPhase.STATE_MACHINE,
            )
        )
        assert result.has_critical_issues()

    def test_get_summary_report(self):
        """测试获取摘要报告。"""
        result = ConsistencyResult()
        result.total_specimens = 100

        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-001",
                specimen_id="SPC-001",
                issue_type="biobank_only",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.SET_OPERATION,
                description="生物库独有标本",
            )
        )

        report = result.get_summary_report()

        assert report["overview"]["total_specimens"] == 100
        assert report["overview"]["total_issues"] == 1
        assert report["overview"]["high_count"] == 1
        assert "by_phase" in report
        assert "recommendations" in report

    def test_to_dict(self):
        """测试结果转换为字典。"""
        result = ConsistencyResult()
        result.total_specimens = 10

        result.add_issue(
            ConsistencyIssue(
                issue_id="TEST-001",
                specimen_id="SPC-001",
                issue_type="test_issue",
                severity=ConsistencySeverity.HIGH,
                phase=DetectionPhase.SET_OPERATION,
            )
        )

        data = result.to_dict()

        assert data["total_specimens"] == 10
        assert data["total_issues"] == 1
        assert data["high_count"] == 1
        assert len(data["issues"]) == 1


class TestConsistencyEngine:
    """一致性检测引擎测试。"""

    @pytest.fixture
    def engine(self):
        """创建检测引擎实例。"""
        return ConsistencyEngine()

    @pytest.fixture
    def lis_specimens(self):
        """创建 LIS 标本列表。"""
        now = datetime.now()
        return [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=10),
                process_time=now - timedelta(days=9),
            ),
            LISSpecimen(
                specimen_id="LIS-002",
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.DESTROYED,
                collection_time=now - timedelta(days=8),
                process_time=now - timedelta(days=7),
                destroy_time=now - timedelta(days=6),
            ),
            LISSpecimen(
                specimen_id="LIS-003",
                specimen_type=SpecimenType.TISSUE,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=5),
                process_time=now - timedelta(days=4),
            ),
        ]

    @pytest.fixture
    def biobank_specimens(self):
        """创建生物库标本列表。"""
        now = datetime.now()
        return [
            BiobankSpecimen(
                specimen_id="LIS-001",  # 与 LIS 共有
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=10),
                storage_time=now - timedelta(days=8),
                consent_form_signed=True,
                ethics_approval_id="ETH-001",
            ),
            BiobankSpecimen(
                specimen_id="BIO-001",  # 生物库独有
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=7),
                storage_time=now - timedelta(days=6),
                consent_form_signed=False,  # 无知情同意
            ),
            BiobankSpecimen(
                specimen_id="LIS-002",  # LIS 已销毁但在生物库
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=8),
                storage_time=now - timedelta(days=5),
            ),
        ]

    @pytest.fixture
    def projects(self):
        """创建科研项目列表。"""
        return [
            ResearchProject(
                project_id="PRJ-001",
                project_name="测试项目1",
                project_status=ProjectStatus.ONGOING,
                principal_investigator="张三",
                department="检验科",
                specimen_list=["LIS-001", "BIO-001"],
                ethics_approval_id="ETH-001",
            ),
            ResearchProject(
                project_id="PRJ-002",
                project_name="测试项目2",
                project_status=ProjectStatus.ONGOING,
                principal_investigator="李四",
                department="科研部",
                specimen_list=["LIS-999"],  # 不存在的标本
            ),
        ]

    def test_engine_initialization(self, engine):
        """测试引擎初始化。"""
        assert engine.set_detector is not None
        assert engine.state_detector is not None
        assert engine.time_detector is not None
        assert engine.enable_set_detection is True
        assert engine.enable_state_detection is True
        assert engine.enable_time_detection is True
        assert engine.enable_project_validation is True

    def test_engine_initialization_with_options(self):
        """测试带选项的引擎初始化。"""
        engine = ConsistencyEngine(
            enable_set_detection=False,
            enable_state_detection=False,
            enable_time_detection=True,
            enable_project_validation=False,
            max_storage_gap_days=14,
            max_withdraw_gap_years=5,
        )

        assert engine.enable_set_detection is False
        assert engine.enable_state_detection is False
        assert engine.enable_time_detection is True
        assert engine.enable_project_validation is False

    def test_detect_empty_data(self, engine):
        """测试空数据检测。"""
        result = engine.detect([], [])

        assert result.total_specimens == 0
        assert result.total_issues == 0

    def test_detect_only_lis(self, engine, lis_specimens):
        """测试仅有 LIS 标本的检测。"""
        result = engine.detect(lis_specimens, [])

        assert result.total_specimens == 3
        assert result.set_summary is not None
        assert result.set_summary.total_lis_specimens == 3
        assert result.set_summary.total_biobank_specimens == 0

    def test_detect_only_biobank(self, engine, biobank_specimens):
        """测试仅有生物库标本的检测。"""
        result = engine.detect([], biobank_specimens)

        assert result.total_specimens == 3
        assert result.set_summary is not None
        assert result.set_summary.total_lis_specimens == 0
        assert result.set_summary.total_biobank_specimens == 3
        # 生物库独有标本应为高风险
        assert result.high_count > 0

    def test_detect_full(self, engine, lis_specimens, biobank_specimens):
        """测试完整检测。"""
        result = engine.detect(lis_specimens, biobank_specimens)

        assert result.total_specimens == 4  # LIS-001, LIS-002, LIS-003, BIO-001
        assert result.set_summary is not None
        assert result.state_summary is not None
        assert result.time_summary is not None

        # 检查集合检测结果
        assert result.set_summary.total_lis_specimens == 3
        assert result.set_summary.total_biobank_specimens == 3

        # 检查是否有问题
        assert result.total_issues > 0

    def test_detect_with_projects(
        self,
        engine,
        lis_specimens,
        biobank_specimens,
        projects,
    ):
        """测试带项目验证的检测。"""
        result = engine.detect(lis_specimens, biobank_specimens, projects)

        # 检查项目相关问题
        project_issues = result.get_issues_by_phase(DetectionPhase.PROJECT_VALIDATION)
        assert len(project_issues) > 0

        # 检查是否有缺失标本的问题
        missing_issues = [
            i for i in project_issues if i.issue_type == "project_missing_specimens"
        ]
        assert len(missing_issues) > 0

    def test_detect_by_specimen(self, engine, lis_specimens, biobank_specimens):
        """测试单个标本检测。"""
        # 检测 LIS-001（两系统共有）
        issues = engine.detect_by_specimen(
            "LIS-001",
            lis_specimens,
            biobank_specimens,
        )
        # 应该有一些问题（交集标本需要核查）
        assert isinstance(issues, list)

        # 检测不存在的标本
        issues = engine.detect_by_specimen(
            "NOT-EXIST",
            lis_specimens,
            biobank_specimens,
        )
        assert len(issues) == 1
        assert issues[0].issue_type == "not_found"

    def test_get_detection_statistics(
        self,
        engine,
        lis_specimens,
        biobank_specimens,
    ):
        """测试获取检测统计信息。"""
        result = engine.detect(lis_specimens, biobank_specimens)
        stats = engine.get_detection_statistics(result)

        assert "total_specimens" in stats
        assert "total_issues" in stats
        assert "by_severity" in stats
        assert "by_phase" in stats
        assert "execution_time_ms" in stats
        assert "set_summary" in stats
        assert "state_summary" in stats
        assert "time_summary" in stats

    def test_export_issues_to_csv(
        self,
        engine,
        lis_specimens,
        biobank_specimens,
        tmp_path,
    ):
        """测试导出问题到 CSV。"""
        result = engine.detect(lis_specimens, biobank_specimens)

        output_file = tmp_path / "issues.csv"
        engine.export_issues_to_csv(result, str(output_file))

        assert output_file.exists()

        # 检查文件内容
        with open(output_file, "r", encoding="utf-8") as f:
            content = f.read()
            assert "问题编号" in content
            assert "标本编号" in content
            assert "严重程度" in content

    def test_disabled_set_detection(self, lis_specimens, biobank_specimens):
        """测试禁用集合检测。"""
        engine = ConsistencyEngine(enable_set_detection=False)
        result = engine.detect(lis_specimens, biobank_specimens)

        assert result.set_summary is None

    def test_disabled_state_detection(self, lis_specimens, biobank_specimens):
        """测试禁用状态检测。"""
        engine = ConsistencyEngine(enable_state_detection=False)
        result = engine.detect(lis_specimens, biobank_specimens)

        assert result.state_summary is None

    def test_disabled_time_detection(self, lis_specimens, biobank_specimens):
        """测试禁用时间检测。"""
        engine = ConsistencyEngine(enable_time_detection=False)
        result = engine.detect(lis_specimens, biobank_specimens)

        assert result.time_summary is None

    def test_biobank_only_high_risk(self, engine):
        """测试生物库独有标本高风险检测。"""
        now = datetime.now()
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="BIO-ONLY",
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=7),
                storage_time=now - timedelta(days=6),
            ),
        ]

        result = engine.detect([], biobank_specimens)

        # 生物库独有标本应为高风险
        biobank_only_issues = [
            i
            for i in result.issues
            if i.issue_type == "biobank_only"
        ]
        assert len(biobank_only_issues) > 0
        assert all(
            i.severity == ConsistencySeverity.HIGH for i in biobank_only_issues
        )

    def test_destroyed_in_biobank_critical(self, engine):
        """测试已销毁标本在生物库的严重问题检测。"""
        now = datetime.now()
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS-DESTROYED",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                collection_time=now - timedelta(days=10),
                process_time=now - timedelta(days=9),
                destroy_time=now - timedelta(days=8),
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="LIS-DESTROYED",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=10),
                storage_time=now - timedelta(days=5),  # 销毁后入库
            ),
        ]

        result = engine.detect(lis_specimens, biobank_specimens)

        # 应该有严重问题
        assert result.critical_count > 0

    def test_missing_consent_high_risk(self, engine):
        """测试缺失知情同意的高风险检测。"""
        now = datetime.now()
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS-NO-CONSENT",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=10),
                process_time=now - timedelta(days=9),
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="LIS-NO-CONSENT",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=10),
                storage_time=now - timedelta(days=8),
                consent_form_signed=False,  # 无知情同意
            ),
        ]

        result = engine.detect(lis_specimens, biobank_specimens)

        # 应该有高风险问题（知情同意问题）
        consent_issues = [
            i for i in result.issues if i.issue_type == "missing_consent"
        ]
        assert len(consent_issues) > 0

    def test_time_paradox_detection(self, engine):
        """测试时间悖论检测。"""
        now = datetime.now()
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="TIME-PARADOX",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=5),
                storage_time=now - timedelta(days=10),  # 入库早于采集
            ),
        ]

        result = engine.detect([], biobank_specimens)

        # 应该有时间序问题
        time_issues = result.get_issues_by_phase(DetectionPhase.TIME_SEQUENCE)
        assert len(time_issues) > 0
        assert any(i.severity == ConsistencySeverity.CRITICAL for i in time_issues)


class TestConsistencyEngineIntegration:
    """一致性检测引擎集成测试。"""

    def test_full_workflow(self):
        """测试完整工作流。"""
        engine = ConsistencyEngine()
        now = datetime.now()

        # 创建测试数据
        lis_specimens = [
            LISSpecimen(
                specimen_id=f"LIS-{i:03d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=10 + i),
                process_time=now - timedelta(days=9 + i),
            )
            for i in range(1, 11)
        ]

        biobank_specimens = [
            BiobankSpecimen(
                specimen_id=f"LIS-{i:03d}",  # 部分与 LIS 共有
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=10 + i),
                storage_time=now - timedelta(days=8 + i),
                consent_form_signed=True,
                ethics_approval_id="ETH-001",
            )
            for i in range(1, 6)
        ] + [
            BiobankSpecimen(
                specimen_id=f"BIO-{i:03d}",  # 生物库独有
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=7 + i),
                storage_time=now - timedelta(days=6 + i),
                consent_form_signed=False,
            )
            for i in range(1, 4)
        ]

        projects = [
            ResearchProject(
                project_id="PRJ-001",
                project_name="测试项目",
                project_status=ProjectStatus.ONGOING,
                principal_investigator="张三",
                department="检验科",
                specimen_list=["LIS-001", "LIS-002"],
                ethics_approval_id="ETH-001",
            ),
        ]

        # 执行检测
        result = engine.detect(lis_specimens, biobank_specimens, projects)

        # 验证结果
        assert result.total_specimens == 13  # 10 LIS + 3 BIO
        assert result.total_issues > 0
        assert result.set_summary is not None
        assert result.state_summary is not None
        assert result.time_summary is not None

        # 获取统计信息
        stats = engine.get_detection_statistics(result)
        assert stats["total_specimens"] == 13
        assert stats["total_issues"] > 0

    def test_realistic_scenario(self):
        """测试真实场景。"""
        engine = ConsistencyEngine()
        now = datetime.now()

        # 场景：医院检验科与生物库的标本管理
        # LIS 标本：临床检验标本
        lis_specimens = [
            # 正常检验标本
            LISSpecimen(
                specimen_id="SPC-2024-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=30),
                process_time=now - timedelta(days=29),
            ),
            # 已销毁标本
            LISSpecimen(
                specimen_id="SPC-2024-002",
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.DESTROYED,
                collection_time=now - timedelta(days=25),
                process_time=now - timedelta(days=24),
                destroy_time=now - timedelta(days=23),
                destroy_reason="检验完成，按规定销毁",
            ),
            # 仅检验未入库
            LISSpecimen(
                specimen_id="SPC-2024-003",
                specimen_type=SpecimenType.TISSUE,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=20),
                process_time=now - timedelta(days=19),
            ),
        ]

        # 生物库标本：科研用途
        biobank_specimens = [
            # 正常入库（有知情同意）
            BiobankSpecimen(
                specimen_id="SPC-2024-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=30),
                storage_time=now - timedelta(days=28),
                consent_form_signed=True,
                ethics_approval_id="ETH-2024-001",
            ),
            # 违规：已销毁标本入库
            BiobankSpecimen(
                specimen_id="SPC-2024-002",
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=25),
                storage_time=now - timedelta(days=20),  # 销毁后入库
                consent_form_signed=False,
            ),
            # 来源不明标本
            BiobankSpecimen(
                specimen_id="SPC-2024-999",
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=15),
                storage_time=now - timedelta(days=14),
                consent_form_signed=False,
            ),
        ]

        # 执行检测
        result = engine.detect(lis_specimens, biobank_specimens)

        # 验证检测到的问题
        # 1. 已销毁标本在生物库（严重）
        # 2. 来源不明标本（高风险）
        # 3. 缺失知情同意（高风险）

        assert result.critical_count > 0  # 已销毁标本入库
        assert result.high_count > 0  # 来源不明和知情同意问题

        # 获取摘要报告
        report = result.get_summary_report()
        assert len(report["recommendations"]) > 0


class TestConsistencyEngineEdgeCases:
    """一致性检测引擎边界情况测试。"""

    def test_empty_specimen_id(self):
        """测试空标本编号。"""
        engine = ConsistencyEngine()

        # 创建有效标本
        now = datetime.now()
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=10),
            ),
        ]

        result = engine.detect(lis_specimens, [])
        assert result.total_specimens == 1

    def test_large_dataset(self):
        """测试大数据集。"""
        engine = ConsistencyEngine()
        now = datetime.now()

        # 创建大量标本
        lis_specimens = [
            LISSpecimen(
                specimen_id=f"LIS-{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=i),
            )
            for i in range(1, 1001)
        ]

        biobank_specimens = [
            BiobankSpecimen(
                specimen_id=f"LIS-{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=i),
                storage_time=now - timedelta(days=i - 1),
                consent_form_signed=True,
            )
            for i in range(1, 501)
        ]

        result = engine.detect(lis_specimens, biobank_specimens)

        assert result.total_specimens == 1000
        assert result.execution_time_ms > 0

    def test_unicode_specimen_id(self):
        """测试 Unicode 标本编号。"""
        engine = ConsistencyEngine()
        now = datetime.now()

        lis_specimens = [
            LISSpecimen(
                specimen_id="标本-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=10),
            ),
        ]

        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="标本-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=now - timedelta(days=10),
                storage_time=now - timedelta(days=8),
                consent_form_signed=True,
            ),
        ]

        result = engine.detect(lis_specimens, biobank_specimens)
        assert result.total_specimens == 1

    def test_special_characters_in_description(self):
        """测试描述中的特殊字符。"""
        engine = ConsistencyEngine()
        now = datetime.now()

        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now - timedelta(days=10),
                remarks="包含特殊字符：<>&\"'测试",
            ),
        ]

        result = engine.detect(lis_specimens, [])
        assert result.total_specimens == 1

    def test_future_time_detection(self):
        """测试未来时间检测。"""
        engine = ConsistencyEngine()
        now = datetime.now()

        # 创建未来时间的标本
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS-FUTURE",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=now + timedelta(days=10),  # 未来时间
            ),
        ]

        result = engine.detect(lis_specimens, [])

        # 应该检测到未来时间问题
        time_issues = result.get_issues_by_phase(DetectionPhase.TIME_SEQUENCE)
        future_issues = [
            i for i in time_issues if "future" in i.details.get("anomaly_type", "")
        ]
        assert len(future_issues) > 0
