"""秒级数据表（一次跑步一行）。

为什么要单独建表、为什么不一个点一行：
    一次跑步 1101 个点（1 秒 1 个），一年 500 次就是 55 万行。
    一列一个点的存法会让 SQLite 又慢又占地方，而且我们其实不会去 SQL 里查"第 487 秒的心率"，
    而是在 Python 里整段取出来算/AI 打包。所以按列打包成一块二进制存一行，最省空间：
    1101 点 × 约 27 字节 ≈ 30KB，gzip 后约 8~12KB。

编码格式见 docs/DATA_DESIGN.md 4.1：
    头部 8 字节：版本(1) + 通道数(1) + 保留(2) + 点数(4)
    之后按通道依次排：每个通道所有点连续放（列式），不再是"一个点一组"（行式）。
    这样同一列的数据类型一致，压缩率更高。
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''跑步秒级数据（一次跑步一行）'''
class ActivityStream(Base):
    __tablename__ = "activity_stream"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键"
    )
    activity_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("activity.id"),
        unique=True,  # 一次跑步只留一份，重同步时直接覆盖
        index=True,
        nullable=False,
        comment="属于哪次活动",
    )
    sample_rate: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, comment="采样间隔(秒)，现在都是 1"
    )
    point_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, comment="点数，如 1101"
    )
    channels: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        default="",
        comment="通道名，逗号分隔，如 t,hr,cad,speed,dist,alt,lat,lon",
    )
    data: Mapped[bytes] = mapped_column(
        LargeBinary, nullable=False, comment="gzip 压缩后的定长二进制（格式见文档 4.1）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, comment="入库时间"
    )

    def __repr__(self) -> str:
        return (
            f"<ActivityStream activity={self.activity_id} "
            f"points={self.point_count} {len(self.data or b'')}B>"
        )
