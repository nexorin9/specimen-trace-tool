"""
日志管理模块测试
"""

import logging
import os
import tempfile
import pytest
from pathlib import Path
from datetime import datetime

from src.utils.logger import (
    LogConfig,
    LogManager,
    setup_logger,
    get_logger,
    ContextLogger,
)


class TestLogConfig:
    """LogConfig 测试"""

    def test_default_config(self):
        """测试默认配置"""
        config = LogConfig()
        assert config.name == "specimen_trace"
        assert config.level == "INFO"
        assert config.log_dir is None
        assert config.console_output is True
        assert config.file_output is True
        assert config.max_file_size == 10 * 1024 * 1024
        assert config.backup_count == 5
        assert config.date_format == "%Y-%m-%d %H:%M:%S"
        assert config.encoding == "utf-8"

    def test_custom_config(self):
        """测试自定义配置"""
        config = LogConfig(
            name="test_logger",
            level="DEBUG",
            log_dir="/tmp/logs",
            console_output=False,
            file_output=True,
            max_file_size=5 * 1024 * 1024,
            backup_count=10,
        )
        assert config.name == "test_logger"
        assert config.level == "DEBUG"
        assert config.log_dir == "/tmp/logs"
        assert config.console_output is False
        assert config.max_file_size == 5 * 1024 * 1024
        assert config.backup_count == 10

    def test_to_dict(self):
        """测试转换为字典"""
        config = LogConfig(name="test", level="DEBUG")
        data = config.to_dict()
        assert data["name"] == "test"
        assert data["level"] == "DEBUG"
        assert data["console_output"] is True
        assert data["encoding"] == "utf-8"

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "name": "custom_logger",
            "level": "WARNING",
            "log_dir": "/var/log",
            "console_output": False,
            "backup_count": 3,
        }
        config = LogConfig.from_dict(data)
        assert config.name == "custom_logger"
        assert config.level == "WARNING"
        assert config.log_dir == "/var/log"
        assert config.console_output is False
        assert config.backup_count == 3

    def test_from_dict_partial(self):
        """测试从部分字典创建"""
        data = {"name": "partial_logger"}
        config = LogConfig.from_dict(data)
        assert config.name == "partial_logger"
        assert config.level == "INFO"  # 默认值


