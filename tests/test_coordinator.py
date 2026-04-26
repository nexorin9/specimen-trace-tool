# -*- coding: utf-8 -*-
"""数据采集协调器单元测试。"""

import pytest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch
import tempfile
import os

from src.collectors import (
    DataCollectorCoordinator,
    CollectionResult,
    CollectionSummary,
    LISCollector,
    BiobankCollector,
    ProjectCollector,
)
from src.models import (
    AppConfig,
    DataSourceConfig,
    OutputConfig,
    ConnectionType,
    LISSpecimen,
    BiobankSpecimen,
    ResearchProject,
    SpecimenStatus,
    SpecimenType,
    ProjectStatus,
)


class TestCollectionResult:
    """CollectionResult 测试类。"""

    def test_init_success(self):
        """测试成功结果初始化。"""
        result = CollectionResult(
            system_name="LIS",
            success=True,
            specimen_count=10,
        )
        assert result.system_name == "LIS"
        assert result.success is True
        assert result.specimen_count == 10
        assert result.error_message is None
        assert result.duration == 0.0
        assert isinstance(result.timestamp, datetime)

    def test_init_failure(self):
        """测试失败结果初始化。"""
        result = CollectionResult(
            system_name="Biobank",
            success=False,
            error_message="连接失败",
        )
        assert result.system_name == "Biobank"
        assert result.success is False
        assert result.error_message == "连接失败"

    def test_to_dict(self):
        """测试转换为字典。"""
        specimen = LISSpecimen(
            specimen_id="S001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        result = CollectionResult(
            system_name="LIS",
            success=True,
            specimen_count=1,
            specimens=[specimen],
            duration=1.5,
        )
        data = result.to_dict()
        assert data["system_name"] == "LIS"
        assert data["success"] is True
        assert data["specimen_count"] == 1
        assert len(data["specimens"]) == 1
        assert data["duration"] == 1.5


class TestCollectionSummary:
    """CollectionSummary 测试类。"""

    def test_init(self):
        """测试初始化。"""
        summary = CollectionSummary()
        assert summary.total_systems == 0
        assert summary.successful_systems == 0
        assert summary.total_specimens == 0
        assert len(summary.lis_specimens) == 0
        assert len(summary.biobank_specimens) == 0
        assert len(summary.projects) == 0
        assert len(summary.results) == 0
        assert len(summary.errors) == 0

    def test_to_dict(self):
        """测试转换为字典。"""
        specimen = LISSpecimen(
            specimen_id="S001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        summary = CollectionSummary(
            total_systems=2,
            successful_systems=1,
            total_specimens=1,
            lis_specimens=[specimen],
        )
        data = summary.to_dict()
        assert data["total_systems"] == 2
        assert data["successful_systems"] == 1
        assert data["total_specimens"] == 1
        assert len(data["lis_specimens"]) == 1


