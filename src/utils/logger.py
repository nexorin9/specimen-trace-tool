"""
日志管理模块

提供日志记录和管理功能，支持按日期分割日志文件。
"""

import logging
import logging.handlers
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Union


@dataclass
class LogConfig:
    """日志配置

    Attributes:
        name: 日志器名称
        level: 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL）
        log_dir: 日志文件目录
        console_output: 是否输出到控制台
        file_output: 是否输出到文件
        max_file_size: 单个日志文件最大大小（字节）
        backup_count: 保留的日志文件数量
        date_format: 日期格式
        format: 日志格式字符串
        encoding: 日志文件编码
    """

    name: str = "specimen_trace"
    level: str = "INFO"
    log_dir: Optional[str] = None
    console_output: bool = True
    file_output: bool = True
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 5
    date_format: str = "%Y-%m-%d %H:%M:%S"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    encoding: str = "utf-8"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "level": self.level,
            "log_dir": self.log_dir,
            "console_output": self.console_output,
            "file_output": self.file_output,
            "max_file_size": self.max_file_size,
            "backup_count": self.backup_count,
            "date_format": self.date_format,
            "format": self.format,
            "encoding": self.encoding,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LogConfig":
        """从字典创建配置"""
        return cls(
            name=data.get("name", "specimen_trace"),
            level=data.get("level", "INFO"),
            log_dir=data.get("log_dir"),
            console_output=data.get("console_output", True),
            file_output=data.get("file_output", True),
            max_file_size=data.get("max_file_size", 10 * 1024 * 1024),
            backup_count=data.get("backup_count", 5),
            date_format=data.get("date_format", "%Y-%m-%d %H:%M:%S"),
            format=data.get("format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"),
            encoding=data.get("encoding", "utf-8"),
        )


class LogManager:
    """日志管理器

    提供日志器的创建、配置和管理功能。
    支持按日期分割日志文件，支持控制台和文件输出。
    """

    _loggers: Dict[str, logging.Logger] = {}
    _default_config: LogConfig = LogConfig()

    @classmethod
    def setup(
        cls,
        name: str = "specimen_trace",
        level: str = "INFO",
        log_dir: Optional[str] = None,
        console_output: bool = True,
        file_output: bool = True,
        **kwargs,
    ) -> logging.Logger:
        """设置日志器

        Args:
            name: 日志器名称
            level: 日志级别
            log_dir: 日志文件目录
            console_output: 是否输出到控制台
            file_output: 是否输出到文件
            **kwargs: 其他配置参数

        Returns:
            配置好的日志器
        """
        config = LogConfig(
            name=name,
            level=level,
            log_dir=log_dir,
            console_output=console_output,
            file_output=file_output,
            **kwargs,
        )
        return cls._create_logger(config)

    @classmethod
    def setup_with_config(cls, config: LogConfig) -> logging.Logger:
        """使用配置对象设置日志器

        Args:
            config: 日志配置

        Returns:
            配置好的日志器
        """
        return cls._create_logger(config)

    @classmethod
    def _create_logger(cls, config: LogConfig) -> logging.Logger:
        """创建日志器

        Args:
            config: 日志配置

        Returns:
            配置好的日志器
        """
        # 如果已存在同名日志器，先移除
        if config.name in cls._loggers:
            logger = cls._loggers[config.name]
            # 清除现有 handlers
            logger.handlers.clear()
        else:
            logger = logging.getLogger(config.name)
            cls._loggers[config.name] = logger

        # 设置日志级别
        level = cls._get_level(config.level)
        logger.setLevel(level)

        # 创建格式器
        formatter = logging.Formatter(fmt=config.format, datefmt=config.date_format)

        # 添加控制台处理器
        if config.console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(level)
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

        # 添加文件处理器
        if config.file_output and config.log_dir:
            # 创建日志目录
            log_path = Path(config.log_dir)
            log_path.mkdir(parents=True, exist_ok=True)

            # 使用 RotatingFileHandler 按大小分割
            log_file = log_path / f"{config.name}.log"
            file_handler = logging.handlers.RotatingFileHandler(
                filename=str(log_file),
                maxBytes=config.max_file_size,
                backupCount=config.backup_count,
                encoding=config.encoding,
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        # 防止日志向上传播
        logger.propagate = False

        return logger

    @classmethod
    def _get_level(cls, level_str: str) -> int:
        """获取日志级别数值

        Args:
            level_str: 日志级别字符串

        Returns:
            日志级别数值
        """
        level_map = {
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "WARNING": logging.WARNING,
            "ERROR": logging.ERROR,
            "CRITICAL": logging.CRITICAL,
        }
        return level_map.get(level_str.upper(), logging.INFO)

    @classmethod
    def get_logger(cls, name: str = "specimen_trace") -> logging.Logger:
        """获取日志器

        Args:
            name: 日志器名称

        Returns:
            日志器，如果不存在则创建默认配置的日志器
        """
        if name not in cls._loggers:
            return cls.setup(name)
        return cls._loggers[name]

    @classmethod
    def set_default_config(cls, config: LogConfig) -> None:
        """设置默认配置

        Args:
            config: 默认日志配置
        """
        cls._default_config = config

    @classmethod
    def get_default_config(cls) -> LogConfig:
        """获取默认配置

        Returns:
            默认日志配置
        """
        return cls._default_config

    @classmethod
    def remove_logger(cls, name: str) -> bool:
        """移除日志器

        Args:
            name: 日志器名称

        Returns:
            是否成功移除
        """
        if name in cls._loggers:
            logger = cls._loggers[name]
            logger.handlers.clear()
            del cls._loggers[name]
            return True
        return False

    @classmethod
    def list_loggers(cls) -> list:
        """列出所有日志器名称

        Returns:
            日志器名称列表
        """
        return list(cls._loggers.keys())

    @classmethod
    def create_date_based_logger(
        cls, name: str, log_dir: str, level: str = "INFO", suffix: str = "%Y-%m-%d", **kwargs
    ) -> logging.Logger:
        """创建按日期分割的日志器

        Args:
            name: 日志器名称
            log_dir: 日志文件目录
            level: 日志级别
            suffix: 日期后缀格式
            **kwargs: 其他配置参数

        Returns:
            配置好的日志器
        """
        # 创建日志目录
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)

        # 创建配置
        config = LogConfig(name=name, level=level, log_dir=log_dir, **kwargs)

        # 如果已存在同名日志器，先移除
        if name in cls._loggers:
            logger = cls._loggers[name]
            logger.handlers.clear()
        else:
            logger = logging.getLogger(name)
            cls._loggers[name] = logger

        # 设置日志级别
        level_num = cls._get_level(level)
        logger.setLevel(level_num)

        # 创建格式器
        formatter = logging.Formatter(fmt=config.format, datefmt=config.date_format)

        # 添加控制台处理器
        if config.console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(level_num)
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

        # 使用 TimedRotatingFileHandler 按日期分割
        if config.file_output:
            log_file = log_path / f"{name}.log"
            file_handler = logging.handlers.TimedRotatingFileHandler(
                filename=str(log_file),
                when="midnight",
                interval=1,
                backupCount=config.backup_count,
                encoding=config.encoding,
            )
            file_handler.suffix = suffix
            file_handler.setLevel(level_num)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)

        logger.propagate = False

        return logger


