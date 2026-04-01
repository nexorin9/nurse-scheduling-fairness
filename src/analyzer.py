"""
公平性综合分析引擎

整合 BurdenCalculator 和 gini_coefficient，输出：
- 科室整体公平性评分
- 个人苦值排名
- 基尼系数
"""

from typing import Dict, List, Optional, Tuple, Union, Any
from dataclasses import dataclass

try:
    from .burden_index import BurdenCalculator, BurdenScore
    from .gini import gini_coefficient
    from .data_loader import SchedulingDataLoader, load_scheduling_data, LoadResult
except ImportError:
    from burden_index import BurdenCalculator, BurdenScore
    from gini import gini_coefficient
    from data_loader import SchedulingDataLoader, load_scheduling_data, LoadResult


@dataclass
class DepartmentAnalysis:
    """单个科室的分析结果"""
    department: str
    gini_coefficient: float
    fairness_score: float  # 100 - gini * 100，综合公平性评分
    total_nurses: int
    average_burden: float
    burden_scores: List[BurdenScore]
    top_burden_nurses: List[BurdenScore]  # 苦值最高的3人
    bottom_burden_nurses: List[BurdenScore]  # 苦值最低的3人


@dataclass
class MonthlyTrend:
    """月度苦值趋势"""
    month: str  # "2025-01" 格式
    month_label: str  # "1月" 格式
    average_burden: float
    gini_coefficient: float
    fairness_score: float
    total_nurses: int
    nurse_burdens: List[BurdenScore]  # 该月每个护士的苦值


@dataclass
class AnalysisResult:
    """完整分析结果"""
    success: bool
    total_nurses: int
    total_records: int
    departments: List[str]
    overall_gini: float
    overall_fairness_score: float
    department_analyses: List[DepartmentAnalysis]
    all_burden_scores: List[BurdenScore]
    monthly_trends: List[MonthlyTrend]  # 月度趋势列表
    errors: List[str]


