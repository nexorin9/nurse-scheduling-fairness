"""
CLI 彩色摘要输出模块

使用 rich 库在终端输出彩色摘要：
- 科室公平性评分、基尼系数
- 苦值最高/最低 N 人
- 建议调整方向
"""

from typing import List, Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box

try:
    from .analyzer import AnalysisResult, DepartmentAnalysis, BurdenScore
    from .shift_transfer import TransferAdviceGenerator
except ImportError:
    from analyzer import AnalysisResult, DepartmentAnalysis, BurdenScore
    from shift_transfer import TransferAdviceGenerator


class CLIReporter:
    """
    CLI 彩色报告输出器

    使用 rich 库生成格式化的终端输出。
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()

    def print_summary(self, result: AnalysisResult) -> None:
        """
        打印科室公平性综合摘要

        Args:
            result: 分析结果
        """
        if not result.success:
            self.console.print("[red]分析失败：[/red]")
            for err in result.errors:
                self.console.print(f"  - {err}")
            return

        self.console.print()
        self.console.print(Panel.fit(
            "[bold cyan]护理排班公平性量化报告[/bold cyan]",
            border_style="cyan"
        ))
        self.console.print()

        # 整体统计
        stats_table = Table(box=box.ROUNDED, show_header=False)
        stats_table.add_column("指标", style="bold")
        stats_table.add_column("数值", style="cyan")

        stats_table.add_row("总护士人数", str(result.total_nurses))
        stats_table.add_row("总排班记录", str(result.total_records))
        stats_table.add_row("涉及科室", ", ".join(result.departments) if result.departments else "无")
        stats_table.add_row("整体基尼系数", f"{result.overall_gini:.4f}")
        stats_table.add_row("综合公平性评分", f"{result.overall_fairness_score:.1f} / 100")

        self.console.print(Panel(stats_table, title="[bold]整体概览[/bold]", border_style="green"))
        self.console.print()

        # 公平性评判
        fairness_level = self._get_fairness_level(result.overall_gini)
        fairness_color = self._get_fairness_color(result.overall_gini)
        self.console.print(f"{fairness_color}公平性评价：{fairness_level}[/{fairness_color}]")
        self.console.print()

        # 科室详情
        if result.department_analyses:
            self._print_department_details(result.department_analyses)

        # 苦值 Top/Bottom
        self._print_top_bottom(result.all_burden_scores)

        # 调整建议
        self._print_suggestions(result)

        # 调拨建议
        self._print_transfer_advice(result)

    def _print_department_details(self, dept_analyses: List[DepartmentAnalysis]) -> None:
        """打印各科室详情"""
        table = Table(
            title="[bold]各科室公平性详情[/bold]",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold magenta"
        )
        table.add_column("科室", style="cyan")
        table.add_column("人数", justify="center")
        table.add_column("基尼系数", justify="center")
        table.add_column("公平评分", justify="center")
        table.add_column("评价", justify="center")

        for dept in dept_analyses:
            level = self._get_fairness_level(dept.gini_coefficient)
            color = self._get_fairness_color(dept.gini_coefficient)
            table.add_row(
                dept.department,
                str(dept.total_nurses),
                f"{dept.gini_coefficient:.4f}",
                f"{dept.fairness_score:.1f}",
                f"{color}{level}[/{color}]"
            )

        self.console.print(table)
        self.console.print()

    def _print_top_bottom(self, all_burden_scores: List[BurdenScore]) -> None:
        """打印苦值最高/最低 3 人"""
        if not all_burden_scores:
            return

        # 排序
        sorted_scores = sorted(all_burden_scores, key=lambda x: x.normalized_score, reverse=True)
        top_3 = sorted_scores[:3]
        bottom_3 = sorted(sorted_scores[-3:], key=lambda x: x.normalized_score) if len(sorted_scores) >= 3 else sorted_scores

        # Top 3
        top_table = Table(
            title="[bold]苦值最高的前 3 名[/bold]",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold red"
        )
        top_table.add_column("排名", justify="center", style="red")
        top_table.add_column("工号", style="cyan")
        top_table.add_column("姓名", style="cyan")
        top_table.add_column("苦值分", justify="right", style="red bold")

        for i, bs in enumerate(top_3, 1):
            top_table.add_row(str(i), bs.nurse_id, bs.nurse_name or "-", f"{bs.normalized_score:.1f}")

        self.console.print(top_table)
        self.console.print()

        # Bottom 3
        bottom_table = Table(
            title="[bold]苦值最低的前 3 名[/bold]",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold green"
        )
        bottom_table.add_column("排名", justify="center", style="green")
        bottom_table.add_column("工号", style="cyan")
        bottom_table.add_column("姓名", style="cyan")
        bottom_table.add_column("苦值分", justify="right", style="green bold")

        for i, bs in enumerate(bottom_3, 1):
            bottom_table.add_row(str(i), bs.nurse_id, bs.nurse_name or "-", f"{bs.normalized_score:.1f}")

        self.console.print(bottom_table)
        self.console.print()

    def _print_suggestions(self, result: AnalysisResult) -> None:
        """打印调整建议"""
        suggestions: List[str] = []

        # 基于基尼系数的建议
        if result.overall_gini > 0.4:
            suggestions.append("⚠️ 基尼系数偏高（>0.4），建议进行排班调整")
        elif result.overall_gini > 0.3:
            suggestions.append("📋 基尼系数偏高（>0.3），可适当平衡夜班分配")

        # 基于苦值差异的建议
        if result.all_burden_scores and len(result.all_burden_scores) >= 2:
            scores = [b.normalized_score for b in result.all_burden_scores]
            max_score = max(scores)
            min_score = min(scores)
            if max_score - min_score > 50:
                suggestions.append("⚡ 苦值差异过大（>50分），建议将高苦值护士的夜班转移给低苦值护士")

        # 科室建议
        for dept in result.department_analyses:
            if dept.gini_coefficient > 0.4:
                suggestions.append(f"🏥 科室「{dept.department}」基尼系数偏高（{dept.gini_coefficient:.2f}），建议优先调整")

        if not suggestions:
            suggestions.append("✅ 排班分配较为公平，无需大规模调整")

        suggestions_text = "\n".join(f"  {s}" for s in suggestions)

        self.console.print(Panel(
            suggestions_text,
            title="[bold]调整建议[/bold]",
            border_style="yellow",
            padding=(1, 1)
        ))
        self.console.print()

    def _print_transfer_advice(self, result: AnalysisResult) -> None:
        """打印调拨建议"""
        # 生成调拨建议
        advice_generator = TransferAdviceGenerator(burden_gap_threshold=15.0)
        advice_result = advice_generator.generate_advice(result)

        if not advice_result.success:
            return

        if advice_result.total_advice_count == 0:
            self.console.print(Panel(
                "  ✅ 当前排班分配较为均衡，无需大规模调拨",
                title="[bold]调拨建议[/bold]",
                border_style="blue",
                padding=(1, 1)
            ))
        else:
            # 构建调拨建议表格
            table = Table(
                box=box.ROUNDED,
                show_header=True,
                header_style="bold blue"
            )
            table.add_column("调出", style="red bold")
            table.add_column("苦值", justify="right", style="red")
            table.add_column("科室", style="dim")
            table.add_column("→", justify="center", style="cyan")
            table.add_column("调入", style="green bold")
            table.add_column("苦值", justify="right", style="green")
            table.add_column("科室", style="dim")
            table.add_column("建议转移夜班", justify="center", style="yellow")

            for advice in advice_result.advice_list:
                table.add_row(
                    advice.from_nurse_name,
                    f"{self._get_nurse_burden(advice.from_nurse_id, result):.1f}",
                    advice.from_department,
                    "→",
                    advice.to_nurse_name,
                    f"{self._get_nurse_burden(advice.to_nurse_id, result):.1f}",
                    advice.to_department,
                    str(advice.suggested_transfer_count)
                )

            self.console.print(Panel(
                table,
                title=f"[bold]调拨建议（{advice_result.summary}）[/bold]",
                border_style="blue",
                padding=(1, 1)
            ))

        self.console.print()

    @staticmethod
    def _get_nurse_burden(nurse_id: str, result: AnalysisResult) -> float:
        """根据护士ID获取苦值分数"""
        for bs in result.all_burden_scores:
            if bs.nurse_id == nurse_id:
                return bs.normalized_score
        return 0.0

    def print_personal_detail(self, burden_score: BurdenScore) -> None:
        """
        打印单个护士的苦值分解详情

        Args:
            burden_score: 单个护士的苦值分解
        """
        self.console.print()
        self.console.print(Panel.fit(
            f"[bold cyan]护士苦值详情：{burden_score.nurse_name or burden_score.nurse_id}[/bold cyan]",
            border_style="cyan"
        ))
        self.console.print()

        # 基本信息
        info_table = Table(box=box.ROUNDED, show_header=False)
        info_table.add_column("项目", style="bold")
        info_table.add_column("数值", style="cyan")

        info_table.add_row("工号", burden_score.nurse_id)
        info_table.add_row("姓名", burden_score.nurse_name or "-")
        info_table.add_row("夜班次数", str(burden_score.night_shift_count))
        info_table.add_row("节假日班次数", str(burden_score.holiday_shift_count))
        info_table.add_row("连班次数", str(burden_score.consecutive_shift_count))
        info_table.add_row("请假次数", str(burden_score.leave_count))

        self.console.print(info_table)
        self.console.print()

        # 苦值分解
        detail_table = Table(box=box.ROUNDED, show_header=False)
        detail_table.add_column("苦值因子", style="bold")
        detail_table.add_column("计算方式", style="dim")
        detail_table.add_column("贡献分", justify="right", style="cyan")

        night_contrib = burden_score.night_shift_count * burden_score.night_shift_weight
        holiday_contrib = burden_score.holiday_shift_count * burden_score.holiday_weight
        consecutive_contrib = burden_score.consecutive_shift_count * burden_score.consecutive_penalty
        leave_deduct = burden_score.leave_count * burden_score.leave_deduction

        detail_table.add_row(
            "夜班",
            f"{burden_score.night_shift_count} × {burden_score.night_shift_weight}",
            f"+{night_contrib:.1f}"
        )
        detail_table.add_row(
            "节假日班",
            f"{burden_score.holiday_shift_count} × {burden_score.holiday_weight}",
            f"+{holiday_contrib:.1f}"
        )
        detail_table.add_row(
            "连班",
            f"{burden_score.consecutive_shift_count} × {burden_score.consecutive_penalty}",
            f"+{consecutive_contrib:.1f}"
        )
        detail_table.add_row(
            "请假扣除",
            f"{burden_score.leave_count} × {burden_score.leave_deduction}",
            f"-{leave_deduct:.1f}"
        )
        detail_table.add_row(
            "[bold]原始苦值[/bold]",
            "",
            f"[bold]{burden_score.raw_score:.1f}[/bold]"
        )
        detail_table.add_row(
            "[bold]标准化苦值 (0-100)[/bold]",
            "",
            f"[bold cyan]{burden_score.normalized_score:.1f}[/bold cyan]"
        )

        self.console.print(Panel(detail_table, title="[bold]苦值分解[/bold]", border_style="green"))
        self.console.print()

    def quick_top(self, result: AnalysisResult, n: int = 5) -> None:
        """
        快速输出苦值最高的 N 个人

        Args:
            result: 分析结果
            n: 输出人数
        """
        if not result.success or not result.all_burden_scores:
            self.console.print("[yellow]无可用数据[/yellow]")
            return

        sorted_scores = sorted(result.all_burden_scores, key=lambda x: x.normalized_score, reverse=True)
        top_n = sorted_scores[:n]

        table = Table(
            title=f"[bold red]苦值最高的前 {n} 名[/bold red]",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold red"
        )
        table.add_column("排名", justify="center", style="red")
        table.add_column("工号", style="cyan")
        table.add_column("姓名", style="cyan")
        table.add_column("苦值分", justify="right", style="red bold")
        table.add_column("夜班", justify="right")
        table.add_column("节假日", justify="right")
        table.add_column("连班", justify="right")

        for i, bs in enumerate(top_n, 1):
            table.add_row(
                str(i),
                bs.nurse_id,
                bs.nurse_name or "-",
                f"{bs.normalized_score:.1f}",
                str(bs.night_shift_count),
                str(bs.holiday_shift_count),
                str(bs.consecutive_shift_count)
            )

        self.console.print()
        self.console.print(table)
        self.console.print()

    def quick_bottom(self, result: AnalysisResult, n: int = 5) -> None:
        """
        快速输出苦值最低的 N 个人

        Args:
            result: 分析结果
            n: 输出人数
        """
        if not result.success or not result.all_burden_scores:
            self.console.print("[yellow]无可用数据[/yellow]")
            return

        sorted_scores = sorted(result.all_burden_scores, key=lambda x: x.normalized_score, reverse=True)
        bottom_n = sorted_scores[-n:] if len(sorted_scores) >= n else sorted_scores
        bottom_n = sorted(bottom_n, key=lambda x: x.normalized_score)  # 从低到高

        table = Table(
            title=f"[bold green]苦值最低的前 {n} 名[/bold green]",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold green"
        )
        table.add_column("排名", justify="center", style="green")
        table.add_column("工号", style="cyan")
        table.add_column("姓名", style="cyan")
        table.add_column("苦值分", justify="right", style="green bold")
        table.add_column("夜班", justify="right")
        table.add_column("节假日", justify="right")
        table.add_column("连班", justify="right")

        for i, bs in enumerate(bottom_n, 1):
            table.add_row(
                str(i),
                bs.nurse_id,
                bs.nurse_name or "-",
                f"{bs.normalized_score:.1f}",
                str(bs.night_shift_count),
                str(bs.holiday_shift_count),
                str(bs.consecutive_shift_count)
            )

        self.console.print()
        self.console.print(table)
        self.console.print()

    def export_csv(self, result: AnalysisResult, output_path: str) -> None:
        """
        导出个人苦值明细表为 CSV

        Args:
            result: 分析结果
            output_path: 输出文件路径
        """
        import csv
        from pathlib import Path

        if not result.success or not result.all_burden_scores:
            self.console.print("[yellow]无可用数据导出[/yellow]")
            return

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(output_file, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "工号", "姓名", "科室",
                "夜班次数", "节假日班次数", "连班次数", "请假次数",
                "原始苦值", "标准化苦值"
            ])

            for bs in sorted(result.all_burden_scores, key=lambda x: x.normalized_score, reverse=True):
                writer.writerow([
                    bs.nurse_id,
                    bs.nurse_name or "",
                    "",  # 科室信息在 result 中需要单独获取
                    bs.night_shift_count,
                    bs.holiday_shift_count,
                    bs.consecutive_shift_count,
                    bs.leave_count,
                    f"{bs.raw_score:.2f}",
                    f"{bs.normalized_score:.2f}"
                ])

        self.console.print(f"[green]CSV 已导出：{output_file}[/green]")

    def export_excel(self, result: AnalysisResult, output_path: str) -> None:
        """
        导出科室统计摘要为 Excel

        Args:
            result: 分析结果
            output_path: 输出文件路径
        """
        from pathlib import Path

        try:
            import openpyxl
            from openpyxl.styles import Font, Alignment, PatternFill
        except ImportError:
            self.console.print("[yellow]需要安装 openpyxl 才能导出 Excel：pip install openpyxl[/yellow]")
            return

        if not result.success:
            self.console.print("[yellow]无可用数据导出[/yellow]")
            return

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()

        # 科室汇总 sheet
        ws_summary = wb.active
        ws_summary.title = "科室汇总"

        # 标题行
        headers = ["科室", "护士人数", "基尼系数", "公平性评分", "平均苦值"]
        ws_summary.append(headers)

        # 数据行
        for dept in result.department_analyses:
            ws_summary.append([
                dept.department,
                dept.total_nurses,
                round(dept.gini_coefficient, 4),
                round(dept.fairness_score, 2),
                round(dept.average_burden, 2)
            ])

        # 整体汇总
        ws_summary.append([])
        ws_summary.append(["整体汇总"])
        ws_summary.append(["总人数", result.total_nurses])
        ws_summary.append(["总记录数", result.total_records])
        ws_summary.append(["整体基尼系数", round(result.overall_gini, 4)])
        ws_summary.append(["综合公平性评分", round(result.overall_fairness_score, 2)])

        # 个人苦值 sheet
        ws_detail = wb.create_sheet("个人苦值明细")

        headers = ["工号", "姓名", "夜班次数", "节假日班", "连班次数", "请假次数", "原始苦值", "标准化苦值"]
        ws_detail.append(headers)

        for bs in sorted(result.all_burden_scores, key=lambda x: x.normalized_score, reverse=True):
            ws_detail.append([
                bs.nurse_id,
                bs.nurse_name or "",
                bs.night_shift_count,
                bs.holiday_shift_count,
                bs.consecutive_shift_count,
                bs.leave_count,
                round(bs.raw_score, 2),
                round(bs.normalized_score, 2)
            ])

        wb.save(output_file)
        self.console.print(f"[green]Excel 已导出：{output_file}[/green]")

    @staticmethod
    def _get_fairness_level(gini: float) -> str:
        """根据基尼系数返回公平性评价"""
        if gini < 0.2:
            return "非常公平"
        elif gini < 0.3:
            return "较为公平"
        elif gini < 0.4:
            return "基本公平"
        elif gini < 0.5:
            return "不够公平"
        else:
            return "严重不公平"

    @staticmethod
    def _get_fairness_color(gini: float) -> str:
        """根据基尼系数返回 rich 颜色"""
        if gini < 0.2:
            return "[bold green]"
        elif gini < 0.3:
            return "[green]"
        elif gini < 0.4:
            return "[yellow]"
        elif gini < 0.5:
            return "[red]"
        else:
            return "[bold red]"