"""
工具模块

提供日志管理、异常处理、性能优化等通用功能。
"""

from . import error_recovery, exceptions, performance

# 导出错误恢复类
from .error_recovery import (
    ErrorContext,
    ErrorIsolation,
    ErrorRecoveryManager,
    FallbackStrategy,
    RetryConfig,
    RetryResult,
    retry,
    retry_with_result,
    with_fallback,
)

# 导出常用异常类
from .exceptions import (
    AlignmentError,
    CleaningError,
    CollectionError,
    ConfigError,
    ConfigFileNotFoundError,
    ConfigParseError,
    ConfigValidationError,
    DataConnectionError,
    DataError,
    DataFileNotFoundError,
    DataParseError,
    DataQueryError,
    DataSourceConfigError,
    DataValidationError,
    DependencyError,
    DetectionError,
    EmptyDataError,
    ExportError,
    MemoryError,
    PermissionError,
    ProcessingError,
    ReportGenerationError,
    ResourceNotFoundError,
    RuleConfigError,
    SpecimenTraceError,
    SystemError,
    TimeoutError,
    classify_error,
    create_error_summary,
    format_error_message,
    get_error_details,
    get_error_suggestions,
    is_recoverable,
)
from .logger import LogConfig, LogManager, get_logger, setup_logger

__all__ = [
    "setup_logger",
    "get_logger",
    "LogManager",
    "LogConfig",
    "performance",
    "exceptions",
    "error_recovery",
    # 异常类
    "SpecimenTraceError",
    "ConfigError",
    "ConfigFileNotFoundError",
    "ConfigParseError",
    "ConfigValidationError",
    "DataSourceConfigError",
    "RuleConfigError",
    "DataError",
    "DataFileNotFoundError",
    "DataParseError",
    "DataValidationError",
    "DataConnectionError",
    "DataQueryError",
    "EmptyDataError",
    "SystemError",
    "DependencyError",
    "PermissionError",
    "MemoryError",
    "TimeoutError",
    "ResourceNotFoundError",
    "ProcessingError",
    "CollectionError",
    "CleaningError",
    "AlignmentError",
    "DetectionError",
    "ReportGenerationError",
    "ExportError",
    # 工具函数
    "format_error_message",
    "get_error_details",
    "is_recoverable",
    "get_error_suggestions",
    "classify_error",
    "create_error_summary",
    # 错误恢复类
    "RetryConfig",
    "RetryResult",
    "retry",
    "retry_with_result",
    "FallbackStrategy",
    "with_fallback",
    "ErrorIsolation",
    "ErrorContext",
    "ErrorRecoveryManager",
]
