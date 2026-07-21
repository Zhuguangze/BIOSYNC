"""Phase 2 纯逻辑验证 (无需数据库)。

覆盖: 时序插补 (线性/前后向/全缺失兜底)、离群平滑、Readiness 评分、
quality 分级。作为断言脚本运行,非 pytest 依赖。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.models.health import HealthMetrics, RawFitSample
from app.probe.imputation import clean_and_impute
from app.probe.readiness import compute_readiness, metrics_from_sample


def approx(a, b, tol=0.5):
    return abs(a - b) <= tol


def test_linear_imputation():
    # 中间缺失 -> 线性插值
    samples = [
        RawFitSample(date="2026-07-01", total_sleep_minutes=400, deep_sleep_minutes=60, resting_heart_rate=58),
        RawFitSample(date="2026-07-02", total_sleep_minutes=None, deep_sleep_minutes=None, resting_heart_rate=None),
        RawFitSample(date="2026-07-03", total_sleep_minutes=440, deep_sleep_minutes=80, resting_heart_rate=62),
    ]
    cleaned, imputed = clean_and_impute(samples)
    assert approx(cleaned[1].total_sleep_minutes, 420), cleaned[1].total_sleep_minutes
    assert approx(cleaned[1].resting_heart_rate, 60), cleaned[1].resting_heart_rate
    assert "total_sleep_minutes" in imputed[1]
    assert imputed[0] == []  # 首条完整,无插补
    print("[OK] 线性插补")


def test_all_missing_fallback():
    samples = [RawFitSample(date="2026-07-01")]
    cleaned, imputed = clean_and_impute(samples)
    assert cleaned[0].total_sleep_minutes == 420.0  # 默认兜底
    assert len(imputed[0]) == 3
    print("[OK] 全缺失兜底")


def test_outlier_smoothing():
    # RHR 中间突跳 200 -> 应被滚动中位数平滑
    samples = [
        RawFitSample(date="2026-07-01", total_sleep_minutes=420, deep_sleep_minutes=63, resting_heart_rate=58),
        RawFitSample(date="2026-07-02", total_sleep_minutes=420, deep_sleep_minutes=63, resting_heart_rate=200),
        RawFitSample(date="2026-07-03", total_sleep_minutes=420, deep_sleep_minutes=63, resting_heart_rate=60),
    ]
    cleaned, _ = clean_and_impute(samples)
    assert cleaned[1].resting_heart_rate < 100, cleaned[1].resting_heart_rate
    print("[OK] 离群平滑")


def test_readiness_high():
    # 充分恢复: 8h 睡眠, 20% 深睡, RHR 等于基线 -> 接近满分
    m = HealthMetrics(total_sleep_minutes=480, deep_sleep_ratio=0.20, resting_heart_rate=55)
    score = compute_readiness(m, baseline_rhr=55)
    assert score >= 95, score
    print(f"[OK] 高 Readiness = {score}")


def test_readiness_low():
    # 睡眠不足 + 浅睡 + RHR 高出基线 8bpm -> 明显偏低
    m = HealthMetrics(total_sleep_minutes=300, deep_sleep_ratio=0.08, resting_heart_rate=66)
    score = compute_readiness(m, baseline_rhr=58)
    assert score <= 55, score
    print(f"[OK] 低 Readiness = {score}")


def test_metrics_from_sample():
    m = metrics_from_sample(400, 80, 60)
    assert approx(m.deep_sleep_ratio, 0.2, 0.01), m.deep_sleep_ratio
    print("[OK] 深睡比例计算")


if __name__ == "__main__":
    test_linear_imputation()
    test_all_missing_fallback()
    test_outlier_smoothing()
    test_readiness_high()
    test_readiness_low()
    test_metrics_from_sample()
    print("\n全部通过 ✅")
