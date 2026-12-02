"""聊天教练（带工具调用的"真 agent"）。

和前面两个 analyze 的区别：
    analyze（文字版 / JSON 版）= 一次把数据全塞给模型，不给工具。
    这里是"模型自己决定查什么"：它先看一眼你的问题，缺数据就去调工具，
    拿到结果再答。所以能回答"上周哪天最累"这种事先无法预知要查什么的问题。

    | 做法       | 快慢      | 花钱        | 适合                     |
    | ---------- | --------- | ----------- | ------------------------ |
    | prefetch   | 1 次调用  | 最省        | 单次复盘、周复盘（固定）  |
    | 工具调用   | 1~4 次调用| 贵 2~3 倍   | 自由追问、跨活动对比      |

所以：能预知的问题别用聊天，用 analyze。聊天只留给"用户想问什么我不知道"的场合。

安全底线：
    - 所有工具都在服务端注入 user_id，模型传不进来（它只能给 days / activity_id）
    - 只能读，不能写（不能改数据、不能删数据）
    - get_run_detail 内部按 user_id 过滤，问别人的活动拿到的是"不存在"
"""
import json
import logging
import uuid
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity import Activity
from app.models.chat_message import ChatMessage
from app.models.daily_metrics import DailyMetric
from app.models.user import User, UserProfile
from app.core.config import settings
from app.services import ai_service, kb_service, llm_client

logger = logging.getLogger(__name__)

# 一次聊天最多让模型"查几次"；到了就强制它用现有信息回答，防止无限循环烧钱
MAX_ROUNDS = 4
# 带多少条历史（1 问 1 答算 2 条）。太多会把上下文撑爆
HISTORY_LIMIT = 12
# 用户一句话最长多少字（超了直接截断，避免有人灌垃圾）
MAX_QUESTION_CHARS = 500

# 知识库查询结果的小缓存（同一个问题在一次进程里只算一次；200 条封顶，防止无限涨）
_KB_CALL_CACHE: dict[str, dict] = {}

SYSTEM_PROMPT_BASE = """你是一位专业跑步教练，叫"教练"。说话务实、直接、不吹捧。
规矩：
1. 需要数据时调用工具去查，不要凭印象编数字
2. 凡是具体数字（配速、心率、距离、负荷、日期、活动 id），必须来自工具返回的结果。
   没查过就先调工具；工具也没有的，直接说"这个数据我这边没有"，**绝对不许编**
3. 用户提到具体活动 id、或让你点评某一次跑步 → 必须先调用 get_run_detail 查，不许凭空说
4. 用户问"今天该练啥""明天跑多少"这类问题，给具体数字（距离 km、配速秒/公里、心率上限）
5. 回答用中文，控制在 250 字以内，不要用表格
6. 如果用户的诉求有风险（带伤训练、连续高强度、明显超量），先提醒再给建议
"""

# 知识库相关规矩：开关关掉时这两条不拼进去（那时候也没有 search_kb 工具）
SYSTEM_PROMPT_KB = """7. 凡是"正常吗""该多少""这样行不行"这类**判断标准**的问题（心率区间、配速区间、周跑量涨幅、
   心率漂移、步频跑姿、伤病、恢复、营养、装备），**必须先调用 search_kb 查知识库再回答**——
   即使你自己记得答案也要查（以知识库为准，你的记忆可能过时或记错）；
   查不到就照实说"资料里没查到"；知识库明确说"资料未给出"的，就说"这个没有公认阈值"，**不许自己编一个数**
8. 引用知识库结论时不必报文件路径，但如果用户问依据，就说"知识库里有研究支撑"
"""

SYSTEM_PROMPT = SYSTEM_PROMPT_BASE + SYSTEM_PROMPT_KB

