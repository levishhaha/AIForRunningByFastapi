"""聊天记录表。

为什么要存：
    聊天不像"分析一次跑步"那样一问一答就完事 —— 用户会追问（"那明天跑多少？"），
    模型必须看到前面说过什么，否则每次都像失忆。

为什么只存 user / assistant 两种角色：
    工具调用的中间结果（原始 JSON）又长又没用，存了只会让上下文越来越贵。
    所以工具结果只在"当次请求里"流传，落库的只有人看的对话。
"""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


'''一条聊天消息'''
class ChatMessage(Base):
    __tablename__ = "chat_message"

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, autoincrement=True, comment="主键"
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("user.id"), index=True, nullable=False, comment="属于哪个用户"
    )
    session_key: Mapped[str] = mapped_column(
        String(32),
        index=True,
        nullable=False,
        comment="会话标识：前端第一次不传、后端生成一个，之后一直带着它",
    )
    role: Mapped[str] = mapped_column(
        String(16), nullable=False, comment="user（我）/ assistant（教练）"
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="消息内容")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, comment="发送时间"
    )

    def __repr__(self) -> str:
        return f"<ChatMessage {self.session_key} {self.role}>"