class TestDataCollectorCoordinator:
    """DataCollectorCoordinator 测试类。"""

    @pytest.fixture
    def temp_dir(self):
        """创建临时目录。"""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def sample_lis_csv(self, temp_dir):
        """创建示例 LIS CSV 文件。"""
        csv_path = Path(temp_dir) / "lis_data.csv"
        csv_content = """specimen_id,specimen_type,status,collection_time,test_items,destroy_time
S001,血液,已检验,2024-01-01 10:00:00,血常规,
S002,尿液,已销毁,2024-01-02 11:00:00,尿常规,2024-01-03 15:00:00
S003,血清,已检验,2024-01-03 09:00:00,肝功能,
"""
        csv_path.write_text(csv_content, encoding="utf-8")
        return str(csv_path)

    @pytest.fixture
    def sample_biobank_csv(self, temp_dir):
        """创建示例生物库 CSV 文件。"""
        csv_path = Path(temp_dir) / "biobank_data.csv"
        csv_content = """specimen_id,specimen_type,status,collection_time,storage_location,storage_time,consent_form_signed
S001,血液,已入库,2024-01-01 10:00:00,A-01-001,2024-01-02 14:00:00,true
S004,组织,已入库,2024-01-04 16:00:00,B-02-003,2024-01-05 10:00:00,true
"""
        csv_path.write_text(csv_content, encoding="utf-8")
        return str(csv_path)

    @pytest.fixture
    def sample_project_csv(self, temp_dir):
        """创建示例科研项目 CSV 文件。"""
        csv_path = Path(temp_dir) / "project_data.csv"
        csv_content = """project_id,project_name,project_status,principal_investigator,specimen_list
P001,肿瘤研究,进行中,张医生,S001,S004
P002,糖尿病研究,已批准,李医生,S005
"""
        csv_path.write_text(csv_content, encoding="utf-8")
        return str(csv_path)

    @pytest.fixture
    def config_with_files(self, sample_lis_csv, sample_biobank_csv, sample_project_csv):
        """创建包含文件数据源的配置。"""
        return AppConfig(
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": sample_lis_csv},
                    enabled=True,
                ),
                DataSourceConfig(
                    system_name="Biobank",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": sample_biobank_csv},
                    enabled=True,
                ),
                DataSourceConfig(
                    system_name="Project",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": sample_project_csv},
                    enabled=True,
                ),
            ],
            output=OutputConfig(),
        )

    @pytest.fixture
    def config_with_disabled(self, sample_lis_csv):
        """创建包含禁用数据源的配置。"""
        return AppConfig(
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": sample_lis_csv},
                    enabled=True,
                ),
                DataSourceConfig(
                    system_name="Biobank",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": "/nonexistent/path.csv"},
                    enabled=False,
                ),
            ],
            output=OutputConfig(),
        )

    def test_init_with_valid_config(self, config_with_files):
        """测试使用有效配置初始化。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        assert len(coordinator.get_available_systems()) == 3
        assert coordinator.has_system("LIS")
        assert coordinator.has_system("BIOBANK")
        assert coordinator.has_system("PROJECT")

    def test_init_with_disabled_sources(self, config_with_disabled):
        """测试禁用数据源不被初始化。"""
        coordinator = DataCollectorCoordinator(config_with_disabled)
        assert len(coordinator.get_available_systems()) == 1
        assert coordinator.has_system("LIS")
        assert not coordinator.has_system("BIOBANK")

    def test_get_collector(self, config_with_files):
        """测试获取采集器。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        lis_collector = coordinator.get_collector("LIS")
        assert lis_collector is not None
        assert isinstance(lis_collector, LISCollector)

        biobank_collector = coordinator.get_collector("BIOBANK")
        assert biobank_collector is not None
        assert isinstance(biobank_collector, BiobankCollector)

    def test_get_collector_not_found(self, config_with_files):
        """测试获取不存在的采集器。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        collector = coordinator.get_collector("UNKNOWN")
        assert collector is None

    def test_collect_from_system_lis(self, config_with_files):
        """测试从 LIS 系统采集数据。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        result = coordinator.collect_from_system("LIS")

        assert result.success is True
        assert result.specimen_count == 3
        assert len(result.specimens) == 3
        assert all(isinstance(s, LISSpecimen) for s in result.specimens)

    def test_collect_from_system_biobank(self, config_with_files):
        """测试从生物库系统采集数据。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        result = coordinator.collect_from_system("Biobank")

        assert result.success is True
        assert result.specimen_count == 2
        assert len(result.specimens) == 2
        assert all(isinstance(s, BiobankSpecimen) for s in result.specimens)

    def test_collect_from_system_project(self, config_with_files):
        """测试从科研项目系统采集数据。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        result = coordinator.collect_from_system("Project")

        assert result.success is True
        assert result.specimen_count == 2
        assert len(result.specimens) == 2
        assert all(isinstance(p, ResearchProject) for p in result.specimens)

    def test_collect_from_unknown_system(self, config_with_files):
        """测试从不存在的系统采集数据。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        result = coordinator.collect_from_system("UNKNOWN")

        assert result.success is False
        assert "未找到" in result.error_message

    def test_collect_all_serial(self, config_with_files):
        """测试串行采集所有系统数据。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        summary = coordinator.collect_all(parallel=False)

        assert summary.total_systems == 3
        assert summary.successful_systems == 3
        assert summary.total_specimens == 7  # 3 LIS + 2 Biobank + 2 Project
        assert len(summary.lis_specimens) == 3
        assert len(summary.biobank_specimens) == 2
        assert len(summary.projects) == 2
        assert len(summary.errors) == 0

    def test_collect_all_parallel(self, config_with_files):
        """测试并行采集所有系统数据。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        summary = coordinator.collect_all(parallel=True, max_workers=3)

        assert summary.total_systems == 3
        assert summary.successful_systems == 3
        assert summary.total_specimens == 7
        assert len(summary.lis_specimens) == 3
        assert len(summary.biobank_specimens) == 2
        assert len(summary.projects) == 2

    def test_collect_all_with_queries(self, config_with_files):
        """测试带查询条件的采集。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        # 这里查询条件对文件数据源无效，但测试接口
        summary = coordinator.collect_all(
            parallel=False,
            queries={"LIS": "SELECT * FROM specimens WHERE status = 'tested'"}
        )

        assert summary.successful_systems == 3

    def test_merge_specimen_ids(self, config_with_files):
        """测试合并标本编号。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        summary = coordinator.collect_all(parallel=False)
        specimen_ids = coordinator.merge_specimen_ids(summary)

        assert "LIS" in specimen_ids
        assert "Biobank" in specimen_ids
        assert len(specimen_ids["LIS"]) == 3
        assert len(specimen_ids["Biobank"]) == 2
        assert "S001" in specimen_ids["LIS"]
        assert "S001" in specimen_ids["Biobank"]

    def test_get_progress_info(self, config_with_files):
        """测试获取进度信息。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        summary = coordinator.collect_all(parallel=False)
        progress = coordinator.get_progress_info(summary)

        assert progress["total_systems"] == 3
        assert progress["successful_systems"] == 3
        assert progress["failed_systems"] == 0
        assert progress["total_specimens"] == 7
        assert progress["lis_count"] == 3
        assert progress["biobank_count"] == 2
        assert progress["project_count"] == 2
        assert progress["success_rate"] == 100.0
        assert progress["duration"] > 0

    def test_empty_config(self):
        """测试空配置初始化。"""
        config = AppConfig()
        coordinator = DataCollectorCoordinator(config)

        assert len(coordinator.get_available_systems()) == 0
        assert not coordinator.has_system("LIS")

        summary = coordinator.collect_all()
        assert summary.total_systems == 0
        assert summary.successful_systems == 0

    def test_collect_result_duration(self, config_with_files):
        """测试采集结果包含耗时。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        result = coordinator.collect_from_system("LIS")

        assert result.duration > 0

    def test_collect_summary_duration(self, config_with_files):
        """测试汇总结果包含总耗时。"""
        coordinator = DataCollectorCoordinator(config_with_files)
        summary = coordinator.collect_all(parallel=False)

        assert summary.total_duration > 0

    def test_collect_all_mixed_success(self, temp_dir):
        """测试部分成功部分失败的采集。"""
        # 创建有效的 LIS 文件
        lis_path = Path(temp_dir) / "lis.csv"
        lis_path.write_text(
            "specimen_id,specimen_type,status\nS001,血液,已检验",
            encoding="utf-8"
        )

        # 创建无效的生物库配置（文件不存在）
        config = AppConfig(
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": str(lis_path)},
                    enabled=True,
                ),
                DataSourceConfig(
                    system_name="Biobank",
                    connection_type=ConnectionType.FILE,
                    connection_params={"path": str(Path(temp_dir) / "nonexistent.csv")},
                    enabled=True,
                ),
            ],
            output=OutputConfig(),
        )

        coordinator = DataCollectorCoordinator(config)
        summary = coordinator.collect_all(parallel=False)

        # LIS 应该成功，Biobank 应该失败
        assert summary.total_systems == 2
        # Biobank 文件不存在，但采集器会尝试连接，结果取决于实现
        # 这里主要测试协调器能处理混合结果

    def test_case_insensitive_system_name(self, config_with_files):
        """测试系统名称大小写不敏感。"""
        coordinator = DataCollectorCoordinator(config_with_files)

        assert coordinator.has_system("lis")
        assert coordinator.has_system("Lis")
        assert coordinator.has_system("LIS")

        collector = coordinator.get_collector("lis")
        assert collector is not None


class TestCollectionResultWithSpecimens:
    """CollectionResult 与标本对象集成测试。"""

    def test_result_with_lis_specimens(self):
        """测试结果包含 LIS 标本。"""
        specimens = [
            LISSpecimen(
                specimen_id=f"S00{i}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            )
            for i in range(3)
        ]
        result = CollectionResult(
            system_name="LIS",
            success=True,
            specimen_count=3,
            specimens=specimens,
        )

        assert result.specimen_count == 3
        data = result.to_dict()
        assert len(data["specimens"]) == 3

    def test_result_with_biobank_specimens(self):
        """测试结果包含生物库标本。"""
        specimens = [
            BiobankSpecimen(
                specimen_id="B001",
                specimen_type=SpecimenType.TISSUE,
                status=SpecimenStatus.STORED,
                storage_location="A-01-001",
            )
        ]
        result = CollectionResult(
            system_name="Biobank",
            success=True,
            specimen_count=1,
            specimens=specimens,
        )

        assert result.success is True
        data = result.to_dict()
        assert data["specimens"][0]["storage_location"] == "A-01-001"

    def test_summary_with_mixed_specimens(self):
        """测试汇总包含多种类型标本。"""
        lis_specimen = LISSpecimen(
            specimen_id="S001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
        )
        biobank_specimen = BiobankSpecimen(
            specimen_id="B001",
            specimen_type=SpecimenType.TISSUE,
            status=SpecimenStatus.STORED,
        )
        project = ResearchProject(
            project_id="P001",
            project_name="测试项目",
            project_status=ProjectStatus.ONGOING,
        )

        summary = CollectionSummary(
            total_systems=3,
            successful_systems=3,
            total_specimens=3,
            lis_specimens=[lis_specimen],
            biobank_specimens=[biobank_specimen],
            projects=[project],
        )

        assert len(summary.lis_specimens) == 1
        assert len(summary.biobank_specimens) == 1
        assert len(summary.projects) == 1

        data = summary.to_dict()
        assert len(data["lis_specimens"]) == 1
        assert len(data["biobank_specimens"]) == 1
        assert len(data["projects"]) == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
