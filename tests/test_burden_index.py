"""
单元测试：苦值指数计算模块

测试边界情况：
- 全是 0（所有苦值因子为0）
- 全是非 0（正常情况）
- 无差异（所有原始分相等）
"""

import pytest
from src.burden_index import BurdenCalculator, BurdenScore


class TestBurdenCalculatorRawScore:
    """测试原始苦值计算"""

    def setup_method(self):
        self.calc = BurdenCalculator(
            night_shift_weight=3.0,
            holiday_weight=2.0,
            consecutive_penalty=1.5,
            leave_deduction=0.5,
            continuous_night_penalty=0.5,
            weekend_weight=1.5,
        )

    def test_night_shift_only(self):
        """仅夜班"""
        score = self.calc.compute_raw_score(
            night_shift_count=10,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=0,
        )
        assert score == 30.0  # 10 * 3

    def test_holiday_only(self):
        """仅节假日班"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=5,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=0,
        )
        assert score == 10.0  # 5 * 2

    def test_consecutive_only(self):
        """仅连班"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=0,
            consecutive_shift_count=4,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=0,
        )
        assert score == 6.0  # 4 * 1.5

    def test_leave_deduction(self):
        """请假扣除"""
        score = self.calc.compute_raw_score(
            night_shift_count=10,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=4,
        )
        assert score == 28.0  # 10*3 - 4*0.5 = 30 - 2

    def test_all_zeros(self):
        """全是0：应返回0"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=0,
        )
        assert score == 0.0

    def test_negative_prevented(self):
        """请假如超过苦值，不应返回负数"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=100,
        )
        assert score == 0.0  # max(0, -50) = 0

    def test_continuous_night_penalty_within_limit(self):
        """连续夜班2天以内无惩罚"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=2,
            weekend_shift_count=0,
            leave_count=0,
        )
        assert score == 0.0  # 连续2天不惩罚

    def test_continuous_night_penalty_applied(self):
        """连续夜班第3天起开始惩罚"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=3,
            weekend_shift_count=0,
            leave_count=0,
        )
        # 连续3天: (3-2)*0.5 = 0.5
        assert score == 0.5

    def test_continuous_night_penalty_several_days(self):
        """连续夜班5天"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=5,
            weekend_shift_count=0,
            leave_count=0,
        )
        # 连续5天: (5-2)*0.5 = 1.5
        assert score == 1.5

    def test_weekend_weight_applied(self):
        """周末班次权重"""
        score = self.calc.compute_raw_score(
            night_shift_count=0,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=4,
            leave_count=0,
        )
        # 4周末 * 1.5 = 6
        assert score == 6.0

    def test_department_multiplier_icu(self):
        """ICU科室系数1.3"""
        calc_icu = BurdenCalculator(
            night_shift_weight=3.0,
            holiday_weight=2.0,
            consecutive_penalty=1.5,
            leave_deduction=0.5,
            continuous_night_penalty=0.5,
            weekend_weight=1.5,
            department_multipliers={"ICU": 1.3, "普通": 1.0},
        )
        score = calc_icu.compute_raw_score(
            night_shift_count=10,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=0,
            department="ICU",
        )
        # 10*3*1.3 = 39
        assert score == 39.0

    def test_department_multiplier_emergency(self):
        """急诊科室系数1.4"""
        calc_er = BurdenCalculator(
            night_shift_weight=3.0,
            holiday_weight=2.0,
            consecutive_penalty=1.5,
            leave_deduction=0.5,
            continuous_night_penalty=0.5,
            weekend_weight=1.5,
            department_multipliers={"急诊": 1.4, "普通": 1.0},
        )
        score = calc_er.compute_raw_score(
            night_shift_count=10,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=0,
            department="急诊",
        )
        # 10*3*1.4 = 42
        assert score == 42.0

    def test_department_multiplier_unknown(self):
        """未知科室默认系数1.0"""
        score = self.calc.compute_raw_score(
            night_shift_count=10,
            holiday_shift_count=0,
            consecutive_shift_count=0,
            consecutive_night_count=0,
            weekend_shift_count=0,
            leave_count=0,
            department="未知科室",
        )
        # 10*3*1.0 = 30
        assert score == 30.0

    def test_combined_factors_with_department(self):
        """组合因子+科室系数"""
        calc = BurdenCalculator(
            night_shift_weight=3.0,
            holiday_weight=2.0,
            consecutive_penalty=1.5,
            leave_deduction=0.5,
            continuous_night_penalty=0.5,
            weekend_weight=1.5,
            department_multipliers={"ICU": 1.3, "普通": 1.0},
        )
        score = calc.compute_raw_score(
            night_shift_count=10,    # 10*3 = 30
            holiday_shift_count=5,    # 5*2 = 10
            consecutive_shift_count=3, # 3*1.5 = 4.5
            consecutive_night_count=4, # (4-2)*0.5 = 1
            weekend_shift_count=2,     # 2*1.5 = 3
            leave_count=2,            # 2*0.5 = 1
            department="ICU",         # 1.3
        )
        # (30+10+4.5+1+3) * 1.3 - 1 = 48.5 * 1.3 - 1 = 63.05 - 1 = 62.05
        assert score == pytest.approx(62.05, rel=1e-3)


class TestNormalize:
    """测试 Min-Max 标准化"""

    def test_all_zeros(self):
        """全是0：返回全0"""
        calc = BurdenCalculator()
        result = calc._normalize([0.0, 0.0, 0.0])
        assert result == [0.0, 0.0, 0.0]

    def test_all_equal(self):
        """全部相等：返回全50"""
        calc = BurdenCalculator()
        result = calc._normalize([10.0, 10.0, 10.0])
        assert result == [50.0, 50.0, 50.0]

    def test_normal_case(self):
        """正常情况：线性映射到0-100"""
        calc = BurdenCalculator()
        result = calc._normalize([0.0, 50.0, 100.0])
        assert result[0] == 0.0
        assert result[1] == 50.0
        assert result[2] == 100.0

    def test_reversed_order(self):
        """逆序输入"""
        calc = BurdenCalculator()
        result = calc._normalize([100.0, 50.0, 0.0])
        assert result[0] == 100.0
        assert result[1] == 50.0
        assert result[2] == 0.0

    def test_unsorted_input(self):
        """乱序输入：(30-10)/(70-10)*100 = 33.33, (10-10)/60*100 = 0, (70-10)/60*100 = 100"""
        calc = BurdenCalculator()
        result = calc._normalize([30.0, 10.0, 70.0])
        assert result[0] == pytest.approx(33.3333, rel=1e-3)
        assert result[1] == 0.0
        assert result[2] == 100.0

    def test_single_value(self):
        """单个值"""
        calc = BurdenCalculator()
        result = calc._normalize([50.0])
        assert result == [50.0]

    def test_empty_list(self):
        """空列表"""
        calc = BurdenCalculator()
        result = calc._normalize([])
        assert result == []


class TestCalculate:
    """测试完整计算流程"""

    def setup_method(self):
        self.calc = BurdenCalculator(
            night_shift_weight=3.0,
            holiday_weight=2.0,
            consecutive_penalty=1.5,
            leave_deduction=0.5,
            continuous_night_penalty=0.5,
            weekend_weight=1.5,
        )

    def test_all_zeros_nurses(self):
        """所有护士苦值均为0"""
        nurse_data = [
            {"nurse_id": "N001", "nurse_name": "护士A", "night_shift_count": 0, "holiday_shift_count": 0, "consecutive_shift_count": 0, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
            {"nurse_id": "N002", "nurse_name": "护士B", "night_shift_count": 0, "holiday_shift_count": 0, "consecutive_shift_count": 0, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
        ]
        results = self.calc.calculate(nurse_data)
        assert len(results) == 2
        for r in results:
            assert r.raw_score == 0.0
            assert r.normalized_score == 0.0

    def test_all_equal_nurses(self):
        """所有护士苦值相等"""
        nurse_data = [
            {"nurse_id": "N001", "nurse_name": "护士A", "night_shift_count": 5, "holiday_shift_count": 2, "consecutive_shift_count": 1, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
            {"nurse_id": "N002", "nurse_name": "护士B", "night_shift_count": 5, "holiday_shift_count": 2, "consecutive_shift_count": 1, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
        ]
        results = self.calc.calculate(nurse_data)
        for r in results:
            assert r.normalized_score == 50.0

    def test_normal_distribution(self):
        """正常苦值分布"""
        nurse_data = [
            {"nurse_id": "N001", "nurse_name": "护士A", "night_shift_count": 0, "holiday_shift_count": 0, "consecutive_shift_count": 0, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
            {"nurse_id": "N002", "nurse_name": "护士B", "night_shift_count": 10, "holiday_shift_count": 5, "consecutive_shift_count": 3, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
            {"nurse_id": "N003", "nurse_name": "护士C", "night_shift_count": 20, "holiday_shift_count": 10, "consecutive_shift_count": 6, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
        ]
        results = self.calc.calculate(nurse_data)
        assert len(results) == 3
        # N001 最轻松，应为 0
        assert results[0].normalized_score == 0.0
        # N003 最辛苦，应为 100
        assert results[2].normalized_score == 100.0

    def test_fields_populated(self):
        """验证所有字段正确填充"""
        nurse_data = [
            {"nurse_id": "N001", "nurse_name": "护士A", "department": "ICU", "night_shift_count": 8, "holiday_shift_count": 3, "consecutive_shift_count": 2, "consecutive_night_count": 4, "weekend_shift_count": 2, "leave_count": 2},
        ]
        results = self.calc.calculate(nurse_data)
        r = results[0]
        assert r.nurse_id == "N001"
        assert r.nurse_name == "护士A"
        assert r.department == "ICU"
        assert r.night_shift_count == 8
        assert r.holiday_shift_count == 3
        assert r.consecutive_shift_count == 2
        assert r.consecutive_night_count == 4
        assert r.weekend_shift_count == 2
        assert r.leave_count == 2
        assert r.department_multiplier == 1.3  # ICU

    def test_empty_input(self):
        """空输入"""
        results = self.calc.calculate([])
        assert results == []

    def test_missing_keys_default_to_zero(self):
        """缺少键默认为0"""
        nurse_data = [
            {"nurse_id": "N001", "nurse_name": "护士A"},
        ]
        results = self.calc.calculate(nurse_data)
        assert results[0].raw_score == 0.0
        assert results[0].normalized_score == 0.0
        assert results[0].department == "普通"

    def test_department_multiplier_reflected_in_results(self):
        """科室系数在结果中正确反映"""
        nurse_data = [
            {"nurse_id": "N001", "nurse_name": "护士A", "department": "普通", "night_shift_count": 10, "holiday_shift_count": 0, "consecutive_shift_count": 0, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
            {"nurse_id": "N002", "nurse_name": "护士B", "department": "ICU", "night_shift_count": 10, "holiday_shift_count": 0, "consecutive_shift_count": 0, "consecutive_night_count": 0, "weekend_shift_count": 0, "leave_count": 0},
        ]
        results = self.calc.calculate(nurse_data)
        # ICU 系数 1.3，普通系数 1.0
        # ICU 原始分应该更高
        assert results[1].raw_score > results[0].raw_score
        # 标准化后 ICU 得分应该更高
        assert results[1].normalized_score > results[0].normalized_score
