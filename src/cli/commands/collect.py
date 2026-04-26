# -*- coding: utf-8 -*-
"""CLI collect 子命令。

实现从各系统采集标本数据的功能。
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


def _load_config(config_path: Optional[str]) -> Optional[Any]:
    """加载配置文件。

    Args:
        config_path: 配置文件路径

    Returns:
        AppConfig 实例，加载失败返回 None
    """
    if not config_path:
        return None

    try:
        # 尝试导入 yaml
        try:
            import yaml

            has_yaml = True
        except ImportError:
            has_yaml = False

        with open(config_path, "r", encoding="utf-8") as f:
            if config_path.endswith((".yaml", ".yml")):
                if not has_yaml:
                    click.echo("错误: YAML 配置文件需要安装 PyYAML: pip install pyyaml", err=True)
                    return None
                config_dict = yaml.safe_load(f)
            else:
                config_dict = json.load(f)

        from ...models.config import AppConfig

        config = AppConfig.from_dict(config_dict)
        logger.info(f"已加载配置文件: {config_path}")
        return config

    except FileNotFoundError:
        click.echo(f"错误: 配置文件不存在: {config_path}", err=True)
        return None
    except json.JSONDecodeError as e:
        click.echo(f"错误: 配置文件 JSON 格式错误: {e}", err=True)
        return None
    except Exception as e:
        click.echo(f"错误: 加载配置文件失败: {e}", err=True)
        return None


def _create_default_config() -> Any:
    """创建默认配置。

    Returns:
        默认的 AppConfig 实例
    """
    from ...models.config import AppConfig, ConnectionType, DataSourceConfig

    # 创建默认数据源配置（使用示例数据文件）
    data_dir = Path("data")

    data_sources = [
        DataSourceConfig(
            system_name="LIS",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(data_dir / "sample_lis_data.csv")},
            enabled=True,
            description="LIS 检验系统标本数据",
        ),
        DataSourceConfig(
            system_name="Biobank",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(data_dir / "sample_biobank_data.csv")},
            enabled=True,
            description="生物库管理系统标本数据",
        ),
        DataSourceConfig(
            system_name="Project",
            connection_type=ConnectionType.FILE,
            connection_params={"path": str(data_dir / "sample_project_data.csv")},
            enabled=True,
            description="科研项目管理系统数据",
        ),
    ]

    return AppConfig(data_sources=data_sources)


def _save_collected_data(
    summary: Any,
    output_dir: str,
    output_format: str,
    verbose: bool,
) -> Dict[str, str]:
    """保存采集的数据。

    Args:
        summary: 采集汇总结果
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
        json_file = output_path / "collected_data.json"
        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(summary.to_dict(), f, ensure_ascii=False, indent=2)
        saved_files["json"] = str(json_file)

        if verbose:
            click.echo(f"  已保存: {json_file}")

    elif output_format == "csv":
        # 保存为 CSV 格式
        import csv

        # 保存 LIS 标本
        if summary.lis_specimens:
            lis_file = output_path / "lis_specimens.csv"
            with open(lis_file, "w", encoding="utf-8-sig", newline="") as f:
                # 获取所有可能的字段
                fieldnames = [
                    "specimen_id",
                    "source_system",
                    "specimen_type",
                    "status",
                    "collection_time",
                    "process_time",
                    "related_project",
                    "patient_id",
                    "remarks",
                    "test_items",
                    "test_result",
                    "destroy_time",
                    "destroy_reason",
                ]
                writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
                writer.writeheader()
                for specimen in summary.lis_specimens:
                    writer.writerow(specimen.to_dict())
            saved_files["lis_csv"] = str(lis_file)
            if verbose:
                click.echo(f"  已保存: {lis_file}")

        # 保存生物库标本
        if summary.biobank_specimens:
            biobank_file = output_path / "biobank_specimens.csv"
            with open(biobank_file, "w", encoding="utf-8-sig", newline="") as f:
                # 获取所有可能的字段
                fieldnames = [
                    "specimen_id",
                    "source_system",
                    "specimen_type",
                    "status",
                    "collection_time",
                    "process_time",
                    "related_project",
                    "patient_id",
                    "remarks",
                    "storage_location",
                    "storage_time",
                    "withdraw_time",
                    "withdraw_reason",
                    "consent_form_signed",
                    "ethics_approval_id",
                ]
                writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
                writer.writeheader()
                for specimen in summary.biobank_specimens:
                    writer.writerow(specimen.to_dict())
            saved_files["biobank_csv"] = str(biobank_file)
            if verbose:
                click.echo(f"  已保存: {biobank_file}")

        # 保存科研项目
        if summary.projects:
            project_file = output_path / "research_projects.csv"
            with open(project_file, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=[
                        "project_id",
                        "project_name",
                        "project_status",
                        "principal_investigator",
                        "department",
                        "specimen_list",
                        "ethics_approval",
                        "start_date",
                        "end_date",
                    ],
                    extrasaction="ignore",
                )
                writer.writeheader()
                for project in summary.projects:
                    writer.writerow(project.to_dict())
            saved_files["project_csv"] = str(project_file)
            if verbose:
                click.echo(f"  已保存: {project_file}")

    return saved_files


