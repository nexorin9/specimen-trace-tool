# -*- coding: utf-8 -*-
"""规则引擎核心实现。

实现规则加载、执行、结果收集等核心功能。
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from ..models.config import AppConfig, RuleConfig, RuleType
from ..models.project import ResearchProject
from ..models.specimen import BiobankSpecimen, LISSpecimen
from ..rules import (
    BiobankInLISRule,
    DestroyedInBiobankRule,
    ExistenceRule,
    ExistenceRuleResult,
    ExistenceRuleType,
    LISInBiobankRule,
    ProjectSpecimensRule,
    StatusConflictRule,
    StatusRule,
    StatusRuleResult,
    StatusRuleType,
    StorageBeforeCollectionRule,
    TimeRule,
    TimeRuleResult,
    TimeRuleType,
    WithdrawBeforeStorageRule,
)


class RulePriority(Enum):
    """规则优先级枚举。

    用于确定规则执行顺序，优先级高的规则先执行。
    """

    CRITICAL = 1  # 关键规则：必须首先执行
    HIGH = 2  # 高优先级：重要规则
    MEDIUM = 3  # 中优先级：一般规则
    LOW = 4  # 低优先级：辅助规则


@dataclass
class RuleExecutionResult:
    """单条规则执行结果。

    记录单条规则的执行结果，包括检测结果和执行信息。

    Attributes:
        rule_name: 规则名称
        rule_type: 规则类型
        results: 检测结果列表
        execution_time: 执行时间
        duration_ms: 执行耗时（毫秒）
        success: 是否执行成功
        error_message: 错误信息（如果失败）
    """

    rule_name: str
    rule_type: str
    results: List[Dict[str, Any]] = field(default_factory=list)
    execution_time: datetime = field(default_factory=datetime.now)
    duration_ms: float = 0.0
    success: bool = True
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """将结果转换为字典。

        Returns:
            包含结果信息的字典
        """
        return {
            "rule_name": self.rule_name,
            "rule_type": self.rule_type,
            "results": self.results,
            "execution_time": (self.execution_time.isoformat() if self.execution_time else None),
            "duration_ms": self.duration_ms,
            "success": self.success,
            "error_message": self.error_message,
        }

    def get_issue_count(self) -> int:
        """获取问题数量。

        Returns:
            不合规的检测结果数量
        """
        return sum(1 for r in self.results if not r.get("is_compliant", True))

    def get_high_severity_count(self) -> int:
        """获取高严重程度问题数量。

        Returns:
            高严重程度问题数量
        """
        return sum(
            1
            for r in self.results
            if not r.get("is_compliant", True) and r.get("severity") == "high"
        )


@dataclass
class RuleExecutionSummary:
    """规则执行汇总结果。

    汇总所有规则的执行结果。

    Attributes:
        total_rules: 执行的规则总数
        successful_rules: 执行成功的规则数
        failed_rules: 执行失败的规则数
        total_results: 检测结果总数
        total_issues: 问题总数
        high_severity_issues: 高严重程度问题数
        medium_severity_issues: 中严重程度问题数
        low_severity_issues: 低严重程度问题数
        execution_time: 执行时间
        total_duration_ms: 总执行耗时（毫秒）
        rule_results: 各规则执行结果
    """

    total_rules: int = 0
    successful_rules: int = 0
    failed_rules: int = 0
    total_results: int = 0
    total_issues: int = 0
    high_severity_issues: int = 0
    medium_severity_issues: int = 0
    low_severity_issues: int = 0
    execution_time: datetime = field(default_factory=datetime.now)
    total_duration_ms: float = 0.0
    rule_results: List[RuleExecutionResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """将汇总结果转换为字典。

        Returns:
            包含汇总信息的字典
        """
        return {
            "total_rules": self.total_rules,
            "successful_rules": self.successful_rules,
            "failed_rules": self.failed_rules,
            "total_results": self.total_results,
            "total_issues": self.total_issues,
            "high_severity_issues": self.high_severity_issues,
            "medium_severity_issues": self.medium_severity_issues,
            "low_severity_issues": self.low_severity_issues,
            "execution_time": (self.execution_time.isoformat() if self.execution_time else None),
            "total_duration_ms": self.total_duration_ms,
            "rule_results": [r.to_dict() for r in self.rule_results],
        }

    def add_rule_result(self, result: RuleExecutionResult) -> None:
        """添加规则执行结果。

        Args:
            result: 规则执行结果
        """
        self.rule_results.append(result)
        self.total_rules += 1
        self.total_results += len(result.results)

        if result.success:
            self.successful_rules += 1
        else:
            self.failed_rules += 1

        # 统计问题数量
        for r in result.results:
            if not r.get("is_compliant", True):
                self.total_issues += 1
                severity = r.get("severity", "medium")
                if severity == "high":
                    self.high_severity_issues += 1
                elif severity == "medium":
                    self.medium_severity_issues += 1
                else:
                    self.low_severity_issues += 1

        self.total_duration_ms += result.duration_ms


class RuleEngine:
    """规则引擎类。

    负责加载、管理和执行检测规则。

    Attributes:
        config: 应用配置
        rules: 已加载的规则实例列表
        rule_priorities: 规则优先级映射
    """

    # 规则类型到优先级的默认映射
    DEFAULT_PRIORITIES: Dict[str, RulePriority] = {
        "lis_specimen_in_biobank": RulePriority.HIGH,
        "biobank_specimen_in_lis": RulePriority.HIGH,
        "project_specimens_existence": RulePriority.MEDIUM,
        "destroyed_specimen_in_biobank": RulePriority.CRITICAL,
        "status_conflict": RulePriority.HIGH,
        "storage_before_collection": RulePriority.MEDIUM,
        "withdraw_before_storage": RulePriority.MEDIUM,
    }

    # 规则类型到规则类的映射
    RULE_CLASS_MAP: Dict[str, type] = {
        "lis_specimen_in_biobank": LISInBiobankRule,
        "biobank_specimen_in_lis": BiobankInLISRule,
        "project_specimens_existence": ProjectSpecimensRule,
        "destroyed_specimen_in_biobank": DestroyedInBiobankRule,
        "status_conflict": StatusConflictRule,
        "storage_before_collection": StorageBeforeCollectionRule,
        "withdraw_before_storage": WithdrawBeforeStorageRule,
    }

    def __init__(
        self,
        config: Optional[AppConfig] = None,
        custom_priorities: Optional[Dict[str, RulePriority]] = None,
    ):
        """初始化规则引擎。

        Args:
            config: 应用配置
            custom_priorities: 自定义规则优先级映射
        """
        self.config = config
        self.rules: List[Union[ExistenceRule, StatusRule, TimeRule]] = []
        self.rule_priorities: Dict[str, RulePriority] = {
            **self.DEFAULT_PRIORITIES,
            **(custom_priorities or {}),
        }
        self._rule_configs: Dict[str, RuleConfig] = {}

        if config:
            self.load_rules_from_config(config)

    def load_rules_from_config(self, config: AppConfig) -> None:
        """从配置加载规则。

        Args:
            config: 应用配置

        Raises:
            ValueError: 配置无效时抛出
        """
        self.config = config
        self.rules = []
        self._rule_configs = {}

        enabled_rules = config.get_enabled_rules()

        for rule_config in enabled_rules:
            rule_name = rule_config.rule_name
            rule_class = self.RULE_CLASS_MAP.get(rule_name)

            if rule_class is None:
                # 未知规则，跳过
                continue

            # 创建规则实例
            rule_instance = rule_class()

            # 如果配置中指定了严重程度，更新规则
            if rule_config.severity:
                rule_instance.severity = rule_config.severity

            # 如果配置中禁用了规则，跳过
            if not rule_config.enabled:
                continue

            self.rules.append(rule_instance)
            self._rule_configs[rule_name] = rule_config

        # 按优先级排序规则
        self._sort_rules_by_priority()

    def _sort_rules_by_priority(self) -> None:
        """按优先级排序规则。"""
        self.rules.sort(key=lambda r: self._get_rule_priority(r.rule_name).value)

    def _get_rule_priority(self, rule_name: str) -> RulePriority:
        """获取规则优先级。

        Args:
            rule_name: 规则名称

        Returns:
            规则优先级
        """
        return self.rule_priorities.get(rule_name, RulePriority.MEDIUM)

    def add_rule(
        self,
        rule: Union[ExistenceRule, StatusRule, TimeRule],
        priority: Optional[RulePriority] = None,
    ) -> None:
        """添加规则。

        Args:
            rule: 规则实例
            priority: 规则优先级（可选）
        """
        self.rules.append(rule)
        if priority:
            self.rule_priorities[rule.rule_name] = priority
        self._sort_rules_by_priority()

    def remove_rule(self, rule_name: str) -> bool:
        """移除规则。

        Args:
            rule_name: 规则名称

        Returns:
            是否成功移除
        """
        for i, rule in enumerate(self.rules):
            if rule.rule_name == rule_name:
                self.rules.pop(i)
                return True
        return False

    def get_rule(self, rule_name: str) -> Optional[Union[ExistenceRule, StatusRule, TimeRule]]:
        """获取规则实例。

        Args:
            rule_name: 规则名称

        Returns:
            规则实例，不存在则返回 None
        """
        for rule in self.rules:
            if rule.rule_name == rule_name:
                return rule
        return None

    def execute_rule(
        self,
        rule: Union[ExistenceRule, StatusRule, TimeRule],
        lis_specimens: Dict[str, LISSpecimen],
        biobank_specimens: Dict[str, BiobankSpecimen],
        projects: Optional[List[ResearchProject]] = None,
    ) -> RuleExecutionResult:
        """执行单条规则。

        Args:
            rule: 规则实例
            lis_specimens: LIS 标本字典
            biobank_specimens: 生物库标本字典
            projects: 科研项目列表

        Returns:
            规则执行结果
        """
        start_time = datetime.now()
        results: List[Dict[str, Any]] = []
        success = True
        error_message = None

        try:
            if isinstance(rule, LISInBiobankRule):
                # 检测 LIS 标本是否在生物库中
                for specimen_id, lis_specimen in lis_specimens.items():
                    result = rule.check(lis_specimen, biobank_specimens)
                    results.append(result.to_dict())

            elif isinstance(rule, BiobankInLISRule):
                # 检测生物库标本是否在 LIS 中
                for specimen_id, biobank_specimen in biobank_specimens.items():
                    result = rule.check(biobank_specimen, lis_specimens)
                    results.append(result.to_dict())

            elif isinstance(rule, ProjectSpecimensRule):
                # 检测科研项目标本存在性
                if projects:
                    for project in projects:
                        project_results = rule.check(project, lis_specimens, biobank_specimens)
                        for result in project_results:
                            results.append(result.to_dict())

            elif isinstance(rule, DestroyedInBiobankRule):
                # 检测已销毁标本是否在生物库中
                for specimen_id, lis_specimen in lis_specimens.items():
                    biobank_specimen = biobank_specimens.get(specimen_id)
                    result = rule.check(lis_specimen, biobank_specimen)
                    results.append(result.to_dict())

            elif isinstance(rule, StatusConflictRule):
                # 检测状态矛盾
                for specimen_id, lis_specimen in lis_specimens.items():
                    biobank_specimen = biobank_specimens.get(specimen_id)
                    if biobank_specimen:
                        result = rule.check(lis_specimen, biobank_specimen)
                        results.append(result.to_dict())

            elif isinstance(rule, StorageBeforeCollectionRule):
                # 检测入库时间早于采样时间
                for specimen_id, biobank_specimen in biobank_specimens.items():
                    lis_specimen = lis_specimens.get(specimen_id)
                    result = rule.check(biobank_specimen, lis_specimen)
                    results.append(result.to_dict())

            elif isinstance(rule, WithdrawBeforeStorageRule):
                # 检测出库时间早于入库时间
                for specimen_id, biobank_specimen in biobank_specimens.items():
                    result = rule.check(biobank_specimen)
                    results.append(result.to_dict())

        except Exception as e:
            success = False
            error_message = str(e)

        end_time = datetime.now()
        duration_ms = (end_time - start_time).total_seconds() * 1000

        return RuleExecutionResult(
            rule_name=rule.rule_name,
            rule_type=(
                rule.rule_type.value if hasattr(rule.rule_type, "value") else str(rule.rule_type)
            ),
            results=results,
            execution_time=start_time,
            duration_ms=duration_ms,
            success=success,
            error_message=error_message,
        )

    def execute_all(
        self,
        lis_specimens: Dict[str, LISSpecimen],
        biobank_specimens: Dict[str, BiobankSpecimen],
        projects: Optional[List[ResearchProject]] = None,
    ) -> RuleExecutionSummary:
        """执行所有规则。

        Args:
            lis_specimens: LIS 标本字典
            biobank_specimens: 生物库标本字典
            projects: 科研项目列表

        Returns:
            规则执行汇总结果
        """
        summary = RuleExecutionSummary()
        summary.execution_time = datetime.now()

        for rule in self.rules:
            result = self.execute_rule(rule, lis_specimens, biobank_specimens, projects)
            summary.add_rule_result(result)

        return summary

    def execute_by_type(
        self,
        rule_type: RuleType,
        lis_specimens: Dict[str, LISSpecimen],
        biobank_specimens: Dict[str, BiobankSpecimen],
        projects: Optional[List[ResearchProject]] = None,
    ) -> RuleExecutionSummary:
        """执行指定类型的规则。

        Args:
            rule_type: 规则类型
            lis_specimens: LIS 标本字典
            biobank_specimens: 生物库标本字典
            projects: 科研项目列表

        Returns:
            规则执行汇总结果
        """
        summary = RuleExecutionSummary()
        summary.execution_time = datetime.now()

        # 规则类型到规则类的映射
        type_rule_map = {
            RuleType.EXISTENCE: (ExistenceRule, ExistenceRuleType),
            RuleType.STATUS: (StatusRule, StatusRuleType),
            RuleType.TIME: (TimeRule, TimeRuleType),
        }

        rule_class, _ = type_rule_map.get(rule_type, (None, None))

        if rule_class is None:
            return summary

        for rule in self.rules:
            if isinstance(rule, rule_class):
                result = self.execute_rule(rule, lis_specimens, biobank_specimens, projects)
                summary.add_rule_result(result)

        return summary

    def execute_by_names(
        self,
        rule_names: List[str],
        lis_specimens: Dict[str, LISSpecimen],
        biobank_specimens: Dict[str, BiobankSpecimen],
        projects: Optional[List[ResearchProject]] = None,
    ) -> RuleExecutionSummary:
        """执行指定名称的规则。

        Args:
            rule_names: 规则名称列表
            lis_specimens: LIS 标本字典
            biobank_specimens: 生物库标本字典
            projects: 科研项目列表

        Returns:
            规则执行汇总结果
        """
        summary = RuleExecutionSummary()
        summary.execution_time = datetime.now()

        for rule_name in rule_names:
            rule = self.get_rule(rule_name)
            if rule:
                result = self.execute_rule(rule, lis_specimens, biobank_specimens, projects)
                summary.add_rule_result(result)

        return summary

    def get_rule_info(self) -> List[Dict[str, Any]]:
        """获取所有规则信息。

        Returns:
            规则信息列表
        """
        info_list = []
        for rule in self.rules:
            info = {
                "rule_name": rule.rule_name,
                "rule_type": (
                    rule.rule_type.value
                    if hasattr(rule.rule_type, "value")
                    else str(rule.rule_type)
                ),
                "description": rule.description,
                "severity": rule.severity,
                "enabled": rule.enabled,
                "priority": self._get_rule_priority(rule.rule_name).name,
            }
            info_list.append(info)
        return info_list

    def get_enabled_rules(self) -> List[Union[ExistenceRule, StatusRule, TimeRule]]:
        """获取所有启用的规则。

        Returns:
            启用的规则列表
        """
        return [rule for rule in self.rules if rule.enabled]

    def enable_rule(self, rule_name: str) -> bool:
        """启用规则。

        Args:
            rule_name: 规则名称

        Returns:
            是否成功启用
        """
        rule = self.get_rule(rule_name)
        if rule:
            rule.enabled = True
            return True
        return False

    def disable_rule(self, rule_name: str) -> bool:
        """禁用规则。

        Args:
            rule_name: 规则名称

        Returns:
            是否成功禁用
        """
        rule = self.get_rule(rule_name)
        if rule:
            rule.enabled = False
            return True
        return False

    def set_rule_priority(self, rule_name: str, priority: RulePriority) -> bool:
        """设置规则优先级。

        Args:
            rule_name: 规则名称
            priority: 优先级

        Returns:
            是否成功设置
        """
        rule = self.get_rule(rule_name)
        if rule:
            self.rule_priorities[rule_name] = priority
            self._sort_rules_by_priority()
            return True
        return False

    def clear_rules(self) -> None:
        """清除所有规则。"""
        self.rules = []
        self._rule_configs = {}
