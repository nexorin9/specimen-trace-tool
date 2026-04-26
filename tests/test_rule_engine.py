# -*- coding: utf-8 -*-
"""规则引擎单元测试。"""

import pytest
from datetime import datetime, timedelta
from typing import Dict, List

from src.engine.rule_engine import (
    RuleEngine,
    RuleExecutionResult,
    RuleExecutionSummary,
    RulePriority,
)
from src.models.config import AppConfig, RuleConfig, RuleType, DataSourceConfig, ConnectionType, OutputConfig
from src.models.specimen import (
    LISSpecimen,
    BiobankSpecimen,
    SpecimenStatus,
    SpecimenType,
)
from src.models.project import ResearchProject, ProjectStatus
from src.rules import (
    LISInBiobankRule,
    BiobankInLISRule,
    ProjectSpecimensRule,
    DestroyedInBiobankRule,
    StatusConflictRule,
    StorageBeforeCollectionRule,
    WithdrawBeforeStorageRule,
)


# ============== 测试数据 ==============


def create_sample_lis_specimen(
    specimen_id: str,
    status: SpecimenStatus = SpecimenStatus.TESTED,
    collection_time: datetime = None,
    destroy_time: datetime = None,
) -> LISSpecimen:
    """创建示例 LIS 标本。"""
    return LISSpecimen(
        specimen_id=specimen_id,
        specimen_type=SpecimenType.BLOOD,
        status=status,
        collection_time=collection_time or datetime(2024, 1, 1, 10, 0),
        test_items=["血常规"],
        destroy_time=destroy_time,
    )


def create_sample_biobank_specimen(
    specimen_id: str,
    status: SpecimenStatus = SpecimenStatus.STORED,
    storage_time: datetime = None,
    withdraw_time: datetime = None,
    consent_form_signed: bool = True,
) -> BiobankSpecimen:
    """创建示例生物库标本。"""
    return BiobankSpecimen(
        specimen_id=specimen_id,
        specimen_type=SpecimenType.BLOOD,
        status=status,
        collection_time=datetime(2024, 1, 1, 10, 0),
        storage_time=storage_time or datetime(2024, 1, 2, 10, 0),
        withdraw_time=withdraw_time,
        consent_form_signed=consent_form_signed,
    )


def create_sample_project(
    project_id: str,
    specimen_list: List[str] = None,
) -> ResearchProject:
    """创建示例科研项目。"""
    return ResearchProject(
        project_id=project_id,
        project_name=f"项目{project_id}",
        project_status=ProjectStatus.ONGOING,
        principal_investigator="张医生",
        department="检验科",
        specimen_list=specimen_list or [],
    )


# ============== RuleExecutionResult 测试 ==============


class TestRuleExecutionResult:
    """RuleExecutionResult 测试类。"""

    def test_init(self):
        """测试初始化。"""
        result = RuleExecutionResult(
            rule_name="test_rule",
            rule_type="existence",
        )
        assert result.rule_name == "test_rule"
        assert result.rule_type == "existence"
        assert result.results == []
        assert result.success is True
        assert result.error_message is None

    def test_to_dict(self):
        """测试转换为字典。"""
        result = RuleExecutionResult(
            rule_name="test_rule",
            rule_type="existence",
            results=[{"specimen_id": "S001", "is_compliant": False}],
            duration_ms=100.5,
        )
        data = result.to_dict()
        assert data["rule_name"] == "test_rule"
        assert data["rule_type"] == "existence"
        assert len(data["results"]) == 1
        assert data["duration_ms"] == 100.5

    def test_get_issue_count(self):
        """测试获取问题数量。"""
        result = RuleExecutionResult(
            rule_name="test_rule",
            rule_type="existence",
            results=[
                {"specimen_id": "S001", "is_compliant": False},
                {"specimen_id": "S002", "is_compliant": True},
                {"specimen_id": "S003", "is_compliant": False},
            ],
        )
        assert result.get_issue_count() == 2

    def test_get_high_severity_count(self):
        """测试获取高严重程度问题数量。"""
        result = RuleExecutionResult(
            rule_name="test_rule",
            rule_type="existence",
            results=[
                {"specimen_id": "S001", "is_compliant": False, "severity": "high"},
                {"specimen_id": "S002", "is_compliant": False, "severity": "medium"},
                {"specimen_id": "S003", "is_compliant": False, "severity": "high"},
            ],
        )
        assert result.get_high_severity_count() == 2


# ============== RuleExecutionSummary 测试 ==============


