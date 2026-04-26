# -*- coding: utf-8 -*-
"""CLI analyze 子命令测试。"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import click
import pytest

from src.cli.commands.analyze import (
    create_analyze_command,
    execute_analyze,
    _load_collected_data,
    _convert_to_specimens,
    _save_analysis_result,
)


class TestLoadCollectedData:
    """测试加载数据功能。"""

    def test_load_json_file(self, tmp_path):
        """测试加载 JSON 文件。"""
        data = {
            "lis_specimens": [
                {"specimen_id": "LIS001", "status": "collected"}
            ],
            "biobank_specimens": [
                {"specimen_id": "BIO001", "status": "stored"}
            ],
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        result = _load_collected_data(str(json_file))

        assert len(result["lis_specimens"]) == 1
        assert len(result["biobank_specimens"]) == 1
        assert result["lis_specimens"][0]["specimen_id"] == "LIS001"

    def test_load_directory_with_json(self, tmp_path):
        """测试加载包含 JSON 文件的目录。"""
        data = {
            "lis_specimens": [
                {"specimen_id": "LIS001", "status": "collected"}
            ],
            "biobank_specimens": [],
            "projects": []
        }
        json_file = tmp_path / "collected_data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        result = _load_collected_data(str(tmp_path))

        assert len(result["lis_specimens"]) == 1

    def test_load_directory_with_csv_files(self, tmp_path):
        """测试加载包含 CSV 文件的目录。"""
        # 创建 LIS CSV 文件
        lis_csv = tmp_path / "lis_specimens.csv"
        lis_csv.write_text("specimen_id,status\nLIS001,collected\n", encoding="utf-8-sig")

        # 创建生物库 CSV 文件
        biobank_csv = tmp_path / "biobank_specimens.csv"
        biobank_csv.write_text("specimen_id,status\nBIO001,stored\n", encoding="utf-8-sig")

        result = _load_collected_data(str(tmp_path))

        assert len(result["lis_specimens"]) == 1
        assert len(result["biobank_specimens"]) == 1

    def test_load_file_not_found(self):
        """测试文件不存在时抛出异常。"""
        with pytest.raises(FileNotFoundError):
            _load_collected_data("/nonexistent/path")

    def test_load_unsupported_format(self, tmp_path):
        """测试不支持的文件格式。"""
        txt_file = tmp_path / "data.txt"
        txt_file.write_text("some text", encoding="utf-8")

        with pytest.raises(ValueError):
            _load_collected_data(str(txt_file))


class TestConvertToSpecimens:
    """测试数据转换功能。"""

    def test_convert_lis_specimens(self):
        """测试转换 LIS 标本。"""
        data = {
            "lis_specimens": [
                {
                    "specimen_id": "LIS001",
                    "source_system": "LIS",
                    "specimen_type": "blood",
                    "status": "collected",
                    "collection_time": "2024-01-01 10:00:00",
                }
            ],
            "biobank_specimens": [],
            "projects": []
        }

        lis_specs, bio_specs, projects = _convert_to_specimens(data)

        assert len(lis_specs) == 1
        assert lis_specs[0].specimen_id == "LIS001"
        assert lis_specs[0].source_system == "LIS"

    def test_convert_biobank_specimens(self):
        """测试转换生物库标本。"""
        data = {
            "lis_specimens": [],
            "biobank_specimens": [
                {
                    "specimen_id": "BIO001",
                    "source_system": "Biobank",
                    "specimen_type": "serum",
                    "status": "stored",
                    "storage_location": "A1",
                    "consent_form_signed": True,
                }
            ],
            "projects": []
        }

        lis_specs, bio_specs, projects = _convert_to_specimens(data)

        assert len(bio_specs) == 1
        assert bio_specs[0].specimen_id == "BIO001"
        assert bio_specs[0].storage_location == "A1"
        assert bio_specs[0].consent_form_signed is True

    def test_convert_projects(self):
        """测试转换科研项目。"""
        data = {
            "lis_specimens": [],
            "biobank_specimens": [],
            "projects": [
                {
                    "project_id": "PRJ001",
                    "project_name": "Test Project",
                    "project_status": "ongoing",
                    "specimen_list": "BIO001,BIO002",
                }
            ]
        }

        lis_specs, bio_specs, projects = _convert_to_specimens(data)

        assert len(projects) == 1
        assert projects[0].project_id == "PRJ001"
        assert len(projects[0].specimen_list) == 2

    def test_convert_empty_data(self):
        """测试转换空数据。"""
        data = {
            "lis_specimens": [],
            "biobank_specimens": [],
            "projects": []
        }

        lis_specs, bio_specs, projects = _convert_to_specimens(data)

        assert len(lis_specs) == 0
        assert len(bio_specs) == 0
        assert len(projects) == 0

    def test_convert_chinese_status(self):
        """测试转换中文状态。"""
        data = {
            "lis_specimens": [
                {
                    "specimen_id": "LIS001",
                    "status": "销毁",
                }
            ],
            "biobank_specimens": [
                {
                    "specimen_id": "BIO001",
                    "status": "入库",
                }
            ],
            "projects": []
        }

        lis_specs, bio_specs, projects = _convert_to_specimens(data)

        from src.models import SpecimenStatus
        assert lis_specs[0].status == SpecimenStatus.DESTROYED
        assert bio_specs[0].status == SpecimenStatus.STORED


class TestSaveAnalysisResult:
    """测试保存分析结果功能。"""

    def test_save_json_format(self, tmp_path):
        """测试保存 JSON 格式。"""
        from src.engine import ConsistencyResult

        result = ConsistencyResult(
            total_specimens=10,
            total_issues=5,
            critical_count=1,
            high_count=2,
            medium_count=1,
            low_count=1,
        )

        saved = _save_analysis_result(result, str(tmp_path), "json", False)

        assert "json" in saved
        assert Path(saved["json"]).exists()

        # 验证文件内容
        with open(saved["json"], "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["total_specimens"] == 10
        assert data["total_issues"] == 5

    def test_save_csv_format(self, tmp_path):
        """测试保存 CSV 格式。"""
        from src.engine import ConsistencyResult, ConsistencyIssue, ConsistencySeverity, DetectionPhase

        result = ConsistencyResult(
            total_specimens=10,
            total_issues=1,
            critical_count=1,
        )
        result.issues.append(ConsistencyIssue(
            issue_id="TEST-001",
            specimen_id="SPEC001",
            issue_type="test_issue",
            severity=ConsistencySeverity.CRITICAL,
            phase=DetectionPhase.SET_OPERATION,
            description="Test issue",
        ))

        saved = _save_analysis_result(result, str(tmp_path), "csv", False)

        assert "summary_csv" in saved
        assert Path(saved["summary_csv"]).exists()


class TestExecuteAnalyze:
    """测试执行分析功能。"""

    def test_execute_with_valid_data(self, tmp_path):
        """测试使用有效数据执行分析。"""
        # 创建测试数据
        data = {
            "lis_specimens": [
                {
                    "specimen_id": "LIS001",
                    "source_system": "LIS",
                    "status": "collected",
                    "collection_time": "2024-01-01 10:00:00",
                }
            ],
            "biobank_specimens": [
                {
                    "specimen_id": "BIO001",
                    "source_system": "Biobank",
                    "status": "stored",
                    "storage_time": "2024-01-02 10:00:00",
                    "consent_form_signed": True,
                }
            ],
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "output"

        exit_code = execute_analyze(
            input_path=str(json_file),
            rules_config=None,
            output_dir=str(output_dir),
            output_format="json",
            verbose=False,
        )

        assert exit_code == 0
        assert output_dir.exists()

    def test_execute_with_no_data(self, tmp_path):
        """测试无数据时执行分析。"""
        data = {
            "lis_specimens": [],
            "biobank_specimens": [],
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        exit_code = execute_analyze(
            input_path=str(json_file),
            rules_config=None,
            output_dir=str(tmp_path / "output"),
            output_format="json",
            verbose=False,
        )

        assert exit_code == 1

    def test_execute_with_nonexistent_file(self, tmp_path):
        """测试文件不存在时执行分析。"""
        exit_code = execute_analyze(
            input_path="/nonexistent/file.json",
            rules_config=None,
            output_dir=str(tmp_path / "output"),
            output_format="json",
            verbose=False,
        )

        assert exit_code == 1


class TestCreateAnalyzeCommand:
    """测试创建 analyze 命令。"""

    def test_create_command(self):
        """测试创建命令。"""
        cmd = create_analyze_command()
        assert cmd is not None
        assert cmd.name == "analyze"

    def test_command_help(self):
        """测试命令帮助信息。"""
        cmd = create_analyze_command()
        assert cmd.help is not None
        assert "一致性检测" in cmd.help or "consistency" in cmd.help.lower()

    def test_command_options(self):
        """测试命令选项。"""
        cmd = create_analyze_command()
        params = {p.name for p in cmd.params}

        assert "input_path" in params
        assert "rules_config" in params
        assert "output_dir" in params
        assert "output_format" in params


class TestAnalyzeIntegration:
    """集成测试。"""

    def test_full_workflow(self, tmp_path):
        """测试完整工作流。"""
        # 创建测试数据
        data = {
            "lis_specimens": [
                {
                    "specimen_id": "LIS001",
                    "source_system": "LIS",
                    "specimen_type": "blood",
                    "status": "destroyed",
                    "collection_time": "2024-01-01 10:00:00",
                    "destroy_time": "2024-01-05 10:00:00",
                },
                {
                    "specimen_id": "LIS002",
                    "source_system": "LIS",
                    "specimen_type": "serum",
                    "status": "tested",
                    "collection_time": "2024-01-02 10:00:00",
                }
            ],
            "biobank_specimens": [
                {
                    "specimen_id": "BIO001",
                    "source_system": "Biobank",
                    "specimen_type": "serum",
                    "status": "stored",
                    "storage_time": "2024-01-03 10:00:00",
                    "consent_form_signed": False,
                },
                {
                    "specimen_id": "LIS001",  # 与 LIS 重叠，但 LIS 已销毁
                    "source_system": "Biobank",
                    "specimen_type": "blood",
                    "status": "stored",
                    "storage_time": "2024-01-02 10:00:00",
                    "consent_form_signed": True,
                }
            ],
            "projects": [
                {
                    "project_id": "PRJ001",
                    "project_name": "Test Project",
                    "project_status": "ongoing",
                    "specimen_list": ["BIO001"],
                    "ethics_approval_id": None,
                }
            ]
        }

        json_file = tmp_path / "collected_data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "results"

        exit_code = execute_analyze(
            input_path=str(json_file),
            rules_config=None,
            output_dir=str(output_dir),
            output_format="json",
            verbose=True,
        )

        # 应该有严重问题（已销毁标本在生物库中）
        assert exit_code in [0, 2]
        assert output_dir.exists()

        # 验证输出文件
        result_file = output_dir / "analysis_result.json"
        assert result_file.exists()

        with open(result_file, "r", encoding="utf-8") as f:
            result_data = json.load(f)

        assert result_data["total_specimens"] > 0
        assert result_data["total_issues"] > 0

    def test_cli_command_invoke(self, tmp_path):
        """测试 CLI 命令调用。"""
        from click.testing import CliRunner

        # 创建测试数据
        data = {
            "lis_specimens": [
                {"specimen_id": "LIS001", "status": "collected"}
            ],
            "biobank_specimens": [],
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        cmd = create_analyze_command()
        runner = CliRunner()

        result = runner.invoke(cmd, [
            "--input", str(json_file),
            "--output", str(tmp_path / "output"),
            "--format", "json",
        ])

        assert result.exit_code in [0, 1, 2]


class TestEdgeCases:
    """边界情况测试。"""

    def test_empty_specimen_id(self, tmp_path):
        """测试空标本编号。"""
        data = {
            "lis_specimens": [
                {"specimen_id": "", "status": "collected"}
            ],
            "biobank_specimens": [],
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        # 空编号会被模型验证拒绝，返回空列表
        lis_specs, bio_specs, projects = _convert_to_specimens(data)
        assert len(lis_specs) == 0  # 空编号被拒绝

    def test_missing_optional_fields(self, tmp_path):
        """测试缺失可选字段。"""
        data = {
            "lis_specimens": [
                {"specimen_id": "LIS001"}  # 缺失 status 等字段
            ],
            "biobank_specimens": [
                {"specimen_id": "BIO001"}  # 缺失大部分字段
            ],
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        lis_specs, bio_specs, projects = _convert_to_specimens(data)

        assert len(lis_specs) == 1
        assert len(bio_specs) == 1

    def test_unicode_specimen_id(self, tmp_path):
        """测试 Unicode 标本编号。"""
        data = {
            "lis_specimens": [
                {"specimen_id": "标本-001-测试", "status": "collected"}
            ],
            "biobank_specimens": [],
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

        lis_specs, bio_specs, projects = _convert_to_specimens(data)

        assert len(lis_specs) == 1
        assert lis_specs[0].specimen_id == "标本-001-测试"

    def test_large_dataset(self, tmp_path):
        """测试大数据集。"""
        # 创建大量测试数据
        lis_data = [
            {"specimen_id": f"LIS{i:05d}", "status": "collected"}
            for i in range(1000)
        ]
        biobank_data = [
            {"specimen_id": f"BIO{i:05d}", "status": "stored"}
            for i in range(1000)
        ]

        data = {
            "lis_specimens": lis_data,
            "biobank_specimens": biobank_data,
            "projects": []
        }
        json_file = tmp_path / "data.json"
        json_file.write_text(json.dumps(data), encoding="utf-8")

        output_dir = tmp_path / "output"

        exit_code = execute_analyze(
            input_path=str(json_file),
            rules_config=None,
            output_dir=str(output_dir),
            output_format="json",
            verbose=False,
        )

        assert exit_code == 0
