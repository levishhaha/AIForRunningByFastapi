"""聊天接口的请求/响应模型。"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


'''发一句话给教练'''
class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500, description="你想问的话")
    session_key: str | None = Field(
        default=None,
        max_length=32,
        description="会话标识。第一次不传，后端会返回一个；之后追问要带上它，才能接上上下文",
    )


'''一条历史消息'''
class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    created_at: datetime


'''整个会话的历史'''
class ChatHistoryOut(BaseModel):
    session_key: str
    total: int
    items: list[ChatMessageOut]


'''一个会话的摘要（会话列表页用：前端靠它拿到所有 session_key）'''
class ChatSessionOut(BaseModel):
    session_key: str = Field(description="会话标识，拿它去 GET /ai/chat/{session_key} 看完整记录")
    total: int = Field(0, description="这个会话有多少条消息（一问一答算 2 条）")
    title: str = Field("", description="会话标题：取第一条用户提问，太长会截断")
    last_message: str = Field("", description="最后一条消息的内容（截断过），列表页当预览用")
    last_role: str = Field("", description="最后一条是谁说的：user 或 assistant")
    updated_at: datetime | None = Field(None, description="最后一条消息的时间")


'''会话列表'''
class ChatSessionListOut(BaseModel):
    total: int
    items: list[ChatSessionOut]
