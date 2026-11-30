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
