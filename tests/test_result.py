# -*- coding: utf-8 -*-
"""检测结果数据模型单元测试。"""

import pytest
from datetime import datetime
import json

from src.models.result import (
    RuleType,
    Severity,
    DetectionResult,
    SeverityStats,
    RuleTypeStats,
    SummaryReport,
)


class TestRuleTypeEnum:
    """规则类型枚举测试。"""

    def test_rule_type_values(self):
        """测试规则类型枚举值。"""
        assert RuleType.EXISTENCE.value == "existence"
        assert RuleType.STATUS.value == "status"
        assert RuleType.TIME.value == "time"
        assert RuleType.CROSS_SYSTEM.value == "cross_system"
        assert RuleType.PROJECT.value == "project"

    def test_rule_type_from_string(self):
        """测试从字符串创建规则类型。"""
        assert RuleType("existence") == RuleType.EXISTENCE
        assert RuleType("status") == RuleType.STATUS
        assert RuleType("time") == RuleType.TIME

    def test_rule_type_invalid(self):
        """测试无效规则类型。"""
        with pytest.raises(ValueError):
            RuleType("invalid")


class TestSeverityEnum:
    """严重程度枚举测试。"""

    def test_severity_values(self):
        """测试严重程度枚举值。"""
        assert Severity.CRITICAL.value == "critical"
        assert Severity.HIGH.value == "high"
        assert Severity.MEDIUM.value == "medium"
        assert Severity.LOW.value == "low"
        assert Severity.NONE.value == "none"

    def test_severity_from_string(self):
        """测试从字符串创建严重程度。"""
        assert Severity("critical") == Severity.CRITICAL
        assert Severity("high") == Severity.HIGH
        assert Severity("medium") == Severity.MEDIUM

    def test_severity_invalid(self):
        """测试无效严重程度。"""
        with pytest.raises(ValueError):
            Severity("invalid")


