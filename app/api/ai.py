
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import AsyncSessionLocal, get_db
from app.models.chat_message import ChatMessage
from app.models.user import User
from app.schemas.chat import (
    ChatDeleteRequest,
    ChatDeleteResultOut,
    ChatHistoryOut,
    ChatMessageDeleteRequest,
    ChatMessageDeleteResultOut,
    ChatMessageOut,
    ChatRenameRequest,
    ChatRequest,
    ChatSessionListOut,
    ChatSessionOut,
)
from app.services import ai_service, chat_service, llm_client
from app.services.format_rules import sanitize_markdown

router = APIRouter(prefix="/ai", tags=["ai"])

logger = logging.getLogger(__name__)




'''把字典包成 SSE 的一帧。'''
def _sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


'''流式聊天：把 chat_service.stream_chat 的事件原样转发成 SSE 帧。相当于一个外壳'''
async def _stream_chat(user_id: int, data: ChatRequest):
    async with AsyncSessionLocal() as db:
        user = await db.get(User, user_id)
        if user is None:
            yield _sse({"type": "error", "message": "用户不存在"})
            return
        try:
            # stream_chat是生成器，为什么能for循环呢？因为for本质是“问”stream_chat是否有下一个输出，有的话就能for循环。
            async for event in chat_service.stream_chat(db, user, data.message, data.session_key):
                yield _sse(event)
        except llm_client.LlmError as exc:
            yield _sse({"type": "error", "message": exc.detail})
        except ValueError as exc:
            yield _sse({"type": "error", "message": str(exc)})
        except Exception as exc:  # noqa: BLE001 —— 流里出错只能发给前端，不能返回 500 了
            logger.exception("聊天流式出错")
            yield _sse({"type": "error", "message": f"服务器出错了：{exc}"})


'''跟教练聊天（流式：边想边说，前端能边收边显示）'''
@router.post(
    "/chat/stream",
    status_code=status.HTTP_200_OK,
    summary="AI聊天（流式 SSE）",
)
async def ai_chat_stream(
    data: ChatRequest,
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    return StreamingResponse(
        _stream_chat(current_user.id, data),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            # nginx 看到这个头就不再缓冲，否则流会被攒成一坨再发过来
            "X-Accel-Buffering": "no",
        },
    )


'''我的会话列表'''
@router.get(
    "/chat/sessions",
    status_code=status.HTTP_200_OK,
    response_model=ChatSessionListOut,
    summary="AI 聊天：会话列表（含 session_key）",
)
async def ai_chat_sessions(
    limit: int = Query(20, ge=1, le=100, description="最多返回几个会话"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatSessionListOut:
    rows = await chat_service.list_sessions(db, current_user, limit=limit)
    return ChatSessionListOut(
        total=len(rows),
        items=[ChatSessionOut(**row) for row in rows],
    )


'''批量删会话,可一次传多个 session_key（传 1 个就是删单条会话）'''
@router.delete(
    "/chat/sessions",
    status_code=status.HTTP_200_OK,
    response_model=ChatDeleteResultOut,
    summary="AI 聊天：删除会话（支持批量）",
)
async def ai_chat_delete(
    data: ChatDeleteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatDeleteResultOut:
    deleted = await chat_service.delete_sessions(db, current_user, data.session_keys)
    return ChatDeleteResultOut(deleted=deleted)


'''删对话：一个 id 删单条，多个 id 批量删（会话还在，只删消息）'''
@router.delete(
    "/chat/messages",
    status_code=status.HTTP_200_OK,
    response_model=ChatMessageDeleteResultOut,
    summary="AI 聊天：删除对话消息（单条或批量）",
)
async def ai_chat_delete_messages(
    data: ChatMessageDeleteRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatMessageDeleteResultOut:
    deleted = await chat_service.delete_messages(db, current_user, data.message_ids)
    return ChatMessageDeleteResultOut(deleted=deleted)


'''改会话标题,改过之后系统不会再自动覆盖'''
@router.patch(
    "/chat/sessions/{session_key}",
    status_code=status.HTTP_200_OK,
    summary="AI 聊天：改会话标题",
)
async def ai_chat_rename(
    session_key: str,
    data: ChatRenameRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    session = await chat_service.rename_session(db, current_user, session_key, data.title)
    if session is None:
        raise HTTPException(status_code=404, detail="找不到这个会话")
    return {"session_key": session.session_key, "title": session.title, "detail": "标题已更新"}


'''看某个会话之前的聊天记录'''
@router.get(
    "/chat/sessions/{session_key}",
    status_code=status.HTTP_200_OK,
    response_model=ChatHistoryOut,
    summary="AI 聊天：会话历史",
)
async def ai_chat_history(
    session_key: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatHistoryOut:
    rows = (
        await db.execute(
            select(ChatMessage)
            .where(
                ChatMessage.user_id == current_user.id,
                ChatMessage.session_key == session_key,
            )
            .order_by(ChatMessage.id.asc())
            .limit(200)
        )
    ).scalars().all()
    return ChatHistoryOut(
        session_key=session_key,
        total=len(rows),
        items=[ChatMessageOut.model_validate(row) for row in rows],
    )
