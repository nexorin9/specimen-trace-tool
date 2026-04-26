"""
自定义异常类模块

定义标本溯源工具中使用的所有自定义异常类，支持错误分类、
错误恢复和用户友好提示。
"""

from typing import Any, Dict, List, Optional


class SpecimenTraceError(Exception):
    """
    标本溯源工具基础异常类

    所有自定义异常的基类，提供统一的错误处理接口。

    Attributes:
        message: 错误消息
        error_code: 错误代码
        details: 详细信息字典
        suggestions: 建议措施列表
        recoverable: 是否可恢复
    """

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None,
        recoverable: bool = False,
    ):
        super().__init__(message)
        self.message = message
        self.error_code = error_code or "UNKNOWN_ERROR"
        self.details = details or {}
        self.suggestions = suggestions or []
        self.recoverable = recoverable

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "error_type": self.__class__.__name__,
            "message": self.message,
            "error_code": self.error_code,
            "details": self.details,
            "suggestions": self.suggestions,
            "recoverable": self.recoverable,
        }

    def get_user_message(self) -> str:
        """获取用户友好的错误消息"""
        parts = [self.message]
        if self.suggestions:
            parts.append("\n建议措施:")
            for i, suggestion in enumerate(self.suggestions, 1):
                parts.append(f"  {i}. {suggestion}")
        return "\n".join(parts)


# ============================================================================
# 配置错误类
# ============================================================================


class ConfigError(SpecimenTraceError):
    """
    配置错误基类

    用于配置文件加载、解析、验证过程中的错误。
    """

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None,
        config_file: Optional[str] = None,
    ):
        suggestions = suggestions or []
        if config_file:
            suggestions.insert(0, f"检查配置文件: {config_file}")
        super().__init__(
            message=message,
            error_code=error_code or "CONFIG_ERROR",
            details=details,
            suggestions=suggestions,
            recoverable=True,
        )
        self.config_file = config_file


class ConfigFileNotFoundError(ConfigError):
    """配置文件不存在错误"""

    def __init__(self, config_file: str):
        super().__init__(
            message=f"配置文件不存在: {config_file}",
            error_code="CONFIG_FILE_NOT_FOUND",
            config_file=config_file,
            suggestions=[
                "确认配置文件路径是否正确",
                "检查文件是否存在",
                "使用 --config 参数指定正确的配置文件路径",
            ],
        )


class ConfigParseError(ConfigError):
    """配置文件解析错误"""

    def __init__(
        self,
        config_file: str,
        parse_error: Optional[str] = None,
        line_number: Optional[int] = None,
    ):
        details: Dict[str, Any] = {}
        if parse_error:
            details["parse_error"] = parse_error
        if line_number:
            details["line_number"] = line_number

        suggestions = [
            "检查配置文件格式是否正确（YAML 或 JSON）",
            "确认 YAML 缩进是否正确（使用空格而非制表符）",
            "确认 JSON 语法是否正确（引号、逗号、括号）",
        ]

        super().__init__(
            message=f"配置文件解析失败: {config_file}",
            error_code="CONFIG_PARSE_ERROR",
            details=details,
            suggestions=suggestions,
            config_file=config_file,
        )


class ConfigValidationError(ConfigError):
    """配置验证错误"""

    def __init__(
        self,
        message: str,
        validation_errors: Optional[List[str]] = None,
        config_file: Optional[str] = None,
    ):
        details: Dict[str, Any] = {}
        if validation_errors:
            details["validation_errors"] = validation_errors

        suggestions = [
            "检查必填字段是否完整",
            "检查字段类型是否正确",
            "检查字段值是否在允许范围内",
        ]

        super().__init__(
            message=message,
            error_code="CONFIG_VALIDATION_ERROR",
            details=details,
            suggestions=suggestions,
            config_file=config_file,
        )


class DataSourceConfigError(ConfigError):
    """数据源配置错误"""

    def __init__(
        self,
        source_name: str,
        reason: str,
        config_file: Optional[str] = None,
    ):
        super().__init__(
            message=f"数据源配置错误 [{source_name}]: {reason}",
            error_code="DATA_SOURCE_CONFIG_ERROR",
            details={"source_name": source_name, "reason": reason},
            suggestions=[
                "检查数据源连接参数是否正确",
                "确认数据源类型（database/api/file）是否匹配",
                "检查数据源是否启用",
            ],
            config_file=config_file,
        )


