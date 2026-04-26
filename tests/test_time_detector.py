# -*- coding: utf-8 -*-
"""时间序检测器单元测试。"""

import pytest
from datetime import datetime, timedelta

from src.engine.time_detector import (
    TimeDetector,
    TimeDetectionSummary,
    TimeDetectionResult,
    TimeAnomaly,
    TimeAnomalyType,
    TimeSeverity,
)
from src.models.specimen import (
    LISSpecimen,
    BiobankSpecimen,
    SpecimenStatus,
    SpecimenType,
)


class TestTimeAnomalyType:
    """TimeAnomalyType 枚举测试。"""

    def test_enum_values(self):
        """测试枚举值。"""
        assert TimeAnomalyType.STORAGE_BEFORE_COLLECTION.value == "storage_before_collection"
        assert TimeAnomalyType.WITHDRAW_BEFORE_STORAGE.value == "withdraw_before_storage"
        assert TimeAnomalyType.DESTROY_BEFORE_COLLECTION.value == "destroy_before_collection"
        assert TimeAnomalyType.TEST_BEFORE_COLLECTION.value == "test_before_collection"
        assert TimeAnomalyType.MISSING_COLLECTION_TIME.value == "missing_collection_time"
        assert TimeAnomalyType.FUTURE_TIME.value == "future_time"


class TestTimeSeverity:
    """TimeSeverity 枚举测试。"""

    def test_enum_values(self):
        """测试枚举值。"""
        assert TimeSeverity.CRITICAL.value == "critical"
        assert TimeSeverity.HIGH.value == "high"
        assert TimeSeverity.MEDIUM.value == "medium"
        assert TimeSeverity.LOW.value == "low"
        assert TimeSeverity.NONE.value == "none"


class TestTimeAnomaly:
    """TimeAnomaly 测试。"""

    def test_init(self):
        """测试初始化。"""
        anomaly = TimeAnomaly(
            anomaly_type=TimeAnomalyType.STORAGE_BEFORE_COLLECTION,
            specimen_id="SPC001",
            source_system="Biobank",
            time_field="storage_time",
            severity=TimeSeverity.CRITICAL,
            description="入库早于采集",
        )
        assert anomaly.anomaly_type == TimeAnomalyType.STORAGE_BEFORE_COLLECTION
        assert anomaly.specimen_id == "SPC001"
        assert anomaly.source_system == "Biobank"
        assert anomaly.severity == TimeSeverity.CRITICAL

    def test_to_dict(self):
        """测试转换为字典。"""
        now = datetime.now()
        anomaly = TimeAnomaly(
            anomaly_type=TimeAnomalyType.WITHDRAW_BEFORE_STORAGE,
            specimen_id="SPC002",
            source_system="Biobank",
            time_field="withdraw_time",
            actual_time=now,
            severity=TimeSeverity.HIGH,
            description="出库早于入库",
        )
        result = anomaly.to_dict()
        assert result["anomaly_type"] == "withdraw_before_storage"
        assert result["specimen_id"] == "SPC002"
        assert result["severity"] == "high"
        assert result["actual_time"] == now.isoformat()


