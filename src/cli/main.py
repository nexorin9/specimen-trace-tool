# -*- coding: utf-8 -*-
"""CLI main entry point for specimen-trace-tool.

This module defines the main CLI command and subcommands for the
specimen traceability tool.
"""

import sys
from typing import Optional

import click

# Version information
VERSION = "1.0.0"


def print_version(ctx: click.Context, param: click.Parameter, value: bool) -> None:
    """Print version information and exit.

    Args:
        ctx: Click context.
        param: Click parameter.
        value: Whether to print version.
    """
    if not value or ctx.resilient_parsing:
        return
    click.echo(f"specimen-trace-tool version {VERSION}")
    ctx.exit()


@click.group()
@click.option(
    "-v",
    "--version",
    is_flag=True,
    expose_value=False,
    is_eager=True,
    callback=print_version,
    help="Show version information and exit.",
)
@click.option(
    "--verbose",
    "-V",
    is_flag=True,
    help="Enable verbose output.",
)
@click.option(
    "--config",
    "-c",
    "config_file",
    type=click.Path(exists=True, dir_okay=False),
    default=None,
    help="Path to configuration file (YAML or JSON).",
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]),
    default="INFO",
    help="Set logging level.",
)
@click.pass_context
def cli(
    ctx: click.Context,
    verbose: bool,
    config_file: Optional[str],
    log_level: str,
) -> None:
    """科研生物库标本跨系统溯源对账工具。

    自动交叉验证同一标本编号在 LIS（检验记录）、生物库管理系统（入库记录）、
    科研项目管理系统（关联项目）中的状态一致性，发现合规风险并生成可视化差异报告。

    \b
    主要功能:
    - 从 LIS、生物库、科研项目系统采集标本数据
    - 执行一致性检测（集合运算、状态机、时间序）
    - 生成差异报告（HTML、Markdown、Excel、JSON）
    - 导出检测结果

    \b
    示例用法:
    # 使用配置文件执行完整流程
    specimen-trace collect --config config.yaml

    # 分析已采集的数据
    specimen-trace analyze --input data/collected/

    # 生成报告
    specimen-trace report --input results.json --format html

    # 导出结果
    specimen-trace export --input results.json --format excel
    """
    # Initialize context
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["config_file"] = config_file
    ctx.obj["log_level"] = log_level

    # Set up logging
    import logging

    logging.basicConfig(
        level=getattr(logging, log_level),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    ctx.obj["logger"] = logging.getLogger("specimen-trace")

    if verbose:
        ctx.obj["logger"].debug("Verbose mode enabled")


# Register subcommands (will be implemented in separate modules)
def _get_collect_command() -> "click.Command":
    """获取 collect 子命令。"""
    from .commands.collect import create_collect_command

    return create_collect_command()


def _get_analyze_command() -> "click.Command":
    """获取 analyze 子命令。"""
    from .commands.analyze import create_analyze_command

    return create_analyze_command()


def _get_report_command() -> "click.Command":
    """获取 report 子命令。"""
    from .commands.report import create_report_command

    return create_report_command()


def _get_export_command() -> "click.Command":
    """获取 export 子命令。"""
    from .commands.export import create_export_command

    return create_export_command()


# Add collect command to CLI
cli.add_command(_get_collect_command(), name="collect")

# Add analyze command to CLI
cli.add_command(_get_analyze_command(), name="analyze")

# Add report command to CLI
cli.add_command(_get_report_command(), name="report")

# Add export command to CLI
cli.add_command(_get_export_command(), name="export")


@cli.command()
@click.option(
    "--config",
    "-c",
    "config_path",
    type=click.Path(exists=True, dir_okay=False),
    required=True,
    help="Path to configuration file.",
)
@click.option(
    "--output",
    "-o",
    "output_dir",
    type=click.Path(file_okay=False),
    default="data",
    help="Output directory for all generated files.",
)
@click.option(
    "--report-format",
    "-f",
    "report_format",
    type=click.Choice(["html", "markdown", "excel"]),
    default="html",
    help="Report format to generate.",
)
@click.pass_context
def run(
    ctx: click.Context,
    config_path: str,
    output_dir: str,
    report_format: str,
) -> None:
    """执行完整工作流。

    一次性执行数据采集、一致性检测和报告生成的完整流程。

    \b
    示例:
    # 执行完整流程
    specimen-trace run --config config.yaml

    # 指定输出目录和报告格式
    specimen-trace run --config config.yaml --output ./output --report-format html
    """
    logger = ctx.obj["logger"]
    verbose = ctx.obj["verbose"]

    click.echo("=" * 60)
    click.echo("科研生物库标本跨系统溯源对账工具")
    click.echo("=" * 60)

    if verbose:
        click.echo(f"配置文件: {config_path}")
        click.echo(f"输出目录: {output_dir}")
        click.echo(f"报告格式: {report_format}")

    # Execute workflow steps
    click.echo("\n[1/3] 数据采集...")
    from .commands.collect import execute_collect

    execute_collect(
        config_path=config_path,
        output_dir=f"{output_dir}/collected",
        systems=["all"],
        output_format="json",
        parallel=True,
        verbose=verbose,
    )

    click.echo("\n[2/3] 一致性检测...")
    from .commands.analyze import execute_analyze

    execute_analyze(
        input_path=f"{output_dir}/collected",
        rules_config=None,
        output_dir=f"{output_dir}/results",
        output_format="json",
        verbose=verbose,
    )

    click.echo("\n[3/3] 生成报告...")
    from .commands.report import execute_report

    execute_report(
        input_path=f"{output_dir}/results/results.json",
        report_format=report_format,
        output_dir=f"{output_dir}/reports",
        template_path=None,
        generate_charts=True,
        verbose=verbose,
    )

    click.echo("\n" + "=" * 60)
    click.echo("工作流执行完成!")
    click.echo(f"报告位置: {output_dir}/reports/")
    click.echo("=" * 60)


def main() -> None:
    """Main entry point for the CLI."""
    try:
        cli(obj={})
    except KeyboardInterrupt:
        click.echo("\n操作已取消")
        sys.exit(1)
    except Exception as e:
        click.echo(f"错误: {e}", err=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
