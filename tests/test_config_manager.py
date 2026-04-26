"""配置管理器单元测试。"""

import json
import pytest
from pathlib import Path
from typing import Any, Dict
from unittest.mock import patch, mock_open

from src.config.config_manager import ConfigManager, ConfigError
from src.models.config import (
    AppConfig,
    DataSourceConfig,
    OutputConfig,
    RuleConfig,
    ConnectionType,
    RuleType,
)


class TestConfigError:
    """ConfigError 异常测试。"""

    def test_init(self) -> None:
        """测试异常初始化。"""
        error = ConfigError("测试错误")
        assert str(error) == "测试错误"

    def test_inheritance(self) -> None:
        """测试异常继承。"""
        error = ConfigError("测试错误")
        assert isinstance(error, Exception)


class TestConfigManagerInit:
    """ConfigManager 初始化测试。"""

    def test_init_default(self) -> None:
        """测试默认初始化。"""
        manager = ConfigManager()
        assert manager.config is not None
        assert isinstance(manager.config, AppConfig)
        assert manager.config_path is None

    def test_init_with_config(self) -> None:
        """测试带配置初始化。"""
        config = AppConfig(app_name="测试应用")
        manager = ConfigManager(config)
        assert manager.config.app_name == "测试应用"
        assert manager.config_path is None


class TestConfigManagerFromFile:
    """ConfigManager.from_file 测试。"""

    def test_from_json_file(self, tmp_path: Path) -> None:
        """测试从 JSON 文件加载。"""
        config_data = {
            "app_name": "测试应用",
            "version": "1.0.0",
            "data_sources": [
                {
                    "system_name": "LIS",
                    "connection_type": "file",
                    "connection_params": {"path": "data/test.csv"},
                    "enabled": True,
                    "description": "测试数据源",
                }
            ],
            "rules": [],
            "output": {
                "output_dir": "./output",
                "report_format": "html",
                "include_visualization": True,
                "log_level": "INFO",
                "log_file": None,
            },
        }
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")

        manager = ConfigManager.from_file(config_file)
        assert manager.config.app_name == "测试应用"
        assert manager.config_path == config_file
        assert len(manager.config.data_sources) == 1
        assert manager.config.data_sources[0].system_name == "LIS"

    def test_from_yaml_file(self, tmp_path: Path) -> None:
        """测试从 YAML 文件加载。"""
        yaml_content = """
app_name: "YAML 应用"
version: "2.0.0"
data_sources: []
rules: []
output:
  output_dir: "./output"
  report_format: "html"
  include_visualization: true
  log_level: "INFO"
  log_file: null
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content, encoding="utf-8")

        manager = ConfigManager.from_file(config_file)
        assert manager.config.app_name == "YAML 应用"
        assert manager.config.version == "2.0.0"

    def test_from_file_not_exists(self) -> None:
        """测试文件不存在。"""
        with pytest.raises(ConfigError, match="配置文件不存在"):
            ConfigManager.from_file("not_exists.yaml")

    def test_from_file_invalid_json(self, tmp_path: Path) -> None:
        """测试无效 JSON。"""
        config_file = tmp_path / "config.json"
        config_file.write_text("{invalid json}", encoding="utf-8")

        with pytest.raises(ConfigError, match="JSON 解析失败"):
            ConfigManager.from_file(config_file)

    def test_from_file_invalid_yaml(self, tmp_path: Path) -> None:
        """测试无效 YAML。"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text("invalid: yaml: content:", encoding="utf-8")

        with pytest.raises(ConfigError, match="YAML 解析失败"):
            ConfigManager.from_file(config_file)


