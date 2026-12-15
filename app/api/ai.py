"""AI 相关接口，分两类：

1. GET /ai/run|week|today —— 只返回"上下文包"（数据 + 提示词），**不调用大模型**。
   想拿分析结果，把返回的 JSON 连同 prompt 一起发给任意 AI 即可。
2. POST /ai/run/{id}/analyze —— 真的去调大模型（app/services/llm_client.py），
   直接返回分析文字，前端拿来就能显示。
"""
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


'''单次跑步复盘：把这次跑步的数据整理成 AI 能读的一小包'''
@router.get("/run/{activity_id}", status_code=status.HTTP_200_OK, summary="AI 上下文：单次复盘")
async def ai_run(
    activity_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    payload = await ai_service.build_run_payload(db, current_user, activity_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="找不到这条活动，或者它不属于你")
    return payload


'''周复盘'''
@router.get("/week", status_code=status.HTTP_200_OK, summary="AI 上下文：周复盘")
async def ai_week(
    days: int = Query(7, ge=1, le=30, description="看最近多少天"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return await ai_service.build_week_payload(db, current_user, days=days)


'''今天该不该练'''
@router.get("/today", status_code=status.HTTP_200_OK, summary="AI 上下文：今天该不该练")
async def ai_today(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return await ai_service.build_today_payload(db, current_user)


'''让大模型真的分析一次跑步（会花钱，注意调用次数）'''
@router.post(
    "/run/{activity_id}/analyze",
    status_code=status.HTTP_200_OK,
    summary="AI 分析：单次跑步（调用大模型，带缓存）",
)
async def analyze_run(
    activity_id: int,
    refresh: bool = Query(False, description="true = 不用缓存，重新让模型分析一次"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    # ① 先拼上下文包（这一步是本地查库，不花钱）
    payload = await ai_service.build_run_payload(db, current_user, activity_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="找不到这条活动，或者它不属于你")

    # ② 拼 messages：system 放"规矩"（角色 + 输出要求），user 放"数据"
    #    数据里要把 prompt 摘出去，否则同一段提示词会重复喂两遍，白花钱
    data_only = {k: v for k, v in payload.items() if k != "prompt"}
    # sort_keys=True 只是为了让同一份数据每次序列化出来一模一样，
    # 否则字典顺序一变，缓存比对就会误判成"数据变了"。
    payload_text = json.dumps(data_only, ensure_ascii=False, sort_keys=True)
    prompt_version = payload.get("prompt_version") or "run-v1"
    model = settings.llm_model

    # ③ 先看看有没有能复用的旧结论（提示词、模型、数据三者都没变才复用）
    if not refresh:
        cached = await ai_service.get_cached_report(
            db,
            current_user.id,
            scope="run",
            activity_id=activity_id,
            prompt_version=prompt_version,
            model=model,
            payload_text=payload_text,
        )
        if cached is not None:
            return {
                "activity_id": activity_id,
                "prompt_version": prompt_version,
                "model": cached.model,
                "answer": cached.result,
                "cached": True,  # true = 没花钱，直接从库里拿的
                "created_at": cached.created_at.isoformat(),
                "usage": {},
            }

    # ④ 没有缓存（或者要求 refresh）→ 真的调模型。失败时 LlmError 自带 status_code
    messages = [
        {"role": "system", "content": payload["prompt"]},
        {"role": "user", "content": payload_text},
    ]
    try:
        answer, usage = await llm_client.chat(messages)
    except llm_client.LlmError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    # 清一遍排版（表格单元格里的加粗、一级标题），前端才渲染得对
    answer = sanitize_markdown(answer)

    # ⑤ 存下来，下次同样的数据就不用再花钱了
    report = await ai_service.save_report(
        db,
        current_user.id,
        scope="run",
        activity_id=activity_id,
        prompt_version=prompt_version,
        model=model,
        payload_text=payload_text,
        result=answer,
    )

    return {
        "activity_id": activity_id,
        "prompt_version": prompt_version,
        "model": model,
        "answer": answer,
        "cached": False,
        "report_id": report.id,
        "created_at": report.created_at.isoformat(),
        "usage": usage,
    }


# ============ 流式输出（SSE） ============
'''流式分析的真正干活函数（生成器）。

为什么不用 Depends(get_db) 那个会话：
    流式响应是"先返回响应头、再慢慢吐内容"，
    请求处理函数早就返回了，依赖注入的会话那时候可能已经关了，
    所以在生成器里自己开一个会话，用完自己关。
'''


"""把字典包成 SSE 的一帧。"""
def _sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


async def _stream_run_analysis(user_id: int, activity_id: int, refresh: bool):
    async with AsyncSessionLocal() as db:
        user = await db.get(User, user_id)
        if user is None:
            yield _sse({"error": "用户不存在"})
            return

        payload = await ai_service.build_run_payload(db, user, activity_id)
        if payload is None:
            # 404 时响应头已经发出去了，改不了状态码，只能推一条错误事件
            yield _sse({"error": "找不到这条活动，或者它不属于你"})
            return

        data_only = {k: v for k, v in payload.items() if k != "prompt"}
        payload_text = json.dumps(data_only, ensure_ascii=False, sort_keys=True)
        prompt_version = payload.get("prompt_version") or "run-v1"
        model = settings.llm_model

        # 命中缓存：把旧结论一次性推过去（前端看起来像"瞬间写完"）
        if not refresh:
            cached = await ai_service.get_cached_report(
                db,
                user_id,
                scope="run",
                activity_id=activity_id,
                prompt_version=prompt_version,
                model=model,
                payload_text=payload_text,
            )
            if cached is not None:
                yield _sse({"delta": cached.result})
                yield _sse({"done": True, "cached": True, "usage": {}})
                return

        messages = [
            {"role": "system", "content": payload["prompt"]},
            {"role": "user", "content": payload_text},
        ]
        holder: dict = {}
        parts: list[str] = []
        try:
            async for delta in llm_client.chat_stream(messages, holder=holder):
                parts.append(delta)
                yield _sse({"delta": delta})
        except llm_client.LlmError as exc:
            yield _sse({"error": exc.detail})
            return

        answer = "".join(parts).strip()
        if not answer:
            yield _sse({"error": "大模型没有返回任何内容"})
            return

        report = await ai_service.save_report(
            db,
            user_id,
            scope="run",
            activity_id=activity_id,
            prompt_version=prompt_version,
            model=model,
            payload_text=payload_text,
            result=answer,
        )
        yield _sse({"done": True, "cached": False, "report_id": report.id, "usage": holder.get("usage", {})})


'''让大模型逐字分析一次跑步（SSE 流式，首字 1 秒内到）'''
@router.post(
    "/run/{activity_id}/analyze/stream",
    summary="AI 分析：单次跑步（流式，边生成边返回）",
)
async def analyze_run_stream(
    activity_id: int,
    refresh: bool = Query(False, description="true = 不用缓存，重新让模型分析一次"),
    current_user: User = Depends(get_current_user),
):
    return StreamingResponse(
        _stream_run_analysis(current_user.id, activity_id, refresh),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            # 关掉 nginx 之类的缓冲，否则内容会被攒着一次性发，流式就白做了
            "X-Accel-Buffering": "no",
        },
    )


# ============ 结构化输出（前端直接渲染卡片） ============
'''让大模型按固定字段返回，前端拿到就能画卡片、出按钮'''
@router.post(
    "/run/{activity_id}/analyze/structured",
    status_code=status.HTTP_200_OK,
    summary="AI 分析：单次跑步（返回结构化 JSON，带缓存）",
)
async def analyze_run_structured(
    activity_id: int,
    refresh: bool = Query(False, description="true = 不用缓存，重新让模型分析一次"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    base = await ai_service.build_run_payload(db, current_user, activity_id)
    if base is None:
        raise HTTPException(status_code=404, detail="找不到这条活动，或者它不属于你")

    # ① 换上"要 JSON"的提示词（数据不变，只换要求）
    payload = ai_service.build_run_payload_structured(base)
    data_only = {k: v for k, v in payload.items() if k != "prompt"}
    payload_text = json.dumps(data_only, ensure_ascii=False, sort_keys=True)
    prompt_version = payload["prompt_version"]
    model = settings.llm_model

    # ② 缓存：命中的话把存下来的 JSON 文本重新解析一遍再返回
    if not refresh:
        cached = await ai_service.get_cached_report(
            db,
            current_user.id,
            scope="run_json",
            activity_id=activity_id,
            prompt_version=prompt_version,
            model=model,
            payload_text=payload_text,
        )
        if cached is not None:
            try:
                structured = ai_service.normalize_structured(cached.result)
            except ValueError:
                structured = None
            if structured is not None:
                return {
                    "activity_id": activity_id,
                    "prompt_version": prompt_version,
                    "model": cached.model,
                    "data": structured,
                    "cached": True,
                    "created_at": cached.created_at.isoformat(),
                    "usage": {},
                }

    # ③ 真调模型，要求 JSON 模式（response_format=json_object）
    messages = [
        {"role": "system", "content": payload["prompt"]},
        {"role": "user", "content": payload_text},
    ]
    try:
        raw, usage = await llm_client.chat(messages, json_mode=True)
    except llm_client.LlmError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    # ④ 收拾模型返回的 JSON；实在收拾不了就把原文带上，方便你判断是哪里坏了
    try:
        structured = ai_service.normalize_structured(raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"模型返回的不是合法 JSON（{exc}），原文前 200 字：{raw[:200]}",
        ) from exc

    report = await ai_service.save_report(
        db,
        current_user.id,
        scope="run_json",
        activity_id=activity_id,
        prompt_version=prompt_version,
        model=model,
        payload_text=payload_text,
        result=raw,
    )

    return {
        "activity_id": activity_id,
        "prompt_version": prompt_version,
        "model": model,
        "data": structured,
        "cached": False,
        "report_id": report.id,
        "created_at": report.created_at.isoformat(),
        "usage": usage,
    }

# ---------------------------------------------------上面六个接口暂时用不上，chat路由也不会读以上接口生成的内容-------------------------------------
# ============ 聊天教练（工具调用） ============
'''跟教练聊聊'''
@router.post("/chat", status_code=status.HTTP_200_OK, summary="AI聊天，带工具调用的教练")
async def ai_chat(
    data: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    try:
        result = await chat_service.chat(db, current_user, data.message, data.session_key)
    except llm_client.LlmError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return result


"""流式聊天：把 chat_service.stream_chat 的事件原样转发成 SSE 帧。相当于一个外壳"""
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
    "/chat/{session_key}",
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
    "/chat/{session_key}",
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