class FairnessAnalyzer:
    """
    排班公平性综合分析器

    功能：
    1. 加载排班数据
    2. 计算每个护士的苦值指数
    3. 计算科室基尼系数
    4. 生成综合公平性评分
    """

    def __init__(
        self,
        night_shift_weight: float = 3.0,
        holiday_weight: float = 2.0,
        consecutive_penalty: float = 1.5,
        leave_deduction: float = 0.5,
    ):
        self.burden_calculator = BurdenCalculator(
            night_shift_weight=night_shift_weight,
            holiday_weight=holiday_weight,
            consecutive_penalty=consecutive_penalty,
            leave_deduction=leave_deduction,
        )
        self._data: List[Dict] = []
        self._departments: List[str] = []

    def analyze(
        self,
        data_source: Union[str, List[Dict], LoadResult, Any],
    ) -> AnalysisResult:
        """
        分析排班数据

        Args:
            data_source: CSV 或 Excel 文件路径，或 DataFrame/List[Dict]/LoadResult

        Returns:
            AnalysisResult: 包含科室分析、个人苦值排名等
        """
        errors: List[str] = []

        # 判断输入类型
        if isinstance(data_source, LoadResult):
            # 直接是 LoadResult
            load_result = data_source
        elif isinstance(data_source, str):
            # 文件路径
            load_result = load_scheduling_data(data_source)
        elif isinstance(data_source, list):
            # 已经是处理后的数据列表
            load_result = LoadResult(
                success=True,
                data=data_source,
                total_rows=len(data_source),
                valid_rows=len(data_source),
                invalid_rows=0,
                errors=[],
                column_mapping={},
            )
        else:
            # 假设是 DataFrame，转换为列表
            try:
                import pandas as pd
                if isinstance(data_source, pd.DataFrame):
                    data_source = data_source.to_dict("records")
                    load_result = LoadResult(
                        success=True,
                        data=data_source,
                        total_rows=len(data_source),
                        valid_rows=len(data_source),
                        invalid_rows=0,
                        errors=[],
                        column_mapping={},
                    )
                else:
                    load_result = LoadResult(
                        success=False,
                        data=[],
                        total_rows=0,
                        valid_rows=0,
                        invalid_rows=0,
                        errors=["不支持的数据类型"],
                        column_mapping={},
                    )
            except ImportError:
                load_result = LoadResult(
                    success=False,
                    data=[],
                    total_rows=0,
                    valid_rows=0,
                    invalid_rows=0,
                    errors=["无法导入 pandas"],
                    column_mapping={},
                )
        if not load_result.success:
            return AnalysisResult(
                success=False,
                total_nurses=0,
                total_records=0,
                departments=[],
                overall_gini=0.0,
                overall_fairness_score=0.0,
                department_analyses=[],
                all_burden_scores=[],
                monthly_trends=[],
                errors=load_result.errors,
            )

        self._data = load_result.data

        # 按科室分组数据
        department_data = self._group_by_department()

        # 分析每个科室
        department_analyses: List[DepartmentAnalysis] = []
        all_burden_scores: List[BurdenScore] = []

        for dept, records in department_data.items():
            dept_analysis = self._analyze_department(dept, records)
            department_analyses.append(dept_analysis)
            all_burden_scores.extend(dept_analysis.burden_scores)

        # 计算整体基尼系数
        all_scores = [b.normalized_score for b in all_burden_scores]
        overall_gini = gini_coefficient(all_scores)
        overall_fairness_score = 100.0 - overall_gini * 100.0

        # 收集科室列表
        departments = list(department_data.keys())

        # 计算月度趋势
        monthly_trends = self._compute_monthly_trends()

        return AnalysisResult(
            success=True,
            total_nurses=len(all_burden_scores),
            total_records=len(self._data),
            departments=departments,
            overall_gini=overall_gini,
            overall_fairness_score=overall_fairness_score,
            department_analyses=department_analyses,
            all_burden_scores=all_burden_scores,
            monthly_trends=monthly_trends,
            errors=errors if errors else [],
        )

    def _group_by_department(self) -> Dict[str, List[Dict]]:
        """按科室分组数据"""
        grouped: Dict[str, List[Dict]] = {}

        for row in self._data:
            dept = row.get("department", "")
            if not dept:
                dept = "未分科室"
            if dept not in grouped:
                grouped[dept] = []
            grouped[dept].append(row)

        return grouped

    def _analyze_department(
        self,
        department: str,
        records: List[Dict],
    ) -> DepartmentAnalysis:
        """分析单个科室"""
        # 按护士聚合数据
        nurse_stats = self._aggregate_by_nurse(records)

        # 计算苦值
        burden_scores = self.burden_calculator.calculate(nurse_stats)

        # 计算基尼系数
        scores = [b.normalized_score for b in burden_scores]
        gini = gini_coefficient(scores)
        fairness_score = 100.0 - gini * 100.0

        # 计算平均苦值
        avg_burden = sum(scores) / len(scores) if scores else 0.0

        # 排序获取 Top/Bottom
        sorted_scores = sorted(burden_scores, key=lambda x: x.normalized_score, reverse=True)
        top_nurses = sorted_scores[:3]
        bottom_nurses = sorted_scores[-3:] if len(sorted_scores) >= 3 else sorted_scores

        # 逆序排列 bottom（从低到高）
        bottom_nurses = sorted(bottom_nurses, key=lambda x: x.normalized_score)

        return DepartmentAnalysis(
            department=department,
            gini_coefficient=gini,
            fairness_score=fairness_score,
            total_nurses=len(burden_scores),
            average_burden=avg_burden,
            burden_scores=burden_scores,
            top_burden_nurses=top_nurses,
            bottom_burden_nurses=bottom_nurses,
        )

    def _aggregate_by_nurse(self, records: List[Dict]) -> List[Dict]:
        """按护士聚合排班记录"""
        from collections import defaultdict

        nurse_stats: Dict[str, Dict] = defaultdict(lambda: {
            "nurse_id": "",
            "nurse_name": "",
            "night_shift_count": 0,
            "holiday_shift_count": 0,
            "consecutive_shift_count": 0,
            "leave_count": 0,
            "total_shifts": 0,
        })

        # 按日期和护士排序，用于计算连班
        sorted_records = sorted(records, key=lambda x: (x.get("nurse_id", ""), x.get("date", "")))

        prev_record: Optional[Dict] = None

        for record in sorted_records:
            nurse_id = record.get("nurse_id", "")
            if not nurse_id:
                continue

            stats = nurse_stats[nurse_id]
            stats["nurse_id"] = nurse_id
            stats["nurse_name"] = record.get("name", "") or stats["nurse_name"]

            shift_type = record.get("shift_type", "")
            is_holiday = record.get("is_holiday", False)
            is_weekend = record.get("is_weekend", False)

            stats["total_shifts"] += 1

            # 夜班
            if shift_type == "夜班":
                stats["night_shift_count"] += 1

            # 请假
            if shift_type in ["病假", "事假", "年假", "婚假", "产假", "陪产假", "丧假", "工伤"]:
                stats["leave_count"] += 1

            # 节假日班
            if is_holiday and shift_type not in ["休息", "病假", "事假", "年假", "婚假", "产假", "陪产假", "丧假", "工伤"]:
                stats["holiday_shift_count"] += 1

            # 连班判断（连续两天有班次，排除休息/请假）
            if prev_record:
                if (prev_record.get("nurse_id") == nurse_id and
                    prev_record.get("shift_type") not in ["休息", "病假", "事假", "年假", "婚假", "产假", "陪产假", "丧假", "工伤"] and
                    shift_type not in ["休息", "病假", "事假", "年假", "婚假", "产假", "陪产假", "丧假", "工伤"]):
                    stats["consecutive_shift_count"] += 1

            prev_record = record

        return list(nurse_stats.values())

    def _compute_monthly_trends(self) -> List[MonthlyTrend]:
        """
        计算月度苦值趋势

        按月份聚合数据，计算每个月的平均苦值和基尼系数
        """
        from collections import defaultdict
        from datetime import datetime

        # 按月份分组
        monthly_data: Dict[str, List[Dict]] = defaultdict(list)

        for row in self._data:
            date_str = row.get("date", "")
            if date_str:
                # 提取年月
                if isinstance(date_str, str) and len(date_str) >= 7:
                    month_key = date_str[:7]  # "2025-01"
                else:
                    continue
                monthly_data[month_key].append(row)

        # 计算每月趋势
        monthly_trends: List[MonthlyTrend] = []

        for month_key in sorted(monthly_data.keys()):
            records = monthly_data[month_key]

            # 按护士聚合该月数据
            nurse_stats = self._aggregate_by_nurse(records)

            # 添加科室信息
            for nurse in nurse_stats:
                # 从原始记录中找到该护士的科室
                for r in records:
                    if r.get("nurse_id") == nurse["nurse_id"]:
                        nurse["department"] = r.get("department", "普通")
                        break

            # 计算苦值
            burden_scores = self.burden_calculator.calculate(nurse_stats)

            # 计算基尼系数
            scores = [b.normalized_score for b in burden_scores]
            gini = gini_coefficient(scores) if scores else 0.0
            fairness_score = 100.0 - gini * 100.0
            avg_burden = sum(scores) / len(scores) if scores else 0.0

            # 生成月份标签
            if month_key.startswith("2025-"):
                month_num = int(month_key.split("-")[1])
                month_label = f"{month_num}月"
            else:
                month_label = month_key

            monthly_trends.append(MonthlyTrend(
                month=month_key,
                month_label=month_label,
                average_burden=avg_burden,
                gini_coefficient=gini,
                fairness_score=fairness_score,
                total_nurses=len(burden_scores),
                nurse_burdens=burden_scores,
            ))

        return monthly_trends


def analyze_scheduling_fairness(
    data_source: str,
    night_shift_weight: float = 3.0,
    holiday_weight: float = 2.0,
    consecutive_penalty: float = 1.5,
    leave_deduction: float = 0.5,
) -> AnalysisResult:
    """
    便捷函数：分析排班公平性

    Args:
        data_source: CSV 或 Excel 文件路径
        night_shift_weight: 夜班权重
        holiday_weight: 节假日权重
        consecutive_penalty: 连班惩罚系数
        leave_deduction: 请假扣除系数

    Returns:
        AnalysisResult
    """
    analyzer = FairnessAnalyzer(
        night_shift_weight=night_shift_weight,
        holiday_weight=holiday_weight,
        consecutive_penalty=consecutive_penalty,
        leave_deduction=leave_deduction,
    )
    return analyzer.analyze(data_source)