def setup_logger(
    name: str = "specimen_trace",
    level: str = "INFO",
    log_dir: Optional[str] = None,
    console_output: bool = True,
    file_output: bool = True,
    **kwargs,
) -> logging.Logger:
    """设置日志器（便捷函数）

    Args:
        name: 日志器名称
        level: 日志级别
        log_dir: 日志文件目录
        console_output: 是否输出到控制台
        file_output: 是否输出到文件
        **kwargs: 其他配置参数

    Returns:
        配置好的日志器
    """
    return LogManager.setup(
        name=name,
        level=level,
        log_dir=log_dir,
        console_output=console_output,
        file_output=file_output,
        **kwargs,
    )


def get_logger(name: str = "specimen_trace") -> logging.Logger:
    """获取日志器（便捷函数）

    Args:
        name: 日志器名称

    Returns:
        日志器
    """
    return LogManager.get_logger(name)


class ContextLogger:
    """上下文日志器

    提供带上下文信息的日志记录功能。
    """

    def __init__(self, logger: logging.Logger, context: Optional[Dict[str, Any]] = None):
        """初始化上下文日志器

        Args:
            logger: 基础日志器
            context: 上下文信息字典
        """
        self._logger = logger
        self._context = context or {}

    def _format_message(self, msg: str) -> str:
        """格式化消息，添加上下文信息

        Args:
            msg: 原始消息

        Returns:
            格式化后的消息
        """
        if self._context:
            context_str = " | ".join(f"{k}={v}" for k, v in self._context.items())
            return f"[{context_str}] {msg}"
        return msg

    def debug(self, msg: str, *args, **kwargs) -> None:
        """记录 DEBUG 级别日志"""
        self._logger.debug(self._format_message(msg), *args, **kwargs)

    def info(self, msg: str, *args, **kwargs) -> None:
        """记录 INFO 级别日志"""
        self._logger.info(self._format_message(msg), *args, **kwargs)

    def warning(self, msg: str, *args, **kwargs) -> None:
        """记录 WARNING 级别日志"""
        self._logger.warning(self._format_message(msg), *args, **kwargs)

    def error(self, msg: str, *args, **kwargs) -> None:
        """记录 ERROR 级别日志"""
        self._logger.error(self._format_message(msg), *args, **kwargs)

    def critical(self, msg: str, *args, **kwargs) -> None:
        """记录 CRITICAL 级别日志"""
        self._logger.critical(self._format_message(msg), *args, **kwargs)

    def exception(self, msg: str, *args, **kwargs) -> None:
        """记录异常日志"""
        self._logger.exception(self._format_message(msg), *args, **kwargs)

    def update_context(self, key: str, value: Any) -> None:
        """更新上下文信息

        Args:
            key: 键名
            value: 值
        """
        self._context[key] = value

    def remove_context(self, key: str) -> None:
        """移除上下文信息

        Args:
            key: 键名
        """
        self._context.pop(key, None)

    def clear_context(self) -> None:
        """清空上下文信息"""
        self._context.clear()

    def with_context(self, **kwargs) -> "ContextLogger":
        """创建带额外上下文的日志器

        Args:
            **kwargs: 额外的上下文信息

        Returns:
            新的上下文日志器
        """
        new_context = {**self._context, **kwargs}
        return ContextLogger(self._logger, new_context)
