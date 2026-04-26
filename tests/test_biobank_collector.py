# -*- coding: utf-8 -*-
"""生物库数据采集模块单元测试。"""

import json
import math
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from src.models import BiobankSpecimen, ConnectionType, DataSourceConfig, SpecimenStatus, SpecimenType
from src.collectors import BiobankCollector


class TestBiobankCollectorInit:
    """测试 BiobankCollector 初始化。"""

    def test_init_with_valid_config(self):
        """测试使用有效配置初始化。"""
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
            enabled=True,
        )
        collector = BiobankCollector(config)
        assert collector.config == config
        assert collector._connection is None

    def test_init_with_invalid_system_name(self):
        """测试使用无效系统名称初始化。"""
        config = DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
            enabled=True,
        )
        with pytest.raises(ValueError, match="数据源名称应为 Biobank"):
            BiobankCollector(config)


class TestBiobankCollectorConnect:
    """测试 BiobankCollector 连接方法。"""

    def test_connect_file_success(self):
        """测试文件连接成功。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            f.write(b"specimen_id,specimen_type\n")
            f.flush()
            file_path = f.name
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        result = collector.connect()
        assert result is True
        assert collector.is_connected()
        collector.disconnect()
        Path(file_path).unlink()

    def test_connect_file_not_exists(self):
        """测试文件不存在时连接。"""
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "/nonexistent/path.csv"},
            enabled=True,
        )
        collector = BiobankCollector(config)
        result = collector.connect()
        # 文件不存在时仍然返回 True，但会记录警告
        assert result is True

    def test_connect_file_missing_path(self):
        """测试文件连接缺少路径参数。"""
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={},
            enabled=True,
        )
        collector = BiobankCollector(config)
        result = collector.connect()
        assert result is False

    def test_connect_api_success(self):
        """测试 API 连接成功。"""
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.API,
            connection_params={"url": "http://example.com/api"},
            enabled=True,
        )
        collector = BiobankCollector(config)
        result = collector.connect()
        assert result is True
        assert collector.is_connected()

    def test_connect_api_missing_url(self):
        """测试 API 连接缺少 URL 参数。"""
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.API,
            connection_params={},
            enabled=True,
        )
        collector = BiobankCollector(config)
        result = collector.connect()
        assert result is False

    def test_connect_database_success(self):
        """测试数据库连接成功。"""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            file_path = f.name
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.DATABASE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        result = collector.connect()
        assert result is True
        assert collector.is_connected()
        collector.disconnect()
        Path(file_path).unlink()


class TestBiobankCollectorFetchData:
    """测试 BiobankCollector 数据获取方法。"""

    def test_fetch_from_csv(self):
        """测试从 CSV 文件获取数据。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("specimen_id,specimen_type,status,storage_location\n")
            f.write("BIO001,血液,已入库,A区-1-101\n")
            f.write("BIO002,组织,已出库,B区-2-202\n")
            f.flush()
            file_path = f.name

        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        data = collector.fetch_data()

        assert len(data) == 2
        assert data[0]["specimen_id"] == "BIO001"
        assert data[1]["specimen_id"] == "BIO002"
        collector.disconnect()
        Path(file_path).unlink()

    def test_fetch_from_json(self):
        """测试从 JSON 文件获取数据。"""
        test_data = [
            {"specimen_id": "BIO001", "specimen_type": "血液", "status": "已入库"},
            {"specimen_id": "BIO002", "specimen_type": "组织", "status": "已出库"},
        ]
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False, mode="w", encoding="utf-8") as f:
            json.dump(test_data, f, ensure_ascii=False)
            f.flush()
            file_path = f.name

        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        data = collector.fetch_data()

        assert len(data) == 2
        assert data[0]["specimen_id"] == "BIO001"
        collector.disconnect()
        Path(file_path).unlink()

    def test_fetch_from_excel(self):
        """测试从 Excel 文件获取数据。"""
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            file_path = f.name
        df = pd.DataFrame({
            "specimen_id": ["BIO001", "BIO002"],
            "specimen_type": ["血液", "组织"],
            "status": ["已入库", "已出库"],
        })
        df.to_excel(file_path, index=False)

        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        data = collector.fetch_data()

        assert len(data) == 2
        assert data[0]["specimen_id"] == "BIO001"
        collector.disconnect()
        Path(file_path).unlink()

    def test_fetch_empty_file(self):
        """测试空文件获取数据。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("specimen_id,specimen_type,status\n")
            f.flush()
            file_path = f.name

        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        data = collector.fetch_data()

        assert len(data) == 0
        collector.disconnect()
        Path(file_path).unlink()


class TestBiobankCollectorConvert:
    """测试 BiobankCollector 数据转换方法。"""

    @pytest.fixture
    def collector(self):
        """创建测试用的采集器。"""
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
            enabled=True,
        )
        return BiobankCollector(config)

    def test_convert_basic_specimen(self, collector):
        """测试基本标本转换。"""
        raw_data = [{
            "specimen_id": "BIO001",
            "specimen_type": "血液",
            "status": "已入库",
            "storage_location": "A区-1-101",
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].specimen_id == "BIO001"
        assert specimens[0].specimen_type == SpecimenType.BLOOD
        assert specimens[0].status == SpecimenStatus.STORED
        assert specimens[0].storage_location == "A区-1-101"
        assert specimens[0].source_system == "Biobank"

    def test_convert_specimen_with_times(self, collector):
        """测试带时间信息的标本转换。"""
        raw_data = [{
            "specimen_id": "BIO002",
            "specimen_type": "组织",
            "status": "已出库",
            "collection_time": "2024-01-15 10:30:00",
            "storage_time": "2024-01-16 09:00:00",
            "withdraw_time": "2024-02-20 14:00:00",
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].collection_time == datetime(2024, 1, 15, 10, 30, 0)
        assert specimens[0].storage_time == datetime(2024, 1, 16, 9, 0, 0)
        assert specimens[0].withdraw_time == datetime(2024, 2, 20, 14, 0, 0)

    def test_convert_specimen_with_consent(self, collector):
        """测试带知情同意信息的标本转换。"""
        raw_data = [{
            "specimen_id": "BIO003",
            "specimen_type": "血清",
            "status": "已入库",
            "consent_form_signed": "是",
            "ethics_approval_id": "ETH-2024-001",
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].consent_form_signed is True
        assert specimens[0].ethics_approval_id == "ETH-2024-001"

    def test_convert_specimen_with_project(self, collector):
        """测试带项目关联的标本转换。"""
        raw_data = [{
            "specimen_id": "BIO004",
            "specimen_type": "DNA",
            "status": "已使用",
            "related_project": "PRJ-2024-001",
            "patient_id": "P12345",
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].related_project == "PRJ-2024-001"
        assert specimens[0].patient_id == "P12345"

    def test_convert_multiple_specimens(self, collector):
        """测试多标本转换。"""
        raw_data = [
            {"specimen_id": "BIO001", "specimen_type": "血液", "status": "已入库"},
            {"specimen_id": "BIO002", "specimen_type": "组织", "status": "已出库"},
            {"specimen_id": "BIO003", "specimen_type": "血清", "status": "已使用"},
        ]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 3
        assert specimens[0].specimen_id == "BIO001"
        assert specimens[1].specimen_id == "BIO002"
        assert specimens[2].specimen_id == "BIO003"

    def test_convert_missing_specimen_id(self, collector):
        """测试缺少标本编号的数据。"""
        raw_data = [
            {"specimen_type": "血液", "status": "已入库"},
        ]
        specimens = collector.convert_to_specimens(raw_data)
        assert len(specimens) == 0

    def test_convert_english_type_and_status(self, collector):
        """测试英文类型和状态。"""
        raw_data = [{
            "specimen_id": "BIO005",
            "specimen_type": "plasma",
            "status": "withdrawn",
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].specimen_type == SpecimenType.PLASMA
        assert specimens[0].status == SpecimenStatus.WITHDRAWN

    def test_convert_unknown_type(self, collector):
        """测试未知类型。"""
        raw_data = [{
            "specimen_id": "BIO006",
            "specimen_type": "未知类型",
            "status": "已入库",
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].specimen_type == SpecimenType.OTHER


class TestBiobankCollectorWorkflow:
    """测试 BiobankCollector 完整工作流。"""

    def test_full_workflow(self):
        """测试完整采集流程。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="w", encoding="utf-8") as f:
            f.write("specimen_id,specimen_type,status,storage_location,storage_time,consent_form_signed,ethics_approval_id\n")
            f.write("BIO001,血液,已入库,A区-1-101,2024-01-15,是,ETH-001\n")
            f.write("BIO002,组织,已出库,B区-2-202,2024-02-20,是,ETH-002\n")
            f.flush()
            file_path = f.name

        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        specimens = collector.collect()

        assert len(specimens) == 2
        assert specimens[0].specimen_id == "BIO001"
        assert specimens[0].consent_form_signed is True
        assert specimens[0].ethics_approval_id == "ETH-001"
        assert specimens[1].specimen_id == "BIO002"
        collector.disconnect()
        Path(file_path).unlink()

    def test_context_manager(self):
        """测试上下文管理器。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            file_path = f.name
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        with BiobankCollector(config) as collector:
            assert collector.is_connected()
        assert not collector.is_connected()
        Path(file_path).unlink()


class TestBiobankCollectorEdgeCases:
    """测试边界情况。"""

    @pytest.fixture
    def collector(self):
        """创建测试用的采集器。"""
        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": "test.csv"},
            enabled=True,
        )
        return BiobankCollector(config)

    def test_convert_with_nan_values(self, collector):
        """测试 NaN 值处理。"""
        raw_data = [{
            "specimen_id": "BIO001",
            "specimen_type": "血液",
            "status": "已入库",
            "related_project": math.nan,
            "patient_id": math.nan,
            "remarks": math.nan,
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].related_project is None
        assert specimens[0].patient_id is None
        assert specimens[0].remarks is None

    def test_convert_with_empty_strings(self, collector):
        """测试空字符串处理。"""
        raw_data = [{
            "specimen_id": "BIO001",
            "specimen_type": "血液",
            "status": "已入库",
            "related_project": "",
            "remarks": "",
        }]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 1
        assert specimens[0].related_project is None
        assert specimens[0].remarks is None

    def test_convert_various_datetime_formats(self, collector):
        """测试多种日期时间格式。"""
        raw_data = [
            {"specimen_id": "BIO001", "storage_time": "2024-01-15 10:30:00"},
            {"specimen_id": "BIO002", "storage_time": "2024-01-15T10:30:00"},
            {"specimen_id": "BIO003", "storage_time": "2024-01-15"},
            {"specimen_id": "BIO004", "storage_time": "2024/01/15 10:30:00"},
            {"specimen_id": "BIO005", "storage_time": "2024/01/15"},
        ]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 5
        for specimen in specimens:
            assert specimen.storage_time is not None

    def test_convert_various_bool_formats(self, collector):
        """测试多种布尔值格式。"""
        raw_data = [
            {"specimen_id": "BIO001", "consent_form_signed": True},
            {"specimen_id": "BIO002", "consent_form_signed": "true"},
            {"specimen_id": "BIO003", "consent_form_signed": "yes"},
            {"specimen_id": "BIO004", "consent_form_signed": "1"},
            {"specimen_id": "BIO005", "consent_form_signed": "是"},
            {"specimen_id": "BIO006", "consent_form_signed": "已签署"},
            {"specimen_id": "BIO007", "consent_form_signed": False},
            {"specimen_id": "BIO008", "consent_form_signed": "no"},
        ]
        specimens = collector.convert_to_specimens(raw_data)

        assert len(specimens) == 8
        assert specimens[0].consent_form_signed is True
        assert specimens[1].consent_form_signed is True
        assert specimens[2].consent_form_signed is True
        assert specimens[3].consent_form_signed is True
        assert specimens[4].consent_form_signed is True
        assert specimens[5].consent_form_signed is True
        assert specimens[6].consent_form_signed is False
        assert specimens[7].consent_form_signed is False

    def test_fetch_with_gbk_encoding(self):
        """测试 GBK 编码文件。"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False, mode="wb") as f:
            content = "specimen_id,specimen_type,status\nBIO001,血液,已入库\n"
            f.write(content.encode("gbk"))
            f.flush()
            file_path = f.name

        config = DataSourceConfig(
            system_name="BIOBANK",
            connection_type=ConnectionType.FILE,
            connection_params={"path": file_path},
            enabled=True,
        )
        collector = BiobankCollector(config)
        data = collector.fetch_data()

        assert len(data) == 1
        assert data[0]["specimen_id"] == "BIO001"
        collector.disconnect()
        Path(file_path).unlink()
