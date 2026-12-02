"""聊天会话表：一个 session_key 一行。

为什么需要这张表（以前没有它也能跑）：
    会话本来是从 `chat_message` 按 session_key 分组"算"出来的 —— 能算标题和条数，
    但**存不了摘要**（摘要不属于任何一条消息，它是整段对话的压缩）。而且列表接口
    每次都要 group by，聊得越多越慢。有了这张表，摘要、起止时间都有地方放。

两个时间别混：
    started_at / ended_at   = 这个会话第一句、最后一句**对话**的时间（用户眼中的时间）
    created_at / updated_at = 这行记录建立/修改的时间（数据库自己的时间）

摘要怎么用（详见 app/services/chat_service.py）：
    聊天只带最近 12 条消息，更早的靠 `summary` 这一小段话提醒模型。
    每攒够 12 条新消息就重写一次（不是越加越长，是覆盖重写，长度固定）。
    `summarized_upto_id` 是"已经总结到哪条消息"的水位线：
        比它大的消息 = 还没进摘要的
        总结失败时水位线不动，下次聊完会自动重试
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ChatSession(Base):
    __tablename__ = "chat_session"
    __table_args__ = (
        UniqueConstraint("user_id", "session_key", name="uq_chat_session_user_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user.id"), index=True, nullable=False, comment="所属用户 id"
    )
    session_key: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False, comment="会话标识（前端拿着它继续追问）"
    )

    title: Mapped[str] = mapped_column(
        String(64), nullable=False, default="", server_default="", comment="标题"
    )
    title_source: Mapped[str] = mapped_column(
        String(8),
        nullable=False,
        default="",
        server_default="",
        comment="标题来源：''=还没写 / auto=截取第一句提问 / ai=模型概括 / manual=用户自己改的",
    )
    summary: Mapped[str] = mapped_column(
        Text, nullable=False, default="", server_default="", comment="对话概要（滚动重写，≤300 字）"
    )
    summarized_upto_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
        comment="摘要水位线：id 大于它的消息还没进摘要；0 表示一次都没总结过",
    )
    message_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0", comment="消息条数（一问一答算 2 条）"
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, comment="第一句对话的时间"
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, comment="最后一句对话的时间（没聊过为 NULL）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, comment="记录创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now, comment="记录修改时间"
    )