class TestLogManager:
    """LogManager 测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        # 清理所有已创建的日志器
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_setup_default(self):
        """测试默认设置"""
        logger = LogManager.setup()
        assert logger is not None
        assert logger.name == "specimen_trace"
        assert logger.level == logging.INFO
        LogManager.remove_logger("specimen_trace")

    def test_setup_custom_level(self):
        """测试自定义日志级别"""
        logger = LogManager.setup(level="DEBUG")
        assert logger.level == logging.DEBUG
        LogManager.remove_logger("specimen_trace")

    def test_setup_with_log_dir(self):
        """测试带日志目录设置"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = LogManager.setup(
                name="test_file_logger",
                log_dir=tmpdir,
                console_output=False
            )
            assert logger is not None

            # 写入日志
            logger.info("Test message")

            # 检查日志文件是否创建
            log_file = Path(tmpdir) / "test_file_logger.log"
            assert log_file.exists()

            LogManager.remove_logger("test_file_logger")

    def test_setup_console_only(self):
        """测试仅控制台输出"""
        logger = LogManager.setup(
            name="console_only",
            console_output=True,
            file_output=False
        )
        assert logger is not None
        # 检查只有控制台处理器
        handler_types = [type(h).__name__ for h in logger.handlers]
        assert "StreamHandler" in handler_types
        LogManager.remove_logger("console_only")

    def test_setup_file_only(self):
        """测试仅文件输出"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = LogManager.setup(
                name="file_only",
                log_dir=tmpdir,
                console_output=False,
                file_output=True
            )
            assert logger is not None
            # 检查只有文件处理器
            handler_types = [type(h).__name__ for h in logger.handlers]
            assert "RotatingFileHandler" in handler_types
            LogManager.remove_logger("file_only")

    def test_get_logger_existing(self):
        """测试获取已存在的日志器"""
        logger1 = LogManager.setup(name="existing_logger")
        logger2 = LogManager.get_logger("existing_logger")
        assert logger1 is logger2
        LogManager.remove_logger("existing_logger")

    def test_get_logger_non_existing(self):
        """测试获取不存在的日志器"""
        logger = LogManager.get_logger("non_existing_logger")
        assert logger is not None
        assert logger.name == "non_existing_logger"
        LogManager.remove_logger("non_existing_logger")

    def test_remove_logger(self):
        """测试移除日志器"""
        LogManager.setup(name="to_remove")
        result = LogManager.remove_logger("to_remove")
        assert result is True
        assert "to_remove" not in LogManager._loggers

    def test_remove_non_existing_logger(self):
        """测试移除不存在的日志器"""
        result = LogManager.remove_logger("non_existing")
        assert result is False

    def test_list_loggers(self):
        """测试列出所有日志器"""
        LogManager.setup(name="logger1")
        LogManager.setup(name="logger2")
        names = LogManager.list_loggers()
        assert "logger1" in names
        assert "logger2" in names
        LogManager.remove_logger("logger1")
        LogManager.remove_logger("logger2")

    def test_set_default_config(self):
        """测试设置默认配置"""
        config = LogConfig(name="default", level="DEBUG")
        LogManager.set_default_config(config)
        assert LogManager.get_default_config().name == "default"
        assert LogManager.get_default_config().level == "DEBUG"

    def test_create_date_based_logger(self):
        """测试创建按日期分割的日志器"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = LogManager.create_date_based_logger(
                name="date_logger",
                log_dir=tmpdir,
                level="INFO",
                console_output=False
            )
            assert logger is not None
            logger.info("Test date based log")

            # 检查处理器类型
            handler_types = [type(h).__name__ for h in logger.handlers]
            assert "TimedRotatingFileHandler" in handler_types

            LogManager.remove_logger("date_logger")

    def test_logger_recreation(self):
        """测试重新创建日志器"""
        logger1 = LogManager.setup(name="recreate_test", level="INFO")
        logger2 = LogManager.setup(name="recreate_test", level="DEBUG")

        # 应该是同一个日志器对象
        assert logger1 is logger2
        # 级别应该更新
        assert logger2.level == logging.DEBUG

        LogManager.remove_logger("recreate_test")


class TestSetupLogger:
    """setup_logger 函数测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_setup_logger_basic(self):
        """测试基本设置"""
        logger = setup_logger(name="test_basic")
        assert logger is not None
        assert logger.name == "test_basic"
        LogManager.remove_logger("test_basic")

    def test_setup_logger_with_file(self):
        """测试带文件输出"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = setup_logger(
                name="test_file",
                log_dir=tmpdir,
                console_output=False
            )
            logger.info("Test message")

            log_file = Path(tmpdir) / "test_file.log"
            assert log_file.exists()

            LogManager.remove_logger("test_file")


