"""
基尼系数计算模块单元测试

测试边界情况：
- 完全公平（基尼=0）：所有值相等
- 完全不公平（基尼接近1）：一个护士承担所有苦值
- 边界值：空列表、单元素、全零
"""

import pytest
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from gini import gini_coefficient, gini_from_burden_scores


class TestGiniCoefficientEdgeCases:
    """测试基尼系数边界情况"""

    def test_empty_list(self):
        """空列表：应返回 0.0"""
        result = gini_coefficient([])
        assert result == 0.0

    def test_single_zero(self):
        """单个 0 值：应返回 0.0"""
        result = gini_coefficient([0.0])
        assert result == 0.0

    def test_single_value(self):
        """单个非零值：应返回 0.0"""
        result = gini_coefficient([100.0])
        assert result == 0.0

    def test_all_zeros(self):
        """全 0 列表：应返回 0.0"""
        result = gini_coefficient([0.0, 0.0, 0.0, 0.0])
        assert result == 0.0

    def test_all_equal_values(self):
        """所有值相等：应返回 0.0（完全公平）"""
        result = gini_coefficient([50.0, 50.0, 50.0, 50.0])
        assert result == 0.0

    def test_two_equal_values(self):
        """两个相等值：应返回 0.0"""
        result = gini_coefficient([30.0, 30.0])
        assert result == 0.0

    def test_negative_values_filtered(self):
        """负值应被过滤，返回 0.0"""
        result = gini_coefficient([-1.0, 50.0, 100.0])
        # 过滤后变成 [50.0, 100.0]
        assert result >= 0.0
        assert result <= 1.0


class TestGiniCoefficientPerfectFairness:
    """测试完全公平情况（基尼系数应为 0）"""

    def test_perfect_fairness_all_same(self):
        """所有护士苦值完全相等"""
        values = [50.0] * 10
        result = gini_coefficient(values)
        assert result == 0.0

    def test_perfect_fairness_zeros(self):
        """所有护士苦值都为 0"""
        values = [0.0] * 5
        result = gini_coefficient(values)
        assert result == 0.0

    def test_perfect_fairness_small_values(self):
        """小数值完全相等"""
        values = [0.001] * 3
        result = gini_coefficient(values)
        assert result == 0.0


class TestGiniCoefficientPerfectUnfairness:
    """测试完全不公平情况（基尼系数应接近 1）"""

    def test_one_bears_all_burden_4_nurses(self):
        """4个护士，1个承担所有苦值"""
        values = [0.0, 0.0, 0.0, 100.0]
        result = gini_coefficient(values)
        # 4人情况下的基尼系数为 0.75
        assert 0.7 <= result <= 0.8

    def test_one_bears_all_burden_3_nurses(self):
        """3个护士，1个承担所有苦值"""
        values = [0.0, 0.0, 100.0]
        result = gini_coefficient(values)
        # 3人情况下的最大基尼系数
        assert result > 0.66

    def test_one_bears_all_burden_2_nurses(self):
        """2个护士，1个承担所有苦值"""
        values = [0.0, 100.0]
        result = gini_coefficient(values)
        # 2人情况下基尼系数为 0.5
        assert 0.4 <= result <= 0.6

    def test_concentration_high(self):
        """苦值高度集中"""
        values = [0.0, 0.0, 0.0, 0.0, 100.0]
        result = gini_coefficient(values)
        # 5人情况下完全不公平时基尼系数为 0.8
        assert 0.75 <= result <= 0.85


class TestGiniCoefficientNormalCases:
    """测试一般情况"""

    def test_linear_increase(self):
        """线性增长序列 [10, 20, 30, 40]"""
        values = [10.0, 20.0, 30.0, 40.0]
        result = gini_coefficient(values)
        # 线性序列有已知的基尼系数
        assert 0.0 < result < 1.0

    def test_reverse_linear_decrease(self):
        """线性递减序列 [40, 30, 20, 10]"""
        values = [40.0, 30.0, 20.0, 10.0]
        result = gini_coefficient(values)
        # 应该与递增序列结果相同
        values_asc = [10.0, 20.0, 30.0, 40.0]
        result_asc = gini_coefficient(values_asc)
        assert abs(result - result_asc) < 0.0001

    def test_small_variance(self):
        """小差异：[48, 49, 50, 51, 52]"""
        values = [48.0, 49.0, 50.0, 51.0, 52.0]
        result = gini_coefficient(values)
        # 小差异应该导致低基尼系数
        assert 0.0 < result < 0.1

    def test_large_variance(self):
        """大差异：[0, 0, 0, 100]"""
        values = [0.0, 0.0, 0.0, 100.0]
        result = gini_coefficient(values)
        # 大差异应该导致高基尼系数
        assert result > 0.5


class TestGiniFromBurdenScores:
    """测试便捷函数 gini_from_burden_scores"""

    def test_empty_burden_scores(self):
        """空苦值列表"""
        result = gini_from_burden_scores([])
        assert result == 0.0

    def test_single_burden_score(self):
        """单个苦值"""
        result = gini_from_burden_scores([50.0])
        assert result == 0.0

    def test_equal_burden_scores(self):
        """相等苦值"""
        result = gini_from_burden_scores([30.0, 30.0, 30.0])
        assert result == 0.0

    def test_typical_burden_scores(self):
        """典型苦值分布"""
        result = gini_from_burden_scores([20.0, 35.0, 50.0, 65.0, 80.0])
        assert 0.0 < result < 1.0


class TestGiniCoefficientBoundaryConditions:
    """测试边界条件"""

    def test_extreme_small_values(self):
        """极小值"""
        result = gini_coefficient([0.001, 0.002, 0.003, 0.004])
        assert 0.0 < result < 1.0

    def test_extreme_large_values(self):
        """极大值"""
        result = gini_coefficient([1e6, 2e6, 3e6, 4e6])
        assert 0.0 < result < 1.0

    def test_mixed_small_large(self):
        """混合大小值"""
        result = gini_coefficient([0.001, 1000000.0])
        # 两个值之间的差异会导致中等基尼系数
        assert 0.4 < result < 0.6

    def test_result_within_range(self):
        """结果必须在 [0, 1] 范围内"""
        test_cases = [
            [10.0, 20.0, 30.0],
            [0.0, 50.0, 100.0],
            [1.0, 1.0, 1.0, 1.0],
            [0.0, 0.0, 0.0, 0.0, 100.0],
            [25.0, 25.0, 25.0, 25.0],
        ]
        for values in test_cases:
            result = gini_coefficient(values)
            assert 0.0 <= result <= 1.0, f"基尼系数超出范围: {result} for {values}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