class TestDetectionResult:
    """检测结果测试。"""

    def test_init_basic(self):
        """测试基本初始化。"""
        result = DetectionResult(
            rule_name="test_rule",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.HIGH,
        )
        assert result.rule_name == "test_rule"
        assert result.rule_type == RuleType.EXISTENCE
        assert result.specimen_id == "SPEC001"
        assert result.severity == Severity.HIGH
        assert result.description == ""
        assert result.details == {}
        assert result.source_systems == []
        assert result.recommendations == []
        assert isinstance(result.detected_time, datetime)

    def test_init_full(self):
        """测试完整初始化。"""
        now = datetime.now()
        result = DetectionResult(
            rule_name="test_rule",
            rule_type=RuleType.STATUS,
            specimen_id="SPEC002",
            severity=Severity.CRITICAL,
            description="测试描述",
            details={"key": "value"},
            source_systems=["LIS", "Biobank"],
            recommendations=["建议1", "建议2"],
            detected_time=now,
        )
        assert result.rule_name == "test_rule"
        assert result.rule_type == RuleType.STATUS
        assert result.specimen_id == "SPEC002"
        assert result.severity == Severity.CRITICAL
        assert result.description == "测试描述"
        assert result.details == {"key": "value"}
        assert result.source_systems == ["LIS", "Biobank"]
        assert result.recommendations == ["建议1", "建议2"]
        assert result.detected_time == now

    def test_init_empty_rule_name(self):
        """测试空规则名称。"""
        with pytest.raises(ValueError, match="规则名称不能为空"):
            DetectionResult(
                rule_name="",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.HIGH,
            )

    def test_init_empty_specimen_id(self):
        """测试空标本编号。"""
        with pytest.raises(ValueError, match="标本编号不能为空"):
            DetectionResult(
                rule_name="test_rule",
                rule_type=RuleType.EXISTENCE,
                specimen_id="",
                severity=Severity.HIGH,
            )

    def test_to_dict(self):
        """测试转换为字典。"""
        result = DetectionResult(
            rule_name="test_rule",
            rule_type=RuleType.TIME,
            specimen_id="SPEC003",
            severity=Severity.MEDIUM,
            description="测试描述",
            details={"key": "value"},
            source_systems=["LIS"],
            recommendations=["建议"],
        )
        d = result.to_dict()
        assert d["rule_name"] == "test_rule"
        assert d["rule_type"] == "time"
        assert d["specimen_id"] == "SPEC003"
        assert d["severity"] == "medium"
        assert d["description"] == "测试描述"
        assert d["details"] == {"key": "value"}
        assert d["source_systems"] == ["LIS"]
        assert d["recommendations"] == ["建议"]
        assert "detected_time" in d

    def test_from_dict(self):
        """测试从字典创建。"""
        data = {
            "rule_name": "test_rule",
            "rule_type": "existence",
            "specimen_id": "SPEC004",
            "severity": "high",
            "description": "测试描述",
            "details": {"key": "value"},
            "source_systems": ["Biobank"],
            "recommendations": ["建议"],
            "detected_time": "2024-01-15T10:30:00",
        }
        result = DetectionResult.from_dict(data)
        assert result.rule_name == "test_rule"
        assert result.rule_type == RuleType.EXISTENCE
        assert result.specimen_id == "SPEC004"
        assert result.severity == Severity.HIGH
        assert result.description == "测试描述"
        assert result.details == {"key": "value"}
        assert result.source_systems == ["Biobank"]
        assert result.recommendations == ["建议"]

    def test_to_json(self):
        """测试转换为 JSON。"""
        result = DetectionResult(
            rule_name="test_rule",
            rule_type=RuleType.PROJECT,
            specimen_id="SPEC005",
            severity=Severity.LOW,
            description="测试描述",
        )
        json_str = result.to_json()
        assert isinstance(json_str, str)
        data = json.loads(json_str)
        assert data["rule_name"] == "test_rule"
        assert data["specimen_id"] == "SPEC005"

    def test_from_json(self):
        """测试从 JSON 创建。"""
        json_str = '''{
            "rule_name": "test_rule",
            "rule_type": "status",
            "specimen_id": "SPEC006",
            "severity": "critical",
            "description": "测试描述",
            "details": {},
            "source_systems": [],
            "recommendations": []
        }'''
        result = DetectionResult.from_json(json_str)
        assert result.rule_name == "test_rule"
        assert result.rule_type == RuleType.STATUS
        assert result.specimen_id == "SPEC006"
        assert result.severity == Severity.CRITICAL

    def test_is_critical(self):
        """测试是否为严重问题。"""
        critical = DetectionResult(
            rule_name="test",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.CRITICAL,
        )
        high = DetectionResult(
            rule_name="test",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC002",
            severity=Severity.HIGH,
        )
        assert critical.is_critical() is True
        assert high.is_critical() is False

    def test_is_high_risk(self):
        """测试是否为高风险问题。"""
        critical = DetectionResult(
            rule_name="test",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.CRITICAL,
        )
        high = DetectionResult(
            rule_name="test",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC002",
            severity=Severity.HIGH,
        )
        medium = DetectionResult(
            rule_name="test",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC003",
            severity=Severity.MEDIUM,
        )
        assert critical.is_high_risk() is True
        assert high.is_high_risk() is True
        assert medium.is_high_risk() is False

    def test_serialization_roundtrip(self):
        """测试序列化往返。"""
        original = DetectionResult(
            rule_name="test_rule",
            rule_type=RuleType.CROSS_SYSTEM,
            specimen_id="SPEC007",
            severity=Severity.HIGH,
            description="测试描述",
            details={"key": "value", "number": 123},
            source_systems=["LIS", "Biobank"],
            recommendations=["建议1", "建议2"],
        )
        json_str = original.to_json()
        restored = DetectionResult.from_json(json_str)
        assert restored.rule_name == original.rule_name
        assert restored.rule_type == original.rule_type
        assert restored.specimen_id == original.specimen_id
        assert restored.severity == original.severity
        assert restored.description == original.description
        assert restored.details == original.details
        assert restored.source_systems == original.source_systems
        assert restored.recommendations == original.recommendations


