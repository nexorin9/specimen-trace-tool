"""配置管理器模块。

实现配置文件的加载、验证和管理功能。
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from ..models.config import (
    AppConfig,
    ConnectionType,
    DataSourceConfig,
    OutputConfig,
    RuleConfig,
    RuleType,
)


class ConfigError(Exception):
    """配置错误异常。"""

    pass


class ConfigManager:
    """配置管理器类。

    负责配置文件的加载、验证、保存和管理。

    Attributes:
        config: 应用配置实例
        config_path: 配置文件路径
    """

    def __init__(self, config: Optional[AppConfig] = None):
        """初始化配置管理器。

        Args:
            config: 可选的应用配置实例，不提供则使用默认配置
        """
        self.config = config or AppConfig()
        self.config_path: Optional[Path] = None

    @classmethod
    def from_file(cls, file_path: Union[str, Path]) -> "ConfigManager":
        """从配置文件创建配置管理器实例。

        Args:
            file_path: 配置文件路径（支持 YAML 或 JSON 格式）

        Returns:
            ConfigManager 实例

        Raises:
            ConfigError: 配置文件加载或解析失败
        """
        path = Path(file_path)
        if not path.exists():
            raise ConfigError(f"配置文件不存在: {file_path}")

        # 读取文件内容
        try:
            content = path.read_text(encoding="utf-8")
        except Exception as e:
            raise ConfigError(f"读取配置文件失败: {e}")

        # 根据文件扩展名解析
        suffix = path.suffix.lower()
        if suffix in {".yaml", ".yml"}:
            data = cls._parse_yaml(content)
        elif suffix == ".json":
            data = cls._parse_json(content)
        else:
            # 尝试自动检测格式
            try:
                data = cls._parse_json(content)
            except ConfigError:
                data = cls._parse_yaml(content)

        # 创建配置实例
        try:
            config = AppConfig.from_dict(data)
        except Exception as e:
            raise ConfigError(f"解析配置数据失败: {e}")

        manager = cls(config)
        manager.config_path = path
        return manager

    @staticmethod
    def _parse_json(content: str) -> Dict[str, Any]:
        """解析 JSON 格式配置。

        Args:
            content: JSON 字符串

        Returns:
            解析后的字典

        Raises:
            ConfigError: JSON 解析失败
        """
        try:
            return json.loads(content)
        except json.JSONDecodeError as e:
            raise ConfigError(f"JSON 解析失败: {e}")

    @staticmethod
    def _parse_yaml(content: str) -> Dict[str, Any]:
        """解析 YAML 格式配置。

        Args:
            content: YAML 字符串

        Returns:
            解析后的字典

        Raises:
            ConfigError: YAML 解析失败
        """
        try:
            import yaml

            return yaml.safe_load(content)
        except ImportError:
            raise ConfigError("YAML 解析需要 PyYAML 库，请安装: pip install pyyaml")
        except yaml.YAMLError as e:
            raise ConfigError(f"YAML 解析失败: {e}")

    def save(self, file_path: Optional[Union[str, Path]] = None) -> None:
        """保存配置到文件。

        Args:
            file_path: 目标文件路径，不提供则使用原路径

        Raises:
            ConfigError: 保存失败
        """
        path = Path(file_path) if file_path else self.config_path
        if path is None:
            raise ConfigError("未指定保存路径")

        # 确保目录存在
        path.parent.mkdir(parents=True, exist_ok=True)

        # 转换为字典
        data = self.config.to_dict()

        # 根据扩展名选择格式
        suffix = path.suffix.lower()
        if suffix in {".yaml", ".yml"}:
            content = self._to_yaml(data)
        else:
            content = json.dumps(data, indent=2, ensure_ascii=False)

        try:
            path.write_text(content, encoding="utf-8")
        except Exception as e:
            raise ConfigError(f"保存配置文件失败: {e}")

        self.config_path = path

    @staticmethod
    def _to_yaml(data: Dict[str, Any]) -> str:
        """将字典转换为 YAML 字符串。

        Args:
            data: 字典数据

        Returns:
            YAML 字符串

        Raises:
            ConfigError: 转换失败
        """
        try:
            import yaml

            return yaml.dump(data, allow_unicode=True, default_flow_style=False)
        except ImportError:
            raise ConfigError("YAML 导出需要 PyYAML 库，请安装: pip install pyyaml")
        except yaml.YAMLError as e:
            raise ConfigError(f"YAML 转换失败: {e}")

    def validate(self) -> bool:
        """验证当前配置是否有效。

        Returns:
            配置有效返回 True

        Raises:
            ConfigError: 配置无效
        """
        try:
            self.config.validate()
            return True
        except ValueError as e:
            raise ConfigError(f"配置验证失败: {e}")

    def get_data_source(self, name: str) -> Optional[DataSourceConfig]:
        """根据名称获取数据源配置。

        Args:
            name: 数据源名称

        Returns:
            数据源配置，不存在返回 None
        """
        return self.config.get_data_source_by_name(name)

    def get_rule(self, name: str) -> Optional[RuleConfig]:
        """根据名称获取规则配置。

        Args:
            name: 规则名称

        Returns:
            规则配置，不存在返回 None
        """
        return self.config.get_rule_by_name(name)

    def add_data_source(self, data_source: DataSourceConfig) -> None:
        """添加数据源配置。

        Args:
            data_source: 数据源配置实例
        """
        self.config.data_sources.append(data_source)

    def remove_data_source(self, name: str) -> bool:
        """移除数据源配置。

        Args:
            name: 数据源名称

        Returns:
            移除成功返回 True，不存在返回 False
        """
        for i, ds in enumerate(self.config.data_sources):
            if ds.system_name == name:
                self.config.data_sources.pop(i)
                return True
        return False

    def add_rule(self, rule: RuleConfig) -> None:
        """添加规则配置。

        Args:
            rule: 规则配置实例
        """
        self.config.rules.append(rule)

    def remove_rule(self, name: str) -> bool:
        """移除规则配置。

        Args:
            name: 规则名称

        Returns:
            移除成功返回 True，不存在返回 False
        """
        for i, rule in enumerate(self.config.rules):
            if rule.rule_name == name:
                self.config.rules.pop(i)
                return True
        return False

    def set_output_dir(self, output_dir: str) -> None:
        """设置输出目录。

        Args:
            output_dir: 输出目录路径
        """
        self.config.output.output_dir = output_dir

    def set_report_format(self, report_format: str) -> None:
        """设置报告格式。

        Args:
            report_format: 报告格式（html/md/excel/json）

        Raises:
            ValueError: 格式无效
        """
        valid_formats = {"html", "md", "excel", "json"}
        if report_format not in valid_formats:
            raise ValueError(f"报告格式必须是 {valid_formats} 之一，当前值: {report_format}")
        self.config.output.report_format = report_format

    def set_log_level(self, log_level: str) -> None:
        """设置日志级别。

        Args:
            log_level: 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL）

        Raises:
            ValueError: 日志级别无效
        """
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        level = log_level.upper()
        if level not in valid_levels:
            raise ValueError(f"日志级别必须是 {valid_levels} 之一，当前值: {log_level}")
        self.config.output.log_level = level

    @classmethod
    def create_default(cls) -> "ConfigManager":
        """创建默认配置管理器实例。

        Returns:
            包含默认配置的 ConfigManager 实例
        """
        config = AppConfig(
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": "data/sample_lis_data.csv"},
                    enabled=True,
                    description="检验信息系统数据源",
                ),
                DataSourceConfig(
                    system_name="Biobank",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": "data/sample_biobank_data.csv"},
                    enabled=True,
                    description="生物库管理系统数据源",
                ),
                DataSourceConfig(
                    system_name="Project",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": "data/sample_project_data.csv"},
                    enabled=True,
                    description="科研项目管理系统数据源",
                ),
            ],
            rules=[
                RuleConfig(
                    rule_name="lis_in_biobank",
                    rule_type=RuleType.EXISTENCE,
                    rule_params={"source_systems": ["LIS", "Biobank"]},
                    enabled=True,
                    severity="high",
                    description="检测 LIS 标本是否在生物库中存在",
                ),
                RuleConfig(
                    rule_name="biobank_in_lis",
                    rule_type=RuleType.EXISTENCE,
                    rule_params={"source_systems": ["Biobank", "LIS"]},
                    enabled=True,
                    severity="high",
                    description="检测生物库标本是否在 LIS 中存在",
                ),
                RuleConfig(
                    rule_name="destroyed_in_biobank",
                    rule_type=RuleType.STATUS,
                    rule_params={},
                    enabled=True,
                    severity="high",
                    description="检测已销毁标本是否在生物库中存在",
                ),
                RuleConfig(
                    rule_name="storage_before_collection",
                    rule_type=RuleType.TIME,
                    rule_params={},
                    enabled=True,
                    severity="high",
                    description="检测入库时间是否早于采样时间",
                ),
            ],
            output=OutputConfig(
                output_dir="./output",
                report_format="html",
                include_visualization=True,
                log_level="INFO",
                log_file=None,
            ),
            app_name="Specimen Trace Tool",
            version="1.0.0",
        )
        return cls(config)

    def to_dict(self) -> Dict[str, Any]:
        """将配置转换为字典格式。

        Returns:
            配置字典
        """
        return self.config.to_dict()

    def __repr__(self) -> str:
        """返回配置管理器的字符串表示。"""
        return (
            f"ConfigManager("
            f"data_sources={len(self.config.data_sources)}, "
            f"rules={len(self.config.rules)}, "
            f"output_dir='{self.config.output.output_dir}')"
        )