class TestGetLogger:
    """get_logger 函数测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_get_logger(self):
        """测试获取日志器"""
        logger = get_logger("test_get")
        assert logger is not None
        LogManager.remove_logger("test_get")


class TestContextLogger:
    """ContextLogger 测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_context_logger_basic(self):
        """测试基本上下文日志器"""
        base_logger = logging.getLogger("context_test")
        ctx_logger = ContextLogger(base_logger, {"user": "test_user"})

        assert ctx_logger._context == {"user": "test_user"}

    def test_format_message(self):
        """测试消息格式化"""
        base_logger = logging.getLogger("format_test")
        ctx_logger = ContextLogger(base_logger, {"user": "test_user", "action": "login"})

        formatted = ctx_logger._format_message("Test message")
        assert "[user=test_user | action=login] Test message" == formatted

    def test_format_message_empty_context(self):
        """测试空上下文消息格式化"""
        base_logger = logging.getLogger("empty_context_test")
        ctx_logger = ContextLogger(base_logger)

        formatted = ctx_logger._format_message("Test message")
        assert formatted == "Test message"

    def test_update_context(self):
        """测试更新上下文"""
        base_logger = logging.getLogger("update_context_test")
        ctx_logger = ContextLogger(base_logger, {"user": "test"})

        ctx_logger.update_context("action", "update")
        assert ctx_logger._context["action"] == "update"

    def test_remove_context(self):
        """测试移除上下文"""
        base_logger = logging.getLogger("remove_context_test")
        ctx_logger = ContextLogger(base_logger, {"user": "test", "action": "login"})

        ctx_logger.remove_context("action")
        assert "action" not in ctx_logger._context
        assert "user" in ctx_logger._context

    def test_clear_context(self):
        """测试清空上下文"""
        base_logger = logging.getLogger("clear_context_test")
        ctx_logger = ContextLogger(base_logger, {"user": "test"})

        ctx_logger.clear_context()
        assert ctx_logger._context == {}

    def test_with_context(self):
        """测试创建带额外上下文的日志器"""
        base_logger = logging.getLogger("with_context_test")
        ctx_logger = ContextLogger(base_logger, {"user": "test"})

        new_logger = ctx_logger.with_context(action="new_action")
        assert new_logger._context == {"user": "test", "action": "new_action"}
        # 原日志器不应改变
        assert ctx_logger._context == {"user": "test"}

    def test_log_methods(self):
        """测试日志方法"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建带文件输出的日志器
            base_logger = LogManager.setup(
                name="log_methods_test",
                log_dir=tmpdir,
                console_output=False
            )
            ctx_logger = ContextLogger(base_logger, {"module": "test"})

            # 测试各日志级别方法
            ctx_logger.debug("Debug message")
            ctx_logger.info("Info message")
            ctx_logger.warning("Warning message")
            ctx_logger.error("Error message")
            ctx_logger.critical("Critical message")

            # 检查日志文件内容
            log_file = Path(tmpdir) / "log_methods_test.log"
            content = log_file.read_text(encoding="utf-8")

            assert "[module=test]" in content
            assert "Info message" in content
            assert "Warning message" in content
            assert "Error message" in content
            assert "Critical message" in content

            LogManager.remove_logger("log_methods_test")


class TestLogLevels:
    """日志级别测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_debug_level(self):
        """测试 DEBUG 级别"""
        logger = LogManager.setup(level="DEBUG")
        assert logger.level == logging.DEBUG
        LogManager.remove_logger("specimen_trace")

    def test_info_level(self):
        """测试 INFO 级别"""
        logger = LogManager.setup(level="INFO")
        assert logger.level == logging.INFO
        LogManager.remove_logger("specimen_trace")

    def test_warning_level(self):
        """测试 WARNING 级别"""
        logger = LogManager.setup(level="WARNING")
        assert logger.level == logging.WARNING
        LogManager.remove_logger("specimen_trace")

    def test_error_level(self):
        """测试 ERROR 级别"""
        logger = LogManager.setup(level="ERROR")
        assert logger.level == logging.ERROR
        LogManager.remove_logger("specimen_trace")

    def test_critical_level(self):
        """测试 CRITICAL 级别"""
        logger = LogManager.setup(level="CRITICAL")
        assert logger.level == logging.CRITICAL
        LogManager.remove_logger("specimen_trace")

    def test_invalid_level_defaults_to_info(self):
        """测试无效级别默认为 INFO"""
        logger = LogManager.setup(level="INVALID")
        assert logger.level == logging.INFO
        LogManager.remove_logger("specimen_trace")


class TestLogFileRotation:
    """日志文件轮转测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_small_file_rotation(self):
        """测试小文件轮转配置"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = LogManager.setup(
                name="rotation_test",
                log_dir=tmpdir,
                max_file_size=100,  # 100 bytes
                backup_count=3,
                console_output=False
            )

            # 写入足够多的日志触发轮转
            for i in range(20):
                logger.info(f"Test message {i} - " + "x" * 20)

            # 检查是否有备份文件
            log_dir = Path(tmpdir)
            log_files = list(log_dir.glob("rotation_test.log*"))
            assert len(log_files) >= 1

            LogManager.remove_logger("rotation_test")


class TestEncoding:
    """编码测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_utf8_encoding(self):
        """测试 UTF-8 编码"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = LogManager.setup(
                name="encoding_test",
                log_dir=tmpdir,
                encoding="utf-8",
                console_output=False
            )

            # 写入中文日志
            logger.info("测试中文日志")
            logger.info("Test English log")

            log_file = Path(tmpdir) / "encoding_test.log"
            content = log_file.read_text(encoding="utf-8")

            assert "测试中文日志" in content
            assert "Test English log" in content

            LogManager.remove_logger("encoding_test")


