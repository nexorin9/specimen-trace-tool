# -*- coding: utf-8 -*-
"""LIS 数据采集模块。

实现从 LIS（检验信息系统）采集标本数据的功能。
支持数据库、API、文件三种数据源。
"""

import csv
import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from ..models import ConnectionType, DataSourceConfig, LISSpecimen, SpecimenStatus, SpecimenType

logger = logging.getLogger(__name__)


class BaseCollector(ABC):
    """采集器基类。

    定义数据采集器的公共接口和通用方法。
    """

    def __init__(self, config: DataSourceConfig) -> None:
        """初始化采集器。

        Args:
            config: 数据源配置
        """
        self.config = config
        self._connection = None

    @abstractmethod
    def connect(self) -> bool:
        """建立数据源连接。

        Returns:
            连接成功返回 True，否则返回 False
        """
        pass

    @abstractmethod
    def disconnect(self) -> None:
        """断开数据源连接。"""
        pass

    @abstractmethod
    def fetch_data(self, query: Optional[str] = None) -> List[Dict[str, Any]]:
        """从数据源获取原始数据。

        Args:
            query: 查询条件（可选）

        Returns:
            原始数据列表
        """
        pass

    def is_connected(self) -> bool:
        """检查是否已连接。

        Returns:
            已连接返回 True，否则返回 False
        """
        return self._connection is not None