class TestConfigManagerSave:
    """ConfigManager.save 测试。"""

    def test_save_json(self, tmp_path: Path) -> None:
        """测试保存为 JSON。"""
        manager = ConfigManager()
        manager.config.app_name = "保存测试"

        config_file = tmp_path / "config.json"
        manager.save(config_file)

        assert config_file.exists()
        data = json.loads(config_file.read_text(encoding="utf-8"))
        assert data["app_name"] == "保存测试"

    def test_save_yaml(self, tmp_path: Path) -> None:
        """测试保存为 YAML。"""
        manager = ConfigManager()
        manager.config.app_name = "YAML 保存测试"

        config_file = tmp_path / "config.yaml"
        manager.save(config_file)

        assert config_file.exists()
        content = config_file.read_text(encoding="utf-8")
        assert "YAML 保存测试" in content

    def test_save_no_path(self) -> None:
        """测试无路径保存。"""
        manager = ConfigManager()
        with pytest.raises(ConfigError, match="未指定保存路径"):
            manager.save()

    def test_save_to_original_path(self, tmp_path: Path) -> None:
        """测试保存到原路径。"""
        config_data = {"app_name": "原配置", "data_sources": [], "rules": [], "output": {}}
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")

        manager = ConfigManager.from_file(config_file)
        manager.config.app_name = "修改后配置"
        manager.save()

        data = json.loads(config_file.read_text(encoding="utf-8"))
        assert data["app_name"] == "修改后配置"


class TestConfigManagerValidate:
    """ConfigManager.validate 测试。"""

    def test_validate_valid(self) -> None:
        """测试有效配置验证。"""
        manager = ConfigManager()
        assert manager.validate() is True

    def test_validate_invalid(self) -> None:
        """测试无效配置验证。"""
        config = AppConfig()
        config.data_sources.append(
            DataSourceConfig(
                system_name="",  # 无效：名称为空
                connection_type=ConnectionType.FILE,
            )
        )
        manager = ConfigManager(config)

        with pytest.raises(ConfigError, match="配置验证失败"):
            manager.validate()


class TestConfigManagerDataSources:
    """ConfigManager 数据源管理测试。"""

    def test_get_data_source(self) -> None:
        """测试获取数据源。"""
        manager = ConfigManager()
        ds = DataSourceConfig(
            system_name="TestSource",
            connection_type=ConnectionType.FILE,
        )
        manager.add_data_source(ds)

        result = manager.get_data_source("TestSource")
        assert result is not None
        assert result.system_name == "TestSource"

    def test_get_data_source_not_exists(self) -> None:
        """测试获取不存在的数据源。"""
        manager = ConfigManager()
        result = manager.get_data_source("NotExists")
        assert result is None

    def test_add_data_source(self) -> None:
        """测试添加数据源。"""
        manager = ConfigManager()
        ds = DataSourceConfig(
            system_name="NewSource",
            connection_type=ConnectionType.API,
        )
        manager.add_data_source(ds)

        assert len(manager.config.data_sources) == 1
        assert manager.config.data_sources[0].system_name == "NewSource"

    def test_remove_data_source(self) -> None:
        """测试移除数据源。"""
        manager = ConfigManager()
        ds = DataSourceConfig(
            system_name="ToRemove",
            connection_type=ConnectionType.FILE,
        )
        manager.add_data_source(ds)

        result = manager.remove_data_source("ToRemove")
        assert result is True
        assert len(manager.config.data_sources) == 0

    def test_remove_data_source_not_exists(self) -> None:
        """测试移除不存在的数据源。"""
        manager = ConfigManager()
        result = manager.remove_data_source("NotExists")
        assert result is False


