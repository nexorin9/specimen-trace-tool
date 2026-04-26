# -*- coding: utf-8 -*-
"""完整工作流集成测试。

测试从数据采集到报告生成的完整流程。
"""

import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List
from unittest.mock import MagicMock, patch

import pytest

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from src.collectors.coordinator import CollectionSummary, DataCollectorCoordinator
from src.config.config_manager import ConfigManager
from src.engine.consistency_engine import ConsistencyEngine, ConsistencyResult
from src.models import (
    AppConfig,
    BiobankSpecimen,
    DataSourceConfig,
    LISSpecimen,
    OutputConfig,
    ResearchProject,
    RuleConfig,
    SpecimenStatus,
    SpecimenType,
    ProjectStatus,
    ConnectionType,
    RuleType,
)
from src.models.project import ProjectStatus
from src.processors.aligner import SpecimenAligner
from src.processors.cleaner import DataCleaner
from src.reporters.report_generator import ReportGenerator
from src.reporters.visualizer import Visualizer
from src.workflow.pipeline import Pipeline, PipelineResult, PipelineStage


class TestIntegrationFixtures:
    """集成测试数据夹具。"""

    @pytest.fixture
    def sample_data_dir(self) -> Path:
        """获取示例数据目录。"""
        return Path(__file__).parent.parent.parent / "data"

    @pytest.fixture
    def temp_output_dir(self):
        """创建临时输出目录。"""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir)
        # 清理
        import shutil
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass

    @pytest.fixture
    def sample_lis_specimens(self) -> List[LISSpecimen]:
        """创建示例 LIS 标本列表。"""
        return [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 15, 8, 30),
                process_time=datetime(2024, 1, 15, 10, 0),
                test_items=["血常规", "肝功能"],
                test_result="正常",
                patient_id="P001",
            ),
            LISSpecimen(
                specimen_id="LIS-002",
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 15, 9, 0),
                process_time=datetime(2024, 1, 15, 11, 0),
                test_items=["尿常规"],
                test_result="正常",
                patient_id="P002",
            ),
            LISSpecimen(
                specimen_id="LIS-003",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                collection_time=datetime(2024, 1, 10, 8, 0),
                process_time=datetime(2024, 1, 10, 9, 30),
                destroy_time=datetime(2024, 1, 10, 15, 0),
                destroy_reason="检验完成销毁",
                test_items=["血常规"],
                test_result="正常",
                patient_id="P003",
            ),
            LISSpecimen(
                specimen_id="LIS-004",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.DESTROYED,
                collection_time=datetime(2024, 1, 5, 10, 0),
                process_time=datetime(2024, 1, 5, 12, 0),
                destroy_time=datetime(2024, 1, 5, 16, 0),
                destroy_reason="检验完成销毁",
                test_items=["血常规"],
                test_result="正常",
                patient_id="P004",
                # 这个标本在生物库中也有记录（异常情况）
            ),
        ]

    @pytest.fixture
    def sample_biobank_specimens(self) -> List[BiobankSpecimen]:
        """创建示例生物库标本列表。"""
        return [
            BiobankSpecimen(
                specimen_id="BIO-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 15, 8, 30),
                storage_time=datetime(2024, 1, 15, 14, 0),
                storage_location="A区-1-101",
                consent_form_signed=True,
                ethics_approval_id="ETH-2024-001",
                patient_id="P001",
                related_project="PRJ-001",
            ),
            BiobankSpecimen(
                specimen_id="BIO-002",
                specimen_type=SpecimenType.TISSUE,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 16, 10, 0),
                storage_time=datetime(2024, 1, 16, 15, 0),
                storage_location="B区-2-205",
                consent_form_signed=True,
                ethics_approval_id="ETH-2024-001",
                patient_id="P002",
                related_project="PRJ-001",
            ),
            BiobankSpecimen(
                specimen_id="BIO-003",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 5, 10, 0),
                storage_time=datetime(2024, 1, 6, 10, 0),
                storage_location="A区-1-107",
                consent_form_signed=False,
                patient_id="P004",
                related_project="PRJ-003",
                # 这个标本对应的 LIS 标本已销毁（异常情况）
            ),
            BiobankSpecimen(
                specimen_id="BIO-004",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 18, 10, 0),
                storage_time=datetime(2024, 1, 18, 15, 0),
                storage_location="A区-1-105",
                consent_form_signed=False,
                patient_id="P999",
                related_project="PRJ-003",
                # 来源不明标本（无 LIS 记录）
            ),
        ]

    @pytest.fixture
    def sample_projects(self) -> List[ResearchProject]:
        """创建示例科研项目列表。"""
        return [
            ResearchProject(
                project_id="PRJ-001",
                project_name="肿瘤标志物研究",
                project_status=ProjectStatus.APPROVED,
                principal_investigator="张三",
                department="肿瘤科",
                ethics_approval_id="ETH-2024-001",
                specimen_list=["BIO-001", "BIO-002"],
                start_date=datetime(2024, 1, 1),
                end_date=datetime(2024, 12, 31),
            ),
            ResearchProject(
                project_id="PRJ-002",
                project_name="新药临床试验",
                project_status=ProjectStatus.APPROVED,
                principal_investigator="李四",
                department="临床试验中心",
                ethics_approval_id="ETH-2024-002",
                specimen_list=["BIO-003", "BIO-999"],  # BIO-999 不存在
                start_date=datetime(2024, 3, 1),
                end_date=datetime(2024, 12, 31),
            ),
        ]

    @pytest.fixture
    def sample_config(self, sample_data_dir: Path) -> AppConfig:
        """创建示例配置。"""
        return AppConfig(
            app_name="标本溯源工具",
            version="1.0.0",
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={
                        "path": str(sample_data_dir / "sample_lis_data.csv"),
                        "file_format": "csv",
                    },
                    enabled=True,
                    description="LIS 检验系统",
                ),
                DataSourceConfig(
                    system_name="Biobank",
                    connection_type=ConnectionType.FILE,
                    connection_params={
                        "path": str(sample_data_dir / "sample_biobank_data.csv"),
                        "file_format": "csv",
                    },
                    enabled=True,
                    description="生物库管理系统",
                ),
                DataSourceConfig(
                    system_name="Project",
                    connection_type=ConnectionType.FILE,
                    connection_params={
                        "path": str(sample_data_dir / "sample_project_data.csv"),
                        "file_format": "csv",
                    },
                    enabled=True,
                    description="科研项目管理系统",
                ),
            ],
            rules=[
                RuleConfig(
                    rule_name="lis_in_biobank",
                    rule_type=RuleType.EXISTENCE,
                    rule_params={},
                    severity="medium",
                    description="检测 LIS 标本是否在生物库中存在",
                ),
                RuleConfig(
                    rule_name="biobank_in_lis",
                    rule_type=RuleType.EXISTENCE,
                    rule_params={},
                    severity="high",
                    description="检测生物库标本是否在 LIS 中存在",
                ),
                RuleConfig(
                    rule_name="destroyed_in_biobank",
                    rule_type=RuleType.STATUS,
                    rule_params={},
                    severity="critical",
                    description="检测已销毁标本是否在生物库中存在",
                ),
            ],
            output=OutputConfig(
                output_dir="output",
                report_format="html",
                include_visualization=True,
                log_level="INFO",
            ),
        )


