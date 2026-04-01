"""
配置加载模块

支持：
- 加载 YAML 配置文件
- CLI 参数覆盖配置文件
- 默认值 fallback
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


class Config:
    """配置数据类"""

    def __init__(
        self,
        night_shift_weight: float = 3.0,
        holiday_weight: float = 2.0,
        consecutive_penalty: float = 1.5,
        leave_deduction: float = 0.5,
        continuous_night_penalty: float = 0.5,
        weekend_weight: float = 1.5,
        department_multipliers: Optional[Dict[str, float]] = None,
        holidays: Optional[Dict[str, Any]] = None,
    ):
        self.night_shift_weight = night_shift_weight
        self.holiday_weight = holiday_weight
        self.consecutive_penalty = consecutive_penalty
        self.leave_deduction = leave_deduction
        self.continuous_night_penalty = continuous_night_penalty
        self.weekend_weight = weekend_weight
        self.department_multipliers = department_multipliers or {"普通": 1.0}
        self.holidays = holidays or {}

    def __repr__(self) -> str:
        return (
            f"Config(night_shift_weight={self.night_shift_weight}, "
            f"holiday_weight={self.holiday_weight}, "
            f"consecutive_penalty={self.consecutive_penalty}, "
            f"leave_deduction={self.leave_deduction}, "
            f"continuous_night_penalty={self.continuous_night_penalty}, "
            f"weekend_weight={self.weekend_weight})"
        )


class ConfigLoader:
    """
    配置加载器

    加载顺序（后面覆盖前面）：
    1. 默认值
    2. config/default.yaml（如存在）
    3. 用户指定配置文件（如 --config 指定）
    4. CLI 参数（如 --night-weight 指定）
    """

    DEFAULT_CONFIG_PATH = Path(__file__).parent.parent / "config" / "default.yaml"

    def __init__(self, config_path: Optional[str] = None):
        self.config_path: Optional[Path] = Path(config_path) if config_path else None

    def load(self) -> Config:
        """
        加载配置

        Returns:
            Config 对象
        """
        # 1. 加载默认值
        config_data: Dict[str, Any] = {
            "burden_weights": {
                "night_shift_weight": 3.0,
                "holiday_weight": 2.0,
                "consecutive_penalty": 1.5,
                "leave_deduction": 0.5,
                "continuous_night_penalty": 0.5,
                "weekend_weight": 1.5,
            },
            "department_multipliers": {
                "ICU": 1.3,
                "急诊": 1.4,
                "手术室": 1.2,
                "普通": 1.0,
            },
            "holidays": {},
        }

        # 2. 尝试加载默认配置文件
        if self.DEFAULT_CONFIG_PATH.exists():
            try:
                with open(self.DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
                    default_data = yaml.safe_load(f)
                    if default_data:
                        config_data.update(default_data)
            except Exception:
                pass  # 使用默认值

        # 3. 加载用户指定配置文件
        if self.config_path and self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    user_data = yaml.safe_load(f)
                    if user_data:
                        self._merge_config(config_data, user_data)
            except Exception as e:
                raise ValueError(f"加载配置文件失败: {e}")

        # 4. 构建 Config 对象
        weights = config_data.get("burden_weights", {})
        dept_multipliers = config_data.get("department_multipliers", {})
        holidays = config_data.get("holidays", {})

        return Config(
            night_shift_weight=weights.get("night_shift_weight", 3.0),
            holiday_weight=weights.get("holiday_weight", 2.0),
            consecutive_penalty=weights.get("consecutive_penalty", 1.5),
            leave_deduction=weights.get("leave_deduction", 0.5),
            continuous_night_penalty=weights.get("continuous_night_penalty", 0.5),
            weekend_weight=weights.get("weekend_weight", 1.5),
            department_multipliers=dept_multipliers,
            holidays=holidays,
        )

    def _merge_config(self, base: Dict[str, Any], override: Dict[str, Any]) -> None:
        """
        深度合并配置（override 覆盖 base）

        Args:
            base: 基础配置（会被修改）
            override: 覆盖配置
        """
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                self._merge_config(base[key], value)
            else:
                base[key] = value

    @staticmethod
    def apply_cli_overrides(
        config: Config,
        *,
        night_shift_weight: Optional[float] = None,
        holiday_weight: Optional[float] = None,
        consecutive_penalty: Optional[float] = None,
        leave_deduction: Optional[float] = None,
        continuous_night_penalty: Optional[float] = None,
        weekend_weight: Optional[float] = None,
    ) -> Config:
        """
        用 CLI 参数覆盖配置

        Args:
            config: 基础配置
            night_shift_weight: CLI --night-weight
            holiday_weight: CLI --holiday-weight
            consecutive_penalty: CLI --consecutive-penalty
            leave_deduction: CLI --leave-deduction
            continuous_night_penalty: CLI --continuous-night-penalty
            weekend_weight: CLI --weekend-weight

        Returns:
            新的 Config 对象（不修改原对象）
        """
        return Config(
            night_shift_weight=night_shift_weight if night_shift_weight is not None else config.night_shift_weight,
            holiday_weight=holiday_weight if holiday_weight is not None else config.holiday_weight,
            consecutive_penalty=consecutive_penalty if consecutive_penalty is not None else config.consecutive_penalty,
            leave_deduction=leave_deduction if leave_deduction is not None else config.leave_deduction,
            continuous_night_penalty=continuous_night_penalty if continuous_night_penalty is not None else config.continuous_night_penalty,
            weekend_weight=weekend_weight if weekend_weight is not None else config.weekend_weight,
            department_multipliers=config.department_multipliers,
            holidays=config.holidays,
        )