class TestTimeDetectionResult:
    """TimeDetectionResult 测试。"""

    def test_init(self):
        """测试初始化。"""
        result = TimeDetectionResult(
            specimen_id="SPC001",
            source_system="LIS",
        )
        assert result.specimen_id == "SPC001"
        assert result.source_system == "LIS"
        assert result.anomalies == []
        assert result.is_valid() is True
        assert result.severity == TimeSeverity.NONE

    def test_add_anomaly(self):
        """测试添加异常。"""
        result = TimeDetectionResult(
            specimen_id="SPC001",
            source_system="LIS",
        )
        anomaly = TimeAnomaly(
            anomaly_type=TimeAnomalyType.TEST_BEFORE_COLLECTION,
            specimen_id="SPC001",
            source_system="LIS",
            severity=TimeSeverity.CRITICAL,
            description="检验早于采集",
        )
        result.add_anomaly(anomaly)
        assert len(result.anomalies) == 1
        assert result.is_valid() is False
        assert result.has_critical is True
        assert result.severity == TimeSeverity.CRITICAL

    def test_add_multiple_anomalies(self):
        """测试添加多个异常。"""
        result = TimeDetectionResult(
            specimen_id="SPC001",
            source_system="LIS",
        )
        anomaly1 = TimeAnomaly(
            anomaly_type=TimeAnomalyType.LONG_STORAGE_GAP,
            specimen_id="SPC001",
            source_system="Biobank",
            severity=TimeSeverity.MEDIUM,
            description="入库间隔过长",
        )
        anomaly2 = TimeAnomaly(
            anomaly_type=TimeAnomalyType.STORAGE_BEFORE_COLLECTION,
            specimen_id="SPC001",
            source_system="Biobank",
            severity=TimeSeverity.CRITICAL,
            description="入库早于采集",
        )
        result.add_anomaly(anomaly1)
        result.add_anomaly(anomaly2)
        assert len(result.anomalies) == 2
        assert result.has_critical is True
        assert result.severity == TimeSeverity.CRITICAL

    def test_to_dict(self):
        """测试转换为字典。"""
        result = TimeDetectionResult(
            specimen_id="SPC001",
            source_system="LIS",
            description="存在时间异常",
        )
        anomaly = TimeAnomaly(
            anomaly_type=TimeAnomalyType.FUTURE_TIME,
            specimen_id="SPC001",
            source_system="LIS",
            severity=TimeSeverity.HIGH,
            description="未来时间",
        )
        result.add_anomaly(anomaly)
        d = result.to_dict()
        assert d["specimen_id"] == "SPC001"
        assert d["source_system"] == "LIS"
        assert len(d["anomalies"]) == 1
        assert d["severity"] == "high"


class TestTimeDetectionSummary:
    """TimeDetectionSummary 测试。"""

    def test_init(self):
        """测试初始化。"""
        summary = TimeDetectionSummary()
        assert summary.total_specimens == 0
        assert summary.valid_count == 0
        assert summary.invalid_count == 0
        assert summary.results == []

    def test_add_valid_result(self):
        """测试添加有效结果。"""
        summary = TimeDetectionSummary()
        result = TimeDetectionResult(
            specimen_id="SPC001",
            source_system="LIS",
        )
        summary.add_result(result)
        assert summary.total_specimens == 1
        assert summary.valid_count == 1
        assert summary.invalid_count == 0

    def test_add_invalid_result(self):
        """测试添加无效结果。"""
        summary = TimeDetectionSummary()
        result = TimeDetectionResult(
            specimen_id="SPC001",
            source_system="LIS",
        )
        anomaly = TimeAnomaly(
            anomaly_type=TimeAnomalyType.STORAGE_BEFORE_COLLECTION,
            specimen_id="SPC001",
            source_system="LIS",
            severity=TimeSeverity.CRITICAL,
            description="严重异常",
        )
        result.add_anomaly(anomaly)
        summary.add_result(result)
        assert summary.total_specimens == 1
        assert summary.valid_count == 0
        assert summary.invalid_count == 1
        assert summary.critical_count == 1

    def test_to_dict(self):
        """测试转换为字典。"""
        summary = TimeDetectionSummary()
        result = TimeDetectionResult(
            specimen_id="SPC001",
            source_system="LIS",
        )
        summary.add_result(result)
        d = summary.to_dict()
        assert d["total_specimens"] == 1
        assert d["valid_count"] == 1


