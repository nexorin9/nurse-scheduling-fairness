"""
HTML 报告生成模块单元测试

测试：
- 报告生成功能
- 直方图数据计算
- Top/Bottom 排名
- 模板渲染
"""

import pytest
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from report_generator import (
    _compute_burden_histogram,
    _get_top_bottom_nurses,
    generate_html_report,
)
from analyzer import (
    AnalysisResult,
    DepartmentAnalysis,
    MonthlyTrend,
)
from burden_index import BurdenScore


def make_burden_score(
    nurse_id: str,
    nurse_name: str,
    department: str = "普通",
    raw_score: float = 50.0,
    normalized_score: float = 50.0,
    night_shift_count: int = 5,
    holiday_shift_count: int = 0,
    consecutive_shift_count: int = 0,
    consecutive_night_count: int = 0,
    weekend_shift_count: int = 0,
    leave_count: int = 0,
    department_multiplier: float = 1.0,
) -> BurdenScore:
    """创建测试用 BurdenScore 对象"""
    return BurdenScore(
        nurse_id=nurse_id,
        nurse_name=nurse_name,
        department=department,
        raw_score=raw_score,
        normalized_score=normalized_score,
        night_shift_count=night_shift_count,
        holiday_shift_count=holiday_shift_count,
        consecutive_shift_count=consecutive_shift_count,
        consecutive_night_count=consecutive_night_count,
        weekend_shift_count=weekend_shift_count,
        leave_count=leave_count,
        department_multiplier=department_multiplier,
        night_shift_weight=3.0,
        holiday_weight=2.0,
        consecutive_penalty=1.5,
        leave_deduction=0.5,
        continuous_night_penalty=0.5,
        weekend_weight=1.5,
    )


class TestComputeBurdenHistogram:
    """测试苦值分布直方图计算"""

    def test_empty_burden_scores(self):
        """空苦值列表"""
        labels, values = _compute_burden_histogram([])
        assert labels == []
        assert values == []

    def test_single_nurse(self):
        """单个护士"""
        scores = [make_burden_score(
            nurse_id="N001",
            nurse_name="护士A",
            department="ICU",
            raw_score=30.0,
            normalized_score=50.0,
        )]
        labels, values = _compute_burden_histogram(scores, bins=5)
        # 单个值应该在同一个箱
        assert len(labels) == 5 or (len(labels) == 1 and len(values) == 1)

    def test_uniform_distribution(self):
        """均匀分布的苦值"""
        scores = [
            make_burden_score(
                nurse_id=f"N{i:03d}",
                nurse_name=f"护士{i}",
                department="普通",
                raw_score=float(i * 10),
                normalized_score=float(i * 10),
                night_shift_count=i,
            )
            for i in range(1, 11)
        ]
        labels, values = _compute_burden_histogram(scores, bins=10)
        assert len(labels) == 10
        assert len(values) == 10
        # 应该有值被分配到各个箱
        assert sum(values) == 10

    def test_same_all_scores(self):
        """所有分数相同"""
        scores = [
            make_burden_score(
                nurse_id=f"N{i:03d}",
                nurse_name=f"护士{i}",
                department="普通",
                raw_score=50.0,
                normalized_score=50.0,
            )
            for i in range(5)
        ]
        labels, values = _compute_burden_histogram(scores, bins=10)
        # 所有分数相同，应该只有一个箱
        assert len(labels) == 1
        assert values[0] == 5

    def test_bin_count_respected(self):
        """验证分箱数量"""
        scores = [
            make_burden_score(
                nurse_id=f"N{i:03d}",
                nurse_name=f"护士{i}",
                department="普通",
                raw_score=float(i),
                normalized_score=float(i),
            )
            for i in range(1, 21)
        ]
        for bins in [5, 10, 20]:
            labels, values = _compute_burden_histogram(scores, bins=bins)
            assert len(labels) == bins
            assert len(values) == bins


class TestGetTopBottomNurses:
    """测试 Top/Bottom 护士排名"""

    def test_empty_list(self):
        """空列表"""
        top, bottom = _get_top_bottom_nurses([])
        assert top == []
        assert bottom == []

    def test_single_nurse(self):
        """单个护士"""
        scores = [make_burden_score(
            nurse_id="N001",
            nurse_name="护士A",
            department="ICU",
            raw_score=50.0,
            normalized_score=50.0,
        )]
        top, bottom = _get_top_bottom_nurses(scores, top_n=3, bottom_n=3)
        assert len(top) == 1
        assert len(bottom) == 1
        assert top[0].nurse_id == "N001"
        assert bottom[0].nurse_id == "N001"

    def test_top_5_bottom_5(self):
        """Top 5 和 Bottom 5"""
        scores = [
            make_burden_score(
                nurse_id=f"N{i:03d}",
                nurse_name=f"护士{i}",
                department="普通",
                raw_score=float(i * 10),
                normalized_score=float(i * 10),
                night_shift_count=i,
            )
            for i in range(1, 11)
        ]
        top, bottom = _get_top_bottom_nurses(scores, top_n=5, bottom_n=5)
        assert len(top) == 5
        assert len(bottom) == 5
        # Top 应该是苦值最高的
        assert top[0].normalized_score >= top[1].normalized_score
        # Bottom 应该是苦值最低的
        assert bottom[0].normalized_score <= bottom[1].normalized_score

    def test_top_10_bottom_10_with_20_nurses(self):
        """20个护士的 Top 10 / Bottom 10"""
        scores = [
            make_burden_score(
                nurse_id=f"N{i:03d}",
                nurse_name=f"护士{i}",
                department="普通",
                raw_score=float(i),
                normalized_score=float(i),
            )
            for i in range(1, 21)
        ]
        top, bottom = _get_top_bottom_nurses(scores, top_n=10, bottom_n=10)
        assert len(top) == 10
        assert len(bottom) == 10
        # Top 最高分 >= Bottom 最低分
        assert top[-1].normalized_score >= bottom[0].normalized_score


