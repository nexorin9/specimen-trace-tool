"""
自定义异常类测试
"""

import pytest
from src.utils.exceptions import (
    SpecimenTraceError,
    ConfigError,
    ConfigFileNotFoundError,
    ConfigParseError,
    ConfigValidationError,
    DataSourceConfigError,
    RuleConfigError,
    DataError,
    DataFileNotFoundError,
    DataParseError,
    DataValidationError,
    DataConnectionError,
    DataQueryError,
    EmptyDataError,
    SystemError,
    DependencyError,
    PermissionError,
    MemoryError,
    TimeoutError,
    ResourceNotFoundError,
    ProcessingError,
    CollectionError,
    CleaningError,
    AlignmentError,
    DetectionError,
    ReportGenerationError,
    ExportError,
    format_error_message,
    get_error_details,
    is_recoverable,
    get_error_suggestions,
    classify_error,
    create_error_summary,
)


class TestSpecimenTraceError:
    """基础异常类测试"""

    def test_init_default(self):
        """测试默认初始化"""
        error = SpecimenTraceError("测试错误")
        assert error.message == "测试错误"
        assert error.error_code == "UNKNOWN_ERROR"
        assert error.details == {}
        assert error.suggestions == []
        assert error.recoverable is False

    def test_init_custom(self):
        """测试自定义初始化"""
        error = SpecimenTraceError(
            message="测试错误",
            error_code="TEST_ERROR",
            details={"key": "value"},
            suggestions=["建议1", "建议2"],
            recoverable=True,
        )
        assert error.message == "测试错误"
        assert error.error_code == "TEST_ERROR"
        assert error.details == {"key": "value"}
        assert error.suggestions == ["建议1", "建议2"]
        assert error.recoverable is True

    def test_to_dict(self):
        """测试转换为字典"""
        error = SpecimenTraceError(
            message="测试错误",
            error_code="TEST_ERROR",
            details={"key": "value"},
            suggestions=["建议1"],
            recoverable=True,
        )
        result = error.to_dict()
        assert result["error_type"] == "SpecimenTraceError"
        assert result["message"] == "测试错误"
        assert result["error_code"] == "TEST_ERROR"
        assert result["details"] == {"key": "value"}
        assert result["suggestions"] == ["建议1"]
        assert result["recoverable"] is True

    def test_get_user_message(self):
        """测试获取用户友好消息"""
        error = SpecimenTraceError(
            message="测试错误",
            suggestions=["建议1", "建议2"],
        )
        message = error.get_user_message()
        assert "测试错误" in message
        assert "建议措施:" in message
        assert "1. 建议1" in message
        assert "2. 建议2" in message

    def test_get_user_message_no_suggestions(self):
        """测试无建议时的用户消息"""
        error = SpecimenTraceError("测试错误")
        message = error.get_user_message()
        assert message == "测试错误"


class TestConfigErrors:
    """配置错误类测试"""

    def test_config_error(self):
        """测试配置错误基类"""
        error = ConfigError(
            message="配置错误",
            config_file="config.yaml",
        )
        assert error.message == "配置错误"
        assert error.config_file == "config.yaml"
        assert error.recoverable is True
        assert "检查配置文件: config.yaml" in error.suggestions

    def test_config_file_not_found_error(self):
        """测试配置文件不存在错误"""
        error = ConfigFileNotFoundError("config.yaml")
        assert "配置文件不存在" in error.message
        assert error.error_code == "CONFIG_FILE_NOT_FOUND"
        assert error.config_file == "config.yaml"
        assert len(error.suggestions) >= 3  # 至少有 3 条建议

    def test_config_parse_error(self):
        """测试配置解析错误"""
        error = ConfigParseError(
            config_file="config.yaml",
            parse_error="YAML 语法错误",
            line_number=10,
        )
        assert "配置文件解析失败" in error.message
        assert error.error_code == "CONFIG_PARSE_ERROR"
        assert error.details["parse_error"] == "YAML 语法错误"
        assert error.details["line_number"] == 10

    def test_config_validation_error(self):
        """测试配置验证错误"""
        error = ConfigValidationError(
            message="配置验证失败",
            validation_errors=["缺少必填字段", "字段类型错误"],
        )
        assert error.error_code == "CONFIG_VALIDATION_ERROR"
        assert error.details["validation_errors"] == ["缺少必填字段", "字段类型错误"]

    def test_data_source_config_error(self):
        """测试数据源配置错误"""
        error = DataSourceConfigError(
            source_name="LIS",
            reason="连接参数缺失",
        )
        assert "数据源配置错误" in error.message
        assert error.details["source_name"] == "LIS"

    def test_rule_config_error(self):
        """测试规则配置错误"""
        error = RuleConfigError(
            rule_name="existence_rule",
            reason="规则参数缺失",
        )
        assert "规则配置错误" in error.message
        assert error.details["rule_name"] == "existence_rule"