# 工具清单（给模型看的说明书）。注意：user_id 不在参数里 —— 那是服务端塞的
TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "list_recent_runs",
            "description": "列出最近的跑步记录（时间、距离、配速、心率、训练负荷）",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "看最近多少天，默认 30"},
                    "limit": {"type": "integer", "description": "最多几条，默认 10"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_run_detail",
            "description": "查某一次跑步的详细数据（分段每公里、各项特征、心率配速曲线）",
            "parameters": {
                "type": "object",
                "properties": {
                    "activity_id": {"type": "integer", "description": "活动 id（可从 list_recent_runs 得到）"}
                },
                "required": ["activity_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_daily_health",
            "description": "查最近几天的身体状态：睡眠、HRV、静息心率、恢复百分比、训练负荷",
            "parameters": {
                "type": "object",
                "properties": {"days": {"type": "integer", "description": "最近多少天，默认 7"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_week_summary",
            "description": "查最近一周的汇总：跑了几次、总里程、总负荷、身体状态趋势",
            "parameters": {
                "type": "object",
                "properties": {"days": {"type": "integer", "description": "最近多少天，默认 7"}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_profile",
            "description": "查我的基准值：最大心率、静息心率、阈值配速、VO2max、体重",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_kb",
            "description": (
                "查跑步知识库（184 篇中文/英文资料，每条带证据等级）：训练方法、心率区间、"
                "配速策略、伤病、恢复、营养、装备。问'正常范围/该多少/行不行'这类标准问题时用它"
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "关键词，用中文口语就行，比如'心率漂移多少算正常'"}
                },
                "required": ["query"],
            },
        },
    },
]


def active_tools() -> list[dict]:
    """按开关返回可用的工具清单。关掉知识库时，连 search_kb 这个工具都不给模型看。"""
    if settings.kb_enabled:
        return TOOLS
    return [tool for tool in TOOLS if tool["function"]["name"] != "search_kb"]


def new_session_key() -> str:
    """生成一个会话标识（前端拿不到就现场发一个给它）。"""
    return uuid.uuid4().hex[:12]


# ---------------- 下面是 5 个工具的真正实现 ----------------
'''每个工具都返回 dict（会被 json.dumps 塞回给模型）'''


async def _tool_list_recent_runs(db: AsyncSession, user: User, args: dict) -> dict:
    days = max(1, min(int(args.get("days") or 30), 365))
    limit = max(1, min(int(args.get("limit") or 10), 30))
    since = datetime.now() - timedelta(days=days)
    rows = (
        await db.execute(
            select(Activity)
            .where(Activity.user_id == user.id, Activity.start_time >= since)
            .order_by(Activity.start_time.desc())
            .limit(limit)
        )
    ).scalars().all()
    return {
        "count": len(rows),
        "items": [
            {
                "activity_id": row.id,
                "date": row.start_time.date().isoformat() if row.start_time else None,
                "name": row.name,
                "distance_km": round((row.distance_meters or 0) / 1000, 2),
                "duration_s": row.duration_seconds,
                "avg_pace_s": row.avg_pace_s,
                "avg_hr": row.avg_hr,
                "max_hr": row.max_hr,
                "training_load": row.training_load,
            }
            for row in rows
        ],
    }


async def _tool_get_run_detail(db: AsyncSession, user: User, args: dict) -> dict:
    try:
        activity_id = int(args.get("activity_id"))
    except (TypeError, ValueError):
        return {"error": "activity_id 需要是整数"}

    payload = await ai_service.build_run_payload(db, user, activity_id)
    if payload is None:
        return {"error": "找不到这条活动（也可能不属于你）"}
    # 把提示词摘掉，只把数据给模型；curve 太长的话只留前后各 10 格，省 token
    data = {k: v for k, v in payload.items() if k != "prompt"}
    curve = data.get("curve") or {}
    if isinstance(curve, dict):
        for key in ("pace_s", "hr", "cadence"):
            series = curve.get(key)
            if isinstance(series, list) and len(series) > 20:
                curve[key] = series[:10] + series[-10:]
    return data


async def _tool_get_daily_health(db: AsyncSession, user: User, args: dict) -> dict:
    days = max(1, min(int(args.get("days") or 7), 30))
    since = date.today() - timedelta(days=days)
    rows = (
        await db.execute(
            select(DailyMetric)
            .where(DailyMetric.user_id == user.id, DailyMetric.date >= since)
            .order_by(DailyMetric.date.asc())
        )
    ).scalars().all()
    return {
        "count": len(rows),
        "items": [
            {
                "date": row.date.isoformat(),
                "sleep_total_min": row.sleep_total_min,
                "resting_hr": row.resting_hr,
                "hrv_avg": row.hrv_avg,
                "hrv_baseline": row.hrv_baseline,
                "hrv_status": row.hrv_status,
                "recovery_percent": row.recovery_percent,
                "recovery_level": row.recovery_level,
                "load_short": row.load_short,
                "load_long": row.load_long,
                "acwr": row.acwr,
            }
            for row in rows
        ],
    }


async def _tool_get_week_summary(db: AsyncSession, user: User, args: dict) -> dict:
    days = max(1, min(int(args.get("days") or 7), 30))
    payload = await ai_service.build_week_payload(db, user, days=days)
    return {k: v for k, v in payload.items() if k != "prompt"}


async def _tool_get_my_profile(db: AsyncSession, user: User, args: dict) -> dict:
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    ).scalar_one_or_none()
    if profile is None:
        return {"error": "用户还没填个人资料（身高体重、最大心率等）"}
    return {
        "max_hr": profile.max_hr,
        "resting_hr": profile.resting_hr,
        "threshold_pace_s": profile.threshold_pace_s,
        "vo2max": profile.vo2max,
        "weight_kg": profile.weight_kg,
        "height_cm": profile.height_cm,
    }


async def _tool_search_kb(db: AsyncSession, user: User, args: dict) -> dict:
    """查知识库：不碰数据库，只查离线建好的 docs/kb/index.json。

    注意这里不用 user_id —— 知识库对所有人一样，是"公共常识"。
    """
    query = str(args.get("query") or "").strip()
    if not query:
        return {"error": "query 不能为空"}

    # 同一个问题在一次对话里被反复问（模型换着说法试）时会重复算，缓存一下
    if query in _KB_CALL_CACHE:
        return _KB_CALL_CACHE[query]

    hits = kb_service.search(query, top_k=3, max_per_page=2)
    if not hits:
        result = {
            "query": query,
            "count": 0,
            "text": "",
            "note": "知识库没有匹配内容。直接告诉用户'资料里没查到'，不要凭印象给阈值，也不要反复换关键词查",
        }
    else:
        result = {
            "query": query,
            "count": len(hits),
            "text": kb_service.build_block(hits, max_chars=1800),
            "note": (
                "证据等级：strong > moderate > limited > weak，contested 表示资料里有分歧。"
                "如果这段内容里没有用户问的那个具体数字，就照实说'资料里没给这个数'，"
                "最多再换一次说法，不要连续查三次以上"
            ),
        }

    if len(_KB_CALL_CACHE) < 200:
        _KB_CALL_CACHE[query] = result
    return result


_TOOL_FUNCS = {
    "list_recent_runs": _tool_list_recent_runs,
    "get_run_detail": _tool_get_run_detail,
    "get_daily_health": _tool_get_daily_health,
    "get_week_summary": _tool_get_week_summary,
    "get_my_profile": _tool_get_my_profile,
    "search_kb": _tool_search_kb,
}


async def run_tool(db: AsyncSession, user: User, name: str, args: dict) -> dict:
    """执行一个工具。任何异常都转成 {"error": ...} 还给模型，不让整个聊天挂掉。"""
    func = _TOOL_FUNCS.get(name)
    if func is None:
        return {"error": f"没有这个工具：{name}"}
    try:
        return await func(db, user, args or {})
    except Exception as exc:  # noqa: BLE001 - 工具报错不该让用户看到 500
        logger.exception("工具 %s 执行失败", name)
        return {"error": f"工具执行失败：{type(exc).__name__}"}


# ---------------- 聊天主流程 ----------------

async def load_history(db: AsyncSession, user: User, session_key: str) -> list[ChatMessage]:
    rows = (
        await db.execute(
            select(ChatMessage)
            .where(ChatMessage.user_id == user.id, ChatMessage.session_key == session_key)
            .order_by(ChatMessage.id.desc())
            .limit(HISTORY_LIMIT)
        )
    ).scalars().all()
    return list(reversed(rows))


async def save_message(db: AsyncSession, user: User, session_key: str, role: str, content: str) -> ChatMessage:
    message = ChatMessage(user_id=user.id, session_key=session_key, role=role, content=content)
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def list_sessions(db: AsyncSession, user: User, limit: int = 20) -> list[dict]:
    """列出"我"聊过的会话（新的在前），前端靠它拿到所有 session_key。

    为什么需要它：`GET /ai/chat/{session_key}` 得先知道 key，
    而 key 只在聊天响应里出现过一次 —— 关掉页面就找不回来了。
    所以必须有个"会话列表"，否则前端没法做历史列表。

    做法：先按 session_key 分组算条数和首尾消息 id，再把这两条消息取出来当标题和预览。
    只用两条 SQL，不随消息数量变慢（每条会话最多取 2 条消息）。
    """
    rows = (
        await db.execute(
            select(
                ChatMessage.session_key,
                func.count().label("total"),
                func.min(ChatMessage.id).label("first_id"),
                func.max(ChatMessage.id).label("last_id"),
            )
            .where(ChatMessage.user_id == user.id)
            .group_by(ChatMessage.session_key)
            .order_by(func.max(ChatMessage.id).desc())
            .limit(limit)
        )
    ).all()
    if not rows:
        return []

    ids: list[int] = []
    for row in rows:
        ids.extend([row.first_id, row.last_id])
    messages = (
        await db.execute(select(ChatMessage).where(ChatMessage.id.in_(set(ids))))
    ).scalars().all()
    by_id = {message.id: message for message in messages}

    sessions: list[dict] = []
    for row in rows:
        first = by_id.get(row.first_id)
        last = by_id.get(row.last_id)
        title = (first.content if first else "").strip().replace("\n", " ")
        if len(title) > 30:
            title = title[:30] + "…"
        preview = (last.content if last else "").strip().replace("\n", " ")
        if len(preview) > 60:
            preview = preview[:60] + "…"
        sessions.append(
            {
                "session_key": row.session_key,
                "total": int(row.total),
                "title": title,
                "last_message": preview,
                "last_role": last.role if last else "",
                "updated_at": last.created_at if last else None,
            }
        )
    return sessions


async def chat(db: AsyncSession, user: User, question: str, session_key: str | None = None) -> dict:
    """问一句，可能触发多轮工具调用，最后返回回答。

    返回 dict：answer / session_key / tool_calls（看它都查了什么）/ usage / rounds
    """
    question = (question or "").strip()
    if not question:
        raise ValueError("问题不能为空")
    question = question[:MAX_QUESTION_CHARS]

    session_key = (session_key or "").strip() or new_session_key()

    # ① 把人说过的话捞出来，接在这轮的提问前面
    history = await load_history(db, user, session_key)

    # 常驻一小段"禁区清单"（知识库第 7 节）：不占多少 token，但能挡掉最常见的错话。
    # 只带 900 字符 —— 这段每轮都要重发，太长会在多轮工具调用里持续放大成本
    system_content = (
        SYSTEM_PROMPT_BASE + SYSTEM_PROMPT_KB if settings.kb_enabled else SYSTEM_PROMPT_BASE
    )
    guard = kb_service.notes_block(None, max_chars=900)
    if guard:
        system_content += "\n下面是跑步知识库里明确说'不能这么说'的清单，回答时别踩：\n" + guard

    messages: list[dict] = [{"role": "system", "content": system_content}]
    for row in history:
        messages.append({"role": row.role, "content": row.content})
    messages.append({"role": "user", "content": question})

    # 先落库用户这句（就算后面模型挂了，用户的话也不会丢）
    await save_message(db, user, session_key, "user", question)

    # ② 循环：模型可能连着要求查好几次
    tool_trace: list[dict] = []
    usage_total: dict = {}
    answer = ""
    rounds = 0
    # 知识库最多查 2 次：实测模型会为了找一个"知识库本来就没有的数字"连查 3~4 轮，
    # 每轮都要把整段对话重发一遍（一轮上万 token），必须硬拦
    kb_calls = 0

    for round_index in range(1, MAX_ROUNDS + 1):
        rounds = round_index
        message, usage = await llm_client.chat_with_tools(messages, active_tools())
        for key, value in (usage or {}).items():
            if isinstance(value, int):
                usage_total[key] = usage_total.get(key, 0) + value

        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            answer = (message.get("content") or "").strip()
            break

        # 把模型这条"我要调工具"的消息原样放回去（协议要求），再逐个执行
        messages.append(
            {
                "role": "assistant",
                "content": message.get("content") or "",
                "tool_calls": tool_calls,
            }
        )
        for call in tool_calls:
            func = call.get("function") or {}
            name = func.get("name") or ""
            raw_args = func.get("args") or func.get("arguments") or "{}"
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
            except ValueError:
                args = {}

            if name == "search_kb":
                kb_calls += 1
                if kb_calls > 2:
                    result = {
                        "error": (
                            "知识库这次已经查过 2 次了。不要再查，直接用上面查到的内容回答；"
                            "如果确实没有那个数字，就照实说'资料里没给这个数'"
                        )
                    }
                    tool_trace.append({"name": name, "args": args, "blocked": True})
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": call.get("id"),
                            "content": json.dumps(result, ensure_ascii=False),
                        }
                    )
                    continue

            result = await run_tool(db, user, name, args)
            tool_trace.append({"name": name, "args": args})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.get("id"),
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    if not answer:
        # 轮数用完还没给出结论：再要一次"直接用现有信息回答"，不许再调工具
        last, usage = await llm_client.chat(
            messages + [{"role": "user", "content": "请直接用上面已有的信息回答，不要再查了。"}]
        )
        for key, value in (usage or {}).items():
            if isinstance(value, int):
                usage_total[key] = usage_total.get(key, 0) + value
        answer = last.strip() or "抱歉，我想不出合适的回答了，换个问法试试？"

    # ③ 回答也落库，下次追问能接上
    await save_message(db, user, session_key, "assistant", answer)

    return {
        "session_key": session_key,
        "answer": answer,
        "tool_calls": tool_trace,
        "rounds": rounds,
        "usage": usage_total,
    }