def _display_progress(summary: Any, verbose: bool) -> None:
    """显示采集进度和结果。

    Args:
        summary: 采集汇总结果
        verbose: 是否显示详细信息
    """
    click.echo("")
    click.echo("=" * 60)
    click.echo("数据采集结果")
    click.echo("=" * 60)

    # 系统统计
    click.echo(f"\n系统统计:")
    click.echo(f"  总系统数: {summary.total_systems}")
    click.echo(f"  成功采集: {summary.successful_systems}")
    click.echo(f"  采集失败: {summary.total_systems - summary.successful_systems}")

    # 标本统计
    click.echo(f"\n标本统计:")
    click.echo(f"  总标本数: {summary.total_specimens}")
    click.echo(f"  LIS 标本: {len(summary.lis_specimens)}")
    click.echo(f"  生物库标本: {len(summary.biobank_specimens)}")
    click.echo(f"  科研项目: {len(summary.projects)}")

    # 耗时统计
    click.echo(f"\n采集耗时: {summary.total_duration:.2f} 秒")

    # 详细信息
    if verbose:
        click.echo(f"\n各系统采集详情:")
        for result in summary.results:
            status = "✓ 成功" if result.success else "✗ 失败"
            click.echo(f"  {result.system_name}: {status}")
            if result.success:
                click.echo(f"    标本数量: {result.specimen_count}")
                click.echo(f"    耗时: {result.duration:.2f} 秒")
            else:
                click.echo(f"    错误: {result.error_message}")

    # 错误信息
    if summary.errors:
        click.echo(f"\n错误信息:")
        for error in summary.errors:
            click.echo(f"  - {error}")

    click.echo("=" * 60)


