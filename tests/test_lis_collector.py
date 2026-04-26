# -*- coding: utf-8 -*-
"""LIS 数据采集器单元测试。"""

import json
import tempfile
from pathlib import Path
from datetime import datetime

import pytest

from src.models import (
    ConnectionType,
    DataSourceConfig,
    LISSpecimen,
    SpecimenStatus,
    SpecimenType,
)
from src.collectors import LISCollector


class TestLISCollector:
    """LIS 采集器测试类。"""

    @pytest.fixture
    def file_config(self, tmp_path: Path) -> DataSourceConfig:
        """创建文件数据源配置。"""
        csv_file = tmp_path / "lis_data.csv"
        csv_file.write_text(
            "specimen_id,specimen_type,status,collection_time,test_items,destroy_time\n"
            "LIS001,blood,collected,2024-01-15 10:00:00,blood routine,\n"
            "LIS002,urine,tested,2024-01-15 11:00:00,urine routine,\n"
            "LIS003,serum,destroyed,2024-01-15 09:00:00,liver function,2024-01-16 14:00:00\n",
            encoding="utf-8",
        )
        return DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(csv_file)},
        )

    @pytest.fixture
    def json_config(self, tmp_path: Path) -> DataSourceConfig:
        """创建 JSON 文件数据源配置。"""
        json_file = tmp_path / "lis_data.json"
        data = [
            {
                "specimen_id": "LIS101",
                "specimen_type": "blood",
                "status": "collected",
                "collection_time": "2024-02-01T08:00:00",
                "test_items": ["blood routine", "biochemistry"],
                "related_project": "PRJ001",
            },
            {
                "specimen_id": "LIS102",
                "specimen_type": "tissue",
                "status": "tested",
                "collection_time": "2024-02-01T09:30:00",
                "process_time": "2024-02-01T10:00:00",
                "test_items": ["pathology"],
                "patient_id": "P12345",
            },
        ]
        json_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(json_file)},
        )

    @pytest.fixture
    def api_config(self) -> DataSourceConfig:
        """创建 API 数据源配置。"""
        return DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.API,
            connection_params={
                "url": "http://example.com/api",
                "endpoint": "/specimens",
            },
        )

    @pytest.fixture
    def database_config(self, tmp_path: Path) -> DataSourceConfig:
        """创建数据库数据源配置。"""
        db_file = tmp_path / "lis.db"
        return DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.DATABASE,
            connection_params={"path": str(db_file)},
        )

    def test_init_with_valid_config(self, file_config: DataSourceConfig) -> None:
        """测试使用有效配置初始化。"""
        collector = LISCollector(file_config)
        assert collector.config == file_config
        assert not collector.is_connected()

    def test_init_with_invalid_config(self) -> None:
        """测试使用无效配置初始化。"""
        invalid_config = DataSourceConfig(
            system_name="Other",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "/tmp/test.csv"},
        )
        with pytest.raises(ValueError, match="数据源名称应为 LIS"):
            LISCollector(invalid_config)

    def test_connect_file(self, file_config: DataSourceConfig) -> None:
        """测试文件连接。"""
        collector = LISCollector(file_config)
        assert collector.connect()
        assert collector.is_connected()
        collector.disconnect()
        assert not collector.is_connected()

    def test_connect_api(self, api_config: DataSourceConfig) -> None:
        """测试 API 连接。"""
        collector = LISCollector(api_config)
        assert collector.connect()
        assert collector.is_connected()

    def test_connect_database(self, database_config: DataSourceConfig) -> None:
        """测试数据库连接。"""
        collector = LISCollector(database_config)
        assert collector.connect()
        assert collector.is_connected()
        collector.disconnect()

    def test_fetch_from_csv(self, file_config: DataSourceConfig) -> None:
        """测试从 CSV 文件获取数据。"""
        collector = LISCollector(file_config)
        raw_data = collector.fetch_data()
        assert len(raw_data) == 3
        assert raw_data[0]["specimen_id"] == "LIS001"
        assert raw_data[1]["specimen_type"] == "urine"
        assert raw_data[2]["status"] == "destroyed"

    def test_fetch_from_json(self, json_config: DataSourceConfig) -> None:
        """测试从 JSON 文件获取数据。"""
        collector = LISCollector(json_config)
        raw_data = collector.fetch_data()
        assert len(raw_data) == 2
        assert raw_data[0]["specimen_id"] == "LIS101"
        assert raw_data[1]["specimen_type"] == "tissue"

    def test_convert_to_specimens(self, file_config: DataSourceConfig) -> None:
        """测试转换为标本对象。"""
        collector = LISCollector(file_config)
        raw_data = collector.fetch_data()
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 3

        # 验证第一个标本
        spec1 = specimens[0]
        assert isinstance(spec1, LISSpecimen)
        assert spec1.specimen_id == "LIS001"
        assert spec1.specimen_type == SpecimenType.BLOOD
        assert spec1.status == SpecimenStatus.COLLECTED
        assert spec1.source_system == "LIS"

        # 验证第二个标本
        spec2 = specimens[1]
        assert spec2.specimen_id == "LIS002"
        assert spec2.specimen_type == SpecimenType.URINE
        assert spec2.status == SpecimenStatus.TESTED

        # 验证第三个标本（已销毁）
        spec3 = specimens[2]
        assert spec3.specimen_id == "LIS003"
        assert spec3.status == SpecimenStatus.DESTROYED
        assert spec3.destroy_time is not None

    def test_collect_full_workflow(self, file_config: DataSourceConfig) -> None:
        """测试完整采集流程。"""
        collector = LISCollector(file_config)
        specimens = collector.collect()

        assert len(specimens) == 3
        assert all(isinstance(s, LISSpecimen) for s in specimens)
        assert not collector.is_connected()  # 采集后应断开连接

    def test_context_manager(self, file_config: DataSourceConfig) -> None:
        """测试上下文管理器。"""
        with LISCollector(file_config) as collector:
            assert collector.is_connected()
            raw_data = collector.fetch_data()
            assert len(raw_data) == 3
        # 退出上下文后应断开连接
        assert not collector.is_connected()

    def test_parse_specimen_type(self, file_config: DataSourceConfig) -> None:
        """测试标本类型解析。"""
        collector = LISCollector(file_config)

        assert collector._parse_specimen_type("blood") == SpecimenType.BLOOD
        assert collector._parse_specimen_type("血液") == SpecimenType.BLOOD
        assert collector._parse_specimen_type("urine") == SpecimenType.URINE
        assert collector._parse_specimen_type("尿液") == SpecimenType.URINE
        assert collector._parse_specimen_type("tissue") == SpecimenType.TISSUE
        assert collector._parse_specimen_type("组织") == SpecimenType.TISSUE
        assert collector._parse_specimen_type("serum") == SpecimenType.SERUM
        assert collector._parse_specimen_type("血清") == SpecimenType.SERUM
        assert collector._parse_specimen_type("plasma") == SpecimenType.PLASMA
        assert collector._parse_specimen_type("血浆") == SpecimenType.PLASMA
        assert collector._parse_specimen_type("unknown") == SpecimenType.OTHER

    def test_parse_status(self, file_config: DataSourceConfig) -> None:
        """测试状态解析。"""
        collector = LISCollector(file_config)

        assert collector._parse_status("collected") == SpecimenStatus.COLLECTED
        assert collector._parse_status("已采集") == SpecimenStatus.COLLECTED
        assert collector._parse_status("tested") == SpecimenStatus.TESTED
        assert collector._parse_status("已检验") == SpecimenStatus.TESTED
        assert collector._parse_status("destroyed") == SpecimenStatus.DESTROYED
        assert collector._parse_status("已销毁") == SpecimenStatus.DESTROYED

    def test_parse_datetime(self, file_config: DataSourceConfig) -> None:
        """测试日期时间解析。"""
        collector = LISCollector(file_config)

        # 标准格式
        dt1 = collector._parse_datetime("2024-01-15 10:00:00")
        assert dt1 is not None
        assert dt1.year == 2024
        assert dt1.month == 1
        assert dt1.day == 15

        # ISO 格式
        dt2 = collector._parse_datetime("2024-01-15T10:00:00")
        assert dt2 is not None

        # 日期格式
        dt3 = collector._parse_datetime("2024-01-15")
        assert dt3 is not None

        # 无效格式
        dt4 = collector._parse_datetime("invalid")
        assert dt4 is None

        # None 值
        dt5 = collector._parse_datetime(None)
        assert dt5 is None

    def test_file_not_found(self, tmp_path: Path) -> None:
        """测试文件不存在的情况。"""
        config = DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(tmp_path / "nonexistent.csv")},
        )
        collector = LISCollector(config)
        assert collector.connect()  # 连接成功但文件不存在
        raw_data = collector.fetch_data()
        assert len(raw_data) == 0  # 返回空列表

    def test_empty_file(self, tmp_path: Path) -> None:
        """测试空文件。"""
        empty_file = tmp_path / "empty.csv"
        empty_file.write_text("")

        config = DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(empty_file)},
        )
        collector = LISCollector(config)
        raw_data = collector.fetch_data()
        assert len(raw_data) == 0

    def test_missing_specimen_id(self, tmp_path: Path) -> None:
        """测试缺少标本编号的数据。"""
        csv_file = tmp_path / "missing_id.csv"
        csv_file.write_text(
            "specimen_id,specimen_type,status\n"
            ",blood,collected\n"  # 缺少标本编号
            "LIS001,urine,tested\n",
            encoding="utf-8",
        )

        config = DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(csv_file)},
        )
        collector = LISCollector(config)
        raw_data = collector.fetch_data()
        specimens = collector.convert_to_specimens(raw_data)

        # 只有有效标本编号的记录被转换
        assert len(specimens) == 1
        assert specimens[0].specimen_id == "LIS001"

    def test_to_dict(self, file_config: DataSourceConfig) -> None:
        """测试标本对象序列化。"""
        collector = LISCollector(file_config)
        specimens = collector.collect()

        for spec in specimens:
            spec_dict = spec.to_dict()
            assert "specimen_id" in spec_dict
            assert "source_system" in spec_dict
            assert "specimen_type" in spec_dict
            assert "status" in spec_dict
            assert spec_dict["source_system"] == "LIS"

    def test_is_destroyed(self, file_config: DataSourceConfig) -> None:
        """测试销毁状态检查。"""
        collector = LISCollector(file_config)
        specimens = collector.collect()

        # 第三个标本已销毁
        assert not specimens[0].is_destroyed()
        assert not specimens[1].is_destroyed()
        assert specimens[2].is_destroyed()


