# -*- coding: utf-8 -*-
"""数据清洗模块单元测试。"""

import pytest
from datetime import datetime

from src.models import (
    BiobankSpecimen,
    LISSpecimen,
    ResearchProject,
    Specimen,
    SpecimenStatus,
    SpecimenType,
    ProjectStatus,
)
from src.processors import DataCleaner, CleaningResult, CleaningStats


class TestDataCleanerInit:
    """测试 DataCleaner 初始化。"""

    def test_default_init(self):
        """测试默认初始化。"""
        cleaner = DataCleaner()
        assert cleaner.id_prefix_mapping is not None
        assert cleaner.status_mapping is not None
        assert cleaner.type_mapping is not None
        assert cleaner.strict_mode is False

    def test_custom_mappings(self):
        """测试自定义映射。"""
        custom_prefix = {"custom": "CUS"}
        custom_status = {"custom_status": SpecimenStatus.COLLECTED}
        custom_type = {"custom_type": SpecimenType.BLOOD}

        cleaner = DataCleaner(
            id_prefix_mapping=custom_prefix,
            status_mapping=custom_status,
            type_mapping=custom_type,
            strict_mode=True,
        )

        assert "custom" in cleaner.id_prefix_mapping
        assert "custom_status" in cleaner.status_mapping
        assert "custom_type" in cleaner.type_mapping
        assert cleaner.strict_mode is True


class TestCleanSpecimenId:
    """测试标本编号清洗。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_strip_whitespace(self):
        """测试去除空格。"""
        cleaned, changes = self.cleaner.clean_specimen_id("  SP001  ")
        assert cleaned == "SP001"
        assert len(changes) == 1
        assert "去除首尾空格" in changes[0]

    def test_remove_inner_spaces(self):
        """测试去除内部空格。"""
        cleaned, changes = self.cleaner.clean_specimen_id("SP 001")
        assert cleaned == "SP001"
        assert any("去除内部空格" in c for c in changes)

    def test_normalize_prefix_bio(self):
        """测试标准化 bio 前缀。"""
        cleaned, changes = self.cleaner.clean_specimen_id("bio-001")
        assert cleaned == "BIO-001"
        assert any("标准化前缀" in c for c in changes)

    def test_normalize_prefix_lis(self):
        """测试标准化 lis 前缀。"""
        cleaned, changes = self.cleaner.clean_specimen_id("lis-001")
        assert cleaned == "LIS-001"

    def test_already_normalized(self):
        """测试已标准化的编号。"""
        cleaned, changes = self.cleaner.clean_specimen_id("LIS-001")
        assert cleaned == "LIS-001"
        assert len(changes) == 0

    def test_empty_id(self):
        """测试空编号。"""
        cleaned, changes = self.cleaner.clean_specimen_id("")
        assert cleaned == ""
        assert len(changes) == 0

    def test_none_id(self):
        """测试 None 编号。"""
        cleaned, changes = self.cleaner.clean_specimen_id(None)
        assert cleaned is None
        assert len(changes) == 0


class TestNormalizeStatus:
    """测试状态标准化。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_enum_status(self):
        """测试枚举类型状态。"""
        status, changes = self.cleaner.normalize_status(SpecimenStatus.COLLECTED)
        assert status == SpecimenStatus.COLLECTED
        assert len(changes) == 0

    def test_english_status(self):
        """测试英文状态。"""
        status, changes = self.cleaner.normalize_status("collected")
        assert status == SpecimenStatus.COLLECTED
        assert len(changes) == 0

    def test_chinese_status(self):
        """测试中文状态。"""
        status, changes = self.cleaner.normalize_status("已采集")
        assert status == SpecimenStatus.COLLECTED
        assert len(changes) == 0

    def test_unknown_status(self):
        """测试未知状态。"""
        status, changes = self.cleaner.normalize_status("unknown")
        assert status is None
        assert any("未知状态" in c for c in changes)

    def test_none_status(self):
        """测试 None 状态。"""
        status, changes = self.cleaner.normalize_status(None)
        assert status is None
        assert len(changes) == 0

    def test_all_lis_statuses(self):
        """测试所有 LIS 状态。"""
        mappings = {
            "collected": SpecimenStatus.COLLECTED,
            "已采集": SpecimenStatus.COLLECTED,
            "tested": SpecimenStatus.TESTED,
            "已检验": SpecimenStatus.TESTED,
            "destroyed": SpecimenStatus.DESTROYED,
            "已销毁": SpecimenStatus.DESTROYED,
        }
        for input_val, expected in mappings.items():
            status, _ = self.cleaner.normalize_status(input_val)
            assert status == expected

    def test_all_biobank_statuses(self):
        """测试所有生物库状态。"""
        mappings = {
            "stored": SpecimenStatus.STORED,
            "已入库": SpecimenStatus.STORED,
            "withdrawn": SpecimenStatus.WITHDRAWN,
            "已出库": SpecimenStatus.WITHDRAWN,
            "consumed": SpecimenStatus.CONSUMED,
            "已使用": SpecimenStatus.CONSUMED,
        }
        for input_val, expected in mappings.items():
            status, _ = self.cleaner.normalize_status(input_val)
            assert status == expected


