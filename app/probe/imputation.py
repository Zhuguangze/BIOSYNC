"""时序数据清洗与插补 (Data Imputation)。

容错策略 (按优先级):
  1. 线性插值 — 缺失点两侧均有有效值时,按位置线性填充。
  2. 前向/后向填充 — 序列首/尾缺失时,用最近的有效值兜底。
  3. 历史均值兜底 — 整段全缺失时,用生理常识默认值。

离群平滑: 采用滚动中位数 (窗口=3) 检测,偏离中位数超过阈值的点视为异常并替换,
避免手表偶发错误读数 (如 RHR 突跳到 200) 污染 Readiness 计算。

不依赖 numpy/pandas,纯 Python 实现,保持容器镜像轻量。
"""
from __future__ import annotations

from statistics import median

from app.core.logging import get_logger
from app.models.health import RawFitSample

logger = get_logger(__name__)

# 生理常识默认值 (整段缺失时的最后兜底)
_DEFAULTS = {
    "total_sleep_minutes": 420.0,   # 7h
    "deep_sleep_minutes": 63.0,     # ~15%
    "resting_heart_rate": 60.0,
}

# 离群检测: 与滚动中位数的相对偏离阈值
_OUTLIER_REL_THRESHOLD = 0.4


def _extract(samples: list[RawFitSample], field: str) -> list[float | None]:
    return [getattr(s, field) for s in samples]


def _linear_impute(series: list[float | None], default: float) -> tuple[list[float], list[bool]]:
    """返回 (填充后序列, 每点是否被插补的标记)。"""
    n = len(series)
    imputed_flags = [v is None for v in series]
    out: list[float | None] = list(series)

    # 全缺失 -> 默认值兜底
    if all(v is None for v in series):
        return [default] * n, [True] * n

    # 逐个缺失点插值
    for i in range(n):
        if out[i] is not None:
            continue
        prev_idx = next((j for j in range(i - 1, -1, -1) if out[j] is not None), None)
        next_idx = next((j for j in range(i + 1, n) if out[j] is not None), None)

        if prev_idx is not None and next_idx is not None:
            # 线性插值
            span = next_idx - prev_idx
            step = (out[next_idx] - out[prev_idx]) / span
            out[i] = out[prev_idx] + step * (i - prev_idx)
        elif prev_idx is not None:
            out[i] = out[prev_idx]        # 后向: 用前值
        elif next_idx is not None:
            out[i] = out[next_idx]        # 前向: 用后值

    return [float(v) for v in out], imputed_flags


def _smooth_outliers(series: list[float], field: str) -> list[float]:
    """滚动中位数离群平滑 (窗口=3)。"""
    n = len(series)
    if n < 3:
        return series
    out = list(series)
    for i in range(n):
        lo = max(0, i - 1)
        hi = min(n, i + 2)
        window = series[lo:hi]
        med = median(window)
        if med > 0 and abs(series[i] - med) / med > _OUTLIER_REL_THRESHOLD:
            logger.info("离群平滑 %s[%d]: %.1f -> %.1f", field, i, series[i], med)
            out[i] = med
    return out


def clean_and_impute(samples: list[RawFitSample]) -> tuple[list[RawFitSample], list[list[str]]]:
    """对一批原始样本执行插补 + 离群平滑。

    返回 (清洗后样本, 每条样本被插补的字段名列表)。
    """
    if not samples:
        return [], []

    fields = ["total_sleep_minutes", "deep_sleep_minutes", "resting_heart_rate"]
    imputed_matrix: list[list[bool]] = []
    cleaned_series: dict[str, list[float]] = {}

    for field in fields:
        raw = _extract(samples, field)
        filled, flags = _linear_impute(raw, _DEFAULTS[field])
        cleaned_series[field] = _smooth_outliers(filled, field)
        imputed_matrix.append(flags)

    cleaned: list[RawFitSample] = []
    per_sample_imputed: list[list[str]] = []
    for i, s in enumerate(samples):
        cleaned.append(
            RawFitSample(
                date=s.date,
                total_sleep_minutes=cleaned_series["total_sleep_minutes"][i],
                deep_sleep_minutes=cleaned_series["deep_sleep_minutes"][i],
                resting_heart_rate=cleaned_series["resting_heart_rate"][i],
            )
        )
        imputed = [fields[f] for f in range(len(fields)) if imputed_matrix[f][i]]
        per_sample_imputed.append(imputed)

    return cleaned, per_sample_imputed
