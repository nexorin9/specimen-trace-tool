# -*- coding: utf-8 -*-
"""工作流管道测试模块。"""

import gc
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.models import (
    AppConfig,
    BiobankSpecimen,
    DataSourceConfig,
    LISSpecimen,
    OutputConfig,
    ResearchProject,
    SpecimenStatus,
    SpecimenType,
)
from src.workflow import Pipeline, PipelineResult, PipelineStage
from src.workflow.pipeline import StageResult


class TestPipelineStage:
    """PipelineStage 枚举测试。"""

    def test_stage_values(self):
        """测试阶段枚举值。"""
        assert PipelineStage.INIT.value == "init"
        assert PipelineStage.COLLECT.value == "collect"
        assert PipelineStage.CLEAN.value == "clean"
        assert PipelineStage.ALIGN.value == "align"
        assert PipelineStage.DETECT.value == "detect"
        assert PipelineStage.REPORT.value == "report"
        assert PipelineStage.COMPLETE.value == "complete"
        assert PipelineStage.ERROR.value == "error"

    def test_all_stages(self):
        """测试所有阶段。"""
        stages = list(PipelineStage)
        assert len(stages) == 8


class TestStageResult:
    """StageResult 测试。"""

    def test_init(self):
        """测试初始化。"""
        result = StageResult(stage=PipelineStage.INIT)
        assert result.stage == PipelineStage.INIT
        assert result.success is False
        assert result.message == ""
        assert result.error is None

    def test_to_dict(self):
        """测试转换为字典。"""
        result = StageResult(
            stage=PipelineStage.COLLECT,
            success=True,
            message="采集完成",
            duration=1.5,
        )
        data = result.to_dict()
        assert data["stage"] == "collect"
        assert data["success"] is True
        assert data["message"] == "采集完成"
        assert data["duration"] == 1.5


class TestPipelineResult:
    """PipelineResult 测试。"""

    def test_init(self):
        """测试初始化。"""
        result = PipelineResult()
        assert result.success is False
        assert result.current_stage == PipelineStage.INIT
        assert len(result.stage_results) == 0

    def test_to_dict(self):
        """测试转换为字典。"""
        result = PipelineResult(
            success=True,
            current_stage=PipelineStage.COMPLETE,
            duration=10.5,
        )
        data = result.to_dict()
        assert data["success"] is True
        assert data["current_stage"] == "complete"
        assert data["duration"] == 10.5

    def test_get_summary(self):
        """测试获取摘要。"""
        result = PipelineResult(
            success=True,
            duration=10.5,
        )
        result.stage_results.append(
            StageResult(
                stage=PipelineStage.INIT,
                success=True,
                duration=0.5,
            )
        )
        result.stage_results.append(
            StageResult(
                stage=PipelineStage.COLLECT,
                success=True,
                duration=2.0,
            )
        )

        summary = result.get_summary()
        assert "成功" in summary
        assert "10.5" in summary