class TestNormalizeType:
    """测试标本类型标准化。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_enum_type(self):
        """测试枚举类型。"""
        spec_type, changes = self.cleaner.normalize_type(SpecimenType.BLOOD)
        assert spec_type == SpecimenType.BLOOD
        assert len(changes) == 0

    def test_english_type(self):
        """测试英文类型。"""
        spec_type, changes = self.cleaner.normalize_type("blood")
        assert spec_type == SpecimenType.BLOOD
        assert len(changes) == 0

    def test_chinese_type(self):
        """测试中文类型。"""
        spec_type, changes = self.cleaner.normalize_type("血液")
        assert spec_type == SpecimenType.BLOOD
        assert len(changes) == 0

    def test_unknown_type(self):
        """测试未知类型。"""
        spec_type, changes = self.cleaner.normalize_type("unknown")
        assert spec_type == SpecimenType.OTHER
        assert any("未知类型" in c for c in changes)

    def test_none_type(self):
        """测试 None 类型。"""
        spec_type, changes = self.cleaner.normalize_type(None)
        assert spec_type is None
        assert len(changes) == 0

    def test_all_types(self):
        """测试所有类型映射。"""
        mappings = {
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
            "rna": SpecimenType.RNA,
        }
        for input_val, expected in mappings.items():
            spec_type, _ = self.cleaner.normalize_type(input_val)
            assert spec_type == expected


class TestParseDatetime:
    """测试日期时间解析。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_datetime_object(self):
        """测试 datetime 对象。"""
        dt = datetime(2024, 1, 15, 10, 30, 0)
        result, changes = self.cleaner.parse_datetime(dt)
        assert result == dt
        assert len(changes) == 0

    def test_iso_format(self):
        """测试 ISO 格式。"""
        result, changes = self.cleaner.parse_datetime("2024-01-15 10:30:00")
        assert result == datetime(2024, 1, 15, 10, 30, 0)
        assert len(changes) == 0

    def test_iso_t_format(self):
        """测试 ISO T 格式。"""
        result, changes = self.cleaner.parse_datetime("2024-01-15T10:30:00")
        assert result == datetime(2024, 1, 15, 10, 30, 0)

    def test_date_only(self):
        """测试仅日期格式。"""
        result, changes = self.cleaner.parse_datetime("2024-01-15")
        assert result == datetime(2024, 1, 15, 0, 0, 0)

    def test_chinese_format(self):
        """测试中文日期格式。"""
        result, changes = self.cleaner.parse_datetime("2024年01月15日")
        assert result == datetime(2024, 1, 15, 0, 0, 0)

    def test_slash_format(self):
        """测试斜杠分隔格式。"""
        result, changes = self.cleaner.parse_datetime("2024/01/15")
        assert result == datetime(2024, 1, 15, 0, 0, 0)

    def test_none_value(self):
        """测试 None 值。"""
        result, changes = self.cleaner.parse_datetime(None)
        assert result is None
        assert len(changes) == 0

    def test_invalid_format(self):
        """测试无效格式。"""
        result, changes = self.cleaner.parse_datetime("invalid-date")
        assert result is None
        assert any("无法解析" in c for c in changes)


