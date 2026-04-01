#!/usr/bin/env python3
"""
护理排班公平性量化器 - CLI 入口
"""

import argparse
import sys
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(
        prog="nurse-scheduling-fairness",
        description="护理排班公平性量化器：计算苦值指数与基尼系数，生成公平性报告",
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="排班数据文件路径（CSV 或 Excel）"
    )
    parser.add_argument(
        "--output", "-o",
        default="./output",
        help="输出目录路径（默认：./output）"
    )
    parser.add_argument(
        "--format", "-f",
        choices=["html", "csv", "all"],
        default="all",
        help="输出格式：html（HTML 报告）、csv（个人苦值表）、all（全部，默认）"
    )
    parser.add_argument(
        "--config", "-c",
        help="配置文件路径（YAML）"
    )
    parser.add_argument(
        "--night-weight",
        type=float,
        metavar="F",
        help="夜班权重（覆盖配置文件）"
    )
    parser.add_argument(
        "--holiday-weight",
        type=float,
        metavar="F",
        help="节假日权重（覆盖配置文件）"
    )
    parser.add_argument(
        "--consecutive-penalty",
        type=float,
        metavar="F",
        help="连班惩罚系数（覆盖配置文件）"
    )
    parser.add_argument(
        "--leave-deduction",
        type=float,
        metavar="F",
        help="请假扣除系数（覆盖配置文件）"
    )
    parser.add_argument(
        "--top", "-t",
        type=int,
        metavar="N",
        help="快速输出苦值最高的 N 个人"
    )
    parser.add_argument(
        "--bottom", "-b",
        type=int,
        metavar="N",
        help="快速输出苦值最低的 N 个人"
    )
    parser.add_argument(
        "--export",
        choices=["csv", "excel", "both"],
        help="导出个人苦值明细表"
    )
    parser.add_argument(
        "--version", "-v",
        action="version",
        version="%(prog)s 1.0.0"
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # 验证输入文件存在
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在：{args.input}", file=sys.stderr)
        sys.exit(1)

    # 创建输出目录
    output_path = Path(args.output)
    output_path.mkdir(parents=True, exist_ok=True)

    # 加载配置
    try:
        from .config import ConfigLoader
    except ImportError as e:
        print(f"错误：配置模块导入失败：{e}", file=sys.stderr)
        sys.exit(1)

    config_loader = ConfigLoader(config_path=args.config)
    config = config_loader.load()

    # CLI 参数覆盖配置文件
    if any([args.night_weight, args.holiday_weight, args.consecutive_penalty, args.leave_deduction]):
        from .config import Config
        config = ConfigLoader.apply_cli_overrides(
            config,
            night_shift_weight=args.night_weight,
            holiday_weight=args.holiday_weight,
            consecutive_penalty=args.consecutive_penalty,
            leave_deduction=args.leave_deduction,
        )

    # 后续模块加载
    try:
        from .analyzer import FairnessAnalyzer
        from .data_loader import SchedulingDataLoader
        from .reporter import CLIReporter
    except ImportError as e:
        print(f"错误：模块导入失败：{e}", file=sys.stderr)
        sys.exit(1)

    # 加载数据
    loader = SchedulingDataLoader()
    if input_path.suffix.lower() == ".csv":
        df = loader.load_csv(str(input_path))
    else:
        df = loader.load_excel(str(input_path))

    # 验证数据格式
    if not loader.validate_schema():
        print("错误：数据格式不符合要求", file=sys.stderr)
        sys.exit(1)

    # 分析
    analyzer = FairnessAnalyzer(
        night_shift_weight=config.night_shift_weight,
        holiday_weight=config.holiday_weight,
        consecutive_penalty=config.consecutive_penalty,
        leave_deduction=config.leave_deduction,
    )
    result = analyzer.analyze(df)

    # CLI 摘要输出
    reporter = CLIReporter()

    # 快速命令（直接打印，不走完整报告流程）
    is_quick_only = args.top is not None or args.bottom is not None
    if not is_quick_only:
        reporter.print_summary(result)

    if args.top is not None:
        reporter.quick_top(result, args.top)
    if args.bottom is not None:
        reporter.quick_bottom(result, args.bottom)

    # 生成报告
    if args.format in ("html", "all"):
        from .report_generator import generate_html_report
        report_file = output_path / "fairness_report.html"
        generate_html_report(result, str(report_file))
        print(f"HTML 报告已生成：{report_file}")

    # 导出
    if args.export in ("csv", "both"):
        reporter.export_csv(result, str(output_path / "burden_details.csv"))
    if args.export in ("excel", "both"):
        reporter.export_excel(result, str(output_path / "burden_summary.xlsx"))


if __name__ == "__main__":
    main()