class TestSeverityStats:
    """严重程度统计测试。"""

    def test_init_default(self):
        """测试默认初始化。"""
        stats = SeverityStats()
        assert stats.critical == 0
        assert stats.high == 0
        assert stats.medium == 0
        assert stats.low == 0
        assert stats.none == 0

    def test_init_with_values(self):
        """测试带值初始化。"""
        stats = SeverityStats(critical=1, high=2, medium=3, low=4, none=5)
        assert stats.critical == 1
        assert stats.high == 2
        assert stats.medium == 3
        assert stats.low == 4
        assert stats.none == 5

    def test_to_dict(self):
        """测试转换为字典。"""
        stats = SeverityStats(critical=1, high=2, medium=3, low=4, none=5)
        d = stats.to_dict()
        assert d == {"critical": 1, "high": 2, "medium": 3, "low": 4, "none": 5}

    def test_from_dict(self):
        """测试从字典创建。"""
        d = {"critical": 2, "high": 3, "medium": 4, "low": 5, "none": 6}
        stats = SeverityStats.from_dict(d)
        assert stats.critical == 2
        assert stats.high == 3
        assert stats.medium == 4
        assert stats.low == 5
        assert stats.none == 6

    def test_total_issues(self):
        """测试问题总数。"""
        stats = SeverityStats(critical=1, high=2, medium=3, low=4, none=5)
        assert stats.total_issues() == 10

    def test_add_severity(self):
        """测试添加严重程度。"""
        stats = SeverityStats()
        stats.add_severity(Severity.CRITICAL)
        stats.add_severity(Severity.HIGH)
        stats.add_severity(Severity.HIGH)
        stats.add_severity(Severity.MEDIUM)
        stats.add_severity(Severity.NONE)
        assert stats.critical == 1
        assert stats.high == 2
        assert stats.medium == 1
        assert stats.low == 0
        assert stats.none == 1


class TestRuleTypeStats:
    """规则类型统计测试。"""

    def test_init_default(self):
        """测试默认初始化。"""
        stats = RuleTypeStats()
        assert stats.existence == 0
        assert stats.status == 0
        assert stats.time == 0
        assert stats.cross_system == 0
        assert stats.project == 0

    def test_init_with_values(self):
        """测试带值初始化。"""
        stats = RuleTypeStats(existence=1, status=2, time=3, cross_system=4, project=5)
        assert stats.existence == 1
        assert stats.status == 2
        assert stats.time == 3
        assert stats.cross_system == 4
        assert stats.project == 5

    def test_to_dict(self):
        """测试转换为字典。"""
        stats = RuleTypeStats(existence=1, status=2, time=3, cross_system=4, project=5)
        d = stats.to_dict()
        assert d == {"existence": 1, "status": 2, "time": 3, "cross_system": 4, "project": 5}

    def test_from_dict(self):
        """测试从字典创建。"""
        d = {"existence": 2, "status": 3, "time": 4, "cross_system": 5, "project": 6}
        stats = RuleTypeStats.from_dict(d)
        assert stats.existence == 2
        assert stats.status == 3
        assert stats.time == 4
        assert stats.cross_system == 5
        assert stats.project == 6

    def test_total_issues(self):
        """测试问题总数。"""
        stats = RuleTypeStats(existence=1, status=2, time=3, cross_system=4, project=5)
        assert stats.total_issues() == 15

    def test_add_rule_type(self):
        """测试添加规则类型。"""
        stats = RuleTypeStats()
        stats.add_rule_type(RuleType.EXISTENCE)
        stats.add_rule_type(RuleType.STATUS)
        stats.add_rule_type(RuleType.STATUS)
        stats.add_rule_type(RuleType.TIME)
        stats.add_rule_type(RuleType.CROSS_SYSTEM)
        stats.add_rule_type(RuleType.PROJECT)
        assert stats.existence == 1
        assert stats.status == 2
        assert stats.time == 1
        assert stats.cross_system == 1
        assert stats.project == 1


