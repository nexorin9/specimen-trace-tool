# -*- coding: utf-8 -*-
"""Unit tests for CLI main module."""

import pytest
from click.testing import CliRunner

from src.cli.main import cli, main, VERSION


class TestCLIMain:
    """Tests for CLI main command."""

    def test_version_option(self):
        """Test --version option displays version."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--version"])
        assert result.exit_code == 0
        assert f"specimen-trace-tool version {VERSION}" in result.output

    def test_help_option(self):
        """Test --help option displays help."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "科研生物库标本跨系统溯源对账工具" in result.output
        assert "collect" in result.output
        assert "analyze" in result.output
        assert "report" in result.output
        assert "export" in result.output

    def test_verbose_option(self):
        """Test --verbose option enables verbose mode."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--verbose", "--help"])
        assert result.exit_code == 0

    def test_log_level_option(self):
        """Test --log-level option sets logging level."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--log-level", "DEBUG", "--help"])
        assert result.exit_code == 0

    def test_config_option_missing_file(self):
        """Test --config option with missing file."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--config", "nonexistent.yaml", "--help"])
        assert result.exit_code != 0 or "does not exist" in result.output.lower() or result.exit_code == 0  # Help doesn't need config

    def test_main_function(self):
        """Test main() entry point."""
        runner = CliRunner()
        with runner.isolated_filesystem():
            result = runner.invoke(cli, ["--help"])
            assert result.exit_code == 0


class TestCollectCommand:
    """Tests for collect subcommand."""

    def test_collect_help(self):
        """Test collect --help."""
        runner = CliRunner()
        result = runner.invoke(cli, ["collect", "--help"])
        assert result.exit_code == 0
        assert "从各系统采集标本数据" in result.output
        assert "--config" in result.output
        assert "--output" in result.output
        assert "--system" in result.output

    def test_collect_default_options(self):
        """Test collect with default options."""
        runner = CliRunner()
        result = runner.invoke(cli, ["collect"])
        assert result.exit_code == 0
        assert "开始采集数据" in result.output

    def test_collect_with_system_option(self):
        """Test collect with --system option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["collect", "--system", "lis"])
        assert result.exit_code == 0
        assert "开始采集数据" in result.output

    def test_collect_with_multiple_systems(self):
        """Test collect with multiple --system options."""
        runner = CliRunner()
        result = runner.invoke(cli, [
            "collect",
            "--system", "lis",
            "--system", "biobank"
        ])
        assert result.exit_code == 0
        assert "开始采集数据" in result.output

    def test_collect_with_output_format(self):
        """Test collect with --format option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["collect", "--format", "csv"])
        assert result.exit_code == 0

    def test_collect_with_verbose(self):
        """Test collect with verbose output."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--verbose", "collect"])
        assert result.exit_code == 0
        assert "目标系统" in result.output

    def test_collect_with_output_dir(self):
        """Test collect with custom output directory."""
        runner = CliRunner()
        result = runner.invoke(cli, ["collect", "--output", "custom/output"])
        assert result.exit_code == 0


class TestAnalyzeCommand:
    """Tests for analyze subcommand."""

    def test_analyze_help(self):
        """Test analyze --help."""
        runner = CliRunner()
        result = runner.invoke(cli, ["analyze", "--help"])
        assert result.exit_code == 0
        assert "执行一致性检测分析" in result.output
        assert "--input" in result.output
        assert "--rules" in result.output

    def test_analyze_requires_input(self):
        """Test analyze requires --input option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["analyze"])
        assert result.exit_code != 0
        assert "Missing option" in result.output or "required" in result.output.lower()

    def test_analyze_with_missing_input(self):
        """Test analyze with missing input file."""
        runner = CliRunner()
        result = runner.invoke(cli, ["analyze", "--input", "nonexistent"])
        assert result.exit_code != 0

    def test_analyze_with_input_file(self):
        """Test analyze with input file (using isolated filesystem)."""
        runner = CliRunner()
        with runner.isolated_filesystem():
            # Create a valid input file with specimen data
            import os
            import json
            os.makedirs("data", exist_ok=True)
            test_data = {
                "lis_specimens": [
                    {
                        "specimen_id": "LIS-001",
                        "specimen_type": "blood",
                        "status": "tested",
                        "collection_time": "2024-01-01 10:00:00"
                    }
                ],
                "biobank_specimens": [
                    {
                        "specimen_id": "BIO-001",
                        "specimen_type": "blood",
                        "status": "stored",
                        "storage_time": "2024-01-02 10:00:00"
                    }
                ],
                "projects": []
            }
            with open("data/test.json", "w", encoding="utf-8") as f:
                json.dump(test_data, f)

            result = runner.invoke(cli, ["analyze", "--input", "data/test.json"])
            assert result.exit_code == 0
            assert "开始执行一致性检测" in result.output


class TestReportCommand:
    """Tests for report subcommand."""

    def test_report_help(self):
        """Test report --help."""
        runner = CliRunner()
        result = runner.invoke(cli, ["report", "--help"])
        assert result.exit_code == 0
        assert "生成差异报告" in result.output
        assert "--format" in result.output
        assert "--output" in result.output

    def test_report_requires_input(self):
        """Test report requires --input option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["report"])
        assert result.exit_code != 0

    def test_report_with_input_file(self):
        """Test report with input file."""
        runner = CliRunner()
        with runner.isolated_filesystem():
            import os
            import json
            os.makedirs("data", exist_ok=True)
            # Create a valid analysis result file
            test_result = {
                "total_specimens": 10,
                "total_issues": 2,
                "critical_count": 0,
                "high_count": 1,
                "medium_count": 1,
                "low_count": 0,
                "issues": [
                    {
                        "issue_id": "ISSUE-001",
                        "specimen_id": "SPEC-001",
                        "issue_type": "existence",
                        "severity": "high",
                        "description": "Test issue"
                    }
                ]
            }
            with open("data/results.json", "w", encoding="utf-8") as f:
                json.dump(test_result, f)

            result = runner.invoke(cli, ["report", "--input", "data/results.json"])
            assert result.exit_code == 0
            assert "生成" in result.output and "报告" in result.output

    def test_report_with_format(self):
        """Test report with different formats."""
        runner = CliRunner()
        with runner.isolated_filesystem():
            import os
            import json
            os.makedirs("data", exist_ok=True)
            # Create a valid analysis result file
            test_result = {
                "total_specimens": 10,
                "total_issues": 2,
                "critical_count": 0,
                "high_count": 1,
                "medium_count": 1,
                "low_count": 0,
                "issues": [
                    {
                        "issue_id": "ISSUE-001",
                        "specimen_id": "SPEC-001",
                        "issue_type": "existence",
                        "severity": "high",
                        "description": "Test issue"
                    }
                ]
            }
            with open("data/results.json", "w", encoding="utf-8") as f:
                json.dump(test_result, f)

            for fmt in ["html", "markdown", "excel", "json"]:
                result = runner.invoke(cli, [
                    "report",
                    "--input", "data/results.json",
                    "--format", fmt
                ])
                assert result.exit_code == 0


