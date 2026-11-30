"""AI 分析结果缓存表。

为什么要有：同一个数据反复调模型，既费钱、每次说法还会飘（今天说你练得好，明天说你练坏了）。
存下来以后"点开就看"，同一个 prompt_version 直接复用。

prompt_version 是重点：改过提示词就应该重新生成，所以版本一变，旧缓存在查询条件里自动不算数。
"""
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''AI 分析结果缓存'''
class AiReport(Base):
    __tablename__ = "ai_report"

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
    scope: Mapped[str] = mapped_column(
        String(16), nullable=False, comment="分析范围:run / week / today"
    )
    activity_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("activity.id"),
        nullable=True,
        comment="scope=run 时指向哪次跑步",
    )
    period_start: Mapped[date | None] = mapped_column(
        Date, nullable=True, comment="统计开始日期"
    )
    period_end: Mapped[date | None] = mapped_column(
        Date, nullable=True, comment="统计结束日期"
    )
    prompt_version: Mapped[str] = mapped_column(
        String(16), nullable=False, default="v1", comment="提示词版本，改提示词就改这个"
    )
    model: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="用的哪个模型"
    )
    payload: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="喂给模型的上下文(JSON)，便于复现"
    )
    result: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="模型返回的分析文本"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, comment="生成时间"
    )

    def __repr__(self) -> str:
        return f"<AiReport user={self.user_id} scope={self.scope} v={self.prompt_version}>"
