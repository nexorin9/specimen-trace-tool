# -*- coding: utf-8 -*-
"""科研项目数据采集模块。

实现从科研项目管理系统采集项目数据的功能。
支持数据库、API、文件三种数据源。
"""

import csv
import json
import logging
import math
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import pandas as pd

from ..models import ConnectionType, DataSourceConfig, ProjectStatus, ResearchProject

logger = logging.getLogger(__name__)


class ProjectCollector:
    """科研项目数据采集器。

    从科研项目管理系统采集项目数据，支持数据库、API、文件三种数据源。

    Attributes:
        config: 数据源配置
        _connection: 数据库连接或文件句柄
    """

    def __init__(self, config: DataSourceConfig) -> None:
        """初始化科研项目采集器。

        Args:
            config: 数据源配置

        Raises:
            ValueError: 配置无效时抛出
        """
        system_name = config.system_name.upper()
        if system_name not in ("PROJECT", "PROJECTS", "RESEARCH", "科研"):
            raise ValueError(f"数据源名称应为 PROJECT/RESEARCH，当前为: {config.system_name}")
        self.config = config
        self._connection = None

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

    def is_connected(self) -> bool:
        """检查是否已连接。

        Returns:
            已连接返回 True，否则返回 False
        """
        return self._connection is not None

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
                    project_id,
                    project_name,
                    project_status,
                    principal_investigator,
                    department,
                    start_date,
                    end_date,
                    ethics_approval_id,
                    specimen_list,
                    specimen_count,
                    created_time,
                    updated_time,
                    remarks
                FROM projects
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
        endpoint = query or self.config.connection_params.get("endpoint", "/projects")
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
            elif isinstance(data, dict) and "projects" in data:
                return data["projects"]
            else:
                return [data]

    def convert_to_projects(self, raw_data: List[Dict[str, Any]]) -> List[ResearchProject]:
        """将原始数据转换为 ResearchProject 对象列表。

        Args:
            raw_data: 原始数据列表

        Returns:
            ResearchProject 对象列表
        """
        projects = []
        for item in raw_data:
            try:
                project = self._convert_item(item)
                if project is not None:
                    projects.append(project)
            except Exception as e:
                logger.warning(f"转换数据项失败: {item.get('project_id', 'unknown')}, 错误: {e}")

        logger.info(f"成功转换 {len(projects)} 条科研项目记录")
        return projects

    def _convert_item(self, item: Dict[str, Any]) -> Optional[ResearchProject]:
        """转换单条数据为 ResearchProject 对象。

        Args:
            item: 单条原始数据

        Returns:
            ResearchProject 对象，转换失败返回 None
        """
        project_id = item.get("project_id")
        if not project_id:
            logger.warning("项目编号为空，跳过")
            return None

        # 处理 pandas NaN 值
        if isinstance(project_id, float) and math.isnan(project_id):
            logger.warning("项目编号为 NaN，跳过")
            return None

        project_name = item.get("project_name")
        if not project_name or (isinstance(project_name, float) and math.isnan(project_name)):
            logger.warning(f"项目名称为空，跳过: {project_id}")
            return None

        # 解析项目状态
        project_status = self._parse_status(item.get("project_status"))

        # 解析时间字段
        start_date = self._parse_datetime(item.get("start_date"))
        end_date = self._parse_datetime(item.get("end_date"))
        created_time = self._parse_datetime(item.get("created_time"))
        updated_time = self._parse_datetime(item.get("updated_time"))

        # 解析标本列表
        specimen_list = self._parse_specimen_list(item.get("specimen_list"))

        # 处理其他可能为 NaN 的字段
        def safe_str(value: Any) -> Optional[str]:
            if value is None:
                return None
            if isinstance(value, float) and math.isnan(value):
                return None
            return str(value) if value else None

        def safe_int(value: Any) -> int:
            if value is None:
                return 0
            if isinstance(value, float) and math.isnan(value):
                return 0
            try:
                return int(value)
            except (ValueError, TypeError):
                return 0

        return ResearchProject(
            project_id=str(project_id),
            project_name=str(project_name),
            project_status=project_status,
            principal_investigator=safe_str(item.get("principal_investigator")),
            department=safe_str(item.get("department")),
            start_date=start_date,
            end_date=end_date,
            ethics_approval_id=safe_str(item.get("ethics_approval_id")),
            specimen_list=specimen_list,
            specimen_count=safe_int(item.get("specimen_count")) or len(specimen_list),
            created_time=created_time,
            updated_time=updated_time,
            remarks=safe_str(item.get("remarks")),
        )

    def _parse_status(self, value: Any) -> ProjectStatus:
        """解析项目状态。

        Args:
            value: 原始值

        Returns:
            ProjectStatus 枚举值
        """
        if isinstance(value, ProjectStatus):
            return value

        if isinstance(value, str):
            status_map = {
                "pending": ProjectStatus.PENDING,
                "待审批": ProjectStatus.PENDING,
                "approved": ProjectStatus.APPROVED,
                "已批准": ProjectStatus.APPROVED,
                "ongoing": ProjectStatus.ONGOING,
                "进行中": ProjectStatus.ONGOING,
                "completed": ProjectStatus.COMPLETED,
                "已完成": ProjectStatus.COMPLETED,
                "terminated": ProjectStatus.TERMINATED,
                "已终止": ProjectStatus.TERMINATED,
                "suspended": ProjectStatus.SUSPENDED,
                "已暂停": ProjectStatus.SUSPENDED,
            }
            return status_map.get(value.lower(), ProjectStatus.PENDING)

        return ProjectStatus.PENDING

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

    def _parse_specimen_list(self, value: Any) -> List[str]:
        """解析标本列表。

        Args:
            value: 原始值

        Returns:
            标本编号列表
        """
        if value is None:
            return []

        # 处理 NaN
        if isinstance(value, float) and math.isnan(value):
            return []

        # 已经是列表
        if isinstance(value, list):
            return [str(s) for s in value if s and not (isinstance(s, float) and math.isnan(s))]

        # 字符串，按逗号分隔
        if isinstance(value, str):
            return [s.strip() for s in value.split(",") if s.strip()]

        return []

    def collect(self, query: Optional[str] = None) -> List[ResearchProject]:
        """执行完整的数据采集流程。

        Args:
            query: 查询条件

        Returns:
            ResearchProject 对象列表
        """
        logger.info("开始科研项目数据采集...")

        # 建立连接
        if not self.connect():
            logger.error("无法连接到科研项目数据源")
            return []

        try:
            # 获取原始数据
            raw_data = self.fetch_data(query)
            logger.info(f"获取到 {len(raw_data)} 条原始记录")

            # 转换为项目对象
            projects = self.convert_to_projects(raw_data)

            return projects
        finally:
            self.disconnect()

    def __enter__(self) -> "ProjectCollector":
        """上下文管理器入口。"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """上下文管理器出口。"""
        self.disconnect()