class TestConfigManagerRules:
    """ConfigManager 规则管理测试。"""

    def test_get_rule(self) -> None:
        """测试获取规则。"""
        manager = ConfigManager()
        rule = RuleConfig(
            rule_name="TestRule",
            rule_type=RuleType.EXISTENCE,
        )
        manager.add_rule(rule)

        result = manager.get_rule("TestRule")
        assert result is not None
        assert result.rule_name == "TestRule"

    def test_get_rule_not_exists(self) -> None:
        """测试获取不存在的规则。"""
        manager = ConfigManager()
        result = manager.get_rule("NotExists")
        assert result is None

    def test_add_rule(self) -> None:
        """测试添加规则。"""
        manager = ConfigManager()
        rule = RuleConfig(
            rule_name="NewRule",
            rule_type=RuleType.STATUS,
        )
        manager.add_rule(rule)

        assert len(manager.config.rules) == 1
        assert manager.config.rules[0].rule_name == "NewRule"

    def test_remove_rule(self) -> None:
        """测试移除规则。"""
        manager = ConfigManager()
        rule = RuleConfig(
            rule_name="ToRemove",
            rule_type=RuleType.TIME,
        )
        manager.add_rule(rule)

        result = manager.remove_rule("ToRemove")
        assert result is True
        assert len(manager.config.rules) == 0

    def test_remove_rule_not_exists(self) -> None:
        """测试移除不存在的规则。"""
        manager = ConfigManager()
        result = manager.remove_rule("NotExists")
        assert result is False


class TestConfigManagerSetters:
    """ConfigManager 设置方法测试。"""

    def test_set_output_dir(self) -> None:
        """测试设置输出目录。"""
        manager = ConfigManager()
        manager.set_output_dir("/custom/output")
        assert manager.config.output.output_dir == "/custom/output"

    def test_set_report_format(self) -> None:
        """测试设置报告格式。"""
        manager = ConfigManager()
        manager.set_report_format("excel")
        assert manager.config.output.report_format == "excel"

    def test_set_report_format_invalid(self) -> None:
        """测试设置无效报告格式。"""
        manager = ConfigManager()
        with pytest.raises(ValueError, match="报告格式必须是"):
            manager.set_report_format("invalid")

    def test_set_log_level(self) -> None:
        """测试设置日志级别。"""
        manager = ConfigManager()
        manager.set_log_level("DEBUG")
        assert manager.config.output.log_level == "DEBUG"

    def test_set_log_level_case_insensitive(self) -> None:
        """测试日志级别大小写不敏感。"""
        manager = ConfigManager()
        manager.set_log_level("warning")
        assert manager.config.output.log_level == "WARNING"

    def test_set_log_level_invalid(self) -> None:
        """测试设置无效日志级别。"""
        manager = ConfigManager()
        with pytest.raises(ValueError, match="日志级别必须是"):
            manager.set_log_level("INVALID")


class TestConfigManagerCreateDefault:
    """ConfigManager.create_default 测试。"""

    def test_create_default(self) -> None:
        """测试创建默认配置。"""
        manager = ConfigManager.create_default()
        assert manager.config.app_name == "Specimen Trace Tool"
        assert manager.config.version == "1.0.0"
        assert len(manager.config.data_sources) == 3
        assert len(manager.config.rules) == 4

    def test_create_default_data_sources(self) -> None:
        """测试默认数据源配置。"""
        manager = ConfigManager.create_default()
        source_names = [ds.system_name for ds in manager.config.data_sources]
        assert "LIS" in source_names
        assert "Biobank" in source_names
        assert "Project" in source_names

    def test_create_default_rules(self) -> None:
        """测试默认规则配置。"""
        manager = ConfigManager.create_default()
        rule_names = [r.rule_name for r in manager.config.rules]
        assert "lis_in_biobank" in rule_names
        assert "biobank_in_lis" in rule_names
        assert "destroyed_in_biobank" in rule_names
        assert "storage_before_collection" in rule_names


class TestConfigManagerToDict:
    """ConfigManager.to_dict 测试。"""

    def test_to_dict(self) -> None:
        """测试转换为字典。"""
        manager = ConfigManager()
        manager.config.app_name = "字典测试"

        data = manager.to_dict()
        assert isinstance(data, dict)
        assert data["app_name"] == "字典测试"

    def test_to_dict_complete(self) -> None:
        """测试完整配置转换。"""
        manager = ConfigManager.create_default()
        data = manager.to_dict()

        assert "app_name" in data
        assert "version" in data
        assert "data_sources" in data
        assert "rules" in data
        assert "output" in data
        assert len(data["data_sources"]) == 3
        assert len(data["rules"]) == 4