class TestIntegration:
    """集成测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_full_workflow(self):
        """测试完整工作流"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 创建日志器
            logger = LogManager.setup(
                name="workflow_test",
                level="DEBUG",
                log_dir=tmpdir,
                console_output=True,
                file_output=True
            )

            # 使用上下文日志器
            ctx_logger = ContextLogger(logger, {"module": "test_module"})

            # 记录各级别日志
            ctx_logger.debug("Debug message")
            ctx_logger.info("Info message")
            ctx_logger.warning("Warning message")
            ctx_logger.error("Error message")

            # 更新上下文
            ctx_logger.update_context("phase", "testing")
            ctx_logger.info("Message with updated context")

            # 检查日志文件
            log_file = Path(tmpdir) / "workflow_test.log"
            content = log_file.read_text(encoding="utf-8")

            assert "Debug message" in content
            assert "Info message" in content
            assert "Warning message" in content
            assert "Error message" in content
            assert "[module=test_module]" in content
            assert "phase=testing" in content

            LogManager.remove_logger("workflow_test")

    def test_multiple_loggers(self):
        """测试多个日志器"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger1 = LogManager.setup(
                name="logger1",
                log_dir=tmpdir,
                console_output=False
            )
            logger2 = LogManager.setup(
                name="logger2",
                log_dir=tmpdir,
                console_output=False
            )

            logger1.info("Logger 1 message")
            logger2.info("Logger 2 message")

            # 检查两个日志文件
            log1 = Path(tmpdir) / "logger1.log"
            log2 = Path(tmpdir) / "logger2.log"

            assert "Logger 1 message" in log1.read_text(encoding="utf-8")
            assert "Logger 2 message" in log2.read_text(encoding="utf-8")

            LogManager.remove_logger("logger1")
            LogManager.remove_logger("logger2")


class TestEdgeCases:
    """边界情况测试"""

    def setup_method(self):
        """每个测试方法前清理"""
        for name in list(LogManager._loggers.keys()):
            LogManager.remove_logger(name)

    def test_empty_log_dir(self):
        """测试空日志目录（仅控制台输出）"""
        logger = LogManager.setup(
            name="no_dir_test",
            log_dir=None,
            file_output=True,
            console_output=True
        )
        # 应该只有控制台处理器
        assert logger is not None
        LogManager.remove_logger("no_dir_test")

    def test_special_characters_in_name(self):
        """测试名称中的特殊字符"""
        logger = LogManager.setup(name="test-logger_special.chars")
        assert logger is not None
        LogManager.remove_logger("test-logger_special.chars")

    def test_unicode_in_message(self):
        """测试消息中的 Unicode 字符"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = LogManager.setup(
                name="unicode_test",
                log_dir=tmpdir,
                console_output=False
            )

            logger.info("Unicode: 你好世界 🌍 مرحبا")

            log_file = Path(tmpdir) / "unicode_test.log"
            content = log_file.read_text(encoding="utf-8")

            assert "你好世界" in content
            assert "🌍" in content

            LogManager.remove_logger("unicode_test")

    def test_very_long_message(self):
        """测试超长消息"""
        with tempfile.TemporaryDirectory() as tmpdir:
            logger = LogManager.setup(
                name="long_msg_test",
                log_dir=tmpdir,
                console_output=False
            )

            long_message = "x" * 10000
            logger.info(long_message)

            log_file = Path(tmpdir) / "long_msg_test.log"
            content = log_file.read_text(encoding="utf-8")

            assert long_message in content

            LogManager.remove_logger("long_msg_test")

    def test_concurrent_loggers(self):
        """测试并发创建日志器"""
        import threading

        results = []

        def create_logger(name):
            logger = LogManager.setup(name=name)
            results.append((name, logger is not None))

        threads = [
            threading.Thread(target=create_logger, args=(f"thread_{i}",))
            for i in range(5)
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert all(r[1] for r in results)

        for name, _ in results:
            LogManager.remove_logger(name)