class TestPipeline:
    """Pipeline 测试。"""

    @pytest.fixture
    def sample_config(self):
        """创建示例配置。"""
        return AppConfig(
            app_name="test",
            version="1.0.0",
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type="file",
                    connection_params={
                        "file_path": "data/sample_lis_data.csv",
                        "file_type": "csv",
                    },
                    enabled=True,
                ),
                DataSourceConfig(
                    system_name="Biobank",
                    connection_type="file",
                    connection_params={
                        "file_path": "data/sample_biobank_data.csv",
                        "file_type": "csv",
                    },
                    enabled=True,
                ),
            ],
            output=OutputConfig(
                output_dir="output",
                report_format="html",
            ),
        )

    @pytest.fixture
    def sample_lis_specimens(self):
        """创建示例 LIS 标本。"""
        return [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                process_time=datetime(2024, 1, 1, 12, 0),
            ),
            LISSpecimen(
                specimen_id="LIS-002",
                specimen_type=SpecimenType.SERUM,
                status=SpecimenStatus.DESTROYED,
                collection_time=datetime(2024, 1, 2, 10, 0),
                process_time=datetime(2024, 1, 2, 12, 0),
                destroy_time=datetime(2024, 1, 3, 10, 0),
            ),
        ]

    @pytest.fixture
    def sample_biobank_specimens(self):
        """创建示例生物库标本。"""
        return [
            BiobankSpecimen(
                specimen_id="BIO-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                storage_time=datetime(2024, 1, 1, 14, 0),
                consent_form_signed=True,
            ),
            BiobankSpecimen(
                specimen_id="BIO-003",
                specimen_type=SpecimenType.TISSUE,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 3, 10, 0),
                storage_time=datetime(2024, 1, 3, 14, 0),
                consent_form_signed=False,
            ),
        ]

    @pytest.fixture
    def temp_output_dir(self):
        """创建临时输出目录。"""
        tmpdir = tempfile.mkdtemp()
        yield tmpdir
        # 清理：强制垃圾回收以释放文件句柄
        gc.collect()
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass

    def test_init_with_config(self, sample_config, temp_output_dir):
        """测试使用配置初始化。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
        )
        assert pipeline.config == sample_config
        assert pipeline.output_dir == Path(temp_output_dir)

    def test_init_without_config(self, temp_output_dir):
        """测试无配置初始化（使用默认配置）。"""
        pipeline = Pipeline(output_dir=temp_output_dir)
        assert pipeline.config is not None
        # 默认配置由 ConfigManager.create_default() 创建

    def test_get_stage_info(self, sample_config, temp_output_dir):
        """测试获取阶段信息。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
        )
        info = pipeline.get_stage_info()
        assert "stages" in info
        assert "total_stages" in info
        assert info["total_stages"] == 8

    def test_run_init_stage(self, sample_config, temp_output_dir):
        """测试初始化阶段。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
        )
        result = pipeline._run_init_stage()
        assert result.stage == PipelineStage.INIT
        assert result.success is True

    def test_run_init_stage_no_data_sources(self, temp_output_dir):
        """测试初始化阶段无数据源。"""
        config = AppConfig(
            app_name="test",
            version="1.0.0",
            data_sources=[],
            output=OutputConfig(output_dir="output"),
        )
        pipeline = Pipeline(
            config=config,
            output_dir=temp_output_dir,
        )
        result = pipeline._run_init_stage()
        assert result.success is False
        assert "没有可用的数据源" in result.error

    def test_run_clean_stage(
        self,
        sample_config,
        temp_output_dir,
        sample_lis_specimens,
        sample_biobank_specimens,
    ):
        """测试数据清洗阶段。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
        )

        collection_summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=4,
            lis_specimens=sample_lis_specimens,
            biobank_specimens=sample_biobank_specimens,
            projects=[],
        )

        result = pipeline._run_clean_stage(collection_summary)
        assert result.stage == PipelineStage.CLEAN
        assert result.success is True
        assert result.data is not None
        assert "lis_specimens" in result.data
        assert "biobank_specimens" in result.data
        assert "stats" in result.data

    def test_run_align_stage(
        self,
        sample_config,
        temp_output_dir,
        sample_lis_specimens,
        sample_biobank_specimens,
    ):
        """测试编码对齐阶段。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
        )

        cleaned_data = {
            "lis_specimens": sample_lis_specimens,
            "biobank_specimens": sample_biobank_specimens,
            "projects": [],
        }

        result = pipeline._run_align_stage(cleaned_data)
        assert result.stage == PipelineStage.ALIGN
        assert result.success is True
        assert result.data is not None
        assert "stats" in result.data

    def test_run_detect_stage(
        self,
        sample_config,
        temp_output_dir,
        sample_lis_specimens,
        sample_biobank_specimens,
    ):
        """测试一致性检测阶段。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
        )

        cleaned_data = {
            "lis_specimens": sample_lis_specimens,
            "biobank_specimens": sample_biobank_specimens,
            "projects": [],
        }

        result = pipeline._run_detect_stage(cleaned_data)
        assert result.stage == PipelineStage.DETECT
        assert result.success is True
        assert result.data is not None
        assert result.data.total_specimens > 0

    def test_run_report_stage(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试报告生成阶段。"""
        from src.engine.consistency_engine import ConsistencyResult

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            report_format="html",
            enable_charts=False,  # 禁用图表以加快测试
        )

        consistency_result = ConsistencyResult(
            total_specimens=10,
            total_issues=2,
            critical_count=0,
            high_count=1,
            medium_count=1,
            low_count=0,
        )

        result = pipeline._run_report_stage(consistency_result)
        assert result.stage == PipelineStage.REPORT
        assert result.success is True

    def test_run_report_stage_markdown(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试 Markdown 报告生成。"""
        from src.engine.consistency_engine import ConsistencyResult

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            report_format="md",
            enable_charts=False,
        )

        consistency_result = ConsistencyResult(
            total_specimens=10,
            total_issues=0,
        )

        result = pipeline._run_report_stage(consistency_result)
        assert result.success is True

    def test_run_report_stage_json(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试 JSON 报告生成。"""
        from src.engine.consistency_engine import ConsistencyResult

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            report_format="json",
            enable_charts=False,
        )

        consistency_result = ConsistencyResult(
            total_specimens=10,
            total_issues=0,
        )

        result = pipeline._run_report_stage(consistency_result)
        assert result.success is True

    def test_analyze_only(
        self,
        sample_config,
        temp_output_dir,
        sample_lis_specimens,
        sample_biobank_specimens,
    ):
        """测试仅执行分析。"""
        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
        )

        result = pipeline.analyze_only(
            sample_lis_specimens,
            sample_biobank_specimens,
        )
        assert result is not None
        assert result.total_specimens > 0

    def test_report_only(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试仅生成报告。"""
        from src.engine.consistency_engine import ConsistencyResult

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        consistency_result = ConsistencyResult(
            total_specimens=10,
            total_issues=0,
        )

        report_path = pipeline.report_only(consistency_result)
        assert report_path is not None
        assert Path(report_path).exists()

    def test_progress_callback(self, sample_config, temp_output_dir):
        """测试进度回调。"""
        progress_calls = []

        def progress_callback(stage, message, progress):
            progress_calls.append((stage, message, progress))

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            progress_callback=progress_callback,
        )

        pipeline._report_progress(
            PipelineStage.INIT, "测试消息", 50.0
        )

        assert len(progress_calls) == 1
        assert progress_calls[0][0] == PipelineStage.INIT
        assert progress_calls[0][1] == "测试消息"
        assert progress_calls[0][2] == 50.0