class TestValidateSpecimen:
    """测试标本验证。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_valid_specimen(self):
        """测试有效标本。"""
        specimen = LISSpecimen(
            specimen_id="LIS-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.COLLECTED,
        )
        is_valid, warnings, errors = self.cleaner.validate_specimen(specimen)
        assert is_valid is True
        assert len(errors) == 0

    def test_missing_specimen_id(self):
        """测试缺少标本编号。"""
        # Specimen 基类在 __post_init__ 中验证，会抛出 ValueError
        with pytest.raises(ValueError, match="标本编号不能为空"):
            Specimen(
                specimen_id="",
                source_system="LIS",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            )

    def test_missing_source_system(self):
        """测试缺少来源系统。"""
        # Specimen 基类在 __post_init__ 中验证，会抛出 ValueError
        with pytest.raises(ValueError, match="来源系统不能为空"):
            Specimen(
                specimen_id="LIS-001",
                source_system="",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            )

    def test_time_logic_warning(self):
        """测试时间逻辑警告。"""
        specimen = LISSpecimen(
            specimen_id="LIS-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.TESTED,
            collection_time=datetime(2024, 1, 15, 12, 0, 0),
            process_time=datetime(2024, 1, 15, 10, 0, 0),  # 早于采集时间
        )
        is_valid, warnings, errors = self.cleaner.validate_specimen(specimen)
        assert is_valid is True  # 警告不影响有效性
        assert any("处理时间早于采集时间" in w for w in warnings)

    def test_lis_destroyed_without_time(self):
        """测试 LIS 标本已销毁但缺少销毁时间。"""
        specimen = LISSpecimen(
            specimen_id="LIS-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,
        )
        is_valid, warnings, errors = self.cleaner.validate_specimen(specimen)
        assert any("缺少销毁时间" in w for w in warnings)

    def test_biobank_consent_warning(self):
        """测试生物库标本知情同意警告。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            consent_form_signed=False,
        )
        is_valid, warnings, errors = self.cleaner.validate_specimen(specimen)
        assert any("未签署知情同意书" in w for w in warnings)

    def test_biobank_time_logic(self):
        """测试生物库时间逻辑。"""
        specimen = BiobankSpecimen(
            specimen_id="BIO-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            collection_time=datetime(2024, 1, 15, 12, 0, 0),
            storage_time=datetime(2024, 1, 15, 10, 0, 0),  # 早于采集时间
        )
        is_valid, warnings, errors = self.cleaner.validate_specimen(specimen)
        assert any("入库时间早于采集时间" in w for w in warnings)

    def test_strict_mode(self):
        """测试严格模式。"""
        strict_cleaner = DataCleaner(strict_mode=True)
        specimen = LISSpecimen(
            specimen_id="LIS-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.DESTROYED,  # 已销毁但无销毁时间
        )
        is_valid, warnings, errors = strict_cleaner.validate_specimen(specimen)
        assert is_valid is False  # 严格模式下警告也导致无效


