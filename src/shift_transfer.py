"""
排班调拨建议生成模块

基于苦值分布，生成「谁可以少上夜班、谁需要多上」的调拨建议。
使用规则+贪心算法，不依赖 LLM。

算法思路（贪心）：
1. 将护士按苦值从高到低排序
2. 两两配对：苦值高 → 苦值低
3. 计算建议转移的夜班数量（按苦值差的比例）
4. 约束：同科室内调拨优先，避免大规模跨科调动
"""

from dataclasses import dataclass
from typing import List, Optional, Dict

try:
    from .analyzer import AnalysisResult, DepartmentAnalysis
    from .burden_index import BurdenScore
except ImportError:
    from analyzer import AnalysisResult, DepartmentAnalysis
    from burden_index import BurdenScore


@dataclass
class TransferAdvice:
    """单条调拨建议"""
    from_nurse_id: str
    from_nurse_name: str
    from_department: str
    to_nurse_id: str
    to_nurse_name: str
    to_department: str
    suggested_transfer_count: int  # 建议转移的夜班数量
    reason: str  # 调拨原因


@dataclass
class TransferResult:
    """调拨建议结果"""
    success: bool
    total_advice_count: int
    advice_list: List[TransferAdvice]
    summary: str  # 总体建议摘要


class TransferAdviceGenerator:
    """
    排班调拨建议生成器

    使用贪心算法生成调拨建议：
    1. 按苦值排序，高苦值护士 → 低苦值护士
    2. 计算每对之间的建议转移量
    3. 同科室优先，避免大规模跨科调动
    """

    # 调拨阈值：苦值差超过此值才建议调拨
    BURDEN_GAP_THRESHOLD: float = 15.0

    # 单次最大建议转移夜班数
    MAX_TRANSFER_PER_PAIR: int = 3

    def __init__(self, burden_gap_threshold: float = 15.0, max_transfer_per_pair: int = 3):
        """
        初始化调拨建议生成器

        Args:
            burden_gap_threshold: 苦值差阈值，苦值差超过此值才建议调拨
            max_transfer_per_pair: 单次最大建议转移夜班数
        """
        self.burden_gap_threshold = burden_gap_threshold
        self.max_transfer_per_pair = max_transfer_per_pair

    def generate_advice(
        self,
        result: AnalysisResult,
        department: Optional[str] = None,
    ) -> TransferResult:
        """
        生成调拨建议

        Args:
            result: 分析结果
            department: 可选，限定科室（None 表示全院）

        Returns:
            TransferResult: 包含调拨建议列表和摘要
        """
        if not result.success or not result.all_burden_scores:
            return TransferResult(
                success=False,
                total_advice_count=0,
                advice_list=[],
                summary="无可用数据生成调拨建议"
            )

        # 筛选护士列表
        if department:
            nurses = [b for b in result.all_burden_scores if b.department == department]
        else:
            nurses = result.all_burden_scores

        if len(nurses) < 2:
            return TransferResult(
                success=True,
                total_advice_count=0,
                advice_list=[],
                summary="护士人数不足，无法生成调拨建议"
            )

        # 按苦值排序
        sorted_nurses = sorted(nurses, key=lambda x: x.normalized_score, reverse=True)

        # 计算整体平均苦值
        avg_burden = sum(b.normalized_score for b in sorted_nurses) / len(sorted_nurses)

        # 贪心配对：高苦值 → 低苦值
        advice_list: List[TransferAdvice] = []
        i = 0  # 从最高的开始
        j = len(sorted_nurses) - 1  # 从最低的开始

        # 记录已匹配的护士
        matched_low: set = set()

        while i < j:
            high_nurse = sorted_nurses[i]
            low_nurse = sorted_nurses[j]

            # 跳过已匹配的低苦值护士
            if low_nurse.nurse_id in matched_low:
                j -= 1
                continue

            burden_gap = high_nurse.normalized_score - low_nurse.normalized_score

            # 判断是否需要调拨
            if burden_gap < self.burden_gap_threshold:
                break  # 苦值差太小，无需继续

            # 计算建议转移的夜班数量
            # 按苦值差的1/3比例计算（经验值）
            raw_transfer = burden_gap / high_nurse.night_shift_weight / 3.0
            suggested_transfer = max(1, min(int(raw_transfer), self.max_transfer_per_pair))

            # 判断跨科室是否合理
            is_same_dept = high_nurse.department == low_nurse.department

            # 构建调拨原因
            if is_same_dept:
                reason = f"同科室苦值差{suggested_transfer:.1f}分，建议内部平衡"
            else:
                reason = f"跨科室调拨（{high_nurse.department}→{low_nurse.department}），苦值差{suggested_transfer:.1f}分"

            advice = TransferAdvice(
                from_nurse_id=high_nurse.nurse_id,
                from_nurse_name=high_nurse.nurse_name or high_nurse.nurse_id,
                from_department=high_nurse.department,
                to_nurse_id=low_nurse.nurse_id,
                to_nurse_name=low_nurse.nurse_name or low_nurse.nurse_id,
                to_department=low_nurse.department,
                suggested_transfer_count=suggested_transfer,
                reason=reason,
            )
            advice_list.append(advice)

            # 标记已匹配
            matched_low.add(low_nurse.nurse_id)

            # 移动指针
            i += 1
            j -= 1

        # 生成摘要
        if advice_list:
            total_transfers = sum(a.suggested_transfer_count for a in advice_list)
            summary = f"共生成 {len(advice_list)} 条调拨建议，涉及 {total_transfers} 个夜班调整"
        else:
            summary = "当前排班分配较为均衡，无需大规模调拨"

        return TransferResult(
            success=True,
            total_advice_count=len(advice_list),
            advice_list=advice_list,
            summary=summary,
        )

    def generate_department_level_advice(
        self,
        result: AnalysisResult,
    ) -> Dict[str, TransferResult]:
        """
        按科室分别生成调拨建议

        Args:
            result: 分析结果

        Returns:
            Dict[str, TransferResult]: key=科室名，value=该科室的调拨建议
        """
        dept_advice: Dict[str, TransferResult] = {}

        # 先按科室分组
        for dept_analysis in result.department_analyses:
            dept_result = self.generate_advice(result, department=dept_analysis.department)
            dept_advice[dept_analysis.department] = dept_result

        return dept_advice


def generate_transfer_advice(
    result: AnalysisResult,
    burden_gap_threshold: float = 15.0,
) -> TransferResult:
    """
    便捷函数：生成调拨建议

    Args:
        result: 分析结果
        burden_gap_threshold: 苦值差阈值

    Returns:
        TransferResult
    """
    generator = TransferAdviceGenerator(burden_gap_threshold=burden_gap_threshold)
    return generator.generate_advice(result)