class RuleConfigError(ConfigError):
    """规则配置错误"""

    def __init__(
        self,
        rule_name: str,
        reason: str,
        config_file: Optional[str] = None,
    ):
        super().__init__(
            message=f"规则配置错误 [{rule_name}]: {reason}",
            error_code="RULE_CONFIG_ERROR",
            details={"rule_name": rule_name, "reason": reason},
            suggestions=[
                "检查规则类型是否正确（existence/status/time）",
                "检查规则参数是否完整",
                "确认规则是否启用",
            ],
            config_file=config_file,
        )


# ============================================================================
# 数据错误类
# ============================================================================


class DataError(SpecimenTraceError):
    """
    数据错误基类

    用于数据处理过程中的错误。
    """

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None,
        data_source: Optional[str] = None,
    ):
        suggestions = suggestions or []
        if data_source:
            suggestions.insert(0, f"检查数据源: {data_source}")
        super().__init__(
            message=message,
            error_code=error_code or "DATA_ERROR",
            details=details,
            suggestions=suggestions,
            recoverable=True,
        )
        self.data_source = data_source


class DataFileNotFoundError(DataError):
    """数据文件不存在错误"""

    def __init__(self, file_path: str, data_source: Optional[str] = None):
        super().__init__(
            message=f"数据文件不存在: {file_path}",
            error_code="DATA_FILE_NOT_FOUND",
            details={"file_path": file_path},
            suggestions=[
                "确认文件路径是否正确",
                "检查文件是否存在",
                "确认文件扩展名是否正确",
            ],
            data_source=data_source,
        )


class DataParseError(DataError):
    """数据解析错误"""

    def __init__(
        self,
        file_path: str,
        parse_error: Optional[str] = None,
        row_number: Optional[int] = None,
        data_source: Optional[str] = None,
    ):
        details: Dict[str, Any] = {"file_path": file_path}
        if parse_error:
            details["parse_error"] = parse_error
        if row_number:
            details["row_number"] = row_number

        suggestions = [
            "检查文件格式是否正确（CSV/JSON/Excel）",
            "检查文件编码是否正确（推荐 UTF-8）",
            "检查文件是否损坏",
        ]

        super().__init__(
            message=f"数据文件解析失败: {file_path}",
            error_code="DATA_PARSE_ERROR",
            details=details,
            suggestions=suggestions,
            data_source=data_source,
        )


class DataValidationError(DataError):
    """数据验证错误"""

    def __init__(
        self,
        message: str,
        validation_errors: Optional[List[str]] = None,
        specimen_id: Optional[str] = None,
        data_source: Optional[str] = None,
    ):
        details: Dict[str, Any] = {}
        if validation_errors:
            details["validation_errors"] = validation_errors
        if specimen_id:
            details["specimen_id"] = specimen_id

        suggestions = [
            "检查必填字段是否完整",
            "检查字段格式是否正确",
            "检查字段值是否在允许范围内",
        ]

        super().__init__(
            message=message,
            error_code="DATA_VALIDATION_ERROR",
            details=details,
            suggestions=suggestions,
            data_source=data_source,
        )


class DataConnectionError(DataError):
    """数据连接错误"""

    def __init__(
        self,
        source_name: str,
        connection_type: str,
        reason: Optional[str] = None,
    ):
        suggestions = {
            "database": [
                "检查数据库连接参数是否正确",
                "确认数据库服务是否运行",
                "检查网络连接是否正常",
                "确认数据库用户权限是否足够",
            ],
            "api": [
                "检查 API 地址是否正确",
                "确认 API 服务是否可用",
                "检查网络连接是否正常",
                "确认 API 认证信息是否正确",
            ],
            "file": [
                "检查文件路径是否正确",
                "确认文件是否存在",
                "检查文件读取权限",
            ],
        }

        super().__init__(
            message=f"数据源连接失败 [{source_name}]: {reason or '未知原因'}",
            error_code="DATA_CONNECTION_ERROR",
            details={
                "source_name": source_name,
                "connection_type": connection_type,
                "reason": reason,
            },
            suggestions=suggestions.get(connection_type, ["检查连接参数是否正确"]),
            data_source=source_name,
        )


