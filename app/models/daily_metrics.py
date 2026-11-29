"""每日身体状态表（一个用户一天一行）。

为什么需要它：AI 只看到"今天跑了 6 公里、配速 4:30"是没法判断好坏的，
得知道"你今天静息心率涨了 5、HRV 低于基线、昨晚只睡 5 小时、最近 7 天负荷翻了 2 倍"。
这些判断全部依赖这张按天累积的表。

数据来源（全部来自高驰，我们只做搬运和换算）：
    queryDailyHealthData  → 步数 / 卡路里 / 运动分钟 / 楼层 / 压力 / 睡眠各段时长 / 睡眠心率 / 静息心率
    querySleepHrv         → HRV 均值、基线、正常范围、状态
    queryRecoveryStatus   → 恢复百分比、等级、还差几小时恢复满
    queryTrainingLoadAssessment → 短期/长期负荷、比值、评语
    acwr                  → 我们自己算的（见 docs/DATA_DESIGN.md 3.12）

⚠️ 睡眠算"醒来那天"：22:00 睡到第二天 7:00，这条记录算在第二天。高驰自己也这么标。
"""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''每日身体状态（一个用户一天一行）'''
class DailyMetric(Base):
    __tablename__ = "daily_metrics"
    # 同一个用户同一天只能有一行，同步时按这个键做"有则更新、无则插入"
    __table_args__ = (
        UniqueConstraint("user_id", "date", name="uq_daily_metric_user_date"),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键"
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user.id"),
        index=True,
        nullable=False,
        comment="属于哪个用户",
    )
    date: Mapped[date] = mapped_column(
        Date, index=True, nullable=False, comment="日期（睡眠算醒来那天）"
    )

    # ---- 日常活动 ----
    steps: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="步数")
    calories: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="消耗卡路里"
    )
    exercise_minutes: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="运动分钟数"
    )
    floors: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="爬楼层数"
    )
    stress_avg: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="全天平均压力"
    )

    # ---- 睡眠 ----
    sleep_total_min: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="总睡眠(分钟)"
    )
    sleep_deep_min: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="深睡(分钟)"
    )
    sleep_light_min: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="浅睡(分钟)"
    )
    sleep_rem_min: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="REM(分钟)"
    )
    sleep_awake_min: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="清醒(分钟)"
    )
    sleep_hr_avg: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="睡眠平均心率"
    )
    sleep_hr_min: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="睡眠最低心率"
    )
    sleep_hr_max: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="睡眠最高心率"
    )

    # ---- 心率变异性 HRV（判断"今天该不该练"最灵的指标之一）----
    resting_hr: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="静息心率"
    )
    hrv_avg: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="HRV 均值(毫秒)"
    )
    hrv_baseline: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="HRV 长期基线"
    )
    hrv_low: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="正常范围下限"
    )
    hrv_high: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="正常范围上限"
    )
    hrv_status: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="HRV 状态:Normal / Below normal 等"
    )

    # ---- 恢复与负荷 ----
    recovery_percent: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="恢复百分比"
    )
    recovery_level: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="恢复等级:Fresh / Normal 等"
    )
    recovery_eta_hours: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="还差几小时完全恢复"
    )
    load_short: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="短期训练负荷(约7天)"
    )
    load_long: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="长期训练负荷(约28天)"
    )
    load_ratio: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="短期÷长期负荷比"
    )
    load_comment: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="高驰给的评语:Maintaining / Optimized 等"
    )
    acwr: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="我们自己算的急慢性负荷比"
    )

    synced_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="最后同步时间",
    )

    def __repr__(self) -> str:
        return f"<DailyMetric user={self.user_id} {self.date} hrv={self.hrv_avg}>"
