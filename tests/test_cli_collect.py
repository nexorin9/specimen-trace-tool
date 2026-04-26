# -*- coding: utf-8 -*-
"""CLI collect 子命令测试。

测试数据采集子命令的功能。
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.cli.commands.collect import (
    create_collect_command,
    execute_collect,
    _load_config,
    _create_default_config,
    _save_collected_data,
    _display_progress,
)


class TestLoadConfig:
    """测试配置文件加载功能。"""

    def test_load_config_none(self):
        """测试传入 None 时返回 None。"""
        result = _load_config(None)
        assert result is None

    def test_load_config_json_file(self, tmp_path):
        """测试加载 JSON 配置文件。"""
        config_data = {
            "app_name": "Test App",
            "version": "1.0.0",
            "data_sources": [
                {
                    "system_name": "LIS",
                    "connection_type": "file",
                    "connection_params": {"path": "data/test.csv"},
                    "enabled": True,
                }
            ],
            "rules": [],
            "output": {"output_dir": "./output"},
        }

        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")

        result = _load_config(str(config_file))

        assert result is not None
        assert result.app_name == "Test App"
        assert len(result.data_sources) == 1
        assert result.data_sources[0].system_name == "LIS"

    def test_load_config_yaml_file(self, tmp_path):
        """测试加载 YAML 配置文件。"""
        yaml_content = """
app_name: Test App YAML
version: "2.0.0"
data_sources:
  - system_name: Biobank
    connection_type: file
    connection_params:
      path: data/biobank.csv
    enabled: true
rules: []
output:
  output_dir: ./output
