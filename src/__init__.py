# -*- coding: utf-8 -*-
"""标本溯源工具包。

科研生物库标本跨系统溯源对账工具，用于自动交叉验证同一标本编号在 LIS（检验记录）、
生物库管理系统（入库记录）、科研项目管理系统（关联项目）中的状态一致性。

主要模块:
    - models: 数据模型（标本、项目、配置、结果）
    - collectors: 数据采集模块（LIS、生物库、科研项目）
    - processors: 数据处理模块（清洗、对齐）
    - rules: 检测规则（存在性、状态、时间）
    - engine: 检测引擎（规则引擎、集合检测、状态检测、时间检测）
    - reporters: 报告生成模块（报告生成、可视化、导出）
    - cli: 命令行接口
    - config: 配置管理
    - utils: 工具类（日志、性能优化、错误处理）
    - workflow: 工作流管道

使用方式:
    # 作为模块运行
    python -m src

    # 或使用入口脚本
    python run.py

    # CLI 命令
    specimen-trace collect --config config.yaml
    specimen-trace analyze --input data/collected/
    specimen-trace report --input results.json --format html
"""

__version__ = "1.0.0"
__author__ = "Specimen Trace Tool"
__description__ = "科研生物库标本跨系统溯源对账工具"

# Package metadata
__all__ = [
    "__version__",
    "__author__",
    "__description__",
]