class TestSummaryReport:
    """汇总报告测试。"""

    def test_init_default(self):
        """测试默认初始化。"""
        report = SummaryReport()
        assert report.total_specimens == 0
        assert report.total_issues == 0
        assert isinstance(report.by_severity, SeverityStats)
        assert isinstance(report.by_rule_type, RuleTypeStats)
        assert report.results == []
        assert isinstance(report.detected_time, datetime)
        assert report.execution_time_ms == 0
        assert report.metadata == {}

    def test_init_with_values(self):
        """测试带值初始化。"""
        now = datetime.now()
        report = SummaryReport(
            total_specimens=100,
            total_issues=10,
            by_severity=SeverityStats(critical=2, high=3, medium=3, low=2),
            by_rule_type=RuleTypeStats(existence=4, status=3, time=3),
            execution_time_ms=1500,
            metadata={"version": "1.0"},
            detected_time=now,
        )
        assert report.total_specimens == 100
        assert report.total_issues == 10
        assert report.by_severity.critical == 2
        assert report.by_rule_type.existence == 4
        assert report.execution_time_ms == 1500
        assert report.metadata == {"version": "1.0"}
        assert report.detected_time == now

    def test_to_dict(self):
        """测试转换为字典。"""
        report = SummaryReport(
            total_specimens=50,
            total_issues=5,
            by_severity=SeverityStats(critical=1, high=2, medium=1, low=1),
            by_rule_type=RuleTypeStats(existence=2, status=2, time=1),
            execution_time_ms=500,
        )
        d = report.to_dict()
        assert d["total_specimens"] == 50
        assert d["total_issues"] == 5
        assert d["by_severity"]["critical"] == 1
        assert d["by_rule_type"]["existence"] == 2
        assert d["execution_time_ms"] == 500

    def test_from_dict(self):
        """测试从字典创建。"""
        data = {
            "total_specimens": 100,
            "total_issues": 10,
            "by_severity": {"critical": 2, "high": 3, "medium": 3, "low": 2, "none": 0},
            "by_rule_type": {"existence": 4, "status": 3, "time": 3, "cross_system": 0, "project": 0},
            "results": [
                {
                    "rule_name": "rule1",
                    "rule_type": "existence",
                    "specimen_id": "SPEC001",
                    "severity": "high",
                    "description": "测试",
                    "details": {},
                    "source_systems": [],
                    "recommendations": [],
                }
            ],
            "execution_time_ms": 1000,
            "metadata": {"key": "value"},
        }
        report = SummaryReport.from_dict(data)
        assert report.total_specimens == 100
        assert report.total_issues == 10
        assert report.by_severity.critical == 2
        assert report.by_rule_type.existence == 4
        assert len(report.results) == 1
        assert report.results[0].rule_name == "rule1"

    def test_to_json(self):
        """测试转换为 JSON。"""
        report = SummaryReport(
            total_specimens=50,
            total_issues=5,
            execution_time_ms=500,
        )
        json_str = report.to_json()
        assert isinstance(json_str, str)
        data = json.loads(json_str)
        assert data["total_specimens"] == 50

    def test_from_json(self):
        """测试从 JSON 创建。"""
        json_str = '''{
            "total_specimens": 100,
            "total_issues": 0,
            "by_severity": {"critical": 0, "high": 0, "medium": 0, "low": 0, "none": 0},
            "by_rule_type": {"existence": 0, "status": 0, "time": 0, "cross_system": 0, "project": 0},
            "results": [],
            "execution_time_ms": 0,
            "metadata": {}
        }'''
        report = SummaryReport.from_json(json_str)
        assert report.total_specimens == 100
        assert report.total_issues == 0

    def test_add_result(self):
        """测试添加检测结果。"""
        report = SummaryReport(total_specimens=10)
        result = DetectionResult(
            rule_name="test_rule",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.HIGH,
            description="测试问题",
        )
        report.add_result(result)
        assert report.total_issues == 1
        assert len(report.results) == 1
        assert report.by_severity.high == 1
        assert report.by_rule_type.existence == 1

    def test_add_results(self):
        """测试批量添加检测结果。"""
        report = SummaryReport(total_specimens=10)
        results = [
            DetectionResult(
                rule_name="rule1",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.CRITICAL,
            ),
            DetectionResult(
                rule_name="rule2",
                rule_type=RuleType.STATUS,
                specimen_id="SPEC002",
                severity=Severity.HIGH,
            ),
            DetectionResult(
                rule_name="rule3",
                rule_type=RuleType.TIME,
                specimen_id="SPEC003",
                severity=Severity.MEDIUM,
            ),
        ]
        report.add_results(results)
        assert report.total_issues == 3
        assert len(report.results) == 3
        assert report.by_severity.critical == 1
        assert report.by_severity.high == 1
        assert report.by_severity.medium == 1
        assert report.by_rule_type.existence == 1
        assert report.by_rule_type.status == 1
        assert report.by_rule_type.time == 1

    def test_get_results_by_severity(self):
        """测试按严重程度获取结果。"""
        report = SummaryReport()
        results = [
            DetectionResult(
                rule_name="rule1",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.CRITICAL,
            ),
            DetectionResult(
                rule_name="rule2",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC002",
                severity=Severity.CRITICAL,
            ),
            DetectionResult(
                rule_name="rule3",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC003",
                severity=Severity.HIGH,
            ),
        ]
        report.add_results(results)
        critical_results = report.get_results_by_severity(Severity.CRITICAL)
        assert len(critical_results) == 2
        high_results = report.get_results_by_severity(Severity.HIGH)
        assert len(high_results) == 1

    def test_get_results_by_rule_type(self):
        """测试按规则类型获取结果。"""
        report = SummaryReport()
        results = [
            DetectionResult(
                rule_name="rule1",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.HIGH,
            ),
            DetectionResult(
                rule_name="rule2",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC002",
                severity=Severity.HIGH,
            ),
            DetectionResult(
                rule_name="rule3",
                rule_type=RuleType.STATUS,
                specimen_id="SPEC003",
                severity=Severity.HIGH,
            ),
        ]
        report.add_results(results)
        existence_results = report.get_results_by_rule_type(RuleType.EXISTENCE)
        assert len(existence_results) == 2
        status_results = report.get_results_by_rule_type(RuleType.STATUS)
        assert len(status_results) == 1

    def test_get_results_by_specimen(self):
        """测试按标本编号获取结果。"""
        report = SummaryReport()
        results = [
            DetectionResult(
                rule_name="rule1",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.HIGH,
            ),
            DetectionResult(
                rule_name="rule2",
                rule_type=RuleType.STATUS,
                specimen_id="SPEC001",
                severity=Severity.MEDIUM,
            ),
            DetectionResult(
                rule_name="rule3",
                rule_type=RuleType.TIME,
                specimen_id="SPEC002",
                severity=Severity.HIGH,
            ),
        ]
        report.add_results(results)
        spec001_results = report.get_results_by_specimen("SPEC001")
        assert len(spec001_results) == 2
        spec002_results = report.get_results_by_specimen("SPEC002")
        assert len(spec002_results) == 1

    def test_has_critical_issues(self):
        """测试是否有严重问题。"""
        report1 = SummaryReport()
        report1.add_result(DetectionResult(
            rule_name="rule1",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.CRITICAL,
        ))
        assert report1.has_critical_issues() is True

        report2 = SummaryReport()
        report2.add_result(DetectionResult(
            rule_name="rule2",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC002",
            severity=Severity.HIGH,
        ))
        assert report2.has_critical_issues() is False

    def test_has_high_risk_issues(self):
        """测试是否有高风险问题。"""
        report1 = SummaryReport()
        report1.add_result(DetectionResult(
            rule_name="rule1",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.HIGH,
        ))
        assert report1.has_high_risk_issues() is True

        report2 = SummaryReport()
        report2.add_result(DetectionResult(
            rule_name="rule2",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC002",
            severity=Severity.MEDIUM,
        ))
        assert report2.has_high_risk_issues() is False

    def test_get_issue_ratio(self):
        """测试问题比例。"""
        report = SummaryReport(total_specimens=100)
        report.add_result(DetectionResult(
            rule_name="rule1",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.HIGH,
        ))
        report.add_result(DetectionResult(
            rule_name="rule2",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC002",
            severity=Severity.HIGH,
        ))
        assert report.get_issue_ratio() == 0.02

    def test_get_issue_ratio_zero_specimens(self):
        """测试零标本的问题比例。"""
        report = SummaryReport(total_specimens=0)
        assert report.get_issue_ratio() == 0.0

    def test_get_summary_text(self):
        """测试摘要文本。"""
        report = SummaryReport(
            total_specimens=100,
            total_issues=10,
            by_severity=SeverityStats(critical=2, high=3, medium=3, low=2),
            by_rule_type=RuleTypeStats(existence=4, status=3, time=3),
            execution_time_ms=1500,
        )
        text = report.get_summary_text()
        assert "标本总数: 100" in text
        assert "问题总数: 10" in text
        assert "严重: 2" in text
        assert "高风险: 3" in text
        assert "存在性规则: 4" in text
        assert "执行耗时: 1500 ms" in text

    def test_get_top_issues(self):
        """测试获取最严重的问题。"""
        report = SummaryReport()
        results = [
            DetectionResult(
                rule_name="rule1",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.LOW,
            ),
            DetectionResult(
                rule_name="rule2",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC002",
                severity=Severity.CRITICAL,
            ),
            DetectionResult(
                rule_name="rule3",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC003",
                severity=Severity.HIGH,
            ),
            DetectionResult(
                rule_name="rule4",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC004",
                severity=Severity.MEDIUM,
            ),
        ]
        report.add_results(results)
        top_issues = report.get_top_issues(2)
        assert len(top_issues) == 2
        assert top_issues[0].severity == Severity.CRITICAL
        assert top_issues[1].severity == Severity.HIGH

    def test_get_unique_specimen_ids(self):
        """测试获取唯一标本编号。"""
        report = SummaryReport()
        results = [
            DetectionResult(
                rule_name="rule1",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.HIGH,
            ),
            DetectionResult(
                rule_name="rule2",
                rule_type=RuleType.STATUS,
                specimen_id="SPEC001",
                severity=Severity.MEDIUM,
            ),
            DetectionResult(
                rule_name="rule3",
                rule_type=RuleType.TIME,
                specimen_id="SPEC002",
                severity=Severity.HIGH,
            ),
        ]
        report.add_results(results)
        unique_ids = report.get_unique_specimen_ids()
        assert len(unique_ids) == 2
        assert "SPEC001" in unique_ids
        assert "SPEC002" in unique_ids

    def test_serialization_roundtrip(self):
        """测试序列化往返。"""
        original = SummaryReport(
            total_specimens=100,
            total_issues=5,
            by_severity=SeverityStats(critical=1, high=2, medium=1, low=1),
            by_rule_type=RuleTypeStats(existence=2, status=2, time=1),
            execution_time_ms=1000,
            metadata={"version": "1.0"},
        )
        original.add_result(DetectionResult(
            rule_name="test_rule",
            rule_type=RuleType.EXISTENCE,
            specimen_id="SPEC001",
            severity=Severity.CRITICAL,
            description="测试描述",
        ))
        json_str = original.to_json()
        restored = SummaryReport.from_json(json_str)
        assert restored.total_specimens == original.total_specimens
        assert restored.total_issues == original.total_issues
        assert restored.by_severity.critical == original.by_severity.critical
        assert restored.by_rule_type.existence == original.by_rule_type.existence
        assert restored.execution_time_ms == original.execution_time_ms
        assert restored.metadata == original.metadata
        assert len(restored.results) == len(original.results)


