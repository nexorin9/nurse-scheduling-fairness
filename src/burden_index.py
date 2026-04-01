"""
苦值指数计算模块

计算每个护士的苦值指数，综合考虑：
- 夜班权重 * 夜班次数
- 节假日权重 * 节假日次数
- 连班惩罚
- 请假扣除
最终标准化到 0-100 分
"""

from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime, date


@dataclass
class BurdenScore:
    """单个护士的苦值分解"""
    nurse_id: str
    nurse_name: str
    department: str  # 科室名称
    night_shift_count: int
    holiday_shift_count: int
    consecutive_shift_count: int
    consecutive_night_count: int  # 连续夜班天数
    weekend_shift_count: int      # 周末班次
    leave_count: int
    night_shift_weight: float  # 夜班权重
    holiday_weight: float       # 节假日权重
    consecutive_penalty: float  # 连班惩罚
    leave_deduction: float      # 请假扣除
    continuous_night_penalty: float  # 连续夜班惩罚
    weekend_weight: float        # 周末权重
    department_multiplier: float  # 科室系数
    raw_score: float            # 原始苦值（标准化前）
    normalized_score: float     # 标准化后（0-100）


class BurdenCalculator:
    """
    苦值指数计算器

    苦值因子（可通过配置覆盖）：
        night_shift_weight: 夜班权重（默认 3）
        holiday_weight: 节假日权重（默认 2）
        consecutive_penalty: 连班惩罚系数（默认 1.5）
        leave_deduction: 请假扣除系数（默认 0.5）
        continuous_night_penalty: 连续夜班惩罚系数（默认 0.5/天）
        weekend_weight: 周末权重（默认 1.5）
        department_multipliers: 科室系数字典（默认 ICU=1.3, 急诊=1.4, 普通=1.0）
    """

    # 默认科室系数
    DEFAULT_DEPARTMENT_MULTIPLIERS = {
        "ICU": 1.3,
        "急诊": 1.4,
        "普通": 1.0,
    }

    def __init__(
        self,
        night_shift_weight: float = 3.0,
        holiday_weight: float = 2.0,
        consecutive_penalty: float = 1.5,
        leave_deduction: float = 0.5,
        continuous_night_penalty: float = 0.5,
        weekend_weight: float = 1.5,
        department_multipliers: Optional[Dict[str, float]] = None,
    ):
        self.night_shift_weight = night_shift_weight
        self.holiday_weight = holiday_weight
        self.consecutive_penalty = consecutive_penalty
        self.leave_deduction = leave_deduction
        self.continuous_night_penalty = continuous_night_penalty
        self.weekend_weight = weekend_weight
        self.department_multipliers = department_multipliers or self.DEFAULT_DEPARTMENT_MULTIPLIERS.copy()

    def _compute_continuous_night_penalty(self, consecutive_night_count: int) -> float:
        """
        计算连续夜班惩罚

        公式：连续夜班天数 × 连续夜班惩罚系数
        连续3夜班起开始计算惩罚
        """
        if consecutive_night_count <= 2:
            return 0.0
        # 从第3天开始，每多1天加惩罚
        return (consecutive_night_count - 2) * self.continuous_night_penalty

    def _compute_weekend_weight(self, weekend_shift_count: int) -> float:
        """
        计算周末班次加权

        公式：周末班次 × 周末权重
        """
        return weekend_shift_count * self.weekend_weight

    def _get_department_multiplier(self, department: str) -> float:
        """
        获取科室系数

        未知科室返回 1.0（普通科室）
        """
        return self.department_multipliers.get(department, 1.0)

    def compute_raw_score(
        self,
        night_shift_count: int,
        holiday_shift_count: int,
        consecutive_shift_count: int,
        consecutive_night_count: int,
        weekend_shift_count: int,
        leave_count: int,
        department: str = "普通",
    ) -> float:
        """
        计算单个护士的原始苦值

        公式：(夜班×夜班权重 + 节假日×节假日权重 + 连班×连班惩罚
              + 连续夜班惩罚 + 周末×周末权重) × 科室系数
              - 请假×请假扣除
        """
        # 基础苦值
        base_score = (
            night_shift_count * self.night_shift_weight
            + holiday_shift_count * self.holiday_weight
            + consecutive_shift_count * self.consecutive_penalty
            + self._compute_continuous_night_penalty(consecutive_night_count)
            + self._compute_weekend_weight(weekend_shift_count)
        )

        # 应用科室系数
        dept_multiplier = self._get_department_multiplier(department)
        score = base_score * dept_multiplier

        # 扣除请假
        score -= leave_count * self.leave_deduction

        return max(0.0, score)

    def _normalize(self, scores: List[float]) -> List[float]:
        """
        Min-Max 标准化到 0-100

        - 若所有原始分均为 0，返回全 0
        - 若所有原始分相等（无差异），返回全 50（中间值）
        - 否则：(x - min) / (max - min) * 100
        """
        if not scores:
            return []

        min_score = min(scores)
        max_score = max(scores)

        # 全为 0
        if max_score == 0.0:
            return [0.0] * len(scores)

        # 无差异（全部相等）
        if min_score == max_score:
            return [50.0] * len(scores)

        # 正常标准化
        return [(s - min_score) / (max_score - min_score) * 100.0 for s in scores]

    def calculate(
        self,
        nurse_data: List[Dict],
    ) -> List[BurdenScore]:
        """
        计算所有护士的苦值指数

        nurse_data: List[Dict]，每个 dict 包含：
            - nurse_id: str
            - nurse_name: str
            - night_shift_count: int
            - holiday_shift_count: int
            - consecutive_shift_count: int
            - leave_count: int
        """
        if not nurse_data:
            return []

        # 计算原始分
        raw_scores: List[float] = []
        results: List[BurdenScore] = []

        for nurse in nurse_data:
            department = nurse.get("department", "普通")
            consecutive_night_count = nurse.get("consecutive_night_count", 0)
            weekend_shift_count = nurse.get("weekend_shift_count", 0)

            raw = self.compute_raw_score(
                night_shift_count=nurse.get("night_shift_count", 0),
                holiday_shift_count=nurse.get("holiday_shift_count", 0),
                consecutive_shift_count=nurse.get("consecutive_shift_count", 0),
                consecutive_night_count=consecutive_night_count,
                weekend_shift_count=weekend_shift_count,
                leave_count=nurse.get("leave_count", 0),
                department=department,
            )
            raw_scores.append(raw)
            dept_multiplier = self._get_department_multiplier(department)
            results.append(
                BurdenScore(
                    nurse_id=nurse["nurse_id"],
                    nurse_name=nurse.get("nurse_name", ""),
                    department=department,
                    night_shift_count=nurse.get("night_shift_count", 0),
                    holiday_shift_count=nurse.get("holiday_shift_count", 0),
                    consecutive_shift_count=nurse.get("consecutive_shift_count", 0),
                    consecutive_night_count=consecutive_night_count,
                    weekend_shift_count=weekend_shift_count,
                    leave_count=nurse.get("leave_count", 0),
                    night_shift_weight=self.night_shift_weight,
                    holiday_weight=self.holiday_weight,
                    consecutive_penalty=self.consecutive_penalty,
                    leave_deduction=self.leave_deduction,
                    continuous_night_penalty=self.continuous_night_penalty,
                    weekend_weight=self.weekend_weight,
                    department_multiplier=dept_multiplier,
                    raw_score=raw,
                    normalized_score=0.0,  # 临时值，后面替换
                )
            )

        # 标准化
        normalized = self._normalize(raw_scores)

        # 回填标准化分
        for i, burden in enumerate(results):
            burden.normalized_score = normalized[i]

        return results