class TestCleanSpecimen:
    """测试单个标本清洗。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_clean_lis_specimen(self):
        """测试清洗 LIS 标本。"""
        specimen = LISSpecimen(
            specimen_id="  lis-001  ",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.COLLECTED,
        )
        cleaned, result = self.cleaner.clean_specimen(specimen)

        assert cleaned.specimen_id == "LIS-001"
        assert result.cleaned_id == "LIS-001"
        assert result.original_id == "  lis-001  "
        assert len(result.changes) > 0
        assert result.is_valid is True

    def test_clean_biobank_specimen(self):
        """测试清洗生物库标本。"""
        specimen = BiobankSpecimen(
            specimen_id="bio-001",
            specimen_type=SpecimenType.BLOOD,
            status=SpecimenStatus.STORED,
            consent_form_signed=True,
        )
        cleaned, result = self.cleaner.clean_specimen(specimen)

        assert cleaned.specimen_id == "BIO-001"
        assert result.is_valid is True

    def test_clean_with_invalid_status(self):
        """测试清洗无效状态。"""
        specimen = LISSpecimen(
            specimen_id="LIS-001",
            specimen_type=SpecimenType.BLOOD,
            status="invalid_status",  # type: ignore
        )
        cleaned, result = self.cleaner.clean_specimen(specimen)

        assert result.is_valid is True
        assert any("未知状态" in c for c in result.changes)


class TestCleanSpecimens:
    """测试批量清洗标本。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_clean_multiple_specimens(self):
        """测试清洗多个标本。"""
        specimens = [
            LISSpecimen(
                specimen_id="lis-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
            LISSpecimen(
                specimen_id="lis-002",
                specimen_type=SpecimenType.URINE,
                status=SpecimenStatus.TESTED,
            ),
        ]
        cleaned, results, stats = self.cleaner.clean_specimens(specimens)

        assert len(cleaned) == 2
        assert len(results) == 2
        assert stats.total_specimens == 2
        assert stats.valid_specimens == 2
        assert stats.invalid_specimens == 0

    def test_clean_with_invalid_specimens(self):
        """测试包含无效标本。"""
        # 由于 Specimen 基类在 __post_init__ 中验证空编号会抛出异常
        # 我们使用一个有效但清洗后会有警告的标本
        specimens = [
            LISSpecimen(
                specimen_id="lis-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
            BiobankSpecimen(
                specimen_id="bio-002",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.STORED,
                consent_form_signed=False,  # 会产生警告
            ),
        ]
        cleaned, results, stats = self.cleaner.clean_specimens(specimens)

        assert stats.valid_specimens == 2  # 警告不影响有效性
        assert stats.specimens_with_warnings >= 1


class TestCleanProject:
    """测试科研项目清洗。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_clean_project(self):
        """测试清洗项目。"""
        project = ResearchProject(
            project_id="prj-001",
            project_name="测试项目",
            project_status=ProjectStatus.ONGOING,
            principal_investigator="张三",
            department="检验科",
            specimen_list=["lis-001", "bio-002"],
        )
        cleaned, result = self.cleaner.clean_project(project)

        assert cleaned.project_id == "PRJ-001"
        assert "LIS-001" in cleaned.specimen_list
        assert "BIO-002" in cleaned.specimen_list
        assert result.is_valid is True

    def test_clean_project_invalid_id(self):
        """测试清洗无效项目编号。"""
        # ResearchProject 在 __post_init__ 中验证，会抛出 ValueError
        with pytest.raises(ValueError, match="项目编号不能为空"):
            ResearchProject(
                project_id="",
                project_name="测试项目",
                project_status=ProjectStatus.ONGOING,
            )

    def test_clean_project_missing_name(self):
        """测试清洗缺少项目名称。"""
        # ResearchProject 在 __post_init__ 中验证，会抛出 ValueError
        with pytest.raises(ValueError, match="项目名称不能为空"):
            ResearchProject(
                project_id="PRJ-001",
                project_name="",
                project_status=ProjectStatus.ONGOING,
            )


class TestDuplicateDetection:
    """测试重复检测。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_no_duplicates(self):
        """测试无重复。"""
        specimens = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
            LISSpecimen(
                specimen_id="LIS-002",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
        ]
        duplicates = self.cleaner.get_duplicate_ids(specimens)
        assert len(duplicates) == 0

    def test_with_duplicates(self):
        """测试有重复。"""
        specimens = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
            LISSpecimen(
                specimen_id="lis-001",  # 大小写不同，但标准化后相同
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
        ]
        duplicates = self.cleaner.get_duplicate_ids(specimens)
        assert "LIS-001" in duplicates
        assert duplicates["LIS-001"] == 2


class TestDeduplication:
    """测试去重。"""

    def setup_method(self):
        """每个测试方法前初始化。"""
        self.cleaner = DataCleaner()

    def test_deduplicate_keep_first(self):
        """测试去重保留第一个。"""
        specimens = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
        ]
        unique, removed = self.cleaner.deduplicate_specimens(specimens, keep="first")

        assert len(unique) == 1
        assert len(removed) == 1
        assert unique[0].status == SpecimenStatus.COLLECTED

    def test_deduplicate_keep_last(self):
        """测试去重保留最后一个。"""
        specimens = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
        ]
        unique, removed = self.cleaner.deduplicate_specimens(specimens, keep="last")

        assert len(unique) == 1
        assert len(removed) == 1
        assert unique[0].status == SpecimenStatus.TESTED

    def test_deduplicate_no_duplicates(self):
        """测试无重复时去重。"""
        specimens = [
            LISSpecimen(
                specimen_id="LIS-001",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.COLLECTED,
            ),
            LISSpecimen(
                specimen_id="LIS-002",
                specimen_type=SpecimenType.BLOOD,
                status=SpecimenStatus.TESTED,
            ),
        ]
        unique, removed = self.cleaner.deduplicate_specimens(specimens)

        assert len(unique) == 2
        assert len(removed) == 0


class TestCleaningResult:
    """测试清洗结果数据类。"""

    def test_to_dict(self):
        """测试转换为字典。"""
        result = CleaningResult(
            original_id="lis-001",
            cleaned_id="LIS-001",
            is_valid=True,
            changes=["去除首尾空格"],
            warnings=["未签署知情同意书"],
            errors=[],
        )
        result_dict = result.to_dict()

        assert result_dict["original_id"] == "lis-001"
        assert result_dict["cleaned_id"] == "LIS-001"
        assert result_dict["is_valid"] is True
        assert len(result_dict["changes"]) == 1
        assert len(result_dict["warnings"]) == 1
        assert len(result_dict["errors"]) == 0


class TestCleaningStats:
    """测试清洗统计数据类。"""

    def test_to_dict(self):
        """测试转换为字典。"""
        stats = CleaningStats(
            total_specimens=100,
            valid_specimens=95,
            invalid_specimens=5,
            total_changes=20,
            specimens_with_changes=15,
            specimens_with_warnings=10,
            specimens_with_errors=5,
        )
        stats_dict = stats.to_dict()

        assert stats_dict["total_specimens"] == 100
        assert stats_dict["valid_specimens"] == 95
        assert stats_dict["invalid_specimens"] == 5
        assert stats_dict["total_changes"] == 20
        assert stats_dict["specimens_with_changes"] == 15
        assert stats_dict["specimens_with_warnings"] == 10
        assert stats_dict["specimens_with_errors"] == 5