class LISCollector(BaseCollector):
    """LIS 数据采集器。

    从 LIS 系统采集标本数据，支持数据库、API、文件三种数据源。

    Attributes:
        config: 数据源配置
        _connection: 数据库连接或文件句柄
    """

    def __init__(self, config: DataSourceConfig) -> None:
        """初始化 LIS 采集器。

        Args:
            config: 数据源配置

        Raises:
            ValueError: 配置无效时抛出
        """
        if config.system_name.upper() != "LIS":
            raise ValueError(f"数据源名称应为 LIS，当前为: {config.system_name}")
        super().__init__(config)

    def connect(self) -> bool:
        """建立数据源连接。

        Returns:
            连接成功返回 True，否则返回 False
        """
        try:
            if self.config.connection_type == ConnectionType.DATABASE:
                return self._connect_database()
            elif self.config.connection_type == ConnectionType.API:
                return self._connect_api()
            elif self.config.connection_type == ConnectionType.FILE:
                return self._connect_file()
            else:
                logger.error(f"不支持的连接类型: {self.config.connection_type}")
                return False
        except Exception as e:
            logger.error(f"连接失败: {e}")
            return False

    def disconnect(self) -> None:
        """断开数据源连接。"""
        if self._connection is not None:
            try:
                if self.config.connection_type == ConnectionType.DATABASE:
                    self._connection.close()
                elif self.config.connection_type == ConnectionType.FILE:
                    # 文件句柄在读取后自动关闭
                    pass
            except Exception as e:
                logger.warning(f"断开连接时出错: {e}")
            finally:
                self._connection = None

    def _connect_database(self) -> bool:
        """建立数据库连接。

        Returns:
            连接成功返回 True，否则返回 False
        """
        try:
            import sqlite3

            params = self.config.connection_params
            db_path = params.get("path", ":memory:")

            # 支持 SQLite 作为演示数据库
            self._connection = sqlite3.connect(db_path)
            logger.info(f"已连接到数据库: {db_path}")
            return True
        except ImportError:
            logger.warning("sqlite3 模块不可用，使用模拟连接")
            self._connection = "mock_connection"
            return True
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            return False

    def _connect_api(self) -> bool:
        """建立 API 连接。

        Returns:
            连接成功返回 True，否则返回 False
        """
        # API 连接不需要持久连接，只验证配置
        url = self.config.connection_params.get("url")
        if not url:
            logger.error("API 连接需要 url 参数")
            return False
        self._connection = "api_ready"
        logger.info(f"API 连接已就绪: {url}")
        return True

    def _connect_file(self) -> bool:
        """建立文件连接。

        Returns:
            连接成功返回 True，否则返回 False
        """
        file_path = self.config.connection_params.get("path")
        if not file_path:
            logger.error("文件连接需要 path 参数")
            return False

        path = Path(file_path)
        if not path.exists():
            logger.warning(f"文件不存在: {file_path}，将在读取时创建")
            self._connection = str(path)
            return True

        self._connection = str(path)
        logger.info(f"文件连接已就绪: {file_path}")
        return True

    def fetch_data(self, query: Optional[str] = None) -> List[Dict[str, Any]]:
        """从数据源获取原始数据。

        Args:
            query: 查询条件（SQL 查询语句或文件路径）

        Returns:
            原始数据列表
        """
        if not self.is_connected():
            if not self.connect():
                logger.error("未连接到数据源")
                return []

        try:
            if self.config.connection_type == ConnectionType.DATABASE:
                return self._fetch_from_database(query)
            elif self.config.connection_type == ConnectionType.API:
                return self._fetch_from_api(query)
            elif self.config.connection_type == ConnectionType.FILE:
                return self._fetch_from_file()
            else:
                return []
        except Exception as e:
            logger.error(f"获取数据失败: {e}")
            return []

    def _fetch_from_database(self, query: Optional[str] = None) -> List[Dict[str, Any]]:
        """从数据库获取数据。

        Args:
            query: SQL 查询语句

        Returns:
            原始数据列表
        """
        if query is None:
            query = """
                SELECT
                    specimen_id,
                    specimen_type,
                    status,
                    collection_time,
                    process_time,
                    test_items,
                    test_result,
                    destroy_time,
                    destroy_reason,
                    related_project,
                    patient_id,
                    remarks
                FROM specimens
            """

        try:
            import sqlite3

            if isinstance(self._connection, sqlite3.Connection):
                cursor = self._connection.cursor()
                cursor.execute(query)
                columns = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                return [dict(zip(columns, row)) for row in rows]
            else:
                # 模拟连接，返回空数据
                logger.warning("使用模拟数据库连接，返回空数据")
                return []
        except Exception as e:
            logger.error(f"数据库查询失败: {e}")
            return []

    def _fetch_from_api(self, query: Optional[str] = None) -> List[Dict[str, Any]]:
        """从 API 获取数据。

        Args:
            query: API 端点路径

        Returns:
            原始数据列表
        """
        url = self.config.connection_params.get("url", "")
        endpoint = query or self.config.connection_params.get("endpoint", "/specimens")
        full_url = f"{url.rstrip('/')}{endpoint}"

        try:
            import urllib.error
            import urllib.request

            headers = self.config.connection_params.get("headers", {})
            api_key = self.config.connection_params.get("api_key")
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            request = urllib.request.Request(full_url, headers=headers)
            with urllib.request.urlopen(request, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
                if isinstance(data, list):
                    return data
                elif isinstance(data, dict) and "data" in data:
                    return data["data"]
                else:
                    return [data]
        except ImportError:
            logger.warning("urllib 模块不可用")
            return []
        except urllib.error.URLError as e:
            logger.error(f"API 请求失败: {e}")
            return []
        except Exception as e:
            logger.error(f"API 数据获取失败: {e}")
            return []

    def _fetch_from_file(self) -> List[Dict[str, Any]]:
        """从文件获取数据。

        Returns:
            原始数据列表
        """
        file_path = self._connection
        if not file_path:
            logger.error("未设置文件路径")
            return []

        path = Path(file_path)
        if not path.exists():
            logger.error(f"文件不存在: {file_path}")
            return []

        suffix = path.suffix.lower()

        try:
            if suffix == ".csv":
                return self._read_csv(path)
            elif suffix in (".xlsx", ".xls"):
                return self._read_excel(path)
            elif suffix == ".json":
                return self._read_json(path)
            else:
                logger.error(f"不支持的文件格式: {suffix}")
                return []
        except Exception as e:
            logger.error(f"文件读取失败: {e}")
            return []

    def _read_csv(self, path: Path) -> List[Dict[str, Any]]:
        """读取 CSV 文件。

        Args:
            path: 文件路径

        Returns:
            数据列表
        """
        # 尝试多种编码
        encodings = ["utf-8", "gbk", "gb2312", "utf-8-sig", "latin-1"]
        for encoding in encodings:
            try:
                df = pd.read_csv(path, encoding=encoding)
                return df.to_dict("records")
            except UnicodeDecodeError:
                continue
        # 最后尝试使用 errors='replace'
        df = pd.read_csv(path, encoding="utf-8", errors="replace")
        return df.to_dict("records")

    def _read_excel(self, path: Path) -> List[Dict[str, Any]]:
        """读取 Excel 文件。

        Args:
            path: 文件路径

        Returns:
            数据列表
        """
        df = pd.read_excel(path)
        return df.to_dict("records")

    def _read_json(self, path: Path) -> List[Dict[str, Any]]:
        """读取 JSON 文件。

        Args:
            path: 文件路径

        Returns:
            数据列表
        """
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and "specimens" in data:
                return data["specimens"]
            else:
                return [data]

    def convert_to_specimens(self, raw_data: List[Dict[str, Any]]) -> List[LISSpecimen]:
        """将原始数据转换为 LISSpecimen 对象列表。

        Args:
            raw_data: 原始数据列表

        Returns:
            LISSpecimen 对象列表
        """
        specimens = []
        for item in raw_data:
            try:
                specimen = self._convert_item(item)
                if specimen is not None:
                    specimens.append(specimen)
            except Exception as e:
                logger.warning(f"转换数据项失败: {item.get('specimen_id', 'unknown')}, 错误: {e}")

        logger.info(f"成功转换 {len(specimens)} 条 LIS 标本记录")
        return specimens

    def _convert_item(self, item: Dict[str, Any]) -> Optional[LISSpecimen]:
        """转换单条数据为 LISSpecimen 对象。

        Args:
            item: 单条原始数据

        Returns:
            LISSpecimen 对象，转换失败返回 None
        """
        specimen_id = item.get("specimen_id")
        if not specimen_id:
            logger.warning("标本编号为空，跳过")
            return None

        # 处理 pandas NaN 值
        import math

        if isinstance(specimen_id, float) and math.isnan(specimen_id):
            logger.warning("标本编号为 NaN，跳过")
            return None

        # 解析标本类型
        specimen_type = self._parse_specimen_type(item.get("specimen_type"))

        # 解析状态
        status = self._parse_status(item.get("status"))

        # 解析时间字段
        collection_time = self._parse_datetime(item.get("collection_time"))
        process_time = self._parse_datetime(item.get("process_time"))
        destroy_time = self._parse_datetime(item.get("destroy_time"))

        # 解析检验项目
        test_items = item.get("test_items")
        if isinstance(test_items, str):
            test_items = [t.strip() for t in test_items.split(",") if t.strip()]
        # 处理 NaN
        if isinstance(test_items, float) and math.isnan(test_items):
            test_items = None

        # 处理其他可能为 NaN 的字段
        def safe_str(value: Any) -> Optional[str]:
            if value is None:
                return None
            if isinstance(value, float) and math.isnan(value):
                return None
            return str(value) if value else None

        return LISSpecimen(
            specimen_id=str(specimen_id),
            specimen_type=specimen_type,
            status=status,
            collection_time=collection_time,
            process_time=process_time,
            related_project=safe_str(item.get("related_project")),
            patient_id=safe_str(item.get("patient_id")),
            remarks=safe_str(item.get("remarks")),
            test_items=test_items,
            test_result=safe_str(item.get("test_result")),
            destroy_time=destroy_time,
            destroy_reason=safe_str(item.get("destroy_reason")),
        )

    def _parse_specimen_type(self, value: Any) -> SpecimenType:
        """解析标本类型。

        Args:
            value: 原始值

        Returns:
            SpecimenType 枚举值
        """
        if isinstance(value, SpecimenType):
            return value

        if isinstance(value, str):
            type_map = {
                "blood": SpecimenType.BLOOD,
                "血液": SpecimenType.BLOOD,
                "urine": SpecimenType.URINE,
                "尿液": SpecimenType.URINE,
                "tissue": SpecimenType.TISSUE,
                "组织": SpecimenType.TISSUE,
                "serum": SpecimenType.SERUM,
                "血清": SpecimenType.SERUM,
                "plasma": SpecimenType.PLASMA,
                "血浆": SpecimenType.PLASMA,
                "dna": SpecimenType.DNA,
                "DNA": SpecimenType.DNA,
                "rna": SpecimenType.RNA,
                "RNA": SpecimenType.RNA,
            }
            return type_map.get(value.lower(), SpecimenType.OTHER)

        return SpecimenType.OTHER

    def _parse_status(self, value: Any) -> SpecimenStatus:
        """解析标本状态。

        Args:
            value: 原始值

        Returns:
            SpecimenStatus 枚举值
        """
        if isinstance(value, SpecimenStatus):
            return value

        if isinstance(value, str):
            status_map = {
                "collected": SpecimenStatus.COLLECTED,
                "已采集": SpecimenStatus.COLLECTED,
                "tested": SpecimenStatus.TESTED,
                "已检验": SpecimenStatus.TESTED,
                "destroyed": SpecimenStatus.DESTROYED,
                "已销毁": SpecimenStatus.DESTROYED,
            }
            return status_map.get(value.lower(), SpecimenStatus.COLLECTED)

        return SpecimenStatus.COLLECTED

    def _parse_datetime(self, value: Any) -> Optional[datetime]:
        """解析日期时间。

        Args:
            value: 原始值

        Returns:
            datetime 对象，解析失败返回 None
        """
        if value is None:
            return None

        if isinstance(value, datetime):
            return value

        if isinstance(value, str):
            # 尝试多种日期格式
            formats = [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%d",
                "%Y/%m/%d %H:%M:%S",
                "%Y/%m/%d",
            ]
            for fmt in formats:
                try:
                    return datetime.strptime(value, fmt)
                except ValueError:
                    continue

            # 尝试 pandas 解析
            try:
                return pd.to_datetime(value).to_pydatetime()
            except Exception:
                pass

        return None

    def collect(self, query: Optional[str] = None) -> List[LISSpecimen]:
        """执行完整的数据采集流程。

        Args:
            query: 查询条件

        Returns:
            LISSpecimen 对象列表
        """
        logger.info("开始 LIS 数据采集...")

        # 建立连接
        if not self.connect():
            logger.error("无法连接到 LIS 数据源")
            return []

        try:
            # 获取原始数据
            raw_data = self.fetch_data(query)
            logger.info(f"获取到 {len(raw_data)} 条原始记录")

            # 转换为标本对象
            specimens = self.convert_to_specimens(raw_data)

            return specimens
        finally:
            self.disconnect()

    def __enter__(self) -> "LISCollector":
        """上下文管理器入口。"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """上下文管理器出口。"""
        self.disconnect()
