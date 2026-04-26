#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""科研生物库标本跨系统溯源对账工具 - 入口脚本。

这是项目的主入口脚本，可以通过以下方式运行：

    python run.py [命令] [选项]

示例:
    # 显示帮助信息
    python run.py --help

    # 显示版本信息
    python run.py --version

    # 执行数据采集
    python run.py collect --config config/config.example.yaml

    # 执行一致性检测
    python run.py analyze --input data/collected/

    # 生成报告
    python run.py report --input data/results/results.json --format html

    # 导出结果
    python run.py export --input data/results/results.json --format excel

    # 执行完整工作流
    python run.py run --config config/config.example.yaml
"""

import sys
from pathlib import Path

# Add src to path if needed (for development mode)
src_path = Path(__file__).parent
if str(src_path) not in sys.path:
    sys.path.insert(0, str(src_path))

from src.cli.main import main

if __name__ == "__main__":
    main()