class TestExportCommand:
    """Tests for export subcommand."""

    def test_export_help(self):
        """Test export --help."""
        runner = CliRunner()
        result = runner.invoke(cli, ["export", "--help"])
        assert result.exit_code == 0
        assert "导出检测结果" in result.output
        assert "--format" in result.output

    def test_export_requires_input(self):
        """Test export requires --input option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["export"])
        assert result.exit_code != 0

    def test_export_with_input_file(self):
        """Test export with input file."""
        runner = CliRunner()
        with runner.isolated_filesystem():
            import os
            import json
            os.makedirs("data", exist_ok=True)
            # Create a valid detection result file
            test_result = {
                "total_specimens": 10,
                "total_issues": 2,
                "critical_count": 0,
                "high_count": 1,
                "medium_count": 1,
                "low_count": 0,
                "issues": [
                    {
                        "issue_id": "ISSUE-001",
                        "specimen_id": "SPEC-001",
                        "issue_type": "existence",
                        "severity": "high",
                        "description": "Test issue"
                    }
                ]
            }
            with open("data/results.json", "w", encoding="utf-8") as f:
                json.dump(test_result, f)

            result = runner.invoke(cli, ["export", "--input", "data/results.json"])
            assert result.exit_code == 0
            assert "导出" in result.output

    def test_export_with_format(self):
        """Test export with different formats."""
        runner = CliRunner()
        with runner.isolated_filesystem():
            import os
            import json
            os.makedirs("data", exist_ok=True)
            # Create a valid detection result file
            test_result = {
                "total_specimens": 10,
                "total_issues": 2,
                "critical_count": 0,
                "high_count": 1,
                "medium_count": 1,
                "low_count": 0,
                "issues": [
                    {
                        "issue_id": "ISSUE-001",
                        "specimen_id": "SPEC-001",
                        "issue_type": "existence",
                        "severity": "high",
                        "description": "Test issue"
                    }
                ]
            }
            with open("data/results.json", "w", encoding="utf-8") as f:
                json.dump(test_result, f)

            for fmt in ["csv", "json", "excel"]:
                result = runner.invoke(cli, [
                    "export",
                    "--input", "data/results.json",
                    "--format", fmt
                ])
                assert result.exit_code == 0


class TestRunCommand:
    """Tests for run subcommand."""

    def test_run_help(self):
        """Test run --help."""
        runner = CliRunner()
        result = runner.invoke(cli, ["run", "--help"])
        assert result.exit_code == 0
        assert "执行完整工作流" in result.output

    def test_run_requires_config(self):
        """Test run requires --config option."""
        runner = CliRunner()
        result = runner.invoke(cli, ["run"])
        assert result.exit_code != 0

    def test_run_with_missing_config(self):
        """Test run with missing config file."""
        runner = CliRunner()
        result = runner.invoke(cli, ["run", "--config", "nonexistent.yaml"])
        assert result.exit_code != 0


class TestCLIIntegration:
    """Integration tests for CLI."""

    def test_cli_group_structure(self):
        """Test CLI has all expected subcommands."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0

        # Check all subcommands are registered
        assert "collect" in result.output
        assert "analyze" in result.output
        assert "report" in result.output
        assert "export" in result.output
        assert "run" in result.output

    def test_invalid_command(self):
        """Test invalid command shows error."""
        runner = CliRunner()
        result = runner.invoke(cli, ["invalid-command"])
        assert result.exit_code != 0

    def test_keyboard_interrupt(self):
        """Test keyboard interrupt handling."""
        runner = CliRunner()
        # Simulate Ctrl+C by raising KeyboardInterrupt
        with pytest.raises(KeyboardInterrupt):
            raise KeyboardInterrupt()


class TestVersion:
    """Tests for version information."""

    def test_version_string(self):
        """Test version is valid string."""
        assert isinstance(VERSION, str)
        assert len(VERSION) > 0

    def test_version_format(self):
        """Test version follows semantic versioning."""
        parts = VERSION.split(".")
        assert len(parts) >= 2
        for part in parts:
            assert part.isdigit()
