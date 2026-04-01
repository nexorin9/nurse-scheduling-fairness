"""
排班数据读取模块

支持：
- CSV 文件加载
- Excel 文件加载
- 自动识别列名（工号/姓名/日期/班次）
- 必填列校验
- 缺失值和异常格式处理
"""

import csv
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass


# 必填列及其别名映射（支持多种列名写法）
COLUMN_ALIASES: Dict[str, List[str]] = {
    "nurse_id": ["nurse_id", "工号", "护士编号", "编号", "id"],
    "name": ["name", "姓名", "护士姓名", "护士名"],
    "date": ["date", "日期", "排班日期", "班次日期"],
    "shift_type": ["shift_type", "班次", "班次类型", "shift"],
    "department": ["department", "科室", "部门", "所属科室"],
}

# 必填列（至少需要这些才能进行分析）
REQUIRED_COLUMNS: Set[str] = {"nurse_id", "date", "shift_type"}

# 可选列
OPTIONAL_COLUMNS: Set[str] = {"name", "department", "is_holiday", "holiday_name", "is_weekend"}

# 班次类型标准化映射
SHIFT_TYPE_NORMALIZE: Dict[str, str] = {
    "白班": "白班",
    "夜班": "夜班",
    "休息": "休息",
    "早班": "早班",
    "中班": "中班",
    "加班": "加班",
    "病假": "病假",
    "事假": "事假",
    "年假": "年假",
    "婚假": "婚假",
    "产假": "产假",
    "陪产假": "陪产假",
    "丧假": "丧假",
    "工伤": "工伤",
    "进修": "进修",
    "培训": "培训",
    "会议": "会议",
    "其他": "其他",
}


@dataclass
class LoadResult:
    """数据加载结果"""
    success: bool
    data: List[Dict]
    total_rows: int
    valid_rows: int
    invalid_rows: int
    errors: List[str]
    column_mapping: Dict[str, str]  # 原始列名 -> 标准列名