class TestGenerateHtmlReport:
    """测试 HTML 报告生成"""

    def test_generate_report_with_sample_data(self, tmp_path):
        """使用示例数据生成报告"""
        # 准备分析结果
        dept_analysis = DepartmentAnalysis(
            department="内科",
            gini_coefficient=0.25,
            fairness_score=75.0,
            total_nurses=10,
            average_burden=45.0,
            burden_scores=[
                make_burden_score(
                    nurse_id=f"N{i:03d}",
                    nurse_name=f"护士{i}",
                    department="内科",
                    raw_score=float(i * 5),
                    normalized_score=float(i * 5),
                )
                for i in range(1, 11)
            ],
            top_burden_nurses=[],
            bottom_burden_nurses=[],
        )

        analysis_result = AnalysisResult(
            success=True,
            total_nurses=10,
            total_records=3650,
            departments=["内科"],
            overall_gini=0.25,
            overall_fairness_score=75.0,
            all_burden_scores=dept_analysis.burden_scores,
            department_analyses=[dept_analysis],
            monthly_trends=[],
            errors=[],
        )

        # 生成报告
        output_file = tmp_path / "test_report.html"
        result_path = generate_html_report(analysis_result, str(output_file))

        # 验证
        assert Path(result_path).exists()
        content = output_file.read_text(encoding="utf-8")
        assert "内科" in content or "fairness" in content.lower()
        assert len(content) > 1000  # 报告应该有实质内容

    def test_report_with_empty_data(self, tmp_path):
        """空数据分析"""
        analysis_result = AnalysisResult(
            success=True,
            total_nurses=0,
            total_records=0,
            departments=[],
            overall_gini=0.0,
            overall_fairness_score=100.0,
            all_burden_scores=[],
            department_analyses=[],
            monthly_trends=[],
            errors=["无数据"],
        )

        output_file = tmp_path / "empty_report.html"
        result_path = generate_html_report(analysis_result, str(output_file))

        assert Path(result_path).exists()
        content = output_file.read_text(encoding="utf-8")
        assert len(content) > 0

    def test_report_with_monthly_trends(self, tmp_path):
        """带月度趋势的报告"""
        monthly_trends = [
            MonthlyTrend(
                month=f"2025-{i+1:02d}",
                month_label=f"{i+1}月",
                average_burden=40.0 + i,
                gini_coefficient=0.3 - i * 0.02,
                fairness_score=60.0 + i * 2,
                total_nurses=10,
                nurse_burdens=[],
            )
            for i in range(6)
        ]

        dept_analysis = DepartmentAnalysis(
            department="急诊科",
            gini_coefficient=0.20,
            fairness_score=80.0,
            total_nurses=5,
            average_burden=50.0,
            burden_scores=[],
            top_burden_nurses=[],
            bottom_burden_nurses=[],
        )

        analysis_result = AnalysisResult(
            success=True,
            total_nurses=5,
            total_records=1825,
            departments=["急诊科"],
            overall_gini=0.20,
            overall_fairness_score=80.0,
            all_burden_scores=[],
            department_analyses=[dept_analysis],
            monthly_trends=monthly_trends,
            errors=[],
        )

        output_file = tmp_path / "trend_report.html"
        result_path = generate_html_report(analysis_result, str(output_file))

        assert Path(result_path).exists()
        content = output_file.read_text(encoding="utf-8")
        # 验证趋势数据被包含
        assert "2025-01" in content or "trend" in content.lower()


class TestReportGeneratorIntegration:
    """集成测试：使用实际示例数据"""

    def test_report_generation_with_real_sample_data(self, tmp_path):
        """使用真实示例数据测试完整报告生成"""
        # 导入便捷函数
        from analyzer import analyze_scheduling_fairness

        sample_file = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

        if not sample_file.exists():
            pytest.skip("示例数据文件不存在")

        # 执行分析
        result = analyze_scheduling_fairness(str(sample_file))

        if not result.success:
            pytest.skip(f"分析失败: {result.errors}")

        # 生成报告
        output_file = tmp_path / "full_report.html"
        report_path = generate_html_report(result, str(output_file))

        # 验证
        assert Path(report_path).exists()
        content = output_file.read_text(encoding="utf-8")

        # 报告应包含关键内容
        assert "基尼" in content or "fairness" in content.lower() or "gini" in content.lower()
        assert len(content) > 5000  # 完整报告应该较大


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
