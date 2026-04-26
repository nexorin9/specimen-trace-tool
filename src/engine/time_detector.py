# -*- coding: utf-8 -*-
"""时间序检测器。

实现基于时间序的时间矛盾检测，用于发现标本时间戳的异常情况。
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from ..models.specimen import BiobankSpecimen, LISSpecimen


class TimeAnomalyType(str, Enum):
    """时间异常类型枚举。"""

    STORAGE_BEFORE_COLLECTION = "storage_before_collection"  # 入库早于采集
    WITHDRAW_BEFORE_STORAGE = "withdraw_before_storage"  # 出库早于入库
    DESTROY_BEFORE_COLLECTION = "destroy_before_collection"  # 销毁早于采集
    TEST_BEFORE_COLLECTION = "test_before_collection"  # 检验早于采集
    CONSUME_BEFORE_STORAGE = "consume_before_storage"  # 使用早于入库
    CONSUME_BEFORE_WITHDRAW = "consume_before_withdraw"  # 使用早于出库
    LONG_STORAGE_GAP = "long_storage_gap"  # 入库与采集间隔过长
    LONG_WITHDRAW_GAP = "long_withdraw_gap"  # 出库与入库间隔过长
    MISSING_COLLECTION_TIME = "missing_collection_time"  # 缺失采集时间
    MISSING_STORAGE_TIME = "missing_storage_time"  # 缺失入库时间
    FUTURE_TIME = "future_time"  # 未来时间


class TimeSeverity(str, Enum):
    """时间异常严重程度枚举。"""

    CRITICAL = "critical"  # 严重：时间悖论（如入库早于采集）
    HIGH = "high"  # 高风险：明显异常
    MEDIUM = "medium"  # 中风险：可疑情况
    LOW = "low"  # 低风险：轻微异常
    NONE = "none"  # 无异常


@dataclass
class TimeAnomaly:
    """时间异常记录。

    Attributes:
        anomaly_type: 异常类型
        specimen_id: 标本编号
        source_system: 来源系统
        time_field: 时间字段名称
        expected_time: 期望的时间顺序描述
        actual_time: 实际时间值
        reference_time: 参考时间值
        severity: 严重程度
        description: 问题描述
        details: 详细信息
    """

    anomaly_type: TimeAnomalyType
    specimen_id: str
    source_system: str
    time_field: str = ""
    expected_time: str = ""
    actual_time: Optional[datetime] = None
    reference_time: Optional[datetime] = None
    severity: TimeSeverity = TimeSeverity.NONE
    description: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """将时间异常转换为字典。

        Returns:
            包含异常信息的字典
        """
        return {
            "anomaly_type": self.anomaly_type.value,
            "specimen_id": self.specimen_id,
            "source_system": self.source_system,
            "time_field": self.time_field,
            "expected_time": self.expected_time,
            "actual_time": (self.actual_time.isoformat() if self.actual_time else None),
            "reference_time": (self.reference_time.isoformat() if self.reference_time else None),
            "severity": self.severity.value,
            "description": self.description,
            "details": self.details,
        }


@dataclass
class TimeDetectionResult:
    """时间序检测结果。

    Attributes:
        specimen_id: 标本编号
        source_system: 来源系统
        anomalies: 时间异常列表
        has_critical: 是否有严重异常
        has_high: 是否有高风险异常
        severity: 最高严重程度
        description: 问题描述
        detected_time: 检测时间
    """

    specimen_id: str
    source_system: str
    anomalies: List[TimeAnomaly] = field(default_factory=list)
    has_critical: bool = False
    has_high: bool = False
    severity: TimeSeverity = TimeSeverity.NONE
    description: str = ""
    detected_time: datetime = field(default_factory=datetime.now)

    def is_valid(self) -> bool:
        """检查时间序是否有效（无异常）。

        Returns:
            如果没有异常返回 True，否则返回 False
        """
        return len(self.anomalies) == 0

    def add_anomaly(self, anomaly: TimeAnomaly) -> None:
        """添加时间异常。

        Args:
            anomaly: 时间异常记录
        """
        self.anomalies.append(anomaly)
        if anomaly.severity == TimeSeverity.CRITICAL:
            self.has_critical = True
        elif anomaly.severity == TimeSeverity.HIGH:
            self.has_high = True

        # 更新最高严重程度
        severity_order = [
            TimeSeverity.CRITICAL,
            TimeSeverity.HIGH,
            TimeSeverity.MEDIUM,
            TimeSeverity.LOW,
        ]
        if self.severity == TimeSeverity.NONE:
            self.severity = anomaly.severity
        else:
            current_idx = severity_order.index(self.severity)
            new_idx = severity_order.index(anomaly.severity)
            if new_idx < current_idx:
                self.severity = anomaly.severity

    def to_dict(self) -> Dict[str, Any]:
        """将结果转换为字典。

        Returns:
            包含结果信息的字典
        """
        return {
            "specimen_id": self.specimen_id,
            "source_system": self.source_system,
            "anomalies": [a.to_dict() for a in self.anomalies],
            "has_critical": self.has_critical,
            "has_high": self.has_high,
            "severity": self.severity.value,
            "description": self.description,
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }


@dataclass
class TimeDetectionSummary:
    """时间序检测汇总结果。

    Attributes:
        total_specimens: 标本总数
        valid_count: 有效标本数量
        invalid_count: 无效标本数量
        critical_count: 严重问题数量
        high_count: 高风险问题数量
        medium_count: 中风险问题数量
        low_count: 低风险问题数量
        results: 检测结果列表
        detected_time: 检测时间
    """

    total_specimens: int = 0
    valid_count: int = 0
    invalid_count: int = 0
    critical_count: int = 0
    high_count: int = 0
    medium_count: int = 0
    low_count: int = 0
    results: List[TimeDetectionResult] = field(default_factory=list)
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
            "critical_count": self.critical_count,
            "high_count": self.high_count,
            "medium_count": self.medium_count,
            "low_count": self.low_count,
            "results": [r.to_dict() for r in self.results],
            "detected_time": (self.detected_time.isoformat() if self.detected_time else None),
        }

    def add_result(self, result: TimeDetectionResult) -> None:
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

        if result.has_critical:
            self.critical_count += 1
        elif result.has_high:
            self.high_count += 1
        elif result.severity == TimeSeverity.MEDIUM:
            self.medium_count += 1
        elif result.severity == TimeSeverity.LOW:
            self.low_count += 1


class TimeDetector:
    """时间序检测器。

    检测标本时间戳的异常情况，包括时间悖论、异常时间间隔等。

    Attributes:
        max_storage_gap_days: 入库与采集最大间隔天数（默认 7 天）
        max_withdraw_gap_years: 出库与入库最大间隔年数（默认 10 年）
        tolerance_seconds: 时间比较容差秒数（默认 0）
    """

    def __init__(
        self,
        max_storage_gap_days: int = 7,
        max_withdraw_gap_years: int = 10,
        tolerance_seconds: int = 0,
    ):
        """初始化时间序检测器。

        Args:
            max_storage_gap_days: 入库与采集最大间隔天数
            max_withdraw_gap_years: 出库与入库最大间隔年数
            tolerance_seconds: 时间比较容差秒数
        """
        self.max_storage_gap_days = max_storage_gap_days
        self.max_withdraw_gap_years = max_withdraw_gap_years
        self.tolerance_seconds = tolerance_seconds

    def parse_datetime(
        self,
        value: Any,
        formats: Optional[List[str]] = None,
    ) -> Optional[datetime]:
        """解析日期时间。

        支持多种格式的日期时间解析。

        Args:
            value: 日期时间值（字符串、datetime 对象或时间戳）
            formats: 自定义格式列表

        Returns:
            解析后的 datetime 对象，解析失败返回 None
        """
        if value is None:
            return None

        if isinstance(value, datetime):
            return value

        if isinstance(value, (int, float)):
            # 尝试作为时间戳解析
            try:
                # 判断是秒还是毫秒
                if value > 1e12:  # 毫秒
                    return datetime.fromtimestamp(value / 1000)
                else:
                    return datetime.fromtimestamp(value)
            except (ValueError, OSError):
                return None

        if not isinstance(value, str):
            return None

        value = value.strip()
        if not value:
            return None

        # 默认支持的格式
        default_formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y/%m/%d %H:%M:%S",
            "%Y/%m/%d %H:%M",
            "%Y-%m-%d",
            "%Y/%m/%d",
            "%d-%m-%Y %H:%M:%S",
            "%d/%m/%Y %H:%M:%S",
            "%d-%m-%Y",
            "%d/%m/%Y",
        ]

        all_formats = (formats or []) + default_formats

        for fmt in all_formats:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue

        # 尝试 ISO 格式
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass

        return None

    def compare_times(
        self,
        time1: Optional[datetime],
        time2: Optional[datetime],
    ) -> int:
        """比较两个时间。

        Args:
            time1: 第一个时间
            time2: 第二个时间

        Returns:
            -1 如果 time1 < time2
            0 如果 time1 == time2
            1 如果 time1 > time2
            -2 如果任一时间为 None
        """
        if time1 is None or time2 is None:
            return -2

        # 应用容差
        delta = time1 - time2
        if abs(delta.total_seconds()) <= self.tolerance_seconds:
            return 0
        elif delta.total_seconds() < 0:
            return -1
        else:
            return 1

    def is_before(
        self,
        time1: Optional[datetime],
        time2: Optional[datetime],
    ) -> bool:
        """检查 time1 是否早于 time2。

        Args:
            time1: 第一个时间
            time2: 第二个时间

        Returns:
            如果 time1 早于 time2 返回 True
        """
        return self.compare_times(time1, time2) == -1

    def is_after(
        self,
        time1: Optional[datetime],
        time2: Optional[datetime],
    ) -> bool:
        """检查 time1 是否晚于 time2。

        Args:
            time1: 第一个时间
            time2: 第二个时间

        Returns:
            如果 time1 晚于 time2 返回 True
        """
        return self.compare_times(time1, time2) == 1

    def check_future_time(
        self,
        time_value: Optional[datetime],
    ) -> bool:
        """检查时间是否为未来时间。

        Args:
            time_value: 时间值

        Returns:
            如果是未来时间返回 True
        """
        if time_value is None:
            return False
        return time_value > datetime.now()

    def validate_lis_specimen(
        self,
        specimen: LISSpecimen,
    ) -> TimeDetectionResult:
        """验证 LIS 标本时间序。

        Args:
            specimen: LIS 标本

        Returns:
            时间序检测结果
        """
        result = TimeDetectionResult(
            specimen_id=specimen.specimen_id,
            source_system="LIS",
        )

        collection_time = specimen.collection_time
        process_time = specimen.process_time
        destroy_time = specimen.destroy_time

        # 检查缺失采集时间
        if collection_time is None:
            anomaly = TimeAnomaly(
                anomaly_type=TimeAnomalyType.MISSING_COLLECTION_TIME,
                specimen_id=specimen.specimen_id,
                source_system="LIS",
                time_field="collection_time",
                severity=TimeSeverity.MEDIUM,
                description="LIS 标本缺失采集时间",
            )
            result.add_anomaly(anomaly)
            result.description = f"LIS 标本 {specimen.specimen_id} 缺失采集时间"
            return result

        # 检查未来时间
        for time_val, field_name in [
            (collection_time, "collection_time"),
            (process_time, "process_time"),
            (destroy_time, "destroy_time"),
        ]:
            if time_val and self.check_future_time(time_val):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.FUTURE_TIME,
                    specimen_id=specimen.specimen_id,
                    source_system="LIS",
                    time_field=field_name,
                    actual_time=time_val,
                    severity=TimeSeverity.HIGH,
                    description=f"{field_name} 为未来时间",
                )
                result.add_anomaly(anomaly)

        # 检查检验时间早于采集时间
        if process_time and self.is_before(process_time, collection_time):
            anomaly = TimeAnomaly(
                anomaly_type=TimeAnomalyType.TEST_BEFORE_COLLECTION,
                specimen_id=specimen.specimen_id,
                source_system="LIS",
                time_field="process_time",
                expected_time="检验时间应晚于采集时间",
                actual_time=process_time,
                reference_time=collection_time,
                severity=TimeSeverity.CRITICAL,
                description=f"检验时间 {process_time} 早于采集时间 {collection_time}",
            )
            result.add_anomaly(anomaly)

        # 检查销毁时间早于采集时间
        if destroy_time and self.is_before(destroy_time, collection_time):
            anomaly = TimeAnomaly(
                anomaly_type=TimeAnomalyType.DESTROY_BEFORE_COLLECTION,
                specimen_id=specimen.specimen_id,
                source_system="LIS",
                time_field="destroy_time",
                expected_time="销毁时间应晚于采集时间",
                actual_time=destroy_time,
                reference_time=collection_time,
                severity=TimeSeverity.CRITICAL,
                description=f"销毁时间 {destroy_time} 早于采集时间 {collection_time}",
            )
            result.add_anomaly(anomaly)

        # 检查销毁时间早于检验时间
        if destroy_time and process_time and self.is_before(destroy_time, process_time):
            anomaly = TimeAnomaly(
                anomaly_type=TimeAnomalyType.DESTROY_BEFORE_COLLECTION,
                specimen_id=specimen.specimen_id,
                source_system="LIS",
                time_field="destroy_time",
                expected_time="销毁时间应晚于检验时间",
                actual_time=destroy_time,
                reference_time=process_time,
                severity=TimeSeverity.HIGH,
                description=f"销毁时间 {destroy_time} 早于检验时间 {process_time}",
            )
            result.add_anomaly(anomaly)

        if not result.is_valid():
            result.description = f"LIS 标本 {specimen.specimen_id} 存在时间序异常"
        else:
            result.description = f"LIS 标本 {specimen.specimen_id} 时间序正常"

        return result

    def validate_biobank_specimen(
        self,
        specimen: BiobankSpecimen,
    ) -> TimeDetectionResult:
        """验证生物库标本时间序。

        Args:
            specimen: 生物库标本

        Returns:
            时间序检测结果
        """
        result = TimeDetectionResult(
            specimen_id=specimen.specimen_id,
            source_system="Biobank",
        )

        collection_time = specimen.collection_time
        storage_time = specimen.storage_time
        withdraw_time = specimen.withdraw_time

        # 检查缺失采集时间
        if collection_time is None:
            anomaly = TimeAnomaly(
                anomaly_type=TimeAnomalyType.MISSING_COLLECTION_TIME,
                specimen_id=specimen.specimen_id,
                source_system="Biobank",
                time_field="collection_time",
                severity=TimeSeverity.MEDIUM,
                description="生物库标本缺失采集时间",
            )
            result.add_anomaly(anomaly)

        # 检查缺失入库时间
        if storage_time is None:
            anomaly = TimeAnomaly(
                anomaly_type=TimeAnomalyType.MISSING_STORAGE_TIME,
                specimen_id=specimen.specimen_id,
                source_system="Biobank",
                time_field="storage_time",
                severity=TimeSeverity.MEDIUM,
                description="生物库标本缺失入库时间",
            )
            result.add_anomaly(anomaly)

        # 检查未来时间
        for time_val, field_name in [
            (collection_time, "collection_time"),
            (storage_time, "storage_time"),
            (withdraw_time, "withdraw_time"),
        ]:
            if time_val and self.check_future_time(time_val):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.FUTURE_TIME,
                    specimen_id=specimen.specimen_id,
                    source_system="Biobank",
                    time_field=field_name,
                    actual_time=time_val,
                    severity=TimeSeverity.HIGH,
                    description=f"{field_name} 为未来时间",
                )
                result.add_anomaly(anomaly)

        # 检查入库时间早于采集时间
        if collection_time and storage_time:
            if self.is_before(storage_time, collection_time):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.STORAGE_BEFORE_COLLECTION,
                    specimen_id=specimen.specimen_id,
                    source_system="Biobank",
                    time_field="storage_time",
                    expected_time="入库时间应晚于采集时间",
                    actual_time=storage_time,
                    reference_time=collection_time,
                    severity=TimeSeverity.CRITICAL,
                    description=f"入库时间 {storage_time} 早于采集时间 {collection_time}",
                )
                result.add_anomaly(anomaly)

            # 检查入库与采集间隔是否过长
            gap = storage_time - collection_time
            if gap.days > self.max_storage_gap_days:
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.LONG_STORAGE_GAP,
                    specimen_id=specimen.specimen_id,
                    source_system="Biobank",
                    time_field="storage_time",
                    expected_time=f"入库与采集间隔应不超过 {self.max_storage_gap_days} 天",
                    actual_time=storage_time,
                    reference_time=collection_time,
                    severity=TimeSeverity.MEDIUM,
                    description=(
                        f"入库与采集间隔 {gap.days} 天，" f"超过阈值 {self.max_storage_gap_days} 天"
                    ),
                    details={"gap_days": gap.days},
                )
                result.add_anomaly(anomaly)

        # 检查出库时间早于入库时间
        if storage_time and withdraw_time:
            if self.is_before(withdraw_time, storage_time):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.WITHDRAW_BEFORE_STORAGE,
                    specimen_id=specimen.specimen_id,
                    source_system="Biobank",
                    time_field="withdraw_time",
                    expected_time="出库时间应晚于入库时间",
                    actual_time=withdraw_time,
                    reference_time=storage_time,
                    severity=TimeSeverity.CRITICAL,
                    description=f"出库时间 {withdraw_time} 早于入库时间 {storage_time}",
                )
                result.add_anomaly(anomaly)

            # 检查出库与入库间隔是否过长
            gap = withdraw_time - storage_time
            if gap.days > self.max_withdraw_gap_years * 365:
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.LONG_WITHDRAW_GAP,
                    specimen_id=specimen.specimen_id,
                    source_system="Biobank",
                    time_field="withdraw_time",
                    expected_time=f"出库与入库间隔应不超过 {self.max_withdraw_gap_years} 年",
                    actual_time=withdraw_time,
                    reference_time=storage_time,
                    severity=TimeSeverity.LOW,
                    description=(
                        f"出库与入库间隔 {gap.days} 天（约 {gap.days // 365} 年），"
                        f"超过阈值 {self.max_withdraw_gap_years} 年"
                    ),
                    details={"gap_days": gap.days, "gap_years": gap.days // 365},
                )
                result.add_anomaly(anomaly)

        if not result.is_valid():
            result.description = f"生物库标本 {specimen.specimen_id} 存在时间序异常"
        else:
            result.description = f"生物库标本 {specimen.specimen_id} 时间序正常"

        return result

    def validate_cross_system(
        self,
        lis_specimen: Optional[LISSpecimen],
        biobank_specimen: Optional[BiobankSpecimen],
    ) -> TimeDetectionResult:
        """验证跨系统时间序。

        检查 LIS 标本与生物库标本之间的时间一致性。

        Args:
            lis_specimen: LIS 标本（如果存在）
            biobank_specimen: 生物库标本（如果存在）

        Returns:
            时间序检测结果
        """
        specimen_id = (
            lis_specimen.specimen_id
            if lis_specimen
            else biobank_specimen.specimen_id if biobank_specimen else "unknown"
        )

        result = TimeDetectionResult(
            specimen_id=specimen_id,
            source_system="CrossSystem",
        )

        if lis_specimen is None or biobank_specimen is None:
            result.description = f"标本 {specimen_id} 仅存在于单一系统"
            return result

        lis_collection = lis_specimen.collection_time
        lis_process = lis_specimen.process_time
        lis_destroy = lis_specimen.destroy_time
        biobank_storage = biobank_specimen.storage_time
        biobank_withdraw = biobank_specimen.withdraw_time

        # 检查 LIS 采集时间与生物库入库时间
        if lis_collection and biobank_storage:
            if self.is_before(biobank_storage, lis_collection):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.STORAGE_BEFORE_COLLECTION,
                    specimen_id=specimen_id,
                    source_system="CrossSystem",
                    time_field="storage_time",
                    expected_time="生物库入库时间应晚于 LIS 采集时间",
                    actual_time=biobank_storage,
                    reference_time=lis_collection,
                    severity=TimeSeverity.CRITICAL,
                    description=(
                        f"生物库入库时间 {biobank_storage} " f"早于 LIS 采集时间 {lis_collection}"
                    ),
                )
                result.add_anomaly(anomaly)

        # 检查 LIS 销毁时间与生物库入库时间
        if lis_destroy and biobank_storage:
            # 如果生物库入库时间晚于 LIS 销毁时间，说明已销毁标本被入库（严重违规）
            if self.is_before(lis_destroy, biobank_storage):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.STORAGE_BEFORE_COLLECTION,
                    specimen_id=specimen_id,
                    source_system="CrossSystem",
                    time_field="storage_time",
                    expected_time="生物库入库时间应早于 LIS 销毁时间",
                    actual_time=biobank_storage,
                    reference_time=lis_destroy,
                    severity=TimeSeverity.CRITICAL,
                    description=(
                        f"生物库入库时间 {biobank_storage} "
                        f"晚于 LIS 销毁时间 {lis_destroy}（已销毁标本入库）"
                    ),
                )
                result.add_anomaly(anomaly)

        # 检查 LIS 销毁时间与生物库出库时间
        if lis_destroy and biobank_withdraw:
            # 如果生物库出库时间晚于 LIS 销毁时间，说明已销毁标本被出库
            if self.is_before(lis_destroy, biobank_withdraw):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.WITHDRAW_BEFORE_STORAGE,
                    specimen_id=specimen_id,
                    source_system="CrossSystem",
                    time_field="withdraw_time",
                    expected_time="生物库出库时间应早于 LIS 销毁时间",
                    actual_time=biobank_withdraw,
                    reference_time=lis_destroy,
                    severity=TimeSeverity.HIGH,
                    description=(
                        f"生物库出库时间 {biobank_withdraw} " f"晚于 LIS 销毁时间 {lis_destroy}"
                    ),
                )
                result.add_anomaly(anomaly)

        # 检查 LIS 检验时间与生物库入库时间
        if lis_process and biobank_storage:
            if self.is_before(biobank_storage, lis_process):
                anomaly = TimeAnomaly(
                    anomaly_type=TimeAnomalyType.STORAGE_BEFORE_COLLECTION,
                    specimen_id=specimen_id,
                    source_system="CrossSystem",
                    time_field="storage_time",
                    expected_time="生物库入库时间应晚于 LIS 检验时间",
                    actual_time=biobank_storage,
                    reference_time=lis_process,
                    severity=TimeSeverity.HIGH,
                    description=(
                        f"生物库入库时间 {biobank_storage} " f"早于 LIS 检验时间 {lis_process}"
                    ),
                )
                result.add_anomaly(anomaly)

        if not result.is_valid():
            result.description = f"标本 {specimen_id} 存在跨系统时间序异常"
        else:
            result.description = f"标本 {specimen_id} 跨系统时间序正常"

        return result

    def detect_all(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
    ) -> TimeDetectionSummary:
        """执行所有时间序检测。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表

        Returns:
            时间序检测汇总结果
        """
        summary = TimeDetectionSummary(detected_time=datetime.now())

        # 构建生物库标本索引
        biobank_index: Dict[str, BiobankSpecimen] = {s.specimen_id: s for s in biobank_specimens}

        # 验证 LIS 标本
        for specimen in lis_specimens:
            # 验证 LIS 标本时间序
            result = self.validate_lis_specimen(specimen)
            summary.add_result(result)

            # 验证跨系统时间序
            biobank_specimen = biobank_index.get(specimen.specimen_id)
            if biobank_specimen:
                cross_result = self.validate_cross_system(specimen, biobank_specimen)
                if not cross_result.is_valid():
                    summary.add_result(cross_result)

        # 验证仅在生物库中的标本
        lis_ids = {s.specimen_id for s in lis_specimens}
        for specimen in biobank_specimens:
            if specimen.specimen_id not in lis_ids:
                # 验证生物库标本时间序
                result = self.validate_biobank_specimen(specimen)
                summary.add_result(result)

        return summary

    def get_anomalies_by_type(
        self,
        summary: TimeDetectionSummary,
        anomaly_type: TimeAnomalyType,
    ) -> List[TimeAnomaly]:
        """获取指定类型的异常列表。

        Args:
            summary: 时间序检测汇总结果
            anomaly_type: 异常类型

        Returns:
            指定类型的异常列表
        """
        anomalies = []
        for result in summary.results:
            for anomaly in result.anomalies:
                if anomaly.anomaly_type == anomaly_type:
                    anomalies.append(anomaly)
        return anomalies

    def get_anomalies_report(
        self,
        summary: TimeDetectionSummary,
    ) -> Dict[str, Any]:
        """生成时间异常报告。

        Args:
            summary: 时间序检测汇总结果

        Returns:
            时间异常报告字典
        """
        by_type: Dict[str, List[Dict[str, Any]]] = {t.value: [] for t in TimeAnomalyType}
        by_severity: Dict[str, List[Dict[str, Any]]] = {
            "critical": [],
            "high": [],
            "medium": [],
            "low": [],
        }

        for result in summary.results:
            for anomaly in result.anomalies:
                anomaly_dict = anomaly.to_dict()
                by_type[anomaly.anomaly_type.value].append(anomaly_dict)
                by_severity[anomaly.severity.value].append(anomaly_dict)

        return {
            "total_anomalies": sum(len(a) for a in by_type.values()),
            "by_type": {k: len(v) for k, v in by_type.items()},
            "by_severity": {k: len(v) for k, v in by_severity.items()},
            "details": {
                "by_type": by_type,
                "by_severity": by_severity,
            },
            "summary": {
                "total_specimens": summary.total_specimens,
                "valid_count": summary.valid_count,
                "invalid_count": summary.invalid_count,
            },
        }

    def get_time_gap_statistics(
        self,
        lis_specimens: List[LISSpecimen],
        biobank_specimens: List[BiobankSpecimen],
    ) -> Dict[str, Any]:
        """获取时间间隔统计信息。

        Args:
            lis_specimens: LIS 标本列表
            biobank_specimens: 生物库标本列表

        Returns:
            时间间隔统计字典
        """
        storage_gaps: List[int] = []
        withdraw_gaps: List[int] = []

        for specimen in biobank_specimens:
            if specimen.collection_time and specimen.storage_time:
                gap = (specimen.storage_time - specimen.collection_time).days
                storage_gaps.append(gap)

            if specimen.storage_time and specimen.withdraw_time:
                gap = (specimen.withdraw_time - specimen.storage_time).days
                withdraw_gaps.append(gap)

        def calc_stats(gaps: List[int]) -> Dict[str, Any]:
            if not gaps:
                return {"count": 0, "min": None, "max": None, "avg": None}
            return {
                "count": len(gaps),
                "min": min(gaps),
                "max": max(gaps),
                "avg": sum(gaps) / len(gaps),
            }

        return {
            "storage_gap_days": calc_stats(storage_gaps),
            "withdraw_gap_days": calc_stats(withdraw_gaps),
        }