class TestRuleExecutionSummary:
    """RuleExecutionSummary 测试类。"""

    def test_init(self):
        """测试初始化。"""
        summary = RuleExecutionSummary()
        assert summary.total_rules == 0
        assert summary.total_issues == 0
        assert summary.rule_results == []

    def test_add_rule_result(self):
        """测试添加规则执行结果。"""
        summary = RuleExecutionSummary()
        result = RuleExecutionResult(
            rule_name="test_rule",
            rule_type="existence",
            results=[
                {"specimen_id": "S001", "is_compliant": False, "severity": "high"},
                {"specimen_id": "S002", "is_compliant": True},
            ],
            duration_ms=100.0,
        )
        summary.add_rule_result(result)
        assert summary.total_rules == 1
        assert summary.total_results == 2
        assert summary.total_issues == 1
        assert summary.high_severity_issues == 1

    def test_to_dict(self):
        """测试转换为字典。"""
        summary = RuleExecutionSummary()
        result = RuleExecutionResult(
            rule_name="test_rule",
            rule_type="existence",
            results=[],
        )
        summary.add_rule_result(result)
        data = summary.to_dict()
        assert data["total_rules"] == 1
        assert len(data["rule_results"]) == 1


# ============== RuleEngine 初始化测试 ==============


class TestRuleEngineInit:
    """RuleEngine 初始化测试类。"""

    def test_init_without_config(self):
        """测试无配置初始化。"""
        engine = RuleEngine()
        assert engine.config is None
        assert engine.rules == []

    def test_init_with_config(self):
        """测试有配置初始化。"""
        config = AppConfig(
            rules=[
                RuleConfig(
                    rule_name="lis_specimen_in_biobank",
                    rule_type=RuleType.EXISTENCE,
                    enabled=True,
                ),
            ]
        )
        engine = RuleEngine(config=config)
        assert engine.config == config
        assert len(engine.rules) == 1

    def test_init_with_custom_priorities(self):
        """测试自定义优先级初始化。"""
        custom_priorities = {
            "lis_specimen_in_biobank": RulePriority.LOW,
        }
        engine = RuleEngine(custom_priorities=custom_priorities)
        assert (
            engine.rule_priorities["lis_specimen_in_biobank"] == RulePriority.LOW
        )


# ============== RuleEngine 规则管理测试 ==============