class DataQueryError(DataError):
    """数据查询错误"""

    def __init__(
        self,
        source_name: str,
        query: Optional[str] = None,
        reason: Optional[str] = None,
    ):
        details = {"source_name": source_name}
        if query:
            details["query"] = query
        if reason:
            details["reason"] = reason

        super().__init__(
            message=f"数据查询失败 [{source_name}]: {reason or '未知原因'}",
            error_code="DATA_QUERY_ERROR",
            details=details,
            suggestions=[
                "检查查询语句是否正确",
                "确认表/字段是否存在",
                "检查查询权限是否足够",
            ],
            data_source=source_name,
        )


class EmptyDataError(DataError):
    """空数据错误"""

    def __init__(
        self,
        source_name: str,
        expected_type: Optional[str] = None,
    ):
        details = {"source_name": source_name}
        if expected_type:
            details["expected_type"] = expected_type

        super().__init__(
            message=f"数据源返回空数据 [{source_name}]",
            error_code="EMPTY_DATA_ERROR",
            details=details,
            suggestions=[
                "确认数据源中是否有数据",
                "检查查询条件是否过于严格",
                "确认数据是否已被清空",
            ],
            data_source=source_name,
        )


# ============================================================================
# 系统错误类
# ============================================================================


class SystemError(SpecimenTraceError):
    """
    系统错误基类

    用于系统级别的错误，通常不可恢复。
    """

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None,
    ):
        super().__init__(
            message=message,
            error_code=error_code or "SYSTEM_ERROR",
            details=details,
            suggestions=suggestions,
            recoverable=False,
        )


class DependencyError(SystemError):
    """依赖错误"""

    def __init__(
        self,
        dependency_name: str,
        reason: Optional[str] = None,
        required_version: Optional[str] = None,
    ):
        details = {"dependency_name": dependency_name}
        if reason:
            details["reason"] = reason
        if required_version:
            details["required_version"] = required_version

        suggestions = [
            f"安装依赖: pip install {dependency_name}",
        ]
        if required_version:
            suggestions[0] = f"安装依赖: pip install {dependency_name}>={required_version}"

        super().__init__(
            message=f"缺少依赖 [{dependency_name}]: {reason or '未安装'}",
            error_code="DEPENDENCY_ERROR",
            details=details,
            suggestions=suggestions,
        )


class PermissionError(SystemError):
    """权限错误"""

    def __init__(
        self,
        resource: str,
        operation: str,
        reason: Optional[str] = None,
    ):
        super().__init__(
            message=f"权限不足: 无法{operation} {resource}",
            error_code="PERMISSION_ERROR",
            details={"resource": resource, "operation": operation, "reason": reason},
            suggestions=[
                "检查文件/目录权限",
                "确认当前用户是否有足够的权限",
                "尝试使用管理员权限运行",
            ],
        )


class MemoryError(SystemError):
    """内存错误"""

    def __init__(
        self,
        required_memory: Optional[str] = None,
        available_memory: Optional[str] = None,
    ):
        details: Dict[str, Any] = {}
        if required_memory:
            details["required_memory"] = required_memory
        if available_memory:
            details["available_memory"] = available_memory

        super().__init__(
            message="内存不足，无法完成操作",
            error_code="MEMORY_ERROR",
            details=details,
            suggestions=[
                "减少处理的数据量",
                "使用分批处理模式",
                "关闭其他应用程序释放内存",
                "增加系统可用内存",
            ],
        )


class TimeoutError(SystemError):
    """超时错误"""

    def __init__(
        self,
        operation: str,
        timeout_seconds: Optional[int] = None,
    ):
        details: Dict[str, Any] = {"operation": operation}
        if timeout_seconds:
            details["timeout_seconds"] = timeout_seconds

        super().__init__(
            message=f"操作超时: {operation}",
            error_code="TIMEOUT_ERROR",
            details=details,
            suggestions=[
                "增加超时时间设置",
                "减少处理的数据量",
                "检查网络连接是否正常",
                "检查系统负载是否过高",
            ],
        )