class TestPipelineIntegration:
    """Pipeline 集成测试。"""

    @pytest.fixture
    def sample_config(self):
        """创建示例配置。"""
        return AppConfig(
            app_name="test",
            version="1.0.0",
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type="file",
                    connection_params={
                        "file_path": "data/sample_lis_data.csv",
                        "file_type": "csv",
                    },
                    enabled=True,
                ),
                DataSourceConfig(
                    system_name="Biobank",
                    connection_type="file",
                    connection_params={
                        "file_path": "data/sample_biobank_data.csv",
                        "file_type": "csv",
                    },
                    enabled=True,
                ),
            ],
            output=OutputConfig(
                output_dir="output",
                report_format="html",
            ),
        )

    @pytest.fixture
    def temp_output_dir(self):
        """创建临时输出目录。"""
        tmpdir = tempfile.mkdtemp()
        yield tmpdir
        # 清理：强制垃圾回收以释放文件句柄
        gc.collect()
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass

    def test_full_workflow_with_mock_collect(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试完整工作流（使用模拟采集）。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        # 创建模拟采集数据
        mock_summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=4,
            lis_specimens=[
                LISSpecimen(
                    specimen_id="LIS-001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                    process_time=datetime(2024, 1, 1, 12, 0),
                ),
            ],
            biobank_specimens=[
                BiobankSpecimen(
                    specimen_id="BIO-001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.STORED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                    storage_time=datetime(2024, 1, 1, 14, 0),
                    consent_form_signed=True,
                ),
            ],
            projects=[],
        )

        # 运行工作流（跳过采集）
        result = pipeline.run(skip_collect=True, collected_data=mock_summary)

        assert result.success is True
        assert result.current_stage == PipelineStage.COMPLETE
        assert len(result.stage_results) == 6  # init, collect, clean, align, detect, report
        assert result.consistency_result is not None

    def test_workflow_with_projects(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试包含科研项目的工作流。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        mock_summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=4,
            lis_specimens=[
                LISSpecimen(
                    specimen_id="LIS-001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                    related_project="PRJ-001",
                ),
            ],
            biobank_specimens=[
                BiobankSpecimen(
                    specimen_id="BIO-001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.STORED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                    storage_time=datetime(2024, 1, 1, 14, 0),
                    consent_form_signed=True,
                    related_project="PRJ-001",
                ),
            ],
            projects=[
                ResearchProject(
                    project_id="PRJ-001",
                    project_name="测试项目",
                    project_status="approved",
                    specimen_list=["LIS-001", "BIO-001"],
                ),
            ],
        )

        result = pipeline.run(skip_collect=True, collected_data=mock_summary)

        assert result.success is True
        assert result.consistency_result is not None

    def test_workflow_result_persistence(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试工作流结果持久化。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        mock_summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=2,
            lis_specimens=[
                LISSpecimen(
                    specimen_id="LIS-001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                ),
            ],
            biobank_specimens=[
                BiobankSpecimen(
                    specimen_id="BIO-001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.STORED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                    storage_time=datetime(2024, 1, 1, 14, 0),
                    consent_form_signed=True,
                ),
            ],
            projects=[],
        )

        result = pipeline.run(skip_collect=True, collected_data=mock_summary)

        # 检查结果文件
        result_path = Path(temp_output_dir) / "pipeline_result.json"
        assert result_path.exists()

        with open(result_path, encoding="utf-8") as f:
            saved_result = json.load(f)

        assert saved_result["success"] is True
        assert saved_result["current_stage"] == "complete"


class TestEdgeCases:
    """边界情况测试。"""

    @pytest.fixture
    def sample_config(self):
        """创建示例配置。"""
        return AppConfig(
            app_name="test",
            version="1.0.0",
            data_sources=[
                DataSourceConfig(
                    system_name="LIS",
                    connection_type="file",
                    connection_params={
                        "file_path": "data/sample_lis_data.csv",
                        "file_type": "csv",
                    },
                    enabled=True,
                ),
            ],
            output=OutputConfig(output_dir="output"),
        )

    @pytest.fixture
    def temp_output_dir(self):
        """创建临时输出目录。"""
        tmpdir = tempfile.mkdtemp()
        yield tmpdir
        # 清理：强制垃圾回收以释放文件句柄
        gc.collect()
        try:
            import shutil
            shutil.rmtree(tmpdir, ignore_errors=True)
        except Exception:
            pass

    def test_empty_specimens(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试空标本列表。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        mock_summary = CollectionSummary(
            total_systems=1,
            successful_systems=1,
            total_specimens=0,
            lis_specimens=[],
            biobank_specimens=[],
            projects=[],
        )

        result = pipeline.run(skip_collect=True, collected_data=mock_summary)

        assert result.success is True
        assert result.consistency_result.total_specimens == 0

    def test_unicode_specimen_ids(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试 Unicode 标本编号。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        mock_summary = CollectionSummary(
            total_systems=1,
            successful_systems=1,
            total_specimens=1,
            lis_specimens=[
                LISSpecimen(
                    specimen_id="标本-001-测试",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                ),
            ],
            biobank_specimens=[],
            projects=[],
        )

        result = pipeline.run(skip_collect=True, collected_data=mock_summary)

        assert result.success is True

    def test_large_dataset(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试大数据集。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        # 创建大量标本（减少数量以加快测试）
        lis_specimens = [
            LISSpecimen(
                specimen_id=f"LIS-{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
                collection_time=datetime(2024, 1, 1, 10, 0),
            )
            for i in range(100)
        ]

        biobank_specimens = [
            BiobankSpecimen(
                specimen_id=f"BIO-{i:05d}",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                collection_time=datetime(2024, 1, 1, 10, 0),
                storage_time=datetime(2024, 1, 1, 14, 0),
                consent_form_signed=True,
            )
            for i in range(100)
        ]

        mock_summary = CollectionSummary(
            total_systems=2,
            successful_systems=2,
            total_specimens=200,
            lis_specimens=lis_specimens,
            biobank_specimens=biobank_specimens,
            projects=[],
        )

        result = pipeline.run(skip_collect=True, collected_data=mock_summary)

        assert result.success is True
        assert result.consistency_result.total_specimens == 200

    def test_special_characters_in_data(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试数据中的特殊字符。"""
        from src.collectors.coordinator import CollectionSummary

        pipeline = Pipeline(
            config=sample_config,
            output_dir=temp_output_dir,
            enable_charts=False,
        )

        mock_summary = CollectionSummary(
            total_systems=1,
            successful_systems=1,
            total_specimens=1,
            lis_specimens=[
                LISSpecimen(
                    specimen_id="LIS-001",
                    specimen_type=SpecimenType.BLOOD,
                    status=SpecimenStatus.TESTED,
                    collection_time=datetime(2024, 1, 1, 10, 0),
                    remarks="特殊字符测试: <>&\"'\\n\\t",
                ),
            ],
            biobank_specimens=[],
            projects=[],
        )

        result = pipeline.run(skip_collect=True, collected_data=mock_summary)

        assert result.success is True

    def test_multiple_report_formats(
        self,
        sample_config,
        temp_output_dir,
    ):
        """测试多种报告格式。"""
        from src.collectors.coordinator import CollectionSummary

        for fmt in ["html", "md", "json"]:
            # 为每种格式创建新的临时目录以避免冲突
            format_dir = os.path.join(temp_output_dir, f"format_{fmt}")
            os.makedirs(format_dir, exist_ok=True)

            pipeline = Pipeline(
                config=sample_config,
                output_dir=format_dir,
                report_format=fmt,
                enable_charts=False,
            )

            mock_summary = CollectionSummary(
                total_systems=1,
                successful_systems=1,
                total_specimens=1,
                lis_specimens=[
                    LISSpecimen(
                        specimen_id="LIS-001",
                        specimen_type=SpecimenType.BLOOD,
                        status=SpecimenStatus.TESTED,
                        collection_time=datetime(2024, 1, 1, 10, 0),
                    ),
                ],
                biobank_specimens=[],
                projects=[],
            )

            result = pipeline.run(skip_collect=True, collected_data=mock_summary)
            assert result.success is True