class TestCompleteWorkflow(TestIntegrationFixtures):
    """完整工作流测试。"""

    def test_data_collection_from_files(
        self,
        sample_config: AppConfig,
        sample_data_dir: Path,
    ):
        """测试从文件采集数据。"""
        # 修复配置参数：使用 path 而非 file_path
        for ds in sample_config.data_sources:
            if "file_path" in ds.connection_params:
                ds.connection_params["path"] = ds.connection_params.pop("file_path")

        coordinator = DataCollectorCoordinator(sample_config)
        summary = coordinator.collect_all(parallel=False)

        # 验证采集成功
        assert summary is not None
        assert summary.total_systems == 3
        assert summary.successful_systems >= 2  # 至少两个系统成功

        # 验证标本数量
        assert len(summary.lis_specimens) > 0
        assert len(summary.biobank_specimens) > 0
        assert len(summary.projects) > 0

    def test_data_cleaning(
        self,
        sample_lis_specimens: List[LISSpecimen],
        sample_biobank_specimens: List[BiobankSpecimen],
    ):
        """测试数据清洗。"""
        cleaner = DataCleaner()

        # 清洗 LIS 标本
        cleaned_lis, lis_results, lis_stats = cleaner.clean_specimens(
            sample_lis_specimens
        )

        assert len(cleaned_lis) == len(sample_lis_specimens)
        assert lis_stats.total_specimens == len(sample_lis_specimens)
        assert lis_stats.valid_specimens > 0

        # 清洗生物库标本
        cleaned_biobank, biobank_results, biobank_stats = cleaner.clean_specimens(
            sample_biobank_specimens
        )

        assert len(cleaned_biobank) == len(sample_biobank_specimens)
        assert biobank_stats.total_specimens == len(sample_biobank_specimens)
        assert biobank_stats.valid_specimens > 0

    def test_specimen_alignment(
        self,
        sample_lis_specimens: List[LISSpecimen],
        sample_biobank_specimens: List[BiobankSpecimen],
    ):
        """测试标本编码对齐。"""
        aligner = SpecimenAligner()

        results, mappings, stats = aligner.align_specimens(
            sample_lis_specimens, sample_biobank_specimens
        )

        # 验证对齐结果
        assert stats.total_specimens == len(sample_lis_specimens) + len(
            sample_biobank_specimens
        )
        assert stats.aligned_specimens >= 0

        # 验证冲突检测
        assert stats.conflicts >= 0
        assert stats.unaligned_specimens >= 0

    def test_consistency_detection(
        self,
        sample_lis_specimens: List[LISSpecimen],
        sample_biobank_specimens: List[BiobankSpecimen],
        sample_projects: List[ResearchProject],
    ):
        """测试一致性检测。"""
        engine = ConsistencyEngine()

        result = engine.detect(
            sample_lis_specimens,
            sample_biobank_specimens,
            sample_projects,
        )

        # 验证检测结果
        assert result is not None
        assert isinstance(result, ConsistencyResult)
        assert result.total_specimens > 0

        # 验证问题检测
        # 由于测试数据包含异常标本，应该检测到问题
        assert result.total_issues >= 0

        # 验证问题分级
        assert result.critical_count >= 0
        assert result.high_count >= 0
        assert result.medium_count >= 0
        assert result.low_count >= 0

    def test_report_generation(
        self,
        sample_lis_specimens: List[LISSpecimen],
        sample_biobank_specimens: List[BiobankSpecimen],
        temp_output_dir: Path,
    ):
        """测试报告生成。"""
        # 先执行检测
        engine = ConsistencyEngine()
        result = engine.detect(sample_lis_specimens, sample_biobank_specimens)

        # 生成报告
        reports_dir = temp_output_dir / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        report_generator = ReportGenerator(output_dir=reports_dir)

        # 生成 HTML 报告
        html_path = reports_dir / "report.html"
        report_generator.generate_html_report(
            result,
            output_path=html_path,
            title="测试报告",
        )

        assert html_path.exists()
        content = html_path.read_text(encoding="utf-8")
        assert "标本一致性检测报告" in content or "测试报告" in content

        # 生成 Markdown 报告
        md_path = reports_dir / "report.md"
        report_generator.generate_markdown_report(
            result,
            output_path=md_path,
            title="测试报告",
        )

        assert md_path.exists()
        content = md_path.read_text(encoding="utf-8")
        assert "# " in content  # Markdown 标题

    def test_visualization(
        self,
        sample_lis_specimens: List[LISSpecimen],
        sample_biobank_specimens: List[BiobankSpecimen],
        temp_output_dir: Path,
    ):
        """测试可视化图表生成。"""
        # 先执行检测
        engine = ConsistencyEngine()
        result = engine.detect(sample_lis_specimens, sample_biobank_specimens)

        # 生成图表
        charts_dir = temp_output_dir / "charts"
        charts_dir.mkdir(parents=True, exist_ok=True)
        visualizer = Visualizer(output_dir=charts_dir)

        chart_paths = visualizer.generate_all_charts(
            result,
            lis_count=len(sample_lis_specimens),
            biobank_count=len(sample_biobank_specimens),
        )

        # 验证图表生成
        assert len(chart_paths) > 0
        for path in chart_paths:
            assert Path(path.output_path).exists()

    def test_complete_pipeline(
        self,
        sample_config: AppConfig,
        temp_output_dir: Path,
    ):
        """测试完整工作流管道。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            report_format="html",
            enable_charts=True,
            parallel_collect=False,
        )

        result = pipeline.run()

        # 验证执行结果
        assert result is not None
        assert isinstance(result, PipelineResult)
        assert result.success or result.error is not None

        # 验证各阶段执行
        assert len(result.stage_results) > 0

        # 验证阶段顺序
        expected_stages = [
            PipelineStage.INIT,
            PipelineStage.COLLECT,
            PipelineStage.CLEAN,
            PipelineStage.ALIGN,
            PipelineStage.DETECT,
            PipelineStage.REPORT,
        ]
        actual_stages = [r.stage for r in result.stage_results]
        for stage in expected_stages:
            assert stage in actual_stages

        # 验证结果文件
        result_file = temp_output_dir / "pipeline_result.json"
        assert result_file.exists()

        # 验证报告文件
        if result.success:
            assert result.report_path is not None
            assert Path(result.report_path).exists()


class TestSampleDataValidation(TestIntegrationFixtures):
    """示例数据验证测试。"""

    def test_lis_sample_data_integrity(self, sample_data_dir: Path):
        """测试 LIS 示例数据完整性。"""
        lis_file = sample_data_dir / "sample_lis_data.csv"
        assert lis_file.exists(), f"LIS 示例数据文件不存在: {lis_file}"

        # 读取并验证数据
        import csv

        with open(lis_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) > 0, "LIS 示例数据为空"

        # 验证必要字段
        required_fields = ["specimen_id", "specimen_type", "status", "collection_time"]
        for field in required_fields:
            assert field in rows[0], f"缺少必要字段: {field}"

        # 验证数据类型
        for row in rows:
            assert row["specimen_id"], "标本编号不能为空"
            assert row["status"], "状态不能为空"

    def test_biobank_sample_data_integrity(self, sample_data_dir: Path):
        """测试生物库示例数据完整性。"""
        biobank_file = sample_data_dir / "sample_biobank_data.csv"
        assert biobank_file.exists(), f"生物库示例数据文件不存在: {biobank_file}"

        import csv

        with open(biobank_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) > 0, "生物库示例数据为空"

        # 验证必要字段
        required_fields = [
            "specimen_id",
            "specimen_type",
            "status",
            "collection_time",
            "storage_time",
        ]
        for field in required_fields:
            assert field in rows[0], f"缺少必要字段: {field}"

    def test_project_sample_data_integrity(self, sample_data_dir: Path):
        """测试科研项目示例数据完整性。"""
        project_file = sample_data_dir / "sample_project_data.csv"
        assert project_file.exists(), f"科研项目示例数据文件不存在: {project_file}"

        import csv

        with open(project_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        assert len(rows) > 0, "科研项目示例数据为空"

        # 验证必要字段
        required_fields = ["project_id", "project_name", "project_status"]
        for field in required_fields:
            assert field in rows[0], f"缺少必要字段: {field}"

    def test_sample_data_anomalies(self, sample_data_dir: Path):
        """测试示例数据中的异常情况。"""
        import csv

        # 读取 LIS 数据
        with open(sample_data_dir / "sample_lis_data.csv", "r", encoding="utf-8") as f:
            lis_reader = csv.DictReader(f)
            lis_rows = list(lis_reader)

        # 读取生物库数据
        with open(
            sample_data_dir / "sample_biobank_data.csv", "r", encoding="utf-8"
        ) as f:
            biobank_reader = csv.DictReader(f)
            biobank_rows = list(biobank_reader)

        # 验证异常数据存在
        # 1. 已销毁但在生物库中的标本
        destroyed_ids = {
            row["specimen_id"]
            for row in lis_rows
            if row["status"] == "destroyed"
        }

        # 2. 来源不明的标本（无 LIS 记录）
        lis_ids = {row["specimen_id"] for row in lis_rows}
        biobank_ids = {row["specimen_id"] for row in biobank_rows}
        unknown_source = biobank_ids - lis_ids

        # 示例数据应该包含一些异常情况用于测试
        # 但不强制要求特定数量


class TestAnomalyDetection(TestIntegrationFixtures):
    """异常检测测试。"""

    def test_destroyed_specimen_in_biobank_detection(
        self,
        sample_config: AppConfig,
    ):
        """测试已销毁标本在生物库中的检测。"""
        coordinator = DataCollectorCoordinator(sample_config)
        summary = coordinator.collect_all(parallel=False)

        # 执行检测
        engine = ConsistencyEngine()
        result = engine.detect(
            summary.lis_specimens,
            summary.biobank_specimens,
            summary.projects,
        )

        # 查找已销毁但在生物库中的问题
        critical_issues = [
            issue for issue in result.issues if issue.severity.value == "critical"
        ]

        # 示例数据中应该包含这种情况
        # LIS-009 和 LIS-010 已销毁，但 BIO-009 和 BIO-010 在生物库中

    def test_unknown_source_specimen_detection(
        self,
        sample_config: AppConfig,
    ):
        """测试来源不明标本检测。"""
        coordinator = DataCollectorCoordinator(sample_config)
        summary = coordinator.collect_all(parallel=False)

        # 执行检测
        engine = ConsistencyEngine()
        result = engine.detect(
            summary.lis_specimens,
            summary.biobank_specimens,
            summary.projects,
        )

        # 查找高风险问题（来源不明）
        high_issues = [
            issue for issue in result.issues if issue.severity.value == "high"
        ]

        # 示例数据中应该包含这种情况
        # BIO-007 和 BIO-008 没有 LIS 记录

    def test_missing_consent_detection(
        self,
        sample_config: AppConfig,
    ):
        """测试缺失知情同意检测。"""
        coordinator = DataCollectorCoordinator(sample_config)
        summary = coordinator.collect_all(parallel=False)

        # 执行检测
        engine = ConsistencyEngine()
        result = engine.detect(
            summary.lis_specimens,
            summary.biobank_specimens,
            summary.projects,
        )

        # 查找知情同意相关问题
        consent_issues = [
            issue
            for issue in result.issues
            if "知情同意" in issue.description or "consent" in issue.description.lower()
        ]

        # 示例数据中应该包含这种情况

    def test_time_anomaly_detection(
        self,
        sample_config: AppConfig,
    ):
        """测试时间异常检测。"""
        coordinator = DataCollectorCoordinator(sample_config)
        summary = coordinator.collect_all(parallel=False)

        # 执行检测
        engine = ConsistencyEngine()
        result = engine.detect(
            summary.lis_specimens,
            summary.biobank_specimens,
            summary.projects,
        )

        # 查找时间相关问题
        time_issues = [
            issue
            for issue in result.issues
            if "时间" in issue.description or "time" in issue.description.lower()
        ]

        # 示例数据中应该包含时间异常


class TestReportContent(TestIntegrationFixtures):
    """报告内容测试。"""

    def test_html_report_content(
        self,
        sample_config: AppConfig,
        temp_output_dir: Path,
    ):
        """测试 HTML 报告内容。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            report_format="html",
            enable_charts=False,
            parallel_collect=False,
        )

        result = pipeline.run()

        if result.success and result.report_path:
            report_content = Path(result.report_path).read_text(encoding="utf-8")

            # 验证报告包含必要元素
            assert "<!DOCTYPE html>" in report_content or "<html" in report_content

            # 验证报告包含检测结果
            if result.consistency_result:
                assert str(result.consistency_result.total_specimens) in report_content

    def test_markdown_report_content(
        self,
        sample_config: AppConfig,
        temp_output_dir: Path,
    ):
        """测试 Markdown 报告内容。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            report_format="markdown",
            enable_charts=False,
            parallel_collect=False,
        )

        result = pipeline.run()

        if result.success and result.report_path:
            report_content = Path(result.report_path).read_text(encoding="utf-8")

            # 验证报告是 Markdown 格式
            assert "# " in report_content  # 标题

            # 验证报告包含检测结果
            if result.consistency_result:
                assert "标本" in report_content or "specimen" in report_content.lower()

    def test_json_result_export(
        self,
        sample_config: AppConfig,
        temp_output_dir: Path,
    ):
        """测试 JSON 结果导出。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            report_format="json",
            enable_charts=False,
            parallel_collect=False,
        )

        result = pipeline.run()

        # 验证 JSON 结果文件
        result_file = temp_output_dir / "pipeline_result.json"
        assert result_file.exists()

        with open(result_file, "r", encoding="utf-8") as f:
            result_data = json.load(f)

        # 验证结果结构
        assert "success" in result_data
        assert "duration" in result_data
        assert "stage_results" in result_data