def execute_collect(
    config_path: Optional[str],
    output_dir: str,
    systems: List[str],
    output_format: str,
    parallel: bool,
    verbose: bool,
) -> int:
    """执行数据采集。

    Args:
        config_path: 配置文件路径
        output_dir: 输出目录
        systems: 目标系统列表
        output_format: 输出格式
        parallel: 是否并行采集
        verbose: 是否显示详细信息

    Returns:
        退出码（0 成功，非零失败）
    """
    click.echo("开始采集数据...")

    # 加载配置
    if config_path:
        config = _load_config(config_path)
        if config is None:
            return 1
    else:
        click.echo("使用默认配置（示例数据文件）")
        config = _create_default_config()

    # 确定目标系统
    if "all" in [s.lower() for s in systems]:
        target_systems = ["lis", "biobank", "project"]
    else:
        target_systems = [s.lower() for s in systems]

    if verbose:
        click.echo(f"\n采集配置:")
        click.echo(f"  目标系统: {', '.join(target_systems)}")
        click.echo(f"  输出目录: {output_dir}")
        click.echo(f"  输出格式: {output_format}")
        click.echo(f"  并行采集: {'是' if parallel else '否'}")

    # 过滤数据源配置
    from ...models.config import DataSourceConfig

    filtered_sources = []
    for ds in config.data_sources:
        if ds.system_name.lower() in target_systems:
            filtered_sources.append(ds)

    if not filtered_sources:
        click.echo(f"错误: 未找到目标系统的数据源配置", err=True)
        click.echo(f"  可用系统: {[ds.system_name for ds in config.data_sources]}", err=True)
        return 1

    # 更新配置
    config.data_sources = filtered_sources

    # 创建协调器并采集数据
    try:
        from ...collectors import DataCollectorCoordinator

        coordinator = DataCollectorCoordinator(config)

        # 检查可用系统
        available_systems = coordinator.get_available_systems()
        if not available_systems:
            click.echo("错误: 没有可用的数据源", err=True)
            return 1

        if verbose:
            click.echo(f"\n可用数据源: {', '.join(available_systems)}")

        # 执行采集
        click.echo(f"\n正在采集数据...")
        start_time = time.time()

        summary = coordinator.collect_all(parallel=parallel)

        # 显示结果
        _display_progress(summary, verbose)

        # 保存数据
        if summary.total_specimens > 0:
            click.echo(f"\n保存采集数据...")
            saved_files = _save_collected_data(summary, output_dir, output_format, verbose)

            click.echo(f"\n数据已保存到: {output_dir}")
            for file_type, file_path in saved_files.items():
                click.echo(f"  - {file_path}")
        else:
            click.echo("\n警告: 未采集到任何数据")

        # 返回状态码
        if summary.successful_systems == summary.total_systems:
            return 0
        elif summary.successful_systems > 0:
            return 0  # 部分成功也返回 0
        else:
            return 1

    except ImportError as e:
        click.echo(f"错误: 无法导入采集模块 - {e}", err=True)
        return 1
    except Exception as e:
        click.echo(f"错误: 数据采集失败 - {e}", err=True)
        logger.exception("数据采集异常")
        return 1


def create_collect_command() -> click.Command:
    """创建 collect 子命令。

    Returns:
        Click 命令对象
    """

    @click.command()
    @click.option(
        "--config",
        "-c",
        "config_path",
        type=click.Path(exists=True, dir_okay=False),
        default=None,
        help="配置文件路径（YAML 或 JSON）",
    )
    @click.option(
        "--output",
        "-o",
        "output_dir",
        type=click.Path(file_okay=False),
        default="data/collected",
        help="输出目录",
    )
    @click.option(
        "--system",
        "-s",
        "systems",
        multiple=True,
        type=click.Choice(["lis", "biobank", "project", "all"]),
        default=["all"],
        help="目标系统（可多次指定）",
    )
    @click.option(
        "--format",
        "-f",
        "output_format",
        type=click.Choice(["json", "csv"]),
        default="json",
        help="输出格式",
    )
    @click.option(
        "--parallel",
        "-p",
        is_flag=True,
        default=True,
        help="启用并行采集",
    )
    @click.option(
        "--serial",
        is_flag=True,
        default=False,
        help="使用串行采集（禁用并行）",
    )
    @click.pass_context
    def collect(
        ctx: click.Context,
        config_path: Optional[str],
        output_dir: str,
        systems: tuple,
        output_format: str,
        parallel: bool,
        serial: bool,
    ) -> None:
        """从各系统采集标本数据。

        从 LIS、生物库、科研项目管理系统采集标本数据，
        并保存到指定目录。

        \b
        示例:
        # 从所有系统采集数据
        specimen-trace collect --config config.yaml

        # 仅从 LIS 系统采集
        specimen-trace collect --system lis

        # 从多个系统采集
        specimen-trace collect --system lis --system biobank

        # 指定输出目录和格式
        specimen-trace collect --output ./data --format csv
        """
        verbose = ctx.obj.get("verbose", False)
        logger_obj = ctx.obj.get("logger", logger)

        # 如果指定了 --serial，则禁用并行
        if serial:
            parallel = False

        exit_code = execute_collect(
            config_path=config_path,
            output_dir=output_dir,
            systems=list(systems),
            output_format=output_format,
            parallel=parallel,
            verbose=verbose,
        )

        ctx.exit(exit_code)

    return collect
