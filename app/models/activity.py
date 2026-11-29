"""跑步活动表。

数据不是用户手填的，是从高驰 COROS 同步下来的（走 MCP，见 services/coros_service.py）。
"""
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''高驰同步下来的活动（一次跑步/骑行一条）'''
class Activity(Base):
    __tablename__ = "activity"
    # 同一个用户 + 同一条高驰活动，只能有一行。
    # 这是"重复同步不产生脏数据"的保险：第二次同步同一条活动时走更新，不新增。
    __table_args__ = (
        UniqueConstraint("user_id", "coros_activity_id", name="uq_activity_user_coros"),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键"
    )
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("user.id"),
        index=True,
        nullable=False,
        comment="所属用户 id",
    )
    coros_activity_id: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        comment="高驰那边的活动 id（去重靠它）",
    )
    name: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="活动名称，如 '湘潭市 跑步'"
    )
    sport_type: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="运动类型编号（跑步=100）"
    )
    sport_name: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="运动类型名称，如 Running"
    )

    # 高驰给的是 unix 时间戳（字符串），入库前已经转成 datetime（本地时间）
    start_time: Mapped[datetime] = mapped_column(
        DateTime, index=True, nullable=False, comment="开始时间"
    )
    end_time: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="结束时间"
    )
    duration_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="运动时长(秒)"
    )
    distance_meters: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, comment="距离(米)"
    )

    # 下面这些高驰经常给 null，所以都要允许为空
    avg_hr: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="平均心率")
    max_hr: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="最大心率")
    calories: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="消耗卡路里")
    training_load: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="训练负荷"
    )
    avg_power: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="平均功率")
    normalized_power: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="标准化功率(NP)"
    )
    elevation_gain: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="累计爬升(米)"
    )

    # ================= 汇总指标（来自 getActivityDetail / FIT 的 session 段）=================
    # 列表接口 querySportRecords 只给 8 个字段，这些都得另外调详情接口才有。
    moving_duration_seconds: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="运动时长(秒)，不含暂停"
    )
    avg_pace_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="平均配速(秒/公里)，274 就是 4:34"
    )
    moving_pace_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="移动平均配速(秒/公里)"
    )
    adjusted_pace_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="等价配速(秒/公里)，高驰按坡度折算过"
    )
    best_km_pace_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="最快 1 公里配速(秒/公里)"
    )
    elevation_loss_m: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="累计下降(米)"
    )
    avg_cadence: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="平均步频(步/分)，已按双脚换算"
    )
    avg_stride_length_m: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="平均步幅(米)"
    )
    aerobic_te: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="有氧训练效果"
    )
    anaerobic_te: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="无氧训练效果"
    )
    training_focus: Mapped[str | None] = mapped_column(
        String(32), nullable=True, comment="训练焦点，如 VO2 Max"
    )
    performance: Mapped[str | None] = mapped_column(
        String(16), nullable=True, comment="表现评价，如 Best"
    )
    fit_path: Mapped[str | None] = mapped_column(
        String(255), nullable=True, comment="FIT 原件相对路径"
    )

    # ================= 派生特征（我们自己算的，公式见 docs/DATA_DESIGN.md 第 3 节）=================
    # 全部允许为空：算不出来就留 NULL，绝不填 0（填 0 会让 AI 误判）
    hr_drift_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="心率漂移率(%)，正数=后半程效率下降"
    )
    pace_cv_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="分段配速变异系数(%)，越小越稳"
    )
    pace_fade_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="后程掉速(%)，正数=变慢"
    )
    cadence_fade_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="步频衰减(%)，负数=掉步频"
    )
    intensity_hr_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="平均心率占最大心率(%)"
    )
    intensity_pace_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="阈值配速占平均配速(%)，>100 表示比阈值还快"
    )
    trimp: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="训练冲量(TRIMP)"
    )
    efficiency_factor: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="效率因子(米/分钟÷心率)"
    )
    split_range_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="最快与最慢公里配速差(秒)"
    )
    stance_time_fade_pct: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="触地时间衰减(%)，正数=疲劳"
    )
    recovery_hours: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="预估恢复小时数(经验公式)"
    )
    feature_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="特征公式版本，0=还没算过",
    )

    # ================= 同步标记（三段式同步用来断点续跑）=================
    # 分开三个：detail / lap / stream 可以分别失败、分别重试
    detail_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="汇总详情最后同步时间"
    )
    lap_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="分段最后同步时间"
    )
    stream_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="秒级流最后同步时间"
    )

    # 高驰返回的原始 JSON 存一份。以后想加字段（比如平均步频）不用重新拉数据，
    # 但要注意：新字段必须能从这份 raw_json 里解析出来，解析不到的还得重拉。
    raw_json: Mapped[str | None] = mapped_column(Text, nullable=True, comment="接口原始返回")

    synced_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
        comment="最后同步时间",
    )

    def __repr__(self) -> str:
        return (
            f"<Activity id={self.id} coros_id={self.coros_activity_id} "
            f"name={self.name!r} distance={self.distance_meters}m>"
        )