class TestLISCollectorWithExcel:
    """LIS 采集器 Excel 文件测试类。"""

    @pytest.fixture
    def excel_config(self, tmp_path: Path) -> DataSourceConfig:
        """创建 Excel 文件数据源配置。"""
        import pandas as pd

        excel_file = tmp_path / "lis_data.xlsx"
        df = pd.DataFrame(
            {
                "specimen_id": ["LIS201", "LIS202"],
                "specimen_type": ["blood", "serum"],
                "status": ["collected", "tested"],
                "collection_time": ["2024-03-01 08:00:00", "2024-03-01 09:00:00"],
                "test_items": ["blood routine", "liver function"],
            }
        )
        df.to_excel(excel_file, index=False)

        return DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(excel_file)},
        )

    def test_fetch_from_excel(self, excel_config: DataSourceConfig) -> None:
        """测试从 Excel 文件获取数据。"""
        collector = LISCollector(excel_config)
        raw_data = collector.fetch_data()
        assert len(raw_data) == 2
        assert raw_data[0]["specimen_id"] == "LIS201"

    def test_convert_excel_data(self, excel_config: DataSourceConfig) -> None:
        """测试转换 Excel 数据。"""
        collector = LISCollector(excel_config)
        specimens = collector.collect()
        assert len(specimens) == 2
        assert specimens[0].specimen_id == "LIS201"
        assert specimens[1].specimen_id == "LIS202"
