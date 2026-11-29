"""分段表（一次跑步的每公里一行）。

数据来自高驰的 queryActivityLapData（返回的是结构化 JSON，不是文本，比 detail 好解析）。

两组数据都会存：
    group_type = 0    每公里自动圈（高驰原生叫 type=2）
    group_type = -1   整条汇总（高驰原生叫 type=-1）

⚠️ 单位陷阱（实测出来的，别再猜）：
    distance      高驰给 100000 表示 1 公里 → 单位是厘米，入库 ÷100
    totalLength   名字像距离，其实是"累计用时秒"
    avgPace       秒/公里，可以直接用
    avgStrideLength 厘米（120 = 1.20 米）
    strideHeight  毫米（80 = 8.0 厘米）
    groundTime    毫秒（210 = 210 毫秒）
    avgSpeedV2    单位不明（1313 对不上 3.65m/s），先不用
"""
from sqlalchemy import Boolean, Float, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''跑步分段（每公里一行）'''
class ActivityLap(Base):
    __tablename__ = "activity_lap"
    # 同一次活动的同一组、同一圈，只能有一行。重同步时先删掉整条活动的圈再插，就不会残留脏数据。
    __table_args__ = (
        UniqueConstraint(
            "activity_id", "group_type", "lap_index", name="uq_activity_lap"
        ),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键"
    )
    activity_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("activity.id"),
        index=True,
        nullable=False,
        comment="属于哪次活动",
    )
    group_type: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="0=每公里自动圈，-1=整条汇总"
    )
    lap_index: Mapped[int] = mapped_column(
        Integer, nullable=False, comment="第几圈(从 1 开始)"
    )

    distance_m: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, comment="本段距离(米)"
    )
    duration_s: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, comment="本段用时(秒)"
    )
    cumulative_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="累计用时(秒)"
    )
    avg_pace_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="本段平均配速(秒/公里)"
    )
    adjusted_pace_s: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="本段等价配速(秒/公里)"
    )

    avg_hr: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="本段平均心率"
    )
    max_hr: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="本段最大心率"
    )
    avg_cadence: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="本段平均步频(步/分)"
    )
    max_cadence: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="本段最大步频(步/分)"
    )
    avg_stride_m: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="本段平均步幅(米)"
    )

    # ---- 跑步技术指标（设备不支持时高驰给 0，别当成真实值）----
    ground_time_ms: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="触地时间(毫秒)，跑步技术核心指标"
    )
    ground_balance: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="左右平衡(%)，0 表示设备不支持"
    )
    stride_height_mm: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="垂直振幅(毫米)"
    )
    stride_ratio: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="垂直步幅比(%)"
    )
    form_power: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="姿势功率(W)"
    )
    leg_stiffness: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="下肢刚度(kN/m)"
    )

    elev_gain: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="本段爬升(米)"
    )
    elev_loss: Mapped[float | None] = mapped_column(
        Float, nullable=True, comment="本段下降(米)"
    )
    is_fastest: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, comment="是否最快圈"
    )

    def __repr__(self) -> str:
        return (
            f"<ActivityLap activity={self.activity_id} group={self.group_type} "
            f"lap={self.lap_index} pace={self.avg_pace_s}s>"
        )