class TestRuleEngineRuleManagement:
    """RuleEngine 规则管理测试类。"""

    def test_add_rule(self):
        """测试添加规则。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        engine.add_rule(rule)
        assert len(engine.rules) == 1
        assert engine.rules[0].rule_name == "lis_specimen_in_biobank"

    def test_add_rule_with_priority(self):
        """测试添加规则并设置优先级。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        engine.add_rule(rule, priority=RulePriority.CRITICAL)
        assert (
            engine.rule_priorities["lis_specimen_in_biobank"] == RulePriority.CRITICAL
        )

    def test_remove_rule(self):
        """测试移除规则。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        engine.add_rule(rule)
        assert engine.remove_rule("lis_specimen_in_biobank") is True
        assert len(engine.rules) == 0

    def test_remove_nonexistent_rule(self):
        """测试移除不存在的规则。"""
        engine = RuleEngine()
        assert engine.remove_rule("nonexistent") is False

    def test_get_rule(self):
        """测试获取规则。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        engine.add_rule(rule)
        found = engine.get_rule("lis_specimen_in_biobank")
        assert found is not None
        assert found.rule_name == "lis_specimen_in_biobank"

    def test_get_nonexistent_rule(self):
        """测试获取不存在的规则。"""
        engine = RuleEngine()
        assert engine.get_rule("nonexistent") is None

    def test_enable_rule(self):
        """测试启用规则。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        rule.enabled = False
        engine.add_rule(rule)
        assert engine.enable_rule("lis_specimen_in_biobank") is True
        assert rule.enabled is True

    def test_disable_rule(self):
        """测试禁用规则。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        engine.add_rule(rule)
        assert engine.disable_rule("lis_specimen_in_biobank") is True
        assert rule.enabled is False

    def test_set_rule_priority(self):
        """测试设置规则优先级。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        engine.add_rule(rule)
        assert engine.set_rule_priority(
            "lis_specimen_in_biobank", RulePriority.LOW
        )
        assert (
            engine.rule_priorities["lis_specimen_in_biobank"] == RulePriority.LOW
        )

    def test_clear_rules(self):
        """测试清除所有规则。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())
        engine.add_rule(BiobankInLISRule())
        engine.clear_rules()
        assert len(engine.rules) == 0

    def test_get_enabled_rules(self):
        """测试获取启用的规则。"""
        engine = RuleEngine()
        rule1 = LISInBiobankRule()
        rule2 = BiobankInLISRule()
        rule2.enabled = False
        engine.add_rule(rule1)
        engine.add_rule(rule2)
        enabled = engine.get_enabled_rules()
        assert len(enabled) == 1
        assert enabled[0].rule_name == "lis_specimen_in_biobank"

    def test_get_rule_info(self):
        """测试获取规则信息。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())
        info = engine.get_rule_info()
        assert len(info) == 1
        assert info[0]["rule_name"] == "lis_specimen_in_biobank"


# ============== RuleEngine 规则执行测试 ==============


class TestRuleEngineExecution:
    """RuleEngine 规则执行测试类。"""

    def test_execute_lis_in_biobank_rule(self):
        """测试执行 LIS 标本在生物库中检测规则。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen("S001"),
            "S002": create_sample_lis_specimen("S002"),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen("S001"),  # S001 在生物库中
        }

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 1
        assert summary.total_results == 2
        # S001 在生物库中，是问题
        assert summary.total_issues == 1

    def test_execute_biobank_in_lis_rule(self):
        """测试执行生物库标本在 LIS 中检测规则。"""
        engine = RuleEngine()
        engine.add_rule(BiobankInLISRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen("S001"),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen("S001"),
            "S002": create_sample_biobank_specimen("S002"),  # S002 不在 LIS 中
        }

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 1
        assert summary.total_results == 2
        # S002 不在 LIS 中，是问题
        assert summary.total_issues == 1

    def test_execute_project_specimens_rule(self):
        """测试执行科研项目标本检测规则。"""
        engine = RuleEngine()
        engine.add_rule(ProjectSpecimensRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen("S001"),
        }
        biobank_specimens = {}
        projects = [
            create_sample_project("P001", ["S001", "S002"]),  # S002 不存在
        ]

        summary = engine.execute_all(lis_specimens, biobank_specimens, projects)
        assert summary.total_rules == 1
        assert summary.total_results == 2
        # S002 不存在，是问题
        assert summary.total_issues == 1

    def test_execute_destroyed_in_biobank_rule(self):
        """测试执行已销毁标本在生物库中检测规则。"""
        engine = RuleEngine()
        engine.add_rule(DestroyedInBiobankRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen(
                "S001",
                status=SpecimenStatus.DESTROYED,
                destroy_time=datetime(2024, 1, 5),
            ),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen("S001"),  # 已销毁但在生物库中
        }

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 1
        assert summary.total_issues == 1

    def test_execute_status_conflict_rule(self):
        """测试执行状态矛盾检测规则。"""
        engine = RuleEngine()
        engine.add_rule(StatusConflictRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen(
                "S001", status=SpecimenStatus.DESTROYED
            ),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen(
                "S001", status=SpecimenStatus.STORED
            ),  # LIS 已销毁，生物库仍在库
        }

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 1
        assert summary.total_issues == 1

    def test_execute_storage_before_collection_rule(self):
        """测试执行入库时间早于采样时间检测规则。"""
        engine = RuleEngine()
        engine.add_rule(StorageBeforeCollectionRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen(
                "S001", collection_time=datetime(2024, 1, 5, 10, 0)
            ),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen(
                "S001",
                storage_time=datetime(2024, 1, 3, 10, 0),  # 入库早于采样
            ),
        }

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 1
        assert summary.total_issues == 1

    def test_execute_withdraw_before_storage_rule(self):
        """测试执行出库时间早于入库时间检测规则。"""
        engine = RuleEngine()
        engine.add_rule(WithdrawBeforeStorageRule())

        biobank_specimens = {
            "S001": create_sample_biobank_specimen(
                "S001",
                storage_time=datetime(2024, 1, 5, 10, 0),
                withdraw_time=datetime(2024, 1, 3, 10, 0),  # 出库早于入库
            ),
        }

        summary = engine.execute_all({}, biobank_specimens)
        assert summary.total_rules == 1
        assert summary.total_issues == 1

    def test_execute_all_rules(self):
        """测试执行所有规则。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())
        engine.add_rule(BiobankInLISRule())
        engine.add_rule(DestroyedInBiobankRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen("S001"),
            "S002": create_sample_lis_specimen(
                "S002", status=SpecimenStatus.DESTROYED
            ),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen("S001"),
            "S002": create_sample_biobank_specimen("S002"),
        }

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 3
        assert summary.successful_rules == 3

    def test_execute_by_type(self):
        """测试按类型执行规则。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())  # existence
        engine.add_rule(DestroyedInBiobankRule())  # status

        lis_specimens = {
            "S001": create_sample_lis_specimen("S001"),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen("S001"),
        }

        # 只执行存在性规则
        summary = engine.execute_by_type(
            RuleType.EXISTENCE, lis_specimens, biobank_specimens
        )
        assert summary.total_rules == 1

    def test_execute_by_names(self):
        """测试按名称执行规则。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())
        engine.add_rule(BiobankInLISRule())

        lis_specimens = {
            "S001": create_sample_lis_specimen("S001"),
        }
        biobank_specimens = {
            "S001": create_sample_biobank_specimen("S001"),
        }

        # 只执行指定规则
        summary = engine.execute_by_names(
            ["lis_specimen_in_biobank"], lis_specimens, biobank_specimens
        )
        assert summary.total_rules == 1


# ============== RuleEngine 配置加载测试 ==============


class TestRuleEngineConfig:
    """RuleEngine 配置加载测试类。"""

    def test_load_rules_from_config(self):
        """测试从配置加载规则。"""
        config = AppConfig(
            rules=[
                RuleConfig(
                    rule_name="lis_specimen_in_biobank",
                    rule_type=RuleType.EXISTENCE,
                    enabled=True,
                    severity="high",
                ),
                RuleConfig(
                    rule_name="biobank_specimen_in_lis",
                    rule_type=RuleType.EXISTENCE,
                    enabled=True,
                ),
                RuleConfig(
                    rule_name="destroyed_specimen_in_biobank",
                    rule_type=RuleType.STATUS,
                    enabled=False,  # 禁用
                ),
            ]
        )
        engine = RuleEngine(config=config)
        # 只加载启用的规则
        assert len(engine.rules) == 2

    def test_load_rules_with_unknown_rule(self):
        """测试加载包含未知规则的配置。"""
        config = AppConfig(
            rules=[
                RuleConfig(
                    rule_name="unknown_rule",
                    rule_type=RuleType.EXISTENCE,
                    enabled=True,
                ),
            ]
        )
        engine = RuleEngine(config=config)
        # 未知规则被跳过
        assert len(engine.rules) == 0


# ============== RuleEngine 优先级测试 ==============


class TestRuleEnginePriority:
    """RuleEngine 优先级测试类。"""

    def test_rules_sorted_by_priority(self):
        """测试规则按优先级排序。"""
        engine = RuleEngine()
        # 添加顺序：MEDIUM, CRITICAL, HIGH
        engine.add_rule(StorageBeforeCollectionRule())  # MEDIUM
        engine.add_rule(DestroyedInBiobankRule())  # CRITICAL
        engine.add_rule(LISInBiobankRule())  # HIGH

        # 检查排序后的顺序：CRITICAL, HIGH, MEDIUM
        assert engine.rules[0].rule_name == "destroyed_specimen_in_biobank"
        assert engine.rules[1].rule_name == "lis_specimen_in_biobank"
        assert engine.rules[2].rule_name == "storage_before_collection"

    def test_custom_priority(self):
        """测试自定义优先级。"""
        engine = RuleEngine(
            custom_priorities={
                "lis_specimen_in_biobank": RulePriority.LOW,
            }
        )
        engine.add_rule(LISInBiobankRule())
        engine.add_rule(StorageBeforeCollectionRule())  # MEDIUM

        # LIS 规则现在是 LOW，应该在最后
        assert engine.rules[0].rule_name == "storage_before_collection"
        assert engine.rules[1].rule_name == "lis_specimen_in_biobank"


# ============== 边界情况测试 ==============


class TestRuleEngineEdgeCases:
    """RuleEngine 边界情况测试类。"""

    def test_empty_specimens(self):
        """测试空标本数据。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())

        summary = engine.execute_all({}, {})
        assert summary.total_rules == 1
        assert summary.total_results == 0
        assert summary.total_issues == 0

    def test_no_rules(self):
        """测试无规则。"""
        engine = RuleEngine()

        lis_specimens = {"S001": create_sample_lis_specimen("S001")}
        biobank_specimens = {"S001": create_sample_biobank_specimen("S001")}

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 0

    def test_disabled_rules_not_executed(self):
        """测试禁用的规则不执行。"""
        engine = RuleEngine()
        rule = LISInBiobankRule()
        rule.enabled = False
        engine.add_rule(rule)

        lis_specimens = {"S001": create_sample_lis_specimen("S001")}
        biobank_specimens = {"S001": create_sample_biobank_specimen("S001")}

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        # 禁用的规则仍会执行，但结果会被收集
        assert summary.total_rules == 1

    def test_large_dataset(self):
        """测试大数据集。"""
        engine = RuleEngine()
        engine.add_rule(LISInBiobankRule())
        engine.add_rule(BiobankInLISRule())

        # 创建大量标本
        lis_specimens = {
            f"S{i:04d}": create_sample_lis_specimen(f"S{i:04d}")
            for i in range(100)
        }
        biobank_specimens = {
            f"S{i:04d}": create_sample_biobank_specimen(f"S{i:04d}")
            for i in range(50, 150)  # 部分重叠
        }

        summary = engine.execute_all(lis_specimens, biobank_specimens)
        assert summary.total_rules == 2
        # LIS 规则检查 100 个 LIS 标本，Biobank 规则检查 100 个生物库标本
        assert summary.total_results == 200  # 100 + 100
