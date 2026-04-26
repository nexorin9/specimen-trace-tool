"""配置模型定义。

定义数据源配置、规则配置、应用配置等配置模型类。
"""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class ConnectionType(Enum):
    """数据源连接类型枚举。"""

    DATABASE = "database"
    API = "api"
    FILE = "file"


class RuleType(Enum):
    """规则类型枚举。"""

    EXISTENCE = "existence"  # 存在性检测
    STATUS = "status"  # 状态检测
    TIME = "time"  # 时间序检测


@dataclass
class DataSourceConfig:
    """数据源配置类。

    定义单个数据源的连接配置信息。

    Attributes:
        system_name: 系统名称（如 LIS、Biobank、Project）
        connection_type: 连接类型（database/api/file）
        connection_params: 连接参数（如数据库连接字符串、API URL、文件路径）
        enabled: 是否启用该数据源
        description: 数据源描述
    """

    system_name: str
    connection_type: ConnectionType
    connection_params: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    description: str = ""

    def validate(self) -> bool:
        """验证配置是否有效。

        Returns:
            配置有效返回 True，否则返回 False

        Raises:
            ValueError: 配置无效时抛出
        """
        if not self.system_name:
            raise ValueError("system_name 不能为空")

        if self.connection_type == ConnectionType.DATABASE:
            required_keys = {"host", "port", "database"}
            if not required_keys.issubset(self.connection_params.keys()):
                raise ValueError(
                    f"数据库连接需要以下参数: {required_keys}, "
                    f"当前提供: {set(self.connection_params.keys())}"
                )

        elif self.connection_type == ConnectionType.API:
            if "url" not in self.connection_params:
                raise ValueError("API 连接需要 url 参数")

        elif self.connection_type == ConnectionType.FILE:
            if "path" not in self.connection_params:
                raise ValueError("文件连接需要 path 参数")
            # 验证文件路径是否存在（可选，因为可能尚未创建）
            file_path = Path(self.connection_params["path"])
            if not file_path.exists():
                # 不抛出异常，只记录警告
                pass

        return True

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含所有配置信息的字典
        """
        return {
            "system_name": self.system_name,
            "connection_type": self.connection_type.value,
            "connection_params": self.connection_params,
            "enabled": self.enabled,
            "description": self.description,
        }


@dataclass
class RuleConfig:
    """规则配置类。

    定义单条检测规则的配置信息。

    Attributes:
        rule_name: 规则名称
        rule_type: 规则类型（existence/status/time）
        rule_params: 规则参数
        enabled: 是否启用该规则
        severity: 问题严重程度（high/medium/low）
        description: 规则描述
    """

    rule_name: str
    rule_type: RuleType
    rule_params: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    severity: str = "medium"
    description: str = ""

    def validate(self) -> bool:
        """验证配置是否有效。

        Returns:
            配置有效返回 True，否则返回 False

        Raises:
            ValueError: 配置无效时抛出
        """
        if not self.rule_name:
            raise ValueError("rule_name 不能为空")

        if self.severity not in {"high", "medium", "low"}:
            raise ValueError(f"severity 必须是 high/medium/low 之一，当前值: {self.severity}")

        # 根据规则类型验证参数
        if self.rule_type == RuleType.EXISTENCE:
            # 存在性规则需要指定检测的系统
            if "source_systems" not in self.rule_params:
                # 使用默认值，不抛出异常
                pass

        elif self.rule_type == RuleType.STATUS:
            # 状态规则需要指定状态映射
            if "status_mapping" not in self.rule_params:
                # 使用默认值，不抛出异常
                pass

        elif self.rule_type == RuleType.TIME:
            # 时间规则需要指定时间字段
            if "time_fields" not in self.rule_params:
                # 使用默认值，不抛出异常
                pass

        return True

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含所有配置信息的字典
        """
        return {
            "rule_name": self.rule_name,
            "rule_type": self.rule_type.value,
            "rule_params": self.rule_params,
            "enabled": self.enabled,
            "severity": self.severity,
            "description": self.description,
        }