class TestDataErrors:
    """数据错误类测试"""

    def test_data_error(self):
        """测试数据错误基类"""
        error = DataError(
            message="数据错误",
            data_source="LIS",
        )
        assert error.message == "数据错误"
        assert error.data_source == "LIS"
        assert error.recoverable is True

    def test_data_file_not_found_error(self):
        """测试数据文件不存在错误"""
        error = DataFileNotFoundError(
            file_path="/data/specimens.csv",
            data_source="LIS",
        )
        assert "数据文件不存在" in error.message
        assert error.error_code == "DATA_FILE_NOT_FOUND"
        assert error.details["file_path"] == "/data/specimens.csv"

    def test_data_parse_error(self):
        """测试数据解析错误"""
        error = DataParseError(
            file_path="/data/specimens.csv",
            parse_error="CSV 格式错误",
            row_number=100,
        )
        assert "数据文件解析失败" in error.message
        assert error.details["parse_error"] == "CSV 格式错误"
        assert error.details["row_number"] == 100

    def test_data_validation_error(self):
        """测试数据验证错误"""
        error = DataValidationError(
            message="数据验证失败",
            validation_errors=["标本编号缺失", "状态无效"],
            specimen_id="SPC-001",
        )
        assert error.details["specimen_id"] == "SPC-001"
        assert error.details["validation_errors"] == ["标本编号缺失", "状态无效"]

    def test_data_connection_error(self):
        """测试数据连接错误"""
        error = DataConnectionError(
            source_name="LIS",
            connection_type="database",
            reason="连接超时",
        )
        assert "数据源连接失败" in error.message
        assert error.details["connection_type"] == "database"

    def test_data_query_error(self):
        """测试数据查询错误"""
        error = DataQueryError(
            source_name="LIS",
            query="SELECT * FROM specimens",
            reason="表不存在",
        )
        assert "数据查询失败" in error.message
        assert error.details["query"] == "SELECT * FROM specimens"

    def test_empty_data_error(self):
        """测试空数据错误"""
        error = EmptyDataError(
            source_name="LIS",
            expected_type="specimens",
        )
        assert "数据源返回空数据" in error.message
        assert error.details["expected_type"] == "specimens"


class TestSystemErrors:
    """系统错误类测试"""

    def test_system_error(self):
        """测试系统错误基类"""
        error = SystemError("系统错误")
        assert error.message == "系统错误"
        assert error.recoverable is False

    def test_dependency_error(self):
        """测试依赖错误"""
        error = DependencyError(
            dependency_name="pandas",
            reason="未安装",
            required_version="2.0.0",
        )
        assert "缺少依赖" in error.message
        assert error.details["required_version"] == "2.0.0"
        assert "pip install pandas>=2.0.0" in error.suggestions[0]

    def test_permission_error(self):
        """测试权限错误"""
        error = PermissionError(
            resource="/data/config.yaml",
            operation="写入",
        )
        assert "权限不足" in error.message
        assert error.details["resource"] == "/data/config.yaml"

    def test_memory_error(self):
        """测试内存错误"""
        error = MemoryError(
            required_memory="4GB",
            available_memory="2GB",
        )
        assert "内存不足" in error.message
        assert error.details["required_memory"] == "4GB"

    def test_timeout_error(self):
        """测试超时错误"""
        error = TimeoutError(
            operation="数据采集",
            timeout_seconds=30,
        )
        assert "操作超时" in error.message
        assert error.details["timeout_seconds"] == 30

    def test_resource_not_found_error(self):
        """测试资源不存在错误"""
        error = ResourceNotFoundError(
            resource_type="数据源",
            resource_name="LIS",
        )
        assert "数据源不存在" in error.message