class ResourceNotFoundError(SystemError):
    """资源不存在错误"""

    def __init__(
        self,
        resource_type: str,
        resource_name: str,
    ):
        super().__init__(
            message=f"{resource_type}不存在: {resource_name}",
            error_code="RESOURCE_NOT_FOUND",
            details={"resource_type": resource_type, "resource_name": resource_name},
            suggestions=[
                f"确认{resource_type}名称是否正确",
                f"检查{resource_type}是否存在",
            ],
        )


# ============================================================================
# 处理错误类
# ============================================================================


class ProcessingError(SpecimenTraceError):
    """
    处理错误基类

    用于数据处理、检测、报告生成过程中的错误。
    """

    def __init__(
        self,
        message: str,
        error_code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None,
        phase: Optional[str] = None,
    ):
        suggestions = suggestions or []
        if phase:
            suggestions.insert(0, f"错误发生在阶段: {phase}")
        super().__init__(
            message=message,
            error_code=error_code or "PROCESSING_ERROR",
            details=details,
            suggestions=suggestions,
            recoverable=True,
        )
        self.phase = phase


class CollectionError(ProcessingError):
    """数据采集错误"""

    def __init__(
        self,
        source_name: str,
        reason: str,
        collected_count: Optional[int] = None,
    ):
        details: Dict[str, Any] = {"source_name": source_name, "reason": reason}
        if collected_count is not None:
            details["collected_count"] = collected_count

        super().__init__(
            message=f"数据采集失败 [{source_name}]: {reason}",
            error_code="COLLECTION_ERROR",
            details=details,
            suggestions=[
                "检查数据源连接是否正常",
                "检查数据源配置是否正确",
                "查看详细日志获取更多信息",
            ],
            phase="数据采集",
        )


class CleaningError(ProcessingError):
    """数据清洗错误"""

    def __init__(
        self,
        specimen_id: Optional[str],
        reason: str,
    ):
        details = {"reason": reason}
        if specimen_id:
            details["specimen_id"] = specimen_id

        super().__init__(
            message=f"数据清洗失败: {reason}",
            error_code="CLEANING_ERROR",
            details=details,
            suggestions=[
                "检查数据格式是否正确",
                "检查字段值是否有效",
                "查看详细日志获取更多信息",
            ],
            phase="数据清洗",
        )


class AlignmentError(ProcessingError):
    """编码对齐错误"""

    def __init__(
        self,
        specimen_id: Optional[str],
        reason: str,
    ):
        details = {"reason": reason}
        if specimen_id:
            details["specimen_id"] = specimen_id

        super().__init__(
            message=f"编码对齐失败: {reason}",
            error_code="ALIGNMENT_ERROR",
            details=details,
            suggestions=[
                "检查标本编号格式是否正确",
                "检查对齐规则配置是否正确",
                "查看详细日志获取更多信息",
            ],
            phase="编码对齐",
        )


class DetectionError(ProcessingError):
    """一致性检测错误"""

    def __init__(
        self,
        rule_name: Optional[str],
        reason: str,
    ):
        details = {"reason": reason}
        if rule_name:
            details["rule_name"] = rule_name

        super().__init__(
            message=f"一致性检测失败: {reason}",
            error_code="DETECTION_ERROR",
            details=details,
            suggestions=[
                "检查检测规则配置是否正确",
                "检查数据是否完整",
                "查看详细日志获取更多信息",
            ],
            phase="一致性检测",
        )


class ReportGenerationError(ProcessingError):
    """报告生成错误"""

    def __init__(
        self,
        report_format: Optional[str],
        reason: str,
    ):
        details = {"reason": reason}
        if report_format:
            details["report_format"] = report_format

        suggestions = [
            "检查报告模板是否存在",
            "检查输出目录是否可写",
            "查看详细日志获取更多信息",
        ]

        super().__init__(
            message=f"报告生成失败: {reason}",
            error_code="REPORT_GENERATION_ERROR",
            details=details,
            suggestions=suggestions,
            phase="报告生成",
        )


