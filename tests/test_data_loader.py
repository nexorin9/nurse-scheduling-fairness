"""
排班数据读取模块单元测试
"""

import pytest
from pathlib import Path
import sys

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data_loader import (
    SchedulingDataLoader,
    load_scheduling_data,
    COLUMN_ALIASES,
    REQUIRED_COLUMNS,
)


class TestColumnMapping:
    """测试列名自动识别"""

    def test_detect_standard_columns(self):
        """测试识别标准列名"""
        loader = SchedulingDataLoader("dummy.csv")
        fieldnames = ["nurse_id", "name", "date", "shift_type"]
        mapping = loader._detect_column_mapping(fieldnames)

        assert mapping["nurse_id"] == "nurse_id"
        assert mapping["name"] == "name"
        assert mapping["date"] == "date"
        assert mapping["shift_type"] == "shift_type"

    def test_detect_alias_columns(self):
        """测试识别列名别名"""
        loader = SchedulingDataLoader("dummy.csv")
        fieldnames = ["工号", "护士姓名", "排班日期", "班次"]
        mapping = loader._detect_column_mapping(fieldnames)

        assert mapping["工号"] == "nurse_id"
        assert mapping["护士姓名"] == "name"
        assert mapping["排班日期"] == "date"
        assert mapping["班次"] == "shift_type"

    def test_detect_mixed_columns(self):
        """测试混合列名（部分标准、部分别名）"""
        loader = SchedulingDataLoader("dummy.csv")
        fieldnames = ["nurse_id", "姓名", "日期", "shift_type"]
        mapping = loader._detect_column_mapping(fieldnames)

        assert mapping["nurse_id"] == "nurse_id"
        assert mapping["姓名"] == "name"
        assert mapping["日期"] == "date"
        assert mapping["shift_type"] == "shift_type"


class TestCSVLoading:
    """测试 CSV 文件加载"""

    def test_load_sample_data(self):
        """测试加载示例数据"""
        sample_path = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

        loader = SchedulingDataLoader(str(sample_path))
        result = loader.load_csv()

        assert result.success is True
        assert result.total_rows > 0
        assert result.valid_rows > 0
        assert result.invalid_rows >= 0
        assert len(result.data) > 0
        assert len(result.column_mapping) > 0

    def test_load_sample_data_via_convenience_function(self):
        """测试便捷加载函数"""
        sample_path = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

        result = load_scheduling_data(str(sample_path))

        assert result.success is True
        assert len(result.data) > 0

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        loader = SchedulingDataLoader("nonexistent_file.csv")
        result = loader.load_csv()

        assert result.success is False
        assert len(result.errors) > 0
        assert "不存在" in result.errors[0]

    def test_load_empty_csv(self, tmp_path):
        """测试加载空 CSV 文件"""
        empty_csv = tmp_path / "empty.csv"
        empty_csv.write_text("", encoding="utf-8")

        loader = SchedulingDataLoader(str(empty_csv))
        result = loader.load_csv()

        assert result.success is False

    def test_csv_without_required_columns(self, tmp_path):
        """测试缺少必填列的 CSV"""
        csv_content = tmp_path / "invalid.csv"
        csv_content.write_text("name,age\n张三,30\n", encoding="utf-8")

        loader = SchedulingDataLoader(str(csv_content))
        result = loader.load_csv()

        assert result.success is False
        assert any("缺少必填列" in err for err in result.errors)


class TestDataProcessing:
    """测试数据处理"""

    def test_shift_type_normalization(self):
        """测试班次类型标准化"""
        loader = SchedulingDataLoader("dummy.csv")

        # 测试标准化映射
        assert loader._column_mapping == {}  # 还未调用

        # 模拟处理一行数据
        rows = [
            {"nurse_id": "N001", "date": "2025-01-01", "shift_type": "夜班"},
            {"nurse_id": "N002", "date": "2025-01-01", "shift_type": "白班"},
        ]

        loader._column_mapping = {"nurse_id": "nurse_id", "date": "date", "shift_type": "shift_type"}
        processed = loader._process_rows(rows)

        assert len(processed) == 2
        assert processed[0]["shift_type"] == "夜班"
        assert processed[1]["shift_type"] == "白班"

    def test_duplicate_row_detection(self):
        """测试重复行检测"""
        loader = SchedulingDataLoader("dummy.csv")
        loader._column_mapping = {"nurse_id": "nurse_id", "date": "date", "shift_type": "shift_type"}

        rows = [
            {"nurse_id": "N001", "date": "2025-01-01", "shift_type": "夜班"},
            {"nurse_id": "N001", "date": "2025-01-01", "shift_type": "白班"},  # 重复
        ]

        processed = loader._process_rows(rows)

        # 第二条重复记录应该被跳过
        assert len(processed) == 1
        assert "重复记录" in loader.errors[0]

    def test_missing_required_fields(self):
        """测试缺失必填字段"""
        loader = SchedulingDataLoader("dummy.csv")
        loader._column_mapping = {"nurse_id": "nurse_id", "date": "date", "shift_type": "shift_type"}

        rows = [
            {"nurse_id": "", "date": "2025-01-01", "shift_type": "夜班"},  # 缺少 nurse_id
            {"nurse_id": "N002", "date": "", "shift_type": "白班"},  # 缺少 date
        ]

        processed = loader._process_rows(rows)

        # 两条记录都应被跳过
        assert len(processed) == 0


class TestValidation:
    """测试数据验证"""

    def test_validate_schema_with_valid_data(self):
        """测试验证有效数据"""
        sample_path = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

        loader = SchedulingDataLoader(str(sample_path))
        result = loader.load_csv()

        assert result.success is True

        is_valid, errors = loader.validate_schema()
        assert is_valid is True
        assert len(errors) == 0

    def test_validate_schema_without_data(self):
        """测试验证无数据"""
        loader = SchedulingDataLoader("dummy.csv")

        is_valid, errors = loader.validate_schema()
        assert is_valid is False
        assert any("没有加载任何数据" in err for err in errors)


class TestNurseAggregation:
    """测试护士数据聚合"""

    def test_get_nurse_list(self):
        """测试获取护士列表"""
        sample_path = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

        loader = SchedulingDataLoader(str(sample_path))
        result = loader.load_csv()

        assert result.success is True

        nurse_list = loader.get_nurse_list()
        assert len(nurse_list) > 0

        # 检查每个护士都有基本信息
        for nurse in nurse_list:
            assert "nurse_id" in nurse
            assert "name" in nurse
            assert "department" in nurse

    def test_aggregate_by_nurse(self):
        """测试按护士聚合"""
        sample_path = Path(__file__).parent.parent / "data" / "sample_scheduling_2025.csv"

        loader = SchedulingDataLoader(str(sample_path))
        result = loader.load_csv()

        assert result.success is True

        aggregated = loader.aggregate_by_nurse()
        assert len(aggregated) > 0

        # 检查聚合字段
        for agg in aggregated:
            assert "nurse_id" in agg
            assert "night_shift_count" in agg
            assert "holiday_shift_count" in agg
            assert "leave_count" in agg
            assert "total_shifts" in agg


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