class TestIntegration:
    """集成测试。"""

    def test_full_workflow(self):
        """测试完整工作流。"""
        # 创建汇总报告
        report = SummaryReport(
            total_specimens=1000,
            metadata={"project": "specimen-trace-tool", "version": "1.0"},
        )

        # 添加检测结果
        results = [
            DetectionResult(
                rule_name="LIS_IN_BIOBANK",
                rule_type=RuleType.EXISTENCE,
                specimen_id="SPEC001",
                severity=Severity.HIGH,
                description="LIS 标本在生物库中存在",
                details={"lis_time": "2024-01-01", "biobank_time": "2024-01-02"},
                source_systems=["LIS", "Biobank"],
                recommendations=["核查知情同意书", "核实伦理审批"],
            ),
            DetectionResult(
                rule_name="DESTROYED_IN_BIOBANK",
                rule_type=RuleType.STATUS,
                specimen_id="SPEC002",
                severity=Severity.CRITICAL,
                description="已销毁标本在生物库中存在",
                details={"destroy_time": "2024-01-01", "storage_time": "2024-01-02"},
                source_systems=["LIS", "Biobank"],
                recommendations=["立即核查违规入库原因", "移除入库记录"],
            ),
            DetectionResult(
                rule_name="STORAGE_BEFORE_COLLECTION",
                rule_type=RuleType.TIME,
                specimen_id="SPEC003",
                severity=Severity.MEDIUM,
                description="入库时间早于采集时间",
                details={"storage_time": "2024-01-01", "collection_time": "2024-01-02"},
                source_systems=["Biobank"],
                recommendations=["核查时间录入准确性"],
            ),
        ]
        report.add_results(results)

        # 验证统计
        assert report.total_issues == 3
        assert report.by_severity.critical == 1
        assert report.by_severity.high == 1
        assert report.by_severity.medium == 1
        assert report.by_rule_type.existence == 1
        assert report.by_rule_type.status == 1
        assert report.by_rule_type.time == 1

        # 验证查询
        critical_issues = report.get_results_by_severity(Severity.CRITICAL)
        assert len(critical_issues) == 1
        assert critical_issues[0].specimen_id == "SPEC002"

        # 验证序列化
        json_str = report.to_json()
        restored = SummaryReport.from_json(json_str)
        assert restored.total_issues == report.total_issues
        assert len(restored.results) == len(report.results)

    def test_real_world_scenario(self):
        """测试真实场景。"""
        # 模拟真实检测结果
        report = SummaryReport(
            total_specimens=500,
            execution_time_ms=2500,
            metadata={
                "detection_time": datetime.now().isoformat(),
                "config": {"enable_set_detection": True, "enable_time_detection": True},
            },
        )

        # 添加多种类型的问题
        for i in range(10):
            report.add_result(DetectionResult(
                rule_name="BIOBANK_ONLY",
                rule_type=RuleType.EXISTENCE,
                specimen_id=f"SPEC{i:03d}",
                severity=Severity.HIGH if i < 3 else Severity.MEDIUM,
                description=f"生物库独有标本 SPEC{i:03d}",
                source_systems=["Biobank"],
                recommendations=["核查标本来源"],
            ))

        for i in range(5):
            report.add_result(DetectionResult(
                rule_name="TIME_PARADOX",
                rule_type=RuleType.TIME,
                specimen_id=f"SPEC{i:03d}",
                severity=Severity.MEDIUM,
                description="时间序异常",
                source_systems=["LIS", "Biobank"],
                recommendations=["核查时间记录"],
            ))

        # 验证统计
        assert report.total_issues == 15
        assert report.by_severity.high == 3
        assert report.by_severity.medium == 12
        assert report.by_rule_type.existence == 10
        assert report.by_rule_type.time == 5

        # 获取摘要
        summary = report.get_summary_text()
        assert "问题总数: 15" in summary

        # 获取最严重问题
        top_issues = report.get_top_issues(5)
        assert len(top_issues) == 5
        assert all(i.severity == Severity.HIGH for i in top_issues[:3])