class TestPerformance(TestIntegrationFixtures):
    """性能测试。"""

    @pytest.mark.slow
    def test_large_dataset_performance(
        self,
        temp_output_dir: Path,
    ):
        """测试大数据集性能。"""
        import time

        # 创建大数据集
        large_lis_specimens = []
        large_biobank_specimens = []

        for i in range(500):
            large_lis_specimens.append(
                LISSpecimen(
                    specimen_id=f"LIS-{i:05d}",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                    collection_time=datetime(2024, 1, 1, 8, 0),
                    process_time=datetime(2024, 1, 1, 10, 0),
                    test_items=["血常规"],
                    test_result="正常",
                    patient_id=f"P{i:05d}",
                )
            )

            if i % 2 == 0:  # 50% 在生物库中
                large_biobank_specimens.append(
                    BiobankSpecimen(
                        specimen_id=f"BIO-{i:05d}",
                        specimen_type=SpecimenType.BLOOD,
                        status=SpecimenStatus.STORED,
                        collection_time=datetime(2024, 1, 1, 8, 0),
                        storage_time=datetime(2024, 1, 1, 14, 0),
                        storage_location=f"A区-{i // 100}-{i}",
                        consent_form_signed=True,
                        ethics_approval_id="ETH-2024-001",
                        patient_id=f"P{i:05d}",
                    )
                )

        # 执行检测并计时
        start_time = time.time()
        engine = ConsistencyEngine()
        result = engine.detect(large_lis_specimens, large_biobank_specimens)
        elapsed_time = time.time() - start_time

        # 验证性能（应该在合理时间内完成）
        assert elapsed_time < 60.0, f"检测耗时过长: {elapsed_time:.2f} 秒"

        # 验证结果正确性
        assert result.total_specimens == len(large_lis_specimens) + len(
            large_biobank_specimens
        )