class TestTimeDetector:
    """TimeDetector 测试。"""

    @pytest.fixture
    def detector(self):
        """创建检测器实例。"""
        return TimeDetector()

    @pytest.fixture
    def detector_custom(self):
        """创建自定义参数的检测器实例。"""
        return TimeDetector(
            max_storage_gap_days=3,
            max_withdraw_gap_years=5,
            tolerance_seconds=60,
        )

    # ==================== 初始化测试 ====================

    def test_init_default(self, detector):
        """测试默认初始化。"""
        assert detector.max_storage_gap_days == 7
        assert detector.max_withdraw_gap_years == 10
        assert detector.tolerance_seconds == 0

    def test_init_custom(self, detector_custom):
        """测试自定义初始化。"""
        assert detector_custom.max_storage_gap_days == 3
        assert detector_custom.max_withdraw_gap_years == 5
        assert detector_custom.tolerance_seconds == 60

    # ==================== 时间解析测试 ====================

    def test_parse_datetime_none(self, detector):
        """测试解析 None。"""
        assert detector.parse_datetime(None) is None

    def test_parse_datetime_datetime(self, detector):
        """测试解析 datetime 对象。"""
        now = datetime.now()
        assert detector.parse_datetime(now) == now

    def test_parse_datetime_timestamp_seconds(self, detector):
        """测试解析秒级时间戳。"""
        now = datetime.now()
        timestamp = now.timestamp()
        result = detector.parse_datetime(timestamp)
        assert result is not None
        assert abs((result - now).total_seconds()) < 1

    def test_parse_datetime_timestamp_milliseconds(self, detector):
        """测试解析毫秒级时间戳。"""
        now = datetime.now()
        timestamp = now.timestamp() * 1000
        result = detector.parse_datetime(timestamp)
        assert result is not None
        assert abs((result - now).total_seconds()) < 1

    def test_parse_datetime_iso_format(self, detector):
        """测试解析 ISO 格式。"""
        iso_str = "2024-01-15T10:30:00"
        result = detector.parse_datetime(iso_str)
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_parse_datetime_standard_format(self, detector):
        """测试解析标准格式。"""
        date_str = "2024-01-15 10:30:00"
        result = detector.parse_datetime(date_str)
        assert result is not None
        assert result.year == 2024
        assert result.hour == 10
        assert result.minute == 30

    def test_parse_datetime_date_only(self, detector):
        """测试解析仅日期格式。"""
        date_str = "2024-01-15"
        result = detector.parse_datetime(date_str)
        assert result is not None
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15

    def test_parse_datetime_invalid(self, detector):
        """测试解析无效格式。"""
        assert detector.parse_datetime("invalid") is None
        assert detector.parse_datetime("") is None

    # ==================== 时间比较测试 ====================

    def test_compare_times_both_none(self, detector):
        """测试两个时间都为 None。"""
        assert detector.compare_times(None, None) == -2

    def test_compare_times_one_none(self, detector):
        """测试一个时间为 None。"""
        now = datetime.now()
        assert detector.compare_times(now, None) == -2
        assert detector.compare_times(None, now) == -2

    def test_compare_times_equal(self, detector):
        """测试相等时间。"""
        now = datetime.now()
        assert detector.compare_times(now, now) == 0

    def test_compare_times_before(self, detector):
        """测试 time1 早于 time2。"""
        t1 = datetime(2024, 1, 1)
        t2 = datetime(2024, 1, 2)
        assert detector.compare_times(t1, t2) == -1

    def test_compare_times_after(self, detector):
        """测试 time1 晚于 time2。"""
        t1 = datetime(2024, 1, 2)
        t2 = datetime(2024, 1, 1)
        assert detector.compare_times(t1, t2) == 1

    def test_compare_times_with_tolerance(self, detector_custom):
        """测试带容差的时间比较。"""
        t1 = datetime(2024, 1, 1, 10, 0, 0)
        t2 = datetime(2024, 1, 1, 10, 0, 30)  # 30秒差异
        assert detector_custom.compare_times(t1, t2) == 0

    def test_is_before(self, detector):
        """测试 is_before 方法。"""
        t1 = datetime(2024, 1, 1)
        t2 = datetime(2024, 1, 2)
        assert detector.is_before(t1, t2) is True
        assert detector.is_before(t2, t1) is False

    def test_is_after(self, detector):
        """测试 is_after 方法。"""
        t1 = datetime(2024, 1, 2)
        t2 = datetime(2024, 1, 1)
        assert detector.is_after(t1, t2) is True
        assert detector.is_after(t2, t1) is False

    def test_check_future_time(self, detector):
        """测试未来时间检查。"""
        past = datetime(2020, 1, 1)
        future = datetime.now() + timedelta(days=1)
        assert detector.check_future_time(past) is False
        assert detector.check_future_time(future) is True
        assert detector.check_future_time(None) is False

    # ==================== LIS 标本验证测试 ====================

    def test_validate_lis_specimen_valid(self, detector):
        """测试有效的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            process_time=datetime(2024, 1, 1, 12, 0),
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.is_valid() is True
        assert result.severity == TimeSeverity.NONE

    def test_validate_lis_specimen_missing_collection_time(self, detector):
        """测试缺失采集时间的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS002",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=None,
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.is_valid() is False
        assert result.severity == TimeSeverity.MEDIUM
        assert any(
            a.anomaly_type == TimeAnomalyType.MISSING_COLLECTION_TIME
            for a in result.anomalies
        )

    def test_validate_lis_specimen_test_before_collection(self, detector):
        """测试检验早于采集的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS003",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            process_time=datetime(2024, 1, 1, 10, 0),  # 早于采集
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.is_valid() is False
        assert result.has_critical is True
        assert any(
            a.anomaly_type == TimeAnomalyType.TEST_BEFORE_COLLECTION
            for a in result.anomalies
        )

    def test_validate_lis_specimen_destroy_before_collection(self, detector):
        """测试销毁早于采集的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS004",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            destroy_time=datetime(2024, 1, 1, 10, 0),  # 早于采集
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.is_valid() is False
        assert result.has_critical is True
        assert any(
            a.anomaly_type == TimeAnomalyType.DESTROY_BEFORE_COLLECTION
            for a in result.anomalies
        )

    def test_validate_lis_specimen_future_time(self, detector):
        """测试未来时间的 LIS 标本。"""
        future = datetime.now() + timedelta(days=10)
        specimen = LISSpecimen(
            specimen_id="LIS005",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.COLLECTED,
            collection_time=future,
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.is_valid() is False
        assert result.has_high is True
        assert any(
            a.anomaly_type == TimeAnomalyType.FUTURE_TIME
            for a in result.anomalies
        )

    def test_validate_lis_specimen_destroy_before_test(self, detector):
        """测试销毁早于检验的 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS006",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            process_time=datetime(2024, 1, 2, 10, 0),
            destroy_time=datetime(2024, 1, 1, 15, 0),  # 早于检验
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.is_valid() is False
        assert result.has_high is True

    # ==================== 生物库标本验证测试 ====================

    def test_validate_biobank_specimen_valid(self, detector):
        """测试有效的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            storage_time=datetime(2024, 1, 1, 15, 0),
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.is_valid() is True
        assert result.severity == TimeSeverity.NONE

    def test_validate_biobank_specimen_missing_times(self, detector):
        """测试缺失时间的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO002",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=None,
            storage_time=None,
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.is_valid() is False
        assert any(
            a.anomaly_type == TimeAnomalyType.MISSING_COLLECTION_TIME
            for a in result.anomalies
        )
        assert any(
            a.anomaly_type == TimeAnomalyType.MISSING_STORAGE_TIME
            for a in result.anomalies
        )

    def test_validate_biobank_specimen_storage_before_collection(self, detector):
        """测试入库早于采集的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO003",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            storage_time=datetime(2024, 1, 1, 10, 0),  # 早于采集
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.is_valid() is False
        assert result.has_critical is True
        assert any(
            a.anomaly_type == TimeAnomalyType.STORAGE_BEFORE_COLLECTION
            for a in result.anomalies
        )

    def test_validate_biobank_specimen_withdraw_before_storage(self, detector):
        """测试出库早于入库的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO004",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.WITHDRAWN,
            collection_time=datetime(2024, 1, 1, 10, 0),
            storage_time=datetime(2024, 1, 2, 10, 0),
            withdraw_time=datetime(2024, 1, 1, 15, 0),  # 早于入库
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.is_valid() is False
        assert result.has_critical is True
        assert any(
            a.anomaly_type == TimeAnomalyType.WITHDRAW_BEFORE_STORAGE
            for a in result.anomalies
        )

    def test_validate_biobank_specimen_long_storage_gap(self, detector):
        """测试入库间隔过长的生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO005",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            storage_time=datetime(2024, 1, 15, 10, 0),  # 14天后
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.is_valid() is False
        assert any(
            a.anomaly_type == TimeAnomalyType.LONG_STORAGE_GAP
            for a in result.anomalies
        )

    def test_validate_biobank_specimen_future_time(self, detector):
        """测试未来时间的生物库标本。"""
        future = datetime.now() + timedelta(days=10)
        specimen = BiobankSpecimen(
            specimen_id="BIO006",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=future,
            storage_time=future + timedelta(hours=5),
        )
        result = detector.validate_biobank_specimen(specimen)
        assert result.is_valid() is False
        assert result.has_high is True

    # ==================== 跨系统验证测试 ====================

    def test_validate_cross_system_valid(self, detector):
        """测试有效的跨系统标本。"""
        lis = LISSpecimen(
            specimen_id="SPC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            process_time=datetime(2024, 1, 1, 12, 0),
        )
        biobank = BiobankSpecimen(
            specimen_id="SPC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            storage_time=datetime(2024, 1, 1, 15, 0),
        )
        result = detector.validate_cross_system(lis, biobank)
        assert result.is_valid() is True

    def test_validate_cross_system_storage_before_lis_collection(self, detector):
        """测试生物库入库早于 LIS 采集。"""
        lis = LISSpecimen(
            specimen_id="SPC002",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 2, 10, 0),
        )
        biobank = BiobankSpecimen(
            specimen_id="SPC002",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            storage_time=datetime(2024, 1, 1, 10, 0),  # 早于 LIS 采集
        )
        result = detector.validate_cross_system(lis, biobank)
        assert result.is_valid() is False
        assert result.has_critical is True

    def test_validate_cross_system_storage_after_destroy(self, detector):
        """测试已销毁标本入库。"""
        lis = LISSpecimen(
            specimen_id="SPC003",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            destroy_time=datetime(2024, 1, 1, 15, 0),
        )
        biobank = BiobankSpecimen(
            specimen_id="SPC003",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            storage_time=datetime(2024, 1, 2, 10, 0),  # 晚于销毁
        )
        result = detector.validate_cross_system(lis, biobank)
        assert result.is_valid() is False
        assert result.has_critical is True

    def test_validate_cross_system_only_lis(self, detector):
        """测试仅 LIS 标本。"""
        lis = LISSpecimen(
            specimen_id="SPC004",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
        )
        result = detector.validate_cross_system(lis, None)
        assert result.is_valid() is True

    def test_validate_cross_system_only_biobank(self, detector):
        """测试仅生物库标本。"""
        biobank = BiobankSpecimen(
            specimen_id="SPC005",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 1, 10, 0),
        )
        result = detector.validate_cross_system(None, biobank)
        assert result.is_valid() is True

    def test_validate_cross_system_both_none(self, detector):
        """测试两个标本都为 None。"""
        result = detector.validate_cross_system(None, None)
        assert result.specimen_id == "unknown"

    # ==================== 完整检测测试 ====================

    def test_detect_all(self, detector):
        """测试完整检测流程。"""
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                process_time=datetime(2024, 1, 1, 12, 0),
            ),
            LISSpecimen(
                specimen_id="LIS002",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 2, 10, 0),
                process_time=datetime(2024, 1, 1, 10, 0),  # 异常：检验早于采集
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="BIO001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                storage_time=datetime(2024, 1, 1, 15, 0),
            ),
        ]
        summary = detector.detect_all(lis_specimens, biobank_specimens)
        assert summary.total_specimens == 3  # 2 LIS + 1 Biobank
        assert summary.invalid_count >= 1  # LIS002 有异常

    def test_detect_all_empty(self, detector):
        """测试空列表检测。"""
        summary = detector.detect_all([], [])
        assert summary.total_specimens == 0
        assert summary.valid_count == 0

    # ==================== 报告生成测试 ====================

    def test_get_anomalies_by_type(self, detector):
        """测试按类型获取异常。"""
        lis = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            process_time=datetime(2024, 1, 1, 10, 0),  # 异常
        )
        biobank = BiobankSpecimen(
            specimen_id="BIO001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            storage_time=datetime(2024, 1, 1, 10, 0),  # 异常
        )
        summary = detector.detect_all([lis], [biobank])
        test_anomalies = detector.get_anomalies_by_type(
            summary, TimeAnomalyType.TEST_BEFORE_COLLECTION
        )
        assert len(test_anomalies) >= 1

    def test_get_anomalies_report(self, detector):
        """测试异常报告生成。"""
        lis = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            process_time=datetime(2024, 1, 1, 10, 0),
        )
        summary = detector.detect_all([lis], [])
        report = detector.get_anomalies_report(summary)
        assert "total_anomalies" in report
        assert "by_type" in report
        assert "by_severity" in report

    def test_get_time_gap_statistics(self, detector):
        """测试时间间隔统计。"""
        biobank = BiobankSpecimen(
            specimen_id="BIO001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.WITHDRAWN,
            collection_time=datetime(2024, 1, 1, 10, 0),
            storage_time=datetime(2024, 1, 1, 15, 0),  # 5小时后入库
            withdraw_time=datetime(2024, 1, 10, 10, 0),  # 9天后出库
        )
        stats = detector.get_time_gap_statistics([], [biobank])
        assert stats["storage_gap_days"]["count"] == 1
        assert stats["storage_gap_days"]["min"] == 0  # 同一天
        assert stats["withdraw_gap_days"]["count"] == 1

    def test_get_time_gap_statistics_empty(self, detector):
        """测试空列表的时间间隔统计。"""
        stats = detector.get_time_gap_statistics([], [])
        assert stats["storage_gap_days"]["count"] == 0
        assert stats["withdraw_gap_days"]["count"] == 0


