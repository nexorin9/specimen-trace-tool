# -*- coding: utf-8 -*-
"""CLI analyze 子命令。

实现一致性检测分析功能。
"""

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import click

logger = logging.getLogger(__name__)


def _load_collected_data(input_path: str) -> Dict[str, Any]:
    """加载采集的数据。

    Args:
        input_path: 输入路径（文件或目录）

    Returns:
        包含 LIS 标本、生物库标本、项目数据的字典

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 数据格式错误
    """
    input_path_obj = Path(input_path)
    data = {
        "lis_specimens": [],
        "biobank_specimens": [],
        "projects": [],
    }

    if input_path_obj.is_file():
        # 单个文件
        if input_path_obj.suffix == ".json":
            with open(input_path_obj, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                # 处理 CollectionSummary 格式
                if "lis_specimens" in loaded:
                    data["lis_specimens"] = loaded.get("lis_specimens", [])
                    data["biobank_specimens"] = loaded.get("biobank_specimens", [])
                    data["projects"] = loaded.get("projects", [])
                else:
                    data = loaded
        else:
            raise ValueError(f"不支持的文件格式: {input_path_obj.suffix}")

    elif input_path_obj.is_dir():
        # 目录，查找各数据文件
        json_file = input_path_obj / "collected_data.json"
        if json_file.exists():
            with open(json_file, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                data["lis_specimens"] = loaded.get("lis_specimens", [])
                data["biobank_specimens"] = loaded.get("biobank_specimens", [])
                data["projects"] = loaded.get("projects", [])
        else:
            # 尝试加载单独的 CSV 文件
            import csv

            lis_file = input_path_obj / "lis_specimens.csv"
            if lis_file.exists():
                with open(lis_file, "r", encoding="utf-8-sig") as f:
                    reader = csv.DictReader(f)
                    data["lis_specimens"] = list(reader)

            biobank_file = input_path_obj / "biobank_specimens.csv"
            if biobank_file.exists():
                with open(biobank_file, "r", encoding="utf-8-sig") as f:
                    reader = csv.DictReader(f)
                    data["biobank_specimens"] = list(reader)

            project_file = input_path_obj / "research_projects.csv"
            if project_file.exists():
                with open(project_file, "r", encoding="utf-8-sig") as f:
                    reader = csv.DictReader(f)
                    data["projects"] = list(reader)
    else:
        raise FileNotFoundError(f"输入路径不存在: {input_path}")

    return data


def _convert_to_specimens(
    data: Dict[str, Any],
) -> tuple:
    """将字典数据转换为标本模型对象。

    Args:
        data: 包含标本数据的字典

    Returns:
        (LIS 标本列表, 生物库标本列表, 项目列表)
    """
    from datetime import datetime

    from ...models import (
        BiobankSpecimen,
        LISSpecimen,
        ProjectStatus,
        ResearchProject,
        SpecimenStatus,
        SpecimenType,
    )

    def parse_datetime(value: Any) -> Optional[datetime]:
        """解析日期时间。"""
        if value is None or value == "":
            return None
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            for fmt in [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d",
            ]:
                try:
                    return datetime.strptime(value, fmt)
                except ValueError:
                    continue
        return None

    def parse_status(value: Any) -> SpecimenStatus:
        """解析标本状态。"""
        if isinstance(value, SpecimenStatus):
            return value
        if isinstance(value, str):
            mapping = {
                "collected": SpecimenStatus.COLLECTED,
                "采集": SpecimenStatus.COLLECTED,
                "tested": SpecimenStatus.TESTED,
                "检验": SpecimenStatus.TESTED,
                "destroyed": SpecimenStatus.DESTROYED,
                "销毁": SpecimenStatus.DESTROYED,
                "stored": SpecimenStatus.STORED,
                "入库": SpecimenStatus.STORED,
                "withdrawn": SpecimenStatus.WITHDRAWN,
                "出库": SpecimenStatus.WITHDRAWN,
                "consumed": SpecimenStatus.CONSUMED,
                "使用": SpecimenStatus.CONSUMED,
                "used": SpecimenStatus.CONSUMED,  # 兼容 used
            }
            return mapping.get(value.lower(), SpecimenStatus.COLLECTED)
        return SpecimenStatus.COLLECTED

    def parse_type(value: Any) -> SpecimenType:
        """解析标本类型。"""
        if isinstance(value, SpecimenType):
            return value
        if isinstance(value, str):
            mapping = {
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
            return mapping.get(value.lower(), SpecimenType.OTHER)
        return SpecimenType.OTHER

    def parse_project_status(value: Any) -> ProjectStatus:
        """解析项目状态。"""
        if isinstance(value, ProjectStatus):
            return value
        if isinstance(value, str):
            mapping = {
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
            return mapping.get(value.lower(), ProjectStatus.PENDING)
        return ProjectStatus.PENDING

    def parse_bool(value: Any) -> bool:
        """解析布尔值。"""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.lower() in ("true", "yes", "1", "是", "已签署")
        return False

    def parse_list(value: Any) -> List[str]:
        """解析列表。"""
        if isinstance(value, list):
            return value
        if isinstance(value, str):
            return [s.strip() for s in value.split(",") if s.strip()]
        return []

    # 转换 LIS 标本
    lis_specimens = []
    for item in data.get("lis_specimens", []):
        if isinstance(item, LISSpecimen):
            lis_specimens.append(item)
        elif isinstance(item, dict):
            try:
                spec = LISSpecimen(
                    specimen_id=item.get("specimen_id", ""),
                    specimen_type=parse_type(item.get("specimen_type")),
                    status=parse_status(item.get("status")),
                    collection_time=parse_datetime(item.get("collection_time")),
                    process_time=parse_datetime(item.get("process_time")),
                    related_project=item.get("related_project"),
                    patient_id=item.get("patient_id"),
                    remarks=item.get("remarks"),
                    test_items=parse_list(item.get("test_items", [])),
                    test_result=item.get("test_result"),
                    destroy_time=parse_datetime(item.get("destroy_time")),
                    destroy_reason=item.get("destroy_reason"),
                )
                lis_specimens.append(spec)
            except Exception as e:
                logger.warning(f"转换 LIS 标本失败: {item.get('specimen_id', 'unknown')}: {e}")

    # 转换生物库标本
    biobank_specimens = []
    for item in data.get("biobank_specimens", []):
        if isinstance(item, BiobankSpecimen):
            biobank_specimens.append(item)
        elif isinstance(item, dict):
            try:
                spec = BiobankSpecimen(
                    specimen_id=item.get("specimen_id", ""),
                    specimen_type=parse_type(item.get("specimen_type")),
                    status=parse_status(item.get("status")),
                    collection_time=parse_datetime(item.get("collection_time")),
                    process_time=parse_datetime(item.get("process_time")),
                    related_project=item.get("related_project"),
                    patient_id=item.get("patient_id"),
                    remarks=item.get("remarks"),
                    storage_location=item.get("storage_location"),
                    storage_time=parse_datetime(item.get("storage_time")),
                    withdraw_time=parse_datetime(item.get("withdraw_time")),
                    withdraw_reason=item.get("withdraw_reason"),
                    consent_form_signed=parse_bool(item.get("consent_form_signed")),
                    ethics_approval_id=item.get("ethics_approval_id"),
                )
                biobank_specimens.append(spec)
            except Exception as e:
                logger.warning(f"转换生物库标本失败: {item.get('specimen_id', 'unknown')}: {e}")

    # 转换科研项目
    projects = []
    for item in data.get("projects", []):
        if isinstance(item, ResearchProject):
            projects.append(item)
        elif isinstance(item, dict):
            try:
                proj = ResearchProject(
                    project_id=item.get("project_id", ""),
                    project_name=item.get("project_name", ""),
                    project_status=parse_project_status(item.get("project_status")),
                    principal_investigator=item.get("principal_investigator"),
                    department=item.get("department"),
                    specimen_list=parse_list(item.get("specimen_list", [])),
                    ethics_approval_id=item.get("ethics_approval_id"),
                    start_date=parse_datetime(item.get("start_date")),
                    end_date=parse_datetime(item.get("end_date")),
                )
                projects.append(proj)
            except Exception as e:
                logger.warning(f"转换科研项目失败: {item.get('project_id', 'unknown')}: {e}")

    return lis_specimens, biobank_specimens, projects


def _run_analysis(
    lis_specimens: List[Any],
    biobank_specimens: List[Any],
    projects: List[Any],
    verbose: bool,
) -> Any:
    """执行一致性检测分析。

    Args:
        lis_specimens: LIS 标本列表
        biobank_specimens: 生物库标本列表
        projects: 科研项目列表
        verbose: 是否显示详细信息

    Returns:
        一致性检测结果
    """
    from ...engine import ConsistencyEngine

    # 创建一致性检测引擎
    engine = ConsistencyEngine(
        enable_set_detection=True,
        enable_state_detection=True,
        enable_time_detection=True,
        enable_project_validation=len(projects) > 0,
    )

    if verbose:
        click.echo(f"\n检测配置:")
        click.echo(f"  LIS 标本数: {len(lis_specimens)}")
        click.echo(f"  生物库标本数: {len(biobank_specimens)}")
        click.echo(f"  科研项目数: {len(projects)}")
        click.echo(f"  项目验证: {'启用' if projects else '禁用'}")

    # 执行检测
    click.echo("\n正在执行一致性检测...")
    result = engine.detect(lis_specimens, biobank_specimens, projects)

    return result


def _display_analysis_result(result: Any, verbose: bool) -> None:
    """显示分析结果。

    Args:
        result: 一致性检测结果
        verbose: 是否显示详细信息
    """
    click.echo("")
    click.echo("=" * 60)
    click.echo("一致性检测结果")
    click.echo("=" * 60)

    # 概览统计
    click.echo(f"\n检测概览:")
    click.echo(f"  标本总数: {result.total_specimens}")
    click.echo(f"  问题总数: {result.total_issues}")
    click.echo(f"  执行耗时: {result.execution_time_ms} 毫秒")

    # 问题统计
    click.echo(f"\n问题统计:")
    click.echo(f"  严重问题: {result.critical_count}")
    click.echo(f"  高风险问题: {result.high_count}")
    click.echo(f"  中风险问题: {result.medium_count}")
    click.echo(f"  低风险问题: {result.low_count}")

    # 集合检测结果
    if result.set_summary:
        click.echo(f"\n集合运算检测:")
        click.echo(f"  LIS 标本数: {result.set_summary.total_lis_specimens}")
        click.echo(f"  生物库标本数: {result.set_summary.total_biobank_specimens}")
        click.echo(f"  交集标本数: {result.set_summary.intersection_count}")
        click.echo(f"  LIS 独有标本数: {result.set_summary.lis_only_count}")
        click.echo(f"  生物库独有标本数: {result.set_summary.biobank_only_count}")
        click.echo(f"  高风险标本数: {result.set_summary.high_risk_count}")
        click.echo(f"  中风险标本数: {result.set_summary.medium_risk_count}")

    # 状态机检测结果
    if result.state_summary:
        click.echo(f"\n状态机检测:")
        click.echo(f"  有效流转: {result.state_summary.valid_count}")
        click.echo(f"  无效流转: {result.state_summary.invalid_count}")
        click.echo(f"  严重违规: {result.state_summary.critical_count}")
        click.echo(f"  高风险: {result.state_summary.high_count}")
        click.echo(f"  中风险: {result.state_summary.medium_count}")

    # 时间序检测结果
    if result.time_summary:
        click.echo(f"\n时间序检测:")
        click.echo(f"  有效时间序: {result.time_summary.valid_count}")
        click.echo(f"  时间异常: {result.time_summary.invalid_count}")
        click.echo(f"  严重异常: {result.time_summary.critical_count}")
        click.echo(f"  高风险: {result.time_summary.high_count}")
        click.echo(f"  中风险: {result.time_summary.medium_count}")
        click.echo(f"  低风险: {result.time_summary.low_count}")

    # 详细问题列表
    if verbose and result.issues:
        click.echo(f"\n问题详情 (前 20 条):")
        for i, issue in enumerate(result.issues[:20]):
            click.echo(f"\n  [{i+1}] {issue.issue_id}")
            click.echo(f"      标本编号: {issue.specimen_id}")
            click.echo(f"      问题类型: {issue.issue_type}")
            click.echo(f"      严重程度: {issue.severity.value}")
            click.echo(f"      检测阶段: {issue.phase.value}")
            click.echo(f"      描述: {issue.description}")

    # 处理建议
    if result.issues:
        click.echo(f"\n处理建议:")
        recommendations = result.get_summary_report().get("recommendations", [])
        for rec in recommendations:
            click.echo(f"  - {rec}")

    click.echo("=" * 60)


def _save_analysis_result(
    result: Any,
    output_dir: str,
    output_format: str,
    verbose: bool,
) -> Dict[str, str]:
    """保存分析结果。

    Args:
        result: 一致性检测结果
        output_dir: 输出目录
        output_format: 输出格式（json/csv）
        verbose: 是否显示详细信息

    Returns:
        保存的文件路径字典
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    saved_files = {}

    if output_format == "json":
        # 保存为 JSON 格式
        json_file = output_path / "analysis_result.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(result.to_dict(), f, ensure_ascii=False, indent=2)
        saved_files["json"] = str(json_file)

        if verbose:
            click.echo(f"  已保存: {json_file}")

    elif output_format == "csv":
        # 保存为 CSV 格式
        import csv

        # 保存问题列表
        if result.issues:
            issues_file = output_path / "issues.csv"
            with open(issues_file, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [
                        "问题编号",
                        "标本编号",
                        "问题类型",
                        "严重程度",
                        "检测阶段",
                        "来源系统",
                        "问题描述",
                        "建议处理措施",
                        "检测时间",
                    ]
                )
                for issue in result.issues:
                    writer.writerow(
                        [
                            issue.issue_id,
                            issue.specimen_id,
                            issue.issue_type,
                            issue.severity.value,
                            issue.phase.value,
                            ",".join(issue.source_systems),
                            issue.description,
                            "; ".join(issue.recommendations),
                            issue.detected_time.isoformat() if issue.detected_time else "",
                        ]
                    )
            saved_files["issues_csv"] = str(issues_file)
            if verbose:
                click.echo(f"  已保存: {issues_file}")

        # 保存摘要报告
        summary_file = output_path / "summary.csv"
        with open(summary_file, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["指标", "值"])
            writer.writerow(["标本总数", result.total_specimens])
            writer.writerow(["问题总数", result.total_issues])
            writer.writerow(["严重问题", result.critical_count])
            writer.writerow(["高风险问题", result.high_count])
            writer.writerow(["中风险问题", result.medium_count])
            writer.writerow(["低风险问题", result.low_count])
            writer.writerow(["执行耗时(ms)", result.execution_time_ms])
        saved_files["summary_csv"] = str(summary_file)
        if verbose:
            click.echo(f"  已保存: {summary_file}")

    return saved_files


def execute_analyze(
    input_path: str,
    rules_config: Optional[str],
    output_dir: str,
    output_format: str,
    verbose: bool,
) -> int:
    """执行一致性检测分析。

    Args:
        input_path: 输入数据路径
        rules_config: 规则配置文件路径
        output_dir: 输出目录
        output_format: 输出格式
        verbose: 是否显示详细信息

    Returns:
        退出码（0 成功，非零失败）
    """
    click.echo("开始执行一致性检测...")

    # 加载采集数据
    try:
        click.echo(f"\n加载数据: {input_path}")
        data = _load_collected_data(input_path)

        lis_count = len(data.get("lis_specimens", []))
        biobank_count = len(data.get("biobank_specimens", []))
        project_count = len(data.get("projects", []))

        click.echo(f"  LIS 标本: {lis_count}")
        click.echo(f"  生物库标本: {biobank_count}")
        click.echo(f"  科研项目: {project_count}")

        if lis_count == 0 and biobank_count == 0:
            click.echo("错误: 未找到任何标本数据", err=True)
            return 1

    except FileNotFoundError as e:
        click.echo(f"错误: {e}", err=True)
        return 1
    except ValueError as e:
        click.echo(f"错误: {e}", err=True)
        return 1
    except Exception as e:
        click.echo(f"错误: 加载数据失败 - {e}", err=True)
        logger.exception("加载数据异常")
        return 1

    # 转换数据为模型对象
    try:
        lis_specimens, biobank_specimens, projects = _convert_to_specimens(data)
    except Exception as e:
        click.echo(f"错误: 数据转换失败 - {e}", err=True)
        logger.exception("数据转换异常")
        return 1

    # 执行分析
    try:
        start_time = time.time()
        result = _run_analysis(lis_specimens, biobank_specimens, projects, verbose)
        elapsed = time.time() - start_time

        # 显示结果
        _display_analysis_result(result, verbose)

        # 保存结果
        click.echo(f"\n保存分析结果...")
        saved_files = _save_analysis_result(result, output_dir, output_format, verbose)

        click.echo(f"\n结果已保存到: {output_dir}")
        for file_type, file_path in saved_files.items():
            click.echo(f"  - {file_path}")

        click.echo(f"\n分析完成，耗时: {elapsed:.2f} 秒")

        # 返回状态码
        if result.critical_count > 0:
            return 2  # 有严重问题
        elif result.total_issues > 0:
            return 0  # 有问题但无严重问题
        else:
            return 0  # 无问题

    except ImportError as e:
        click.echo(f"错误: 无法导入检测模块 - {e}", err=True)
        return 1
    except Exception as e:
        click.echo(f"错误: 分析失败 - {e}", err=True)
        logger.exception("分析异常")
        return 1


def create_analyze_command() -> click.Command:
    """创建 analyze 子命令。

    Returns:
        Click 命令对象
    """

    @click.command()
    @click.option(
        "--input",
        "-i",
        "input_path",
        type=click.Path(exists=True),
        required=True,
        help="采集数据路径（文件或目录）",
    )
    @click.option(
        "--rules",
        "-r",
        "rules_config",
        type=click.Path(exists=True, dir_okay=False),
        default=None,
        help="规则配置文件路径",
    )
    @click.option(
        "--output",
        "-o",
        "output_dir",
        type=click.Path(file_okay=False),
        default="data/results",
        help="输出目录",
    )
    @click.option(
        "--format",
        "-f",
        "output_format",
        type=click.Choice(["json", "csv"]),
        default="json",
        help="输出格式",
    )
    @click.pass_context
    def analyze(
        ctx: click.Context,
        input_path: str,
        rules_config: Optional[str],
        output_dir: str,
        output_format: str,
    ) -> None:
        """执行一致性检测分析。

        对采集的标本数据执行一致性检测，包括集合运算、
        状态机检测和时间序检测。

        \b
        示例:
        # 分析采集的数据
        specimen-trace analyze --input data/collected/

        # 使用自定义规则配置
        specimen-trace analyze --input data/collected/ --rules rules.yaml

        # 指定输出目录和格式
        specimen-trace analyze --input data/collected/ --output ./results --format csv
        """
        verbose = ctx.obj.get("verbose", False)
        logger_obj = ctx.obj.get("logger", logger)

        exit_code = execute_analyze(
            input_path=input_path,
            rules_config=rules_config,
            output_dir=output_dir,
            output_format=output_format,
            verbose=verbose,
        )

        ctx.exit(exit_code)

    return analyze