class ExportError(ProcessingError):
    """数据导出错误"""

    def __init__(
        self,
        export_format: Optional[str],
        output_path: Optional[str],
        reason: str,
    ):
        details = {"reason": reason}
        if export_format:
            details["export_format"] = export_format
        if output_path:
            details["output_path"] = output_path

        super().__init__(
            message=f"数据导出失败: {reason}",
            error_code="EXPORT_ERROR",
            details=details,
            suggestions=[
                "检查输出路径是否可写",
                "检查导出格式是否支持",
                "检查磁盘空间是否充足",
            ],
            phase="数据导出",
        )


# ============================================================================
# 错误处理工具函数
# ============================================================================


def format_error_message(error: Exception) -> str:
    """
    格式化错误消息为用户友好的格式

    Args:
        error: 异常对象

    Returns:
        格式化后的错误消息
    """
    if isinstance(error, SpecimenTraceError):
        return error.get_user_message()
    else:
        return f"错误: {str(error)}"


def get_error_details(error: Exception) -> Dict[str, Any]:
    """
    获取错误的详细信息

    Args:
        error: 异常对象

    Returns:
        错误详细信息字典
    """
    if isinstance(error, SpecimenTraceError):
        return error.to_dict()
    else:
        return {
            "error_type": error.__class__.__name__,
            "message": str(error),
            "error_code": "UNKNOWN_ERROR",
            "details": {},
            "suggestions": ["查看详细日志获取更多信息"],
            "recoverable": False,
        }


def is_recoverable(error: Exception) -> bool:
    """
    判断错误是否可恢复

    Args:
        error: 异常对象

    Returns:
        是否可恢复
    """
    if isinstance(error, SpecimenTraceError):
        return error.recoverable
    return False


def get_error_suggestions(error: Exception) -> List[str]:
    """
    获取错误处理建议

    Args:
        error: 异常对象

    Returns:
        建议措施列表
    """
    if isinstance(error, SpecimenTraceError):
        return error.suggestions
    return ["查看详细日志获取更多信息"]


# 错误类型映射
ERROR_TYPE_MAP = {
    "config": [
        ConfigError,
        ConfigFileNotFoundError,
        ConfigParseError,
        ConfigValidationError,
        DataSourceConfigError,
        RuleConfigError,
    ],
    "data": [
        DataError,
        DataFileNotFoundError,
        DataParseError,
        DataValidationError,
        DataConnectionError,
        DataQueryError,
        EmptyDataError,
    ],
    "system": [
        SystemError,
        DependencyError,
        PermissionError,
        MemoryError,
        TimeoutError,
        ResourceNotFoundError,
    ],
    "processing": [
        ProcessingError,
        CollectionError,
        CleaningError,
        AlignmentError,
        DetectionError,
        ReportGenerationError,
        ExportError,
    ],
}


def classify_error(error: Exception) -> str:
    """
    分类错误类型

    Args:
        error: 异常对象

    Returns:
        错误类型（config/data/system/processing/unknown）
    """
    for error_type, error_classes in ERROR_TYPE_MAP.items():
        if isinstance(error, tuple(error_classes)):
            return error_type
    return "unknown"


def create_error_summary(errors: List[Exception]) -> Dict[str, Any]:
    """
    创建错误摘要

    Args:
        errors: 错误列表

    Returns:
        错误摘要字典
    """
    summary: Dict[str, Any] = {
        "total_errors": len(errors),
        "by_type": {},
        "by_category": {},
        "recoverable_count": 0,
        "non_recoverable_count": 0,
        "errors": [],
    }

    for error in errors:
        error_category = classify_error(error)
        error_type = error.__class__.__name__

        # 按类别统计
        if error_category not in summary["by_category"]:
            summary["by_category"][error_category] = 0
        summary["by_category"][error_category] += 1

        # 按类型统计
        if error_type not in summary["by_type"]:
            summary["by_type"][error_type] = 0
        summary["by_type"][error_type] += 1

        # 可恢复统计
        if is_recoverable(error):
            summary["recoverable_count"] += 1
        else:
            summary["non_recoverable_count"] += 1

        # 错误详情
        summary["errors"].append(get_error_details(error))

    return summary
