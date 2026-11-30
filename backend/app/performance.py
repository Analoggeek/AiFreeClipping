"""Shared CPU work-budget settings for clip rendering and export jobs."""
from __future__ import annotations

import math
from typing import Any

CPU_PERFORMANCE_SETTING = "cpu_performance_percent"
CPU_PERFORMANCE_LEVELS = (50, 80, 90)
DEFAULT_CPU_PERFORMANCE_PERCENT = 80


def normalize_cpu_performance_percent(value: Any) -> int:
    """Accept supported CPU work-budget targets; otherwise use the standard default."""
    try:
        percent = int(str(value).strip().removesuffix("%"))
    except (TypeError, ValueError, OverflowError):
        return DEFAULT_CPU_PERFORMANCE_PERCENT
    return percent if percent in CPU_PERFORMANCE_LEVELS else DEFAULT_CPU_PERFORMANCE_PERCENT


def get_cpu_performance_percent() -> int:
    """Read the saved target without importing the database at module load time."""
    from .db import db

    return normalize_cpu_performance_percent(
        db.get_setting(CPU_PERFORMANCE_SETTING, str(DEFAULT_CPU_PERFORMANCE_PERCENT))
    )


def cpu_budget_cores(cpu_count: Any, performance_percent: Any = None) -> int:
    """Convert the selected allocation target into a bounded whole-core budget.

    Rounding up avoids undershooting the chosen target when the machine has an
    odd number of cores. This is an allocation limit, not a CPU-utilization or
    render-speed guarantee.
    """
    try:
        total = max(1, int(cpu_count))
    except (TypeError, ValueError, OverflowError):
        total = 1
    percent = (
        get_cpu_performance_percent()
        if performance_percent is None
        else normalize_cpu_performance_percent(performance_percent)
    )
    return max(1, min(total, math.ceil(total * percent / 100)))