class TestProcessingErrors:
    """处理错误类测试"""

    def test_processing_error(self):
        """测试处理错误基类"""
        error = ProcessingError(
            message="处理错误",
            phase="数据采集",
        )
        assert error.message == "处理错误"
        assert error.phase == "数据采集"
        assert error.recoverable is True

    def test_collection_error(self):
        """测试数据采集错误"""
        error = CollectionError(
            source_name="LIS",
            reason="连接失败",
            collected_count=100,
        )
        assert "数据采集失败" in error.message
        assert error.details["collected_count"] == 100
        assert error.phase == "数据采集"

    def test_cleaning_error(self):
        """测试数据清洗错误"""
        error = CleaningError(
            specimen_id="SPC-001",
            reason="格式错误",
        )
        assert "数据清洗失败" in error.message
        assert error.details["specimen_id"] == "SPC-001"
        assert error.phase == "数据清洗"

    def test_alignment_error(self):
        """测试编码对齐错误"""
        error = AlignmentError(
            specimen_id="SPC-001",
            reason="无法匹配",
        )
        assert "编码对齐失败" in error.message
        assert error.phase == "编码对齐"

    def test_detection_error(self):
        """测试一致性检测错误"""
        error = DetectionError(
            rule_name="existence_rule",
            reason="检测失败",
        )
        assert "一致性检测失败" in error.message
        assert error.phase == "一致性检测"

    def test_report_generation_error(self):
        """测试报告生成错误"""
        error = ReportGenerationError(
            report_format="html",
            reason="模板不存在",
        )
        assert "报告生成失败" in error.message
        assert error.phase == "报告生成"

    def test_export_error(self):
        """测试数据导出错误"""
        error = ExportError(
            export_format="csv",
            output_path="/output/result.csv",
            reason="磁盘空间不足",
        )
        assert "数据导出失败" in error.message
        assert error.phase == "数据导出"


