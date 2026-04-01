"""
基尼系数计算模块

计算科室护士间苦值分配的公平度：
- 0 = 完全公平（所有护士苦值相等）
- 1 = 完全不公平（一个护士承担所有苦值）

基于洛伦兹曲线和基尼系数的标准算法实现。
"""

from typing import List


def gini_coefficient(values: List[float]) -> float:
    """
    计算基尼系数

    算法：基于洛伦兹曲线面积法
    Gini = 1 - (2 * A) / (n * μ)
    其中 A = 洛伦兹曲线下方的面积

    另一种实现（更直观）：
    Gini = Σ(i=1 to n) Σ(j=1 to n) |x_i - x_j| / (2 * n^2 * μ)

    参数：
        values: List[float] - 苦值列表（如每个护士的标准化苦值分）

    返回：
        float - 基尼系数，范围 [0, 1]
        - 0 表示完全公平
        - 1 表示完全不公平
    """
    if not values:
        return 0.0

    # 过滤掉负值和无效值
    values = [v for v in values if v >= 0]

    if not values:
        return 0.0

    # 只有一个值或所有值相等，基尼系数为 0
    n = len(values)
    if n == 1:
        return 0.0

    # 检查是否所有值都相等
    first_val = values[0]
    if all(v == first_val for v in values):
        return 0.0

    # 对数值升序排列
    sorted_values = sorted(values)
    n = len(sorted_values)

    # 使用标准公式计算基尼系数
    # Gini = (2 * Σ(i * x_i)) / (n * Σx_i) - (n+1)/n
    # 其中 i 从 1 到 n

    sum_xi = sum(sorted_values)
    if sum_xi == 0:
        # 所有值都为0，完全公平
        return 0.0

    sum_i_xi = sum((i + 1) * sorted_values[i] for i in range(n))

    gini = (2 * sum_i_xi) / (n * sum_xi) - (n + 1) / n

    # 确保结果在 [0, 1] 范围内
    return max(0.0, min(1.0, gini))


def _sort_and_compute(values: List[float]) -> float:
    """
    排序后计算基尼系数（内部方法）

    这是 gini_coefficient 的核心实现：
    1. 将数值升序排列
    2. 计算洛伦兹曲线下方面积
    3. 计算基尼系数

    参数：
        values: List[float] - 待计算的数值列表

    返回：
        float - 基尼系数
    """
    if not values:
        return 0.0

    # 升序排列
    sorted_values = sorted(values)
    n = len(sorted_values)

    if n == 1:
        return 0.0

    # 检查是否所有值都相等
    first_val = sorted_values[0]
    if all(v == first_val for v in sorted_values):
        return 0.0

    # 计算累计和
    cumsum = 0.0
    sum_xi = sum(sorted_values)

    if sum_xi == 0:
        return 0.0

    # 洛伦兹曲线下方面积 A
    # 使用梯形法则近似：A = Σ(0.5 * (y_i + y_{i-1}) * (x_i - x_{i-1}))
    # 归一化后：每个 x 间距为 1/n
    # y_i = Σx_i / Σx

    lorenz_area = 0.0
    for i in range(n):
        cumsum += sorted_values[i]
        # y_i = cumsum / sum_xi
        # 梯形面积 = 0.5 * (y_{i-1} + y_i) * (1/n)
        if i == 0:
            lorenz_area += 0.5 * (cumsum / sum_xi) * (1 / n)
        else:
            prev_cumsum = cumsum - sorted_values[i]
            lorenz_area += 0.5 * ((prev_cumsum / sum_xi) + (cumsum / sum_xi)) * (1 / n)

    # 基尼系数 = 1 - 2 * A
    gini = 1.0 - 2.0 * lorenz_area

    return max(0.0, min(1.0, gini))


def gini_from_burden_scores(burden_scores: List[float]) -> float:
    """
    从苦值分数列表计算基尼系数

    这是对外的便捷接口，专门用于护理排班公平性分析。

    参数：
        burden_scores: List[float] - 护士苦值分数列表

    返回：
        float - 基尼系数
    """
    if not burden_scores:
        return 0.0
    return gini_coefficient(burden_scores)


if __name__ == "__main__":
    # 简单测试
    # 完全公平：所有值相等
    print("完全公平测试（所有值相等）:")
    print(f"  gini_coefficient([50, 50, 50, 50]) = {gini_coefficient([50, 50, 50, 50])}")  # 期望 0.0

    # 完全不公平：一个承担所有
    print("\n完全不公平测试（一个承担所有）:")
    print(f"  gini_coefficient([0, 0, 0, 100]) = {gini_coefficient([0, 0, 0, 100])}")  # 期望接近 1.0

    # 随机情况
    print("\n随机数据测试:")
    print(f"  gini_coefficient([10, 20, 30, 40]) = {gini_coefficient([10, 20, 30, 40])}")

    # 边界测试
    print("\n边界测试:")
    print(f"  gini_coefficient([]) = {gini_coefficient([])}")  # 空列表
    print(f"  gini_coefficient([0]) = {gini_coefficient([0])}")  # 单个0
    print(f"  gini_coefficient([100]) = {gini_coefficient([100])}")  # 单个100
    print(f"  gini_coefficient([0, 0, 0]) = {gini_coefficient([0, 0, 0])}")  # 全0