class TestTimeDetectorIntegration:
    """时间序检测器集成测试。"""

    @pytest.fixture
    def detector(self):
        """创建检测器实例。"""
        return TimeDetector()

    def test_full_workflow(self, detector):
        """测试完整工作流。"""
        # 创建测试数据
        lis_specimens = [
            LISSpecimen(
                specimen_id="LIS001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                process_time=datetime(2024, 1, 1, 12, 0),
            ),
            LISSpecimen(
                specimen_id="LIS002",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                process_time=datetime(2024, 1, 1, 12, 0),
                destroy_time=datetime(2024, 1, 1, 15, 0),
            ),
        ]
        biobank_specimens = [
            BiobankSpecimen(
                specimen_id="BIO001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                storage_time=datetime(2024, 1, 1, 15, 0),
            ),
        ]
        # 执行检测
        summary = detector.detect_all(lis_specimens, biobank_specimens)
        # 生成报告
        report = detector.get_anomalies_report(summary)
        # 验证
        assert summary.total_specimens == 3
        assert "total_anomalies" in report

    def test_realistic_scenario(self, detector):
        """测试真实场景。"""
        # 创建一个完整的标本生命周期
        lis = LISSpecimen(
            specimen_id="SPC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 9, 0),
            process_time=datetime(2024, 1, 1, 11, 0),
        )
        biobank = BiobankSpecimen(
            specimen_id="SPC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 1, 9, 0),
            storage_time=datetime(2024, 1, 1, 14, 0),  # 检验后入库
            consent_form_signed=True,
        )
        # 验证 LIS 标本
        lis_result = detector.validate_lis_specimen(lis)
        assert lis_result.is_valid() is True
        # 验证生物库标本
        biobank_result = detector.validate_biobank_specimen(biobank)
        assert biobank_result.is_valid() is True
        # 验证跨系统
        cross_result = detector.validate_cross_system(lis, biobank)
        assert cross_result.is_valid() is True

    def test_multiple_anomalies(self, detector):
        """测试多种异常情况。"""
        # 创建一个有多个时间异常的标本
        lis = LISSpecimen(
            specimen_id="SPC001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            process_time=datetime(2024, 1, 1, 10, 0),  # 检验早于采集
            destroy_time=datetime(2024, 1, 1, 15, 0),  # 销毁早于采集
        )
        result = detector.validate_lis_specimen(lis)
        assert result.is_valid() is False
        assert len(result.anomalies) >= 2  # 至少两个异常