class TestUtilityFunctions:
    """工具函数测试"""

    def test_format_error_message_custom(self):
        """测试格式化自定义异常消息"""
        error = SpecimenTraceError(
            message="测试错误",
            suggestions=["建议1", "建议2"],
        )
        message = format_error_message(error)
        assert "测试错误" in message
        assert "建议措施:" in message

    def test_format_error_message_standard(self):
        """测试格式化标准异常消息"""
        error = ValueError("标准错误")
        message = format_error_message(error)
        assert message == "错误: 标准错误"

    def test_get_error_details_custom(self):
        """测试获取自定义异常详情"""
        error = SpecimenTraceError(
            message="测试错误",
            error_code="TEST_ERROR",
        )
        details = get_error_details(error)
        assert details["error_type"] == "SpecimenTraceError"
        assert details["error_code"] == "TEST_ERROR"

    def test_get_error_details_standard(self):
        """测试获取标准异常详情"""
        error = ValueError("标准错误")
        details = get_error_details(error)
        assert details["error_type"] == "ValueError"
        assert details["error_code"] == "UNKNOWN_ERROR"

    def test_is_recoverable_custom(self):
        """测试判断自定义异常是否可恢复"""
        error1 = SpecimenTraceError("可恢复", recoverable=True)
        error2 = SpecimenTraceError("不可恢复", recoverable=False)
        assert is_recoverable(error1) is True
        assert is_recoverable(error2) is False

    def test_is_recoverable_standard(self):
        """测试判断标准异常是否可恢复"""
        error = ValueError("标准错误")
        assert is_recoverable(error) is False

    def test_get_error_suggestions_custom(self):
        """测试获取自定义异常建议"""
        error = SpecimenTraceError(
            message="测试错误",
            suggestions=["建议1", "建议2"],
        )
        suggestions = get_error_suggestions(error)
        assert suggestions == ["建议1", "建议2"]

    def test_get_error_suggestions_standard(self):
        """测试获取标准异常建议"""
        error = ValueError("标准错误")
        suggestions = get_error_suggestions(error)
        assert suggestions == ["查看详细日志获取更多信息"]

    def test_classify_error(self):
        """测试错误分类"""
        assert classify_error(ConfigError("配置错误")) == "config"
        assert classify_error(DataError("数据错误")) == "data"
        assert classify_error(SystemError("系统错误")) == "system"
        assert classify_error(ProcessingError("处理错误")) == "processing"
        assert classify_error(ValueError("标准错误")) == "unknown"

    def test_create_error_summary(self):
        """测试创建错误摘要"""
        errors = [
            ConfigError("配置错误1"),
            ConfigError("配置错误2"),
            DataError("数据错误"),
            SystemError("系统错误"),
            ValueError("标准错误"),
        ]
        summary = create_error_summary(errors)
        assert summary["total_errors"] == 5
        assert summary["by_category"]["config"] == 2
        assert summary["by_category"]["data"] == 1
        assert summary["by_category"]["system"] == 1
        assert summary["by_category"]["unknown"] == 1
        assert summary["recoverable_count"] == 3  # config + data
        assert summary["non_recoverable_count"] == 2  # system + unknown

    def test_create_error_summary_empty(self):
        """测试空错误列表摘要"""
        summary = create_error_summary([])
        assert summary["total_errors"] == 0
        assert summary["by_category"] == {}
        assert summary["recoverable_count"] == 0


class TestErrorInheritance:
    """异常继承关系测试"""

    def test_config_error_inheritance(self):
        """测试配置错误继承"""
        error = ConfigFileNotFoundError("config.yaml")
        assert isinstance(error, ConfigError)
        assert isinstance(error, SpecimenTraceError)
        assert isinstance(error, Exception)

    def test_data_error_inheritance(self):
        """测试数据错误继承"""
        error = DataFileNotFoundError("/data/file.csv")
        assert isinstance(error, DataError)
        assert isinstance(error, SpecimenTraceError)
        assert isinstance(error, Exception)

    def test_system_error_inheritance(self):
        """测试系统错误继承"""
        error = DependencyError("pandas")
        assert isinstance(error, SystemError)
        assert isinstance(error, SpecimenTraceError)
        assert isinstance(error, Exception)

    def test_processing_error_inheritance(self):
        """测试处理错误继承"""
        error = CollectionError("LIS", "连接失败")
        assert isinstance(error, ProcessingError)
        assert isinstance(error, SpecimenTraceError)
        assert isinstance(error, Exception)


class TestEdgeCases:
    """边界情况测试"""

    def test_unicode_message(self):
        """测试 Unicode 消息"""
        error = SpecimenTraceError("测试错误：标本编号「SPC-001」不存在")
        assert error.message == "测试错误：标本编号「SPC-001」不存在"

    def test_special_characters(self):
        """测试特殊字符"""
        error = SpecimenTraceError("错误: \n\t\r特殊字符!@#$%^&*()")
        assert "\n" in error.message
        assert "\t" in error.message

    def test_long_message(self):
        """测试长消息"""
        long_message = "错误消息" * 1000
        error = SpecimenTraceError(long_message)
        assert len(error.message) == len(long_message)

    def test_empty_details(self):
        """测试空详情"""
        error = SpecimenTraceError("错误", details={})
        assert error.details == {}

    def test_none_values(self):
        """测试 None 值"""
        error = ConfigParseError("config.yaml", parse_error=None, line_number=None)
        assert "parse_error" not in error.details
        assert "line_number" not in error.details