class SchedulingDataLoader:
    """
    排班数据读取器

    支持 CSV 和 Excel 格式，自动识别列名，处理缺失值和异常格式。
    """

    def __init__(self, file_path: Optional[str] = None):
        self.file_path: Optional[Path] = Path(file_path) if file_path else None
        self._data: List[Dict] = []
        self._column_mapping: Dict[str, str] = {}
        self._errors: List[str] = []

    @property
    def data(self) -> List[Dict]:
        """返回加载的数据"""
        return self._data

    @property
    def column_mapping(self) -> Dict[str, str]:
        """返回列名映射（原始列名 -> 标准列名）"""
        return self._column_mapping

    @property
    def errors(self) -> List[str]:
        """返回加载过程中的错误列表"""
        return self._errors

    def load_csv(self, file_path: Optional[str] = None, encoding: str = "utf-8-sig") -> LoadResult:
        """
        加载 CSV 文件

        Args:
            file_path: 文件路径，如果为 None 则使用构造函数中的路径
            encoding: 文件编码，默认 utf-8-sig（支持带 BOM 的 UTF-8）

        Returns:
            LoadResult: 包含加载结果和错误信息
        """
        self._errors = []
        self._data = []

        # 确定文件路径
        if file_path:
            self.file_path = Path(file_path)
        elif self.file_path is None:
            return LoadResult(
                success=False,
                data=[],
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                errors=["未指定文件路径"],
                column_mapping={},
            )

        if not self.file_path.exists():
            return LoadResult(
                success=False,
                data=[],
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                errors=[f"文件不存在: {self.file_path}"],
                column_mapping={},
            )

        try:
            with open(self.file_path, "r", encoding=encoding, newline="", errors="replace") as f:
                # 先读取表头
                sample = f.read(4096)
                f.seek(0)

                try:
                    sample_lines = sample.split("\n")
                    if len(sample_lines) > 0:
                        dialect = csv.Sniffer().sniff(sample_lines[0], delimiters=",;\t")
                    else:
                        dialect = csv.excel
                except csv.Error:
                    dialect = csv.excel

                reader = csv.DictReader(f, dialect=dialect)

                # 读取所有行
                rows = list(reader)

                if not rows:
                    return LoadResult(
                        success=False,
                        data=[],
                        total_rows=0,
                        valid_rows=0,
                        invalid_rows=0,
                        errors=["CSV 文件为空"],
                        column_mapping={},
                    )

                # 自动识别列名映射
                if reader.fieldnames is None:
                    return LoadResult(
                        success=False,
                        data=[],
                        total_rows=0,
                        valid_rows=0,
                        invalid_rows=0,
                        errors=["无法读取 CSV 表头"],
                        column_mapping={},
                    )

                self._column_mapping = self._detect_column_mapping(reader.fieldnames)

                # 检查必填列
                missing = self._check_required_columns()
                if missing:
                    return LoadResult(
                        success=False,
                        data=[],
                        total_rows=len(rows),
                        valid_rows=0,
                        invalid_rows=0,
                        errors=[f"缺少必填列: {', '.join(missing)}"],
                        column_mapping=self._column_mapping,
                    )

                # 处理每一行数据
                self._data = self._process_rows(rows)

                total = len(rows)
                valid = len(self._data)
                invalid = total - valid

                return LoadResult(
                    success=True,
                    data=self._data,
                    total_rows=total,
                    valid_rows=valid,
                    invalid_rows=invalid,
                    errors=self._errors if self._errors else [],
                    column_mapping=self._column_mapping,
                )

        except Exception as e:
            return LoadResult(
                success=False,
                data=[],
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                errors=[f"读取 CSV 文件失败: {str(e)}"],
                column_mapping={},
            )

    def load_excel(self, file_path: Optional[str] = None, sheet_name: Optional[str] = None) -> LoadResult:
        """
        加载 Excel 文件

        Args:
            file_path: 文件路径，如果为 None 则使用构造函数中的路径
            sheet_name: 工作表名称，默认为第一个工作表

        Returns:
            LoadResult: 包含加载结果和错误信息
        """
        self._errors = []
        self._data = []

        # 确定文件路径
        if file_path:
            self.file_path = Path(file_path)
        elif self.file_path is None:
            return LoadResult(
                success=False,
                data=[],
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                errors=["未指定文件路径"],
                column_mapping={},
            )

        if not self.file_path.exists():
            return LoadResult(
                success=False,
                data=[],
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                errors=[f"文件不存在: {self.file_path}"],
                column_mapping={},
            )

        try:
            import openpyxl
        except ImportError:
            return LoadResult(
                success=False,
                data=[],
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                errors=["需要安装 openpyxl 库来读取 Excel 文件: pip install openpyxl"],
                column_mapping={},
            )

        try:
            wb = openpyxl.load_workbook(self.file_path, data_only=True)

            if sheet_name:
                if sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                else:
                    return LoadResult(
                        success=False,
                        data=[],
                        total_rows=0,
                        valid_rows=0,
                        invalid_rows=0,
                        errors=[f"未找到工作表: {sheet_name}，可用工作表: {', '.join(wb.sheetnames)}"],
                        column_mapping={},
                    )
            else:
                ws = wb.active

            # 读取表头
            rows = list(ws.iter_rows(values_only=True))

            if not rows:
                return LoadResult(
                    success=False,
                    data=[],
                    total_rows=0,
                    valid_rows=0,
                    invalid_rows=0,
                    errors=["Excel 文件为空"],
                    column_mapping={},
                )

            # 第一行作为表头
            header = [str(h).strip() if h is not None else "" for h in rows[0]]

            # 转换为字典列表
            data_rows = []
            for i, row in enumerate(rows[1:], start=2):
                row_dict = {}
                for j, cell in enumerate(row):
                    if j < len(header):
                        row_dict[header[j]] = cell
                data_rows.append(row_dict)

            # 自动识别列名映射
            self._column_mapping = self._detect_column_mapping(header)

            # 检查必填列
            missing = self._check_required_columns()
            if missing:
                return LoadResult(
                    success=False,
                    data=[],
                    total_rows=len(data_rows),
                    valid_rows=0,
                    invalid_rows=0,
                    errors=[f"缺少必填列: {', '.join(missing)}"],
                    column_mapping=self._column_mapping,
                )

            # 处理每一行数据
            self._data = self._process_rows(data_rows)

            total = len(data_rows)
            valid = len(self._data)
            invalid = total - valid

            return LoadResult(
                success=True,
                data=self._data,
                total_rows=total,
                valid_rows=valid,
                invalid_rows=invalid,
                errors=self._errors if self._errors else [],
                column_mapping=self._column_mapping,
            )

        except Exception as e:
            return LoadResult(
                success=False,
                data=[],
                total_rows=0,
                valid_rows=0,
                invalid_rows=0,
                errors=[f"读取 Excel 文件失败: {str(e)}"],
                column_mapping={},
            )

    def _detect_column_mapping(self, fieldnames: List[str]) -> Dict[str, str]:
        """
        自动识别列名映射

        Args:
            fieldnames: 原始列名列表

        Returns:
            原始列名到标准列名的映射
        """
        mapping: Dict[str, str] = {}

        for std_name, aliases in COLUMN_ALIASES.items():
            for field in fieldnames:
                field_clean = field.strip()
                if field_clean in aliases:
                    mapping[field] = std_name
                    break

        return mapping

    def _check_required_columns(self) -> List[str]:
        """
        检查必填列是否存在

        Returns:
            缺失的必填列列表
        """
        standard_columns = set(self._column_mapping.values())
        missing = []

        for col in REQUIRED_COLUMNS:
            if col not in standard_columns:
                missing.append(col)

        return missing

    def _process_rows(self, rows: List[Dict]) -> List[Dict]:
        """
        处理每一行数据

        - 标准化列名
        - 处理缺失值
        - 标准化班次类型
        - 过滤无效行

        Args:
            rows: 原始行数据

        Returns:
            处理后的数据列表
        """
        processed: List[Dict] = []
        seen: Set[Tuple[str, str]] = set()  # 用于去重 (nurse_id, date)

        for i, row in enumerate(rows, start=2):
            # 标准化列名
            normalized_row: Dict = {}

            for original_col, value in row.items():
                if original_col is None:
                    continue

                col_clean = original_col.strip()

                # 查找对应的标准列名
                std_col = self._column_mapping.get(original_col, col_clean)

                # 如果没有映射，使用原始列名（可能是用户自定义列）
                if original_col not in self._column_mapping:
                    std_col = col_clean

                normalized_row[std_col] = value

            # 检查必填字段
            nurse_id = normalized_row.get("nurse_id", "")

            # 日期处理
            date_val = normalized_row.get("date", "")
            if isinstance(date_val, str):
                date_val = date_val.strip()
            elif hasattr(date_val, "strftime"):
                date_val = date_val.strftime("%Y-%m-%d")

            if not nurse_id:
                self._errors.append(f"第 {i} 行：缺少护士编号")
                continue

            if not date_val:
                self._errors.append(f"第 {i} 行：缺少日期")
                continue

            # 去重检查
            key = (str(nurse_id), str(date_val))
            if key in seen:
                self._errors.append(f"第 {i} 行：重复记录 (护士 {nurse_id}, 日期 {date_val})，跳过")
                continue
            seen.add(key)

            # 班次类型标准化
            shift_type = normalized_row.get("shift_type", "")
            if isinstance(shift_type, str):
                shift_type = shift_type.strip()
                # 尝试匹配标准化班次
                if shift_type in SHIFT_TYPE_NORMALIZE:
                    normalized_row["shift_type"] = SHIFT_TYPE_NORMALIZE[shift_type]
                elif shift_type:
                    # 未知班次类型，记录但不拒绝
                    self._errors.append(f"第 {i} 行：未知班次类型 '{shift_type}'，已保留原值")

            # 处理布尔值
            for bool_col in ["is_holiday", "is_weekend"]:
                if bool_col in normalized_row:
                    val = normalized_row[bool_col]
                    if isinstance(val, bool):
                        normalized_row[bool_col] = val
                    elif isinstance(val, (int, float)):
                        normalized_row[bool_col] = bool(val)
                    elif isinstance(val, str):
                        normalized_row[bool_col] = val.lower() in ("1", "true", "是", "yes", "y")

            # 姓名（可选）
            if "name" not in normalized_row or not normalized_row["name"]:
                normalized_row["name"] = ""

            # 科室（可选）
            if "department" not in normalized_row or not normalized_row["department"]:
                normalized_row["department"] = ""

            processed.append(normalized_row)

        return processed

    def validate_schema(self) -> Tuple[bool, List[str]]:
        """
        验证数据模式是否符合要求

        必填列：nurse_id, date, shift_type
        可选列：name, department, is_holiday, holiday_name, is_weekend

        Returns:
            (是否有效, 错误信息列表)
        """
        errors: List[str] = []

        # 检查是否有数据
        if not self._data:
            errors.append("没有加载任何数据，请先调用 load_csv() 或 load_excel()")
            return False, errors

        # 检查必填列
        if not self._column_mapping:
            errors.append("未识别到任何列名映射")
            return False, errors

        standard_columns = set(self._column_mapping.values())
        for col in REQUIRED_COLUMNS:
            if col not in standard_columns:
                errors.append(f"缺少必填列: {col}")

        # 检查数据类型
        for i, row in enumerate(self._data, start=2):
            if not row.get("nurse_id"):
                errors.append(f"第 {i} 行：护士编号为空")

            if not row.get("date"):
                errors.append(f"第 {i} 行：日期为空")

            if not row.get("shift_type"):
                errors.append(f"第 {i} 行：班次类型为空")

        return len(errors) == 0, errors

    def get_nurse_list(self) -> List[Dict]:
        """
        获取护士列表（去重的护士基本信息）

        Returns:
            List[Dict]，每个 dict 包含 nurse_id, name, department
        """
        nurse_map: Dict[str, Dict] = {}

        for row in self._data:
            nurse_id = row.get("nurse_id", "")
            if not nurse_id:
                continue

            if nurse_id not in nurse_map:
                nurse_map[nurse_id] = {
                    "nurse_id": nurse_id,
                    "name": row.get("name", ""),
                    "department": row.get("department", ""),
                }
            else:
                # 如果有新信息则更新
                if not nurse_map[nurse_id].get("name") and row.get("name"):
                    nurse_map[nurse_id]["name"] = row.get("name")
                if not nurse_map[nurse_id].get("department") and row.get("department"):
                    nurse_map[nurse_id]["department"] = row.get("department")

        return list(nurse_map.values())

    def aggregate_by_nurse(self) -> List[Dict]:
        """
        按护士聚合排班数据，统计各类班次数量

        Returns:
            List[Dict]，每个 dict 包含：
            - nurse_id, name, department
            - night_shift_count, holiday_shift_count, consecutive_shift_count
            - leave_count（请假次数）
            - total_shifts（总班次）
        """
        from collections import defaultdict

        nurse_stats: Dict[str, Dict] = defaultdict(lambda: {
            "night_shift_count": 0,
            "holiday_shift_count": 0,
            "consecutive_shift_count": 0,
            "leave_count": 0,
            "total_shifts": 0,
            "name": "",
            "department": "",
        })

        # 按日期和护士排序，用于计算连班
        sorted_data = sorted(self._data, key=lambda x: (x.get("nurse_id", ""), x.get("date", "")))

        prev_key: Optional[Tuple[str, str]] = None

        for row in sorted_data:
            nurse_id = row.get("nurse_id", "")
            if not nurse_id:
                continue

            stats = nurse_stats[nurse_id]
            stats["name"] = row.get("name", "") or stats["name"]
            stats["department"] = row.get("department", "") or stats["department"]

            shift_type = row.get("shift_type", "")
            is_holiday = row.get("is_holiday", False)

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

            # 连班判断（同一护士连续两天有班次，且不是休息/请假）
            current_key = (nurse_id, row.get("date", ""))
            if prev_key and prev_key[0] == nurse_id:
                # 找前一条记录（需要按日期排序后才能准确判断）
                # 简化处理：同一天算一次，这里暂不实现复杂连班逻辑
                pass

            prev_key = current_key

        # 转换为列表
        result = []
        for nurse_id, stats in nurse_stats.items():
            result.append({
                "nurse_id": nurse_id,
                "name": stats["name"],
                "department": stats["department"],
                "night_shift_count": stats["night_shift_count"],
                "holiday_shift_count": stats["holiday_shift_count"],
                "consecutive_shift_count": stats["consecutive_shift_count"],
                "leave_count": stats["leave_count"],
                "total_shifts": stats["total_shifts"],
            })

        return result


def load_scheduling_data(file_path: str) -> LoadResult:
    """
    便捷函数：自动识别文件类型并加载

    Args:
        file_path: 文件路径（支持 CSV 和 Excel）

    Returns:
        LoadResult
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    loader = SchedulingDataLoader(file_path)

    if suffix == ".csv":
        return loader.load_csv()
    elif suffix in [".xlsx", ".xls"]:
        return loader.load_excel()
    else:
        return LoadResult(
            success=False,
            data=[],
            total_rows=0,
            valid_rows=0,
            invalid_rows=0,
            errors=[f"不支持的文件格式: {suffix}，仅支持 CSV 和 Excel"],
            column_mapping={},
        )
