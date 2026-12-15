"""聊天接口的请求/响应模型。"""
import json
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    # 下面三个是"这条回答干了什么"，只有 assistant 消息有值（数据库里存的是 JSON 字符串，
    # 这里用校验器转成对象，前端直接拿到数组/字典，不用自己再 parse）
    tool_calls: list[dict] | None = Field(
        None, description='这条回答查了哪些数据：[{"name": "list_recent_runs", "args": {...}}]'
    )
    usage: dict | None = Field(
        None, description='消耗的 token：{"prompt_tokens": 1234, "completion_tokens": 567}'
    )
    rounds: int | None = Field(None, description="查了几轮才答出来（1 = 一次就答完）")
    created_at: datetime

    @field_validator("tool_calls", "usage", mode="before")
    @classmethod
    def _parse_json(cls, value):
        """数据库里是 JSON 字符串，转成对象；空串/坏数据当作没有。"""
        if value in (None, "", b""):
            return None
        if isinstance(value, str):
            try:
                return json.loads(value)
            except ValueError:
                return None
        return value


'''整个会话的历史'''
class ChatHistoryOut(BaseModel):
    session_key: str
    total: int
    items: list[ChatMessageOut]


'''一个会话的摘要（会话列表页用：前端靠它拿到所有 session_key）'''
class ChatSessionOut(BaseModel):
    id: int = Field(0, description="会话 id（数据库 chat_session 的主键，前端当本地 key 或做单条删除请求更稳）")
    session_key: str = Field(description="会话标识，拿它去 GET /ai/chat/{session_key} 看完整记录")
    title: str = Field("", description="会话标题：取第一条用户提问，太长会截断")
    summary: str = Field("", description="对话概要（每 12 条消息重写一次，≤300 字）；空表示还没攒够")
    total: int = Field(0, description="这个会话有多少条消息（一问一答算 2 条）")
    last_message: str = Field("", description="最后一条消息的内容（截断过），列表页当预览用")
    last_role: str = Field("", description="最后一条是谁说的：user 或 assistant")
    started_at: datetime | None = Field(None, description="第一句对话的时间")
    ended_at: datetime | None = Field(None, description="最后一句对话的时间")
    updated_at: datetime | None = Field(None, description="最后一条消息的时间（和 ended_at 一样，留着兼容旧前端）")


'''会话列表'''
class ChatSessionListOut(BaseModel):
    total: int
    items: list[ChatSessionOut]


'''改会话标题'''
class ChatRenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=30, description="新标题，最多 30 字")

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("标题不能全是空格")
        return text


'''批量删会话：把要删的 session_key 都放进来'''
class ChatDeleteRequest(BaseModel):
    session_keys: list[str] = Field(
        min_length=1,
        max_length=50,
        description="要删的会话标识，可以一次传多个（最多 50 个）",
    )


'''删会话的结果'''
class ChatDeleteResultOut(BaseModel):
    deleted: int = Field(description="真的删掉了几个（传了不存在的 key 不会算进去）")


'''删对话（单条消息）：一个 id 是删单条，多个 id 是删多条'''
class ChatMessageDeleteRequest(BaseModel):
    message_ids: list[int] = Field(
        min_length=1,
        max_length=200,
        description="要删的消息 id，来自 GET /ai/chat/{session_key} 返回的 items[].id；一个就是单条，多个就是批量",
    )


'''删对话的结果（和删会话共用一个结构，字段含义一样：真的删掉了几条）'''
class ChatMessageDeleteResultOut(BaseModel):
    deleted: int = Field(description="真的删掉了几条消息（不属于你的 id 不会被删，也不会计入）")