@dataclass
class OutputConfig:
    """输出配置类。

    定义输出相关的配置信息。

    Attributes:
        output_dir: 输出目录
        report_format: 报告格式（html/md/excel/json）
        include_visualization: 是否包含可视化图表
        log_level: 日志级别
        log_file: 日志文件路径
    """

    output_dir: str = "./output"
    report_format: str = "html"
    include_visualization: bool = True
    log_level: str = "INFO"
    log_file: Optional[str] = None

    def validate(self) -> bool:
        """验证配置是否有效。

        Returns:
            配置有效返回 True，否则返回 False

        Raises:
            ValueError: 配置无效时抛出
        """
        valid_formats = {"html", "md", "excel", "json"}
        if self.report_format not in valid_formats:
            raise ValueError(
                f"report_format 必须是 {valid_formats} 之一，" f"当前值: {self.report_format}"
            )

        valid_log_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if self.log_level.upper() not in valid_log_levels:
            raise ValueError(
                f"log_level 必须是 {valid_log_levels} 之一，" f"当前值: {self.log_level}"
            )

        return True

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含所有配置信息的字典
        """
        return {
            "output_dir": self.output_dir,
            "report_format": self.report_format,
            "include_visualization": self.include_visualization,
            "log_level": self.log_level,
            "log_file": self.log_file,
        }


@dataclass
class AppConfig:
    """应用配置类。

    定义应用程序的完整配置信息。

    Attributes:
        data_sources: 数据源配置列表
        rules: 规则配置列表
        output: 输出配置
        app_name: 应用名称
        version: 版本号
    """

    data_sources: List[DataSourceConfig] = field(default_factory=list)
    rules: List[RuleConfig] = field(default_factory=list)
    output: OutputConfig = field(default_factory=OutputConfig)
    app_name: str = "Specimen Trace Tool"
    version: str = "1.0.0"

    def validate(self) -> bool:
        """验证配置是否有效。

        Returns:
            配置有效返回 True，否则返回 False

        Raises:
            ValueError: 配置无效时抛出
        """
        # 验证所有数据源配置
        for i, ds in enumerate(self.data_sources):
            try:
                ds.validate()
            except ValueError as e:
                raise ValueError(f"数据源配置 {i} 无效: {e}")

        # 验证所有规则配置
        for i, rule in enumerate(self.rules):
            try:
                rule.validate()
            except ValueError as e:
                raise ValueError(f"规则配置 {i} 无效: {e}")

        # 验证输出配置
        self.output.validate()

        return True

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式。

        Returns:
            包含所有配置信息的字典
        """
        return {
            "app_name": self.app_name,
            "version": self.version,
            "data_sources": [ds.to_dict() for ds in self.data_sources],
            "rules": [rule.to_dict() for rule in self.rules],
            "output": self.output.to_dict(),
        }

    def get_enabled_data_sources(self) -> List[DataSourceConfig]:
        """获取所有启用的数据源配置。

        Returns:
            启用的数据源配置列表
        """
        return [ds for ds in self.data_sources if ds.enabled]

    def get_enabled_rules(self) -> List[RuleConfig]:
        """获取所有启用的规则配置。

        Returns:
            启用的规则配置列表
        """
        return [rule for rule in self.rules if rule.enabled]

    def get_data_source_by_name(self, name: str) -> Optional[DataSourceConfig]:
        """根据名称获取数据源配置。

        Args:
            name: 数据源名称

        Returns:
            数据源配置，不存在则返回 None
        """
        for ds in self.data_sources:
            if ds.system_name == name:
                return ds
        return None

    def get_rule_by_name(self, name: str) -> Optional[RuleConfig]:
        """根据名称获取规则配置。

        Args:
            name: 规则名称

        Returns:
            规则配置，不存在则返回 None
        """
        for rule in self.rules:
            if rule.rule_name == name:
                return rule
        return None

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AppConfig":
        """从字典创建配置实例。

        Args:
            data: 包含配置信息的字典

        Returns:
            AppConfig 实例
        """
        # 解析数据源配置
        data_sources = []
        for ds_data in data.get("data_sources", []):
            ds = DataSourceConfig(
                system_name=ds_data["system_name"],
                connection_type=ConnectionType(ds_data["connection_type"]),
                connection_params=ds_data.get("connection_params", {}),
                enabled=ds_data.get("enabled", True),
                description=ds_data.get("description", ""),
            )
            data_sources.append(ds)

        # 解析规则配置
        rules = []
        for rule_data in data.get("rules", []):
            rule = RuleConfig(
                rule_name=rule_data["rule_name"],
                rule_type=RuleType(rule_data["rule_type"]),
                rule_params=rule_data.get("rule_params", {}),
                enabled=rule_data.get("enabled", True),
                severity=rule_data.get("severity", "medium"),
                description=rule_data.get("description", ""),
            )
            rules.append(rule)

        # 解析输出配置
        output_data = data.get("output", {})
        output = OutputConfig(
            output_dir=output_data.get("output_dir", "./output"),
            report_format=output_data.get("report_format", "html"),
            include_visualization=output_data.get("include_visualization", True),
            log_level=output_data.get("log_level", "INFO"),
            log_file=output_data.get("log_file"),
        )

        return cls(
            data_sources=data_sources,
            rules=rules,
            output=output,
            app_name=data.get("app_name", "Specimen Trace Tool"),
            version=data.get("version", "1.0.0"),
        )
