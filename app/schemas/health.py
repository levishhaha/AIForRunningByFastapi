"""每日身体状态相关的返回结构（对应 daily_metrics 表）。"""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


'''一天的身体状态（AI 分析时"比赛前那几天睡得怎么样"就靠它）'''
class DailyMetricOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    date: date
    steps: int | None = None
    calories: int | None = None
    exercise_minutes: int | None = None
    floors: int | None = None
    stress_avg: int | None = None

    sleep_total_min: int | None = None
    sleep_deep_min: int | None = None
    sleep_light_min: int | None = None
    sleep_rem_min: int | None = None
    sleep_awake_min: int | None = None
    sleep_hr_avg: int | None = None
    sleep_hr_min: int | None = None
    sleep_hr_max: int | None = None

    resting_hr: int | None = None
    hrv_avg: int | None = None
    hrv_baseline: int | None = None
    hrv_low: int | None = None
    hrv_high: int | None = None
    hrv_status: str | None = None

    recovery_percent: int | None = None
    recovery_level: str | None = None
    recovery_eta_hours: int | None = None
    load_short: int | None = None
    load_long: int | None = None
    load_ratio: float | None = None
    load_comment: str | None = None
    acwr: float | None = None

    synced_at: datetime | None = None


'''同步健康数据的结果'''
class HealthSyncResultOut(BaseModel):
    days: int  # 这次一共处理了几天
    inserted: int  # 新插入几天
    updated: int  # 更新几天
    acwr: float | None = None  # 算出来的急慢性负荷比，数据不够就是 null
    profile: dict = {}  # 顺手同步到 user_profile 的基准值（vo2max / 阈值配速 / 静息心率）
