# -*- coding: utf-8 -*-
"""科研项目数据采集模块单元测试。"""

import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.models import ConnectionType, DataSourceConfig, ProjectStatus, ResearchProject
from src.collectors import ProjectCollector


class TestProjectCollectorInit:
    """初始化测试。"""

    def test_init_with_valid_config(self):
        """测试有效配置初始化。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
        )
        collector = ProjectCollector(config)
        assert collector.config == config
        assert collector._connection is None

    def test_init_with_research_name(self):
        """测试使用 RESEARCH 名称初始化。"""
        config = DataSourceConfig(
            system_name="RESEARCH",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
        )
        collector = ProjectCollector(config)
        assert collector.config == config

    def test_init_with_chinese_name(self):
        """测试使用中文名称初始化。"""
        config = DataSourceConfig(
            system_name="科研",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
        )
        collector = ProjectCollector(config)
        assert collector.config == config

    def test_init_with_invalid_name(self):
        """测试无效名称初始化。"""
        config = DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
        )
        with pytest.raises(ValueError, match="数据源名称应为 PROJECT/RESEARCH"):
            ProjectCollector(config)


class TestProjectCollectorConnect:
    """连接测试。"""

    def test_connect_file(self):
        """测试文件连接。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("project_id,project_name\nP001,Test Project\n")
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            collector = ProjectCollector(config)
            assert collector.connect() is True
            assert collector.is_connected() is True
            collector.disconnect()
            assert not collector.is_connected()
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_connect_file_not_exists(self):
        """测试文件不存在时的连接。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "/nonexistent/path.csv"},
        )
        collector = ProjectCollector(config)
        # 文件不存在时仍返回 True（延迟到读取时处理）
        assert collector.connect() is True

    def test_connect_file_missing_path(self):
        """测试文件连接缺少路径参数。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.FILE,
            connection_params={},
        )
        collector = ProjectCollector(config)
        assert collector.connect() is False

    def test_connect_api(self):
        """测试 API 连接。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.API,
            connection_params={"url": "http://example.com/api"},
        )
        collector = ProjectCollector(config)
        assert collector.connect() is True
        assert collector.is_connected() is True

    def test_connect_api_missing_url(self):
        """测试 API 连接缺少 URL。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.API,
            connection_params={},
        )
        collector = ProjectCollector(config)
        assert collector.connect() is False

    def test_connect_database(self):
        """测试数据库连接。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.DATABASE,
            connection_params={"path": ":memory:"},
        )
        collector = ProjectCollector(config)
        assert collector.connect() is True
        assert collector.is_connected() is True
        collector.disconnect()


class TestProjectCollectorFetchData:
    """数据获取测试。"""

    def test_fetch_csv(self):
        """测试读取 CSV 文件。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("project_id,project_name,project_status\n")
            f.write("P001,Test Project 1,ongoing\n")
            f.write("P002,Test Project 2,completed\n")
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            collector = ProjectCollector(config)
            data = collector.fetch_data()
            collector.disconnect()
            assert len(data) == 2
            # 检查数据存在
            project_ids = [d["project_id"] for d in data]
            assert "P001" in project_ids
            assert "P002" in project_ids
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_fetch_json(self):
        """测试读取 JSON 文件。"""
        data = [
            {"project_id": "P001", "project_name": "Test Project 1"},
            {"project_id": "P002", "project_name": "Test Project 2"},
        ]
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w", encoding="utf-8") as f:
            json.dump(data, f)
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            collector = ProjectCollector(config)
            fetched_data = collector.fetch_data()
            collector.disconnect()
            assert len(fetched_data) == 2
            assert fetched_data[0]["project_id"] == "P001"
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_fetch_json_with_projects_key(self):
        """测试读取包含 projects 键的 JSON 文件。"""
        data = {"projects": [{"project_id": "P001", "project_name": "Test Project"}]}
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w", encoding="utf-8") as f:
            json.dump(data, f)
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            collector = ProjectCollector(config)
            fetched_data = collector.fetch_data()
            collector.disconnect()
            assert len(fetched_data) == 1
            assert fetched_data[0]["project_id"] == "P001"
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_fetch_excel(self):
        """测试读取 Excel 文件。"""
        df = pd.DataFrame({
            "project_id": ["P001", "P002"],
            "project_name": ["Test Project 1", "Test Project 2"],
            "project_status": ["ongoing", "completed"],
        })
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            temp_path = f.name
        df.to_excel(temp_path, index=False)

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            collector = ProjectCollector(config)
            data = collector.fetch_data()
            collector.disconnect()
            assert len(data) == 2
            project_ids = [d["project_id"] for d in data]
            assert "P001" in project_ids
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestProjectCollectorConvert:
    """数据转换测试。"""

    @pytest.fixture
    def collector(self):
        """创建测试用采集器。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
        )
        return ProjectCollector(config)

    def test_convert_basic_project(self, collector):
        """测试基本项目转换。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "project_status": "ongoing",
        }]
        projects = collector.convert_to_projects(raw_data)
        assert len(projects) == 1
        assert projects[0].project_id == "P001"
        assert projects[0].project_name == "Test Project"
        assert projects[0].project_status == ProjectStatus.ONGOING

    def test_convert_with_principal_investigator(self, collector):
        """测试带负责人的项目转换。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "principal_investigator": "张医生",
            "department": "检验科",
        }]
        projects = collector.convert_to_projects(raw_data)
        assert projects[0].principal_investigator == "张医生"
        assert projects[0].department == "检验科"

    def test_convert_with_dates(self, collector):
        """测试带日期的项目转换。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "start_date": "2024-01-01",
            "end_date": "2024-12-31",
        }]
        projects = collector.convert_to_projects(raw_data)
        assert projects[0].start_date == datetime(2024, 1, 1)
        assert projects[0].end_date == datetime(2024, 12, 31)

    def test_convert_with_specimen_list(self, collector):
        """测试带标本列表的项目转换。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "specimen_list": "S001,S002,S003",
        }]
        projects = collector.convert_to_projects(raw_data)
        assert projects[0].specimen_list == ["S001", "S002", "S003"]
        assert projects[0].specimen_count == 3

    def test_convert_with_specimen_list_array(self, collector):
        """测试标本列表为数组的项目转换。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "specimen_list": ["S001", "S002"],
        }]
        projects = collector.convert_to_projects(raw_data)
        assert projects[0].specimen_list == ["S001", "S002"]
        assert projects[0].specimen_count == 2

    def test_convert_status_chinese(self, collector):
        """测试中文状态转换。"""
        status_map = {
            "待审批": ProjectStatus.PENDING,
            "已批准": ProjectStatus.APPROVED,
            "进行中": ProjectStatus.ONGOING,
            "已完成": ProjectStatus.COMPLETED,
            "已终止": ProjectStatus.TERMINATED,
            "已暂停": ProjectStatus.SUSPENDED,
        }
        for chinese, expected in status_map.items():
            raw_data = [{
                "project_id": "P001",
                "project_name": "Test Project",
                "project_status": chinese,
            }]
            projects = collector.convert_to_projects(raw_data)
            assert projects[0].project_status == expected

    def test_convert_status_english(self, collector):
        """测试英文状态转换。"""
        status_map = {
            "pending": ProjectStatus.PENDING,
            "approved": ProjectStatus.APPROVED,
            "ongoing": ProjectStatus.ONGOING,
            "completed": ProjectStatus.COMPLETED,
            "terminated": ProjectStatus.TERMINATED,
            "suspended": ProjectStatus.SUSPENDED,
        }
        for english, expected in status_map.items():
            raw_data = [{
                "project_id": "P001",
                "project_name": "Test Project",
                "project_status": english,
            }]
            projects = collector.convert_to_projects(raw_data)
            assert projects[0].project_status == expected

    def test_convert_missing_project_id(self, collector):
        """测试缺少项目编号。"""
        raw_data = [{"project_name": "Test Project"}]
        projects = collector.convert_to_projects(raw_data)
        assert len(projects) == 0

    def test_convert_missing_project_name(self, collector):
        """测试缺少项目名称。"""
        raw_data = [{"project_id": "P001"}]
        projects = collector.convert_to_projects(raw_data)
        assert len(projects) == 0

    def test_convert_with_ethics_approval(self, collector):
        """测试带伦理审批的项目转换。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "ethics_approval_id": "ETH-2024-001",
        }]
        projects = collector.convert_to_projects(raw_data)
        assert projects[0].ethics_approval_id == "ETH-2024-001"


class TestProjectCollectorWorkflow:
    """完整工作流测试。"""

    def test_collect_from_csv(self):
        """测试从 CSV 完整采集流程。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("project_id,project_name,project_status,principal_investigator,specimen_list\n")
            # 使用引号包裹包含逗号的字段
            f.write('P001,Test Project 1,ongoing,张医生,"S001,S002"\n')
            f.write("P002,Test Project 2,completed,李医生,S003\n")
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            collector = ProjectCollector(config)
            projects = collector.collect()

            assert len(projects) == 2
            # 检查项目存在
            project_map = {p.project_id: p for p in projects}
            assert "P001" in project_map
            assert "P002" in project_map
            assert project_map["P001"].principal_investigator == "张医生"
            assert project_map["P001"].specimen_list == ["S001", "S002"]
            assert project_map["P002"].specimen_list == ["S003"]
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_context_manager(self):
        """测试上下文管理器。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("project_id,project_name\nP001,Test Project\n")
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            with ProjectCollector(config) as collector:
                assert collector.is_connected() is True
                data = collector.fetch_data()
                assert len(data) == 1

            assert not collector.is_connected()
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestProjectCollectorEdgeCases:
    """边界情况测试。"""

    @pytest.fixture
    def collector(self):
        """创建测试用采集器。"""
        config = DataSourceConfig(
            system_name="PROJECT",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
        )
        return ProjectCollector(config)

    def test_empty_file(self, collector):
        """测试空文件。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("project_id,project_name\n")
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            coll = ProjectCollector(config)
            data = coll.fetch_data()
            coll.disconnect()
            assert len(data) == 0
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_missing_fields(self, collector):
        """测试缺失字段。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            # 缺少其他字段
        }]
        projects = collector.convert_to_projects(raw_data)
        assert len(projects) == 1
        assert projects[0].principal_investigator is None
        assert projects[0].department is None

    def test_nan_values(self, collector):
        """测试 NaN 值处理。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "principal_investigator": float("nan"),
            "department": float("nan"),
        }]
        projects = collector.convert_to_projects(raw_data)
        assert len(projects) == 1
        assert projects[0].principal_investigator is None
        assert projects[0].department is None

    def test_nan_project_id(self, collector):
        """测试 NaN 项目编号。"""
        raw_data = [{
            "project_id": float("nan"),
            "project_name": "Test Project",
        }]
        projects = collector.convert_to_projects(raw_data)
        assert len(projects) == 0

    def test_various_date_formats(self, collector):
        """测试多种日期格式。"""
        test_cases = [
            ("2024-01-15", datetime(2024, 1, 15)),
            ("2024/01/15", datetime(2024, 1, 15)),
            ("2024-01-15 10:30:00", datetime(2024, 1, 15, 10, 30, 0)),
            ("2024-01-15T10:30:00", datetime(2024, 1, 15, 10, 30, 0)),
        ]
        for date_str, expected in test_cases:
            raw_data = [{
                "project_id": "P001",
                "project_name": "Test Project",
                "start_date": date_str,
            }]
            projects = collector.convert_to_projects(raw_data)
            assert projects[0].start_date == expected

    def test_multiple_encodings(self):
        """测试多种编码读取。"""
        # 测试 UTF-8 编码
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("project_id,project_name,principal_investigator\n")
            f.write("P001,测试项目,张医生\n")
            f.flush()
            temp_path = f.name

        try:
            config = DataSourceConfig(
                system_name="PROJECT",
                connection_type=ConnectionType.FILE,
                connection_params={"path": temp_path},
            )
            collector = ProjectCollector(config)
            data = collector.fetch_data()
            collector.disconnect()
            assert len(data) == 1
            assert data[0]["project_name"] == "测试项目"
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_specimen_list_with_spaces(self, collector):
        """测试带空格的标本列表。"""
        raw_data = [{
            "project_id": "P001",
            "project_name": "Test Project",
            "specimen_list": "S001, S002 , S003",
        }]
        projects = collector.convert_to_projects(raw_data)
        assert projects[0].specimen_list == ["S001", "S002", "S003"]
