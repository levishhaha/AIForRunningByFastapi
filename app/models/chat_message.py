"""聊天记录表。

为什么要存：
    聊天不像"分析一次跑步"那样一问一答就完事 —— 用户会追问（"那明天跑多少？"），
    模型必须看到前面说过什么，否则每次都像失忆。

为什么只存 user / assistant 两种角色：
    工具调用的中间结果（原始 JSON）又长又没用，存了只会让上下文越来越贵。
    所以工具结果只在"当次请求里"流传，落库的只有人看的对话。

那为什么还要存 tool_calls / usage / rounds：
    它们不占模型上下文（不进 messages），但前端看历史时需要知道"这条回答查过什么、
    花了多少钱、几轮查完的"。所以这三列只给前端看，永不回填给模型。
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
    tool_calls: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="这次回答查了哪些数据，JSON 数组："
        '[{"name": "list_recent_runs", "args": {"days": 7}}]（只 user 消息为空）',
    )
    usage: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="这次回答花掉的 token，JSON：{\"prompt_tokens\": 1234, \"completion_tokens\": 567}",
    )
    rounds: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="模型查了几轮才给出答案（1 = 一次就答完）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=datetime.now, comment="发送时间"
    )

    def __repr__(self) -> str:
        return f"<ChatMessage {self.session_key} {self.role}>"