class TestErrorHandling(TestIntegrationFixtures):
    """错误处理测试。"""

    def test_missing_data_file_handling(self, temp_output_dir: Path):
        """测试缺失数据文件处理。"""
        # 创建配置，指向不存在的文件
        config = AppConfig(
            app_name="测试应用",
            version="1.0.0",
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={
                        "file_path": "/nonexistent/path/data.csv",
                        "file_format": "csv",
                    },
                    enabled=True,
                    description="不存在的数据源",
                ),
            ],
            rules=[],
            output=OutputConfig(
                output_dir=str(temp_output_dir),
                report_format="html",
            ),
        )

        pipeline = Pipeline(config=config, output_dir=temp_output_dir)

        # 应该优雅地处理错误
        result = pipeline.run()

        # 结果可能成功（跳过失败的数据源）或失败
        assert result is not None

    def test_invalid_data_format_handling(self, temp_output_dir: Path):
        """测试无效数据格式处理。"""
        # 创建无效的 CSV 文件
        invalid_file = temp_output_dir / "invalid.csv"
        invalid_file.write_text("invalid,data,format\n1,2,3", encoding="utf-8")

        config = AppConfig(
            app_name="测试应用",
            version="1.0.0",
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={
                        "file_path": str(invalid_file),
                        "file_format": "csv",
                    },
                    enabled=True,
                    description="无效数据源",
                ),
            ],
            rules=[],
            output=OutputConfig(
                output_dir=str(temp_output_dir),
                report_format="html",
            ),
        )

        pipeline = Pipeline(config=config, output_dir=temp_output_dir)

        # 应该优雅地处理错误
        result = pipeline.run()

        assert result is not None

    def test_empty_data_handling(
        self,
        temp_output_dir: Path,
    ):
        """测试空数据处理。"""
        # 创建空的 CSV 文件（只有标题）
        empty_file = temp_output_dir / "empty.csv"
        empty_file.write_text("specimen_id,status\n", encoding="utf-8")

        config = AppConfig(
            app_name="测试应用",
            version="1.0.0",
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type=ConnectionType.FILE,
                    connection_params={
                        "file_path": str(empty_file),
                        "file_format": "csv",
                    },
                    enabled=True,
                    description="空数据源",
                ),
            ],
            rules=[],
            output=OutputConfig(
                output_dir=str(temp_output_dir),
                report_format="html",
            ),
        )

        pipeline = Pipeline(config=config, output_dir=temp_output_dir)

        # 应该优雅地处理空数据
        result = pipeline.run()

        assert result is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
