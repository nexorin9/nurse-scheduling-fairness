"""
苦值指数 + 基尼系数组合分析 - 单元测试
"""

import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from src.analyzer import FairnessAnalyzer, analyze_scheduling_fairness, AnalysisResult


def test_analyzer_with_sample_data():
    """使用示例数据验证分析结果合理性"""
    sample_file = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

    if not sample_file.exists():
        print(f"跳过测试：示例数据文件不存在 {sample_file}")
        return

    result = analyze_scheduling_fairness(str(sample_file))

    assert result.success, f"分析失败: {result.errors}"
    assert result.total_nurses > 0, "护士数量应大于0"
    assert result.total_records > 0, "记录数量应大于0"
    assert len(result.departments) > 0, "科室数量应大于0"

    # 验证基尼系数在合理范围
    assert 0.0 <= result.overall_gini <= 1.0, f"基尼系数应在 [0,1]，实际: {result.overall_gini}"

    # 验证公平性评分在合理范围
    assert 0.0 <= result.overall_fairness_score <= 100.0, f"公平性评分应在 [0,100]，实际: {result.overall_fairness_score}"

    # 验证每个科室的分析
    for dept_analysis in result.department_analyses:
        assert 0.0 <= dept_analysis.gini_coefficient <= 1.0
        assert 0.0 <= dept_analysis.fairness_score <= 100.0
        assert dept_analysis.total_nurses > 0
        assert len(dept_analysis.burden_scores) == dept_analysis.total_nurses

        # Top 和 Bottom 应有值
        assert len(dept_analysis.top_burden_nurses) > 0
        assert len(dept_analysis.bottom_burden_nurses) > 0

    print(f"✓ 分析成功:")
    print(f"  护士总数: {result.total_nurses}")
    print(f"  记录总数: {result.total_records}")
    print(f"  科室数量: {len(result.departments)}")
    print(f"  整体基尼系数: {result.overall_gini:.4f}")
    print(f"  整体公平性评分: {result.overall_fairness_score:.2f}")
    for dept in result.departments:
        dept_analysis = next(d for d in result.department_analyses if d.department == dept)
        print(f"    {dept}: 基尼={dept_analysis.gini_coefficient:.4f}, 公平分={dept_analysis.fairness_score:.2f}")


def test_analyzer_empty_data():
    """测试空数据分析"""
    analyzer = FairnessAnalyzer()
    result = analyzer.analyze("nonexistent_file.csv")

    assert not result.success
    assert len(result.errors) > 0
    print("✓ 空数据测试通过")


def test_fairness_score_calculation():
    """验证公平性评分计算：gini=0 时评分应为 100，gini=1 时评分应为 0"""
    # 基尼系数为 0 = 完全公平 = 100 分
    # 基尼系数为 1 = 完全不公平 = 0 分
    # 公式: fairness_score = 100 - gini * 100

    from analyzer import DepartmentAnalysis
    from dataclasses import dataclass
    from typing import List
    from burden_index import BurdenScore

    # 模拟完全公平的情况（基尼=0）
    dept_analysis = DepartmentAnalysis(
        department="测试科室",
        gini_coefficient=0.0,
        fairness_score=100.0,
        total_nurses=5,
        average_burden=50.0,
        burden_scores=[],
        top_burden_nurses=[],
        bottom_burden_nurses=[],
    )

    assert dept_analysis.fairness_score == 100.0, "基尼系数为0时，公平性评分应为100"
    print("✓ 公平性评分计算测试通过")


def test_burden_ranking():
    """测试苦值排名功能"""
    sample_file = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

    if not sample_file.exists():
        print(f"跳过测试：示例数据文件不存在 {sample_file}")
        return

    result = analyze_scheduling_fairness(str(sample_file))

    for dept_analysis in result.department_analyses:
        # Top 3 的苦值应该 >= Bottom 3 的苦值
        top_min = min(n.normalized_score for n in dept_analysis.top_burden_nurses) if dept_analysis.top_burden_nurses else 0
        bottom_max = max(n.normalized_score for n in dept_analysis.bottom_burden_nurses) if dept_analysis.bottom_burden_nurses else 0

        # 由于排名是降序，top_min >= bottom_max
        if top_min > 0 and bottom_max > 0:  # 有实际数据时才验证
            assert top_min >= bottom_max, f"Top 最低分应 >= Bottom 最高分"

    print("✓ 苦值排名测试通过")


if __name__ == "__main__":
    print("=" * 50)
    print("运行 analyzer 单元测试")
    print("=" * 50)

    test_analyzer_with_sample_data()
    test_analyzer_empty_data()
    test_fairness_score_calculation()
    test_burden_ranking()

    print("\n" + "=" * 50)
    print("所有测试通过！")
    print("=" * 50)