class TestConfigManagerRepr:
    """ConfigManager.__repr__ 测试。"""

    def test_repr(self) -> None:
        """测试字符串表示。"""
        manager = ConfigManager.create_default()
        repr_str = repr(manager)
        assert "ConfigManager" in repr_str
        assert "data_sources=3" in repr_str
        assert "rules=4" in repr_str


class TestConfigManagerIntegration:
    """ConfigManager 集成测试。"""

    def test_full_workflow(self, tmp_path: Path) -> None:
        """测试完整工作流。"""
        # 创建默认配置
        manager = ConfigManager.create_default()

        # 修改配置
        manager.set_output_dir(str(tmp_path / "output"))
        manager.set_report_format("html")
        manager.set_log_level("DEBUG")

        # 添加自定义数据源
        custom_ds = DataSourceConfig(
            system_name="CustomSource",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "data/custom.csv"},
            enabled=True,
            description="自定义数据源",
        )
        manager.add_data_source(custom_ds)

        # 添加自定义规则
        custom_rule = RuleConfig(
            rule_name="custom_rule",
            rule_type=RuleType.STATUS,
            enabled=True,
            severity="medium",
            description="自定义规则",
        )
        manager.add_rule(custom_rule)

        # 验证配置
        assert manager.validate() is True

        # 保存配置
        config_file = tmp_path / "config.yaml"
        manager.save(config_file)
        assert config_file.exists()

        # 重新加载
        loaded_manager = ConfigManager.from_file(config_file)
        assert loaded_manager.config.app_name == "Specimen Trace Tool"
        assert len(loaded_manager.config.data_sources) == 4
        assert len(loaded_manager.config.rules) == 5

    def test_json_yaml_roundtrip(self, tmp_path: Path) -> None:
        """测试 JSON/YAML 往返转换。"""
        manager = ConfigManager.create_default()

        # 保存为 JSON
        json_file = tmp_path / "config.json"
        manager.save(json_file)

        # 从 JSON 加载
        json_manager = ConfigManager.from_file(json_file)

        # 保存为 YAML
        yaml_file = tmp_path / "config.yaml"
        json_manager.save(yaml_file)

        # 从 YAML 加载
        yaml_manager = ConfigManager.from_file(yaml_file)

        # 验证一致性
        assert yaml_manager.config.app_name == json_manager.config.app_name
        assert len(yaml_manager.config.data_sources) == len(
            json_manager.config.data_sources
        )
        assert len(yaml_manager.config.rules) == len(json_manager.config.rules)


class TestEdgeCases:
    """边界情况测试。"""

    def test_empty_data_sources(self) -> None:
        """测试空数据源列表。"""
        manager = ConfigManager()
        assert len(manager.config.data_sources) == 0
        assert manager.validate() is True

    def test_empty_rules(self) -> None:
        """测试空规则列表。"""
        manager = ConfigManager()
        assert len(manager.config.rules) == 0
        assert manager.validate() is True

    def test_unicode_config(self, tmp_path: Path) -> None:
        """测试 Unicode 配置。"""
        manager = ConfigManager()
        manager.config.app_name = "中文应用名称"

        config_file = tmp_path / "config.json"
        manager.save(config_file)

        loaded_manager = ConfigManager.from_file(config_file)
        assert loaded_manager.config.app_name == "中文应用名称"

    def test_special_characters_in_path(self, tmp_path: Path) -> None:
        """测试路径中的特殊字符。"""
        manager = ConfigManager()
        manager.set_output_dir("/path/with spaces/and-dashes")

        config_file = tmp_path / "config.json"
        manager.save(config_file)

        loaded_manager = ConfigManager.from_file(config_file)
        assert loaded_manager.config.output.output_dir == "/path/with spaces/and-dashes"