"""
        config_file = tmp_path / "config.yaml"
        config_file.write_text(yaml_content, encoding="utf-8")

        result = _load_config(str(config_file))

        assert result is not None
        assert result.app_name == "Test App YAML"
        assert len(result.data_sources) == 1
        assert result.data_sources[0].system_name == "Biobank"

    def test_load_config_file_not_found(self):
        """测试文件不存在时返回 None。"""
        result = _load_config("/nonexistent/config.json")
        assert result is None

    def test_load_config_invalid_json(self, tmp_path):
        """测试无效 JSON 文件返回 None。"""
        config_file = tmp_path / "invalid.json"
        config_file.write_text("{ invalid json }", encoding="utf-8")

        result = _load_config(str(config_file))
        assert result is None


class TestCreateDefaultConfig:
    """测试默认配置创建功能。"""

    def test_create_default_config(self):
        """测试创建默认配置。"""
        config = _create_default_config()

        assert config is not None
        assert config.app_name == "Specimen Trace Tool"
        assert len(config.data_sources) == 3

        system_names = [ds.system_name for ds in config.data_sources]
        assert "LIS" in system_names
        assert "Biobank" in system_names
        assert "Project" in system_names


class TestSaveCollectedData:
    """测试数据保存功能。"""

    def test_save_json_format(self, tmp_path):
        """测试保存为 JSON 格式。"""
        from src.collectors.coordinator import CollectionSummary
        from src.models.specimen import LISSpecimen, BiobankSpecimen, SpecimenStatus, SpecimenType

        # 创建测试数据（注意：LISSpecimen 和 BiobankSpecimen 的 source_system 是自动设置的）
        summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=2,
            lis_specimens=[
                LISSpecimen(
                    specimen_id="LIS001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                )
            ],
            biobank_specimens=[
                BiobankSpecimen(
                    specimen_id="BIO001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.STORED,
                )
            ],
        )

        saved_files = _save_collected_data(
            summary, str(tmp_path), "json", verbose=False
        )

        assert "json" in saved_files
        assert Path(saved_files["json"]).exists()

        # 验证文件内容
        with open(saved_files["json"], "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["total_specimens"] == 2
        assert len(data["lis_specimens"]) == 1
        assert len(data["biobank_specimens"]) == 1

    def test_save_csv_format(self, tmp_path):
        """测试保存为 CSV 格式。"""
        from src.collectors.coordinator import CollectionSummary
        from src.models.specimen import LISSpecimen, BiobankSpecimen, SpecimenStatus, SpecimenType

        summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=2,
            lis_specimens=[
                LISSpecimen(
                    specimen_id="LIS001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                )
            ],
            biobank_specimens=[
                BiobankSpecimen(
                    specimen_id="BIO001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.STORED,
                )
            ],
        )

        saved_files = _save_collected_data(
            summary, str(tmp_path), "csv", verbose=False
        )

        assert "lis_csv" in saved_files
        assert "biobank_csv" in saved_files
        assert Path(saved_files["lis_csv"]).exists()
        assert Path(saved_files["biobank_csv"]).exists()

    def test_save_empty_data(self, tmp_path):
        """测试保存空数据。"""
        from src.collectors.coordinator import CollectionSummary

        summary = CollectionSummary(
            total_systems=0,
            successful_systems=0,
            total_specimens=0,
        )

        saved_files = _save_collected_data(
            summary, str(tmp_path), "json", verbose=False
        )

        # 空数据也应该保存
        assert "json" in saved_files


class TestDisplayProgress:
    """测试进度显示功能。"""

    def test_display_progress_basic(self, capsys):
        """测试基本进度显示。"""
        from src.collectors.coordinator import CollectionSummary

        summary = CollectionSummary(
            total_systems=3,
            successful_systems=2,
            total_specimens=100,
        )

        _display_progress(summary, verbose=False)

        captured = capsys.readouterr()
        assert "数据采集结果" in captured.out
        assert "总系统数: 3" in captured.out
        assert "成功采集: 2" in captured.out

    def test_display_progress_verbose(self, capsys):
        """测试详细进度显示。"""
        from src.collectors.coordinator import CollectionSummary, CollectionResult

        summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=50,
            results=[
                CollectionResult(
                    system_name="LIS",
                    success=True,
                    specimen_count=30,
                    duration=1.5,
                ),
                CollectionResult(
                    system_name="Biobank",
                    success=True,
                    specimen_count=20,
                    duration=0.8,
                ),
            ],
        )

        _display_progress(summary, verbose=True)

        captured = capsys.readouterr()
        assert "各系统采集详情" in captured.out
        assert "LIS" in captured.out
        assert "Biobank" in captured.out

    def test_display_progress_with_errors(self, capsys):
        """测试带错误的进度显示。"""
        from src.collectors.coordinator import CollectionSummary

        summary = CollectionSummary(
            total_systems=3,
            successful_systems=1,
            total_specimens=10,
            errors=["LIS 连接失败", "Biobank 超时"],
        )

        _display_progress(summary, verbose=False)

        captured = capsys.readouterr()
        assert "错误信息" in captured.out
        assert "LIS 连接失败" in captured.out


class TestExecuteCollect:
    """测试数据采集执行功能。"""

    def test_execute_collect_no_config(self, tmp_path):
        """测试无配置文件时使用默认配置。"""
        # 由于默认配置指向示例数据文件，可能不存在
        # 这里主要测试函数不会崩溃
        output_dir = tmp_path / "output"

        # Mock coordinator - patch where it's used in execute_collect
        with patch("src.cli.commands.collect.DataCollectorCoordinator", create=True) as mock_coordinator:
            mock_instance = MagicMock()
            mock_instance.get_available_systems.return_value = ["LIS"]
            mock_instance.collect_all.return_value = MagicMock(
                total_systems=1,
                successful_systems=1,
                total_specimens=10,
                lis_specimens=[],
                biobank_specimens=[],
                projects=[],
                results=[],
                errors=[],
                total_duration=1.0,
                to_dict=lambda: {
                    "total_systems": 1,
                    "successful_systems": 1,
                    "total_specimens": 10,
                    "lis_specimens": [],
                    "biobank_specimens": [],
                    "projects": [],
                    "results": [],
                    "errors": [],
                    "total_duration": 1.0,
                },
            )
            mock_coordinator.return_value = mock_instance

            exit_code = execute_collect(
                config_path=None,
                output_dir=str(output_dir),
                systems=["all"],
                output_format="json",
                parallel=True,
                verbose=False,
            )

            # 应该成功或因数据文件不存在而失败
            assert exit_code in [0, 1]

    def test_execute_collect_invalid_config(self, tmp_path):
        """测试无效配置文件。"""
        config_file = tmp_path / "invalid.json"
        config_file.write_text("{ invalid }", encoding="utf-8")

        exit_code = execute_collect(
            config_path=str(config_file),
            output_dir=str(tmp_path / "output"),
            systems=["all"],
            output_format="json",
            parallel=True,
            verbose=False,
        )

        assert exit_code == 1

    def test_execute_collect_no_matching_systems(self, tmp_path):
        """测试无匹配系统。"""
        config_data = {
            "data_sources": [
                {
                    "system_name": "LIS",
                    "connection_type": "file",
                    "connection_params": {"path": "data/test.csv"},
                    "enabled": True,
                }
            ],
            "rules": [],
        }

        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")

        exit_code = execute_collect(
            config_path=str(config_file),
            output_dir=str(tmp_path / "output"),
            systems=["biobank"],  # 配置中没有 biobank
            output_format="json",
            parallel=True,
            verbose=False,
        )

        assert exit_code == 1


class TestCollectCommand:
    """测试 collect 命令。"""

    def test_collect_command_help(self):
        """测试命令帮助信息。"""
        runner = CliRunner()
        cmd = create_collect_command()

        result = runner.invoke(cmd, ["--help"])

        assert result.exit_code == 0
        assert "从各系统采集标本数据" in result.output
        assert "--config" in result.output
        assert "--output" in result.output
        assert "--system" in result.output

    def test_collect_command_options(self):
        """测试命令选项。"""
        runner = CliRunner()
        cmd = create_collect_command()

        # 使用 --help 测试选项解析
        result = runner.invoke(cmd, ["--help"])

        assert "--format" in result.output
        assert "--parallel" in result.output
        assert "--serial" in result.output

    def test_collect_command_with_mock(self, tmp_path):
        """测试命令执行（使用 mock）。"""
        runner = CliRunner()
        cmd = create_collect_command()

        # Mock execute_collect
        with patch("src.cli.commands.collect.execute_collect") as mock_execute:
            mock_execute.return_value = 0

            result = runner.invoke(
                cmd,
                ["--output", str(tmp_path)],
                obj={"verbose": False, "logger": MagicMock()},
            )

            assert mock_execute.called


class TestCollectIntegration:
    """集成测试。"""

    @pytest.mark.integration
    def test_full_collect_workflow(self, tmp_path):
        """测试完整采集工作流。"""
        # 创建测试数据文件
        data_dir = tmp_path / "data"
        data_dir.mkdir()

        # LIS 数据
        lis_data = "specimen_id,source_system,specimen_type,status,collection_time\n"
        lis_data += "LIS001,LIS,blood,tested,2024-01-01\n"
        lis_data += "LIS002,LIS,urine,destroyed,2024-01-02\n"
        (data_dir / "sample_lis_data.csv").write_text(lis_data, encoding="utf-8")

        # 生物库数据
        biobank_data = "specimen_id,source_system,specimen_type,status,storage_time\n"
        biobank_data += "BIO001,Biobank,blood,stored,2024-01-01\n"
        biobank_data += "LIS001,Biobank,blood,stored,2024-01-02\n"  # 与 LIS 重叠
        (data_dir / "sample_biobank_data.csv").write_text(biobank_data, encoding="utf-8")

        # 项目数据
        project_data = "project_id,project_name,project_status,specimen_list\n"
        project_data += "PRJ001,研究项目1,approved,BIO001;LIS001\n"
        (data_dir / "sample_project_data.csv").write_text(project_data, encoding="utf-8")

        # 创建配置
        config_data = {
            "data_sources": [
                {
                    "system_name": "LIS",
                    "connection_type": "file",
                    "connection_params": {"path": str(data_dir / "sample_lis_data.csv")},
                    "enabled": True,
                },
                {
                    "system_name": "Biobank",
                    "connection_type": "file",
                    "connection_params": {"path": str(data_dir / "sample_biobank_data.csv")},
                    "enabled": True,
                },
                {
                    "system_name": "Project",
                    "connection_type": "file",
                    "connection_params": {"path": str(data_dir / "sample_project_data.csv")},
                    "enabled": True,
                },
            ],
            "rules": [],
        }

        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(config_data), encoding="utf-8")

        output_dir = tmp_path / "output"

        # 执行采集
        exit_code = execute_collect(
            config_path=str(config_file),
            output_dir=str(output_dir),
            systems=["all"],
            output_format="json",
            parallel=True,
            verbose=True,
        )

        # 验证结果
        assert exit_code == 0
        assert (output_dir / "collected_data.json").exists()

        # 验证输出内容
        with open(output_dir / "collected_data.json", "r", encoding="utf-8") as f:
            result = json.load(f)

        assert result["total_systems"] == 3
        assert result["successful_systems"] >= 1
        assert result["total_specimens"] >= 2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