class TestTimeDetectorEdgeCases:
    """时间序检测器边界情况测试。"""

    @pytest.fixture
    def detector(self):
        """创建检测器实例。"""
        return TimeDetector()

    def test_same_time_values(self, detector):
        """测试相同时间值。"""
        same_time = datetime(2024, 1, 1, 10, 0)
        specimen = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=same_time,
            process_time=same_time,
        )
        result = detector.validate_lis_specimen(specimen)
        # 相同时间不应触发异常
        assert result.is_valid() is True

    def test_very_old_dates(self, detector):
        """测试非常旧的日期。"""
        specimen = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(1990, 1, 1, 10, 0),
            process_time=datetime(1990, 1, 1, 12, 0),
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.is_valid() is True

    def test_large_dataset(self, detector):
        """测试大数据集。"""
        lis_specimens = [
            LISSpecimen(
                specimen_id=f"LIS{i:04d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                process_time=datetime(2024, 1, 1, 12, 0),
            )
            for i in range(1000)
        ]
        summary = detector.detect_all(lis_specimens, [])
        assert summary.total_specimens == 1000
        assert summary.valid_count == 1000

    def test_unicode_specimen_id(self, detector):
        """测试 Unicode 标本编号。"""
        specimen = LISSpecimen(
            specimen_id="标本-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 1, 10, 0),
            process_time=datetime(2024, 1, 1, 12, 0),
        )
        result = detector.validate_lis_specimen(specimen)
        assert result.specimen_id == "标本-001"

    def test_special_characters_in_description(self, detector):
        """测试描述中的特殊字符。"""
        specimen = LISSpecimen(
            specimen_id="LIS001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 2, 10, 0),
            process_time=datetime(2024, 1, 1, 10, 0),
        )
        result = detector.validate_lis_specimen(specimen)
        # 检查描述可以正常处理
        assert result.description is not None
