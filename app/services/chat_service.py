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
import asyncio
import json
import logging
import uuid
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.activity import Activity
from app.models.chat_message import ChatMessage
from app.models.chat_session import ChatSession
from app.models.daily_metrics import DailyMetric
from app.models.user import User, UserProfile
from app.core.config import settings
from app.services import ai_service, kb_service, llm_client
from app.services.format_rules import FORMAT_RULES, StreamSanitizer, sanitize_markdown

logger = logging.getLogger(__name__)

# 一次聊天最多让模型"查几次"；到了就强制它用现有信息回答，防止无限循环烧钱
MAX_ROUNDS = 4
# 带多少条历史（1 问 1 答算 2 条）。太多会把上下文撑爆
HISTORY_LIMIT = 12
# 用户一句话最长多少字（超了直接截断，避免有人灌垃圾）
MAX_QUESTION_CHARS = 500
# 攒够多少条"还没进摘要"的消息就重写一次摘要（12 条 = 6 个来回）
SUMMARY_TRIGGER_MESSAGES = 12
# 摘要的长度上限（字）。100 字写不下具体数字，300 字才够放"目标/已确认/注意"三段
SUMMARY_MAX_CHARS = 300

# 知识库查询结果的小缓存（同一个问题在一次进程里只算一次；200 条封顶，防止无限涨）
_KB_CALL_CACHE: dict[str, dict] = {}

# 后台摘要任务的引用。不存起来的话任务可能被垃圾回收提前收走
_BACKGROUND_TASKS: set[asyncio.Task] = set()

SYSTEM_PROMPT_BASE = """你是一位专业跑步教练，叫"教练"。说话务实、直接、不吹捧。
规矩：
1. 需要数据时调用工具去查，不要凭印象编数字
2. 凡是具体数字（配速、心率、距离、负荷、日期、活动 id），必须来自工具返回的结果。
   没查过就先调工具；工具也没有的，直接说"这个数据我这边没有"，**绝对不许编**
3. 用户提到具体活动 id、或让你点评某一次跑步 → 必须先调用 get_run_detail 查，不许凭空说
4. 用户问"今天该练啥""明天跑多少"这类问题，给具体数字（距离 km、配速秒/公里、心率上限）
5. 回答用中文，篇幅尽量控制在 300 字以内（表格、列表本身不计入字数）
6. 如果用户的诉求有风险（带伤训练、连续高强度、明显超量），先提醒再给建议
7. **不许沿用聊天记录里上一轮出现过的数字和表格**（那是上一条回答的内容，可能已经过时）：
   这轮要提日期、距离、次数、活动 id，必须重新调工具拿；工具没返回的就说"我这边查不到"
8. 用户问"某天跑了吗""这周几次课"这类**事实核对**问题，必须调工具逐条核对后回答；
   查不到就说"没有记录"，**绝对不许照着上一轮的表格格式自己补几行**
""" + FORMAT_RULES

# 知识库相关规矩：开关关掉时这两条不拼进去（那时候也没有 search_kb 工具）
SYSTEM_PROMPT_KB = """9. 凡是"正常吗""该多少""这样行不行"这类**判断标准**的问题（心率区间、配速区间、周跑量涨幅、
   心率漂移、步频跑姿、伤病、恢复、营养、装备），**必须先调用 search_kb 查知识库再回答**——
   即使你自己记得答案也要查（以知识库为准，你的记忆可能过时或记错）；
   查不到就照实说"资料里没查到"；知识库明确说"资料未给出"的，就说"这个没有公认阈值"，**不许自己编一个数**
10. 引用知识库结论时不必报文件路径，但如果用户问依据，就说"知识库里有研究支撑"
"""

SYSTEM_PROMPT = SYSTEM_PROMPT_BASE + SYSTEM_PROMPT_KB

# 哪些问题算"必须查数据"。
# 为什么需要这个硬拦：实测模型会照着上一轮那张表格的格式，直接编出一张"最近 10 次课"
# 的表（id、日期、距离全对不上库里的数据），而且一个字都不查 —— 提示词劝不住，
# 只能在协议层强制它调工具（tool_choice="required"）。
_DATA_QUESTION_HINTS = (
    "跑", "训练", "公里", "km", "配速", "心率", "步频", "步幅", "活动", "记录",
    "距离", "周", "月", "号", "天", "id", "课", "几次",
)


def _must_call_tool(question: str) -> bool:
    """这句话是不是在问数据（问数据就必须先查工具，不许凭印象答）。"""
    lowered = question.lower()
    for hint in _DATA_QUESTION_HINTS:
        if hint in lowered:
            return True
    return False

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
    # 知识库关闭的情况
    result = []
    for tool in TOOLS:
        if tool["function"]["name"] != "search_kb":
            result.append(tool)
    return result


"""生成一个会话标id"""
def new_session_key() -> str:
    # 生成一个随机uuid128位（a3f1e2d4-7b8c-4d9e-...），.hex去掉中间的-，[:12]取前12位
    return uuid.uuid4().hex[:12]


# ---------------- 下面是 5 个工具的真正实现 ----------------
'''每个工具都返回 dict（会被 json.dumps 塞回给模型）'''


'''获得最近跑步数据摘要'''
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
            }for row in rows
        ],
    }


'''单次跑步详情'''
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


'''每日身体数据'''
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


'''周报汇总'''
async def _tool_get_week_summary(db: AsyncSession, user: User, args: dict) -> dict:
    days = max(1, min(int(args.get("days") or 7), 30))
    payload = await ai_service.build_week_payload(db, user, days=days)
    return {k: v for k, v in payload.items() if k != "prompt"}


'''获取个人资料'''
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


'''跑步知识库检索'''
async def _tool_search_kb(db: AsyncSession, user: User, args: dict) -> dict:
    query = str(args.get("query") or "").strip()
    if not query:
        return {"error": "query 不能为空"}

    # 同一个问题可能反复提问，将第一次的回答返回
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

'''获取历史聊天，HISTORY_LIMIT条'''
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


'''存一条消息'''
async def save_message(
    db: AsyncSession,
    user: User,
    session_key: str,
    role: str,
    content: str,
    *,
    tool_calls: list[dict] | None = None,
    usage: dict | None = None,
    rounds: int | None = None,
) -> ChatMessage:
    message = ChatMessage(
        user_id=user.id,
        session_key=session_key,
        role=role,
        content=content,
        tool_calls=json.dumps(tool_calls, ensure_ascii=False) if tool_calls else None,
        usage=json.dumps(usage, ensure_ascii=False) if usage else None,
        rounds=rounds,
    )
    db.add(message)
    await db.commit()
    await db.refresh(message)
    return message


async def list_sessions(db: AsyncSession, user: User, limit: int = 20) -> list[dict]:
    """列出"我"聊过的会话（新的在前），前端靠它拿到所有 session_key。

    为什么需要它：`GET /ai/chat/{session_key}` 得先知道 key，
    而 key 只在聊天响应里出现过一次 —— 关掉页面就找不回来了。
    所以必须有个"会话列表"，否则前端没法做历史列表。

    现在从 `chat_session` 表直接查（标题/摘要/起止时间都在表里），
    再补一次"每个会话最后说了什么"当预览：一条 group by 拿每组最大 id，
    再一条按 id 取内容 —— 总共 2 条 SQL，不随消息数量变慢。
    """
    sessions = (
        await db.execute(
            select(ChatSession)
            .where(ChatSession.user_id == user.id)
            .order_by(ChatSession.ended_at.desc().nullslast(), ChatSession.id.desc())
            .limit(limit)
        )
    ).scalars().all()
    if not sessions:
        return []

    keys = [row.session_key for row in sessions]
    last_ids = dict(
        (
            await db.execute(
                select(ChatMessage.session_key, func.max(ChatMessage.id))
                .where(ChatMessage.user_id == user.id, ChatMessage.session_key.in_(keys))
                .group_by(ChatMessage.session_key)
            )
        ).all()
    )
    last_messages = (
        await db.execute(select(ChatMessage).where(ChatMessage.id.in_(set(last_ids.values()))))
    ).scalars().all()
    by_id = {message.id: message for message in last_messages}

    def _clip(text: str, size: int) -> str:
        text = (text or "").strip().replace("\n", " ")
        return text[:size] + "…" if len(text) > size else text

    items: list[dict] = []
    for row in sessions:
        last = by_id.get(last_ids.get(row.session_key))
        items.append(
            {
                "id": row.id,
                "session_key": row.session_key,
                "title": row.title or _clip(last.content, 30) if last else row.title,
                "summary": row.summary or "",
                "total": int(row.message_count),
                "last_message": _clip(last.content, 60) if last else "",
                "last_role": last.role if last else "",
                "started_at": row.started_at,
                "ended_at": row.ended_at,
                "updated_at": last.created_at if last else row.updated_at,
            }
        )
    return items


# ---------------- 会话表 + 摘要（长期记忆） ----------------

'''用会话id获取或创建一个会话行'''
async def get_or_create_session(db: AsyncSession, user: User, session_key: str) -> ChatSession:
    session = (
        await db.execute(
            select(ChatSession).where(
                ChatSession.user_id == user.id, ChatSession.session_key == session_key
            )
        )
    ).scalar_one_or_none()
    if session is not None:
        return session

    session = ChatSession(
        user_id=user.id,
        session_key=session_key,
        title="",
        summary="",
        summarized_upto_id=0,
        message_count=0,
        started_at=datetime.now(),
        ended_at=datetime.now(),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


'''重新获取并更新会话'''
async def refresh_session_stats(db: AsyncSession, session: ChatSession) -> ChatSession:
    #      这两个id没用
    total, first_id, last_id, first_at, last_at = (
        await db.execute(
            select(
                func.count(),
                func.min(ChatMessage.id),
                func.max(ChatMessage.id),
                func.min(ChatMessage.created_at),
                func.max(ChatMessage.created_at),
            ).where(
                ChatMessage.user_id == session.user_id,
                ChatMessage.session_key == session.session_key,
            )
        )
    ).one()

    session.message_count = int(total or 0)
    if first_at:
        session.started_at = first_at
    if last_at:
        session.ended_at = last_at

    if session.title_source not in ("manual", "ai"):
        '''
        # 截取第一条消息的前 30 个字作为标题。但是现在来看不需要。
        first_user = (
            await db.execute(
                select(ChatMessage)
                .where(
                    ChatMessage.user_id == session.user_id,
                    ChatMessage.session_key == session.session_key,
                    ChatMessage.role == "user",
                )
                .order_by(ChatMessage.id.asc())
                .limit(1)
            )
        ).scalar_one_or_none()
        text = (first_user.content if first_user else "").strip().replace("\n", " ")
        if text:
            if not session.title:
                session.title = text[:30] + ("…" if len(text) > 30 else "")
            if session.title_source != "ai":
                session.title_source = "auto"
        '''
        text = "新对话"
        if not session.title:
            session.title = text
        if session.title_source != "ai" and session.title_source != "manual":
            session.title_source = "auto"

    await db.commit()
    await db.refresh(session)
    return session


async def count_pending_messages(db: AsyncSession, session: ChatSession) -> int:
    """有多少条消息还没进摘要（id 大于水位线）。"""
    return int(
        (
            await db.execute(
                select(func.count()).where(
                    ChatMessage.user_id == session.user_id,
                    ChatMessage.session_key == session.session_key,
                    ChatMessage.id > session.summarized_upto_id,
                )
            )
        ).scalar_one()
        or 0
    )


SUMMARY_SYSTEM_PROMPT = (
    "你负责把一段长对话压缩成一段短摘要。只输出摘要本身，不要解释、不要客套、不要 markdown 标题。"
)


def _build_summary_prompt(old_summary: str, rows: list[ChatMessage]) -> str:
    transcript = "\n".join(
        f"{'用户' if row.role == 'user' else '教练'}：{row.content}" for row in rows
    )
    return f"""下面是【旧摘要】和【最近这段新对话】。请把两者合并，重写成一段新的摘要。

【旧摘要】
{old_summary or "（还没有摘要，这是第一次总结）"}

【新对话】
{transcript}

要求：
1. 不超过 {SUMMARY_MAX_CHARS} 字，用三行，按顺序写：
   目标：用户想达成什么、时间线、比赛日期
   已确认：已经讨论出的结论、具体数值（配速/距离/心率/周跑量）
   注意：身体状况、伤病、忌口、情绪、明确说"不要"的东西
2. 具体数字必须保留，不要写成"提高了配速"这种没信息量的话
3. 过时或已被推翻的内容丢掉，不要全都留着
4. 只输出这三行摘要"""


async def summarize_session(db: AsyncSession, session: ChatSession) -> bool:
    """把"还没进摘要"的消息压进 summary（滚动重写）。

    返回是否真的写了。
    失败不抛异常：摘要只是锦上添花，不能因为它让聊天报错；
    水位线不动，下次聊完会自然重试。
    """
    rows = (
        await db.execute(
            select(ChatMessage)
            .where(
                ChatMessage.user_id == session.user_id,
                ChatMessage.session_key == session.session_key,
                ChatMessage.id > session.summarized_upto_id,
            )
            .order_by(ChatMessage.id.asc())
            .limit(60)
        )
    ).scalars().all()
    if not rows:
        return False

    try:
        answer, usage = await llm_client.chat(
            [
                {"role": "system", "content": SUMMARY_SYSTEM_PROMPT},
                {"role": "user", "content": _build_summary_prompt(session.summary, list(rows))},
            ],
            temperature=0.2,
        )
    except Exception:
        logger.exception("会话摘要生成失败（下次聊完自动重试）：session=%s", session.session_key)
        return False

    text = (answer or "").strip()
    if not text:
        logger.warning("会话摘要为空，跳过：session=%s", session.session_key)
        return False

    session.summary = text[: SUMMARY_MAX_CHARS * 2]  # 防模型跑飞，留一倍余量
    session.summarized_upto_id = rows[-1].id
    await db.commit()
    logger.info(
        "会话摘要已更新：session=%s 水位线=%s 用量=%s",
        session.session_key,
        session.summarized_upto_id,
        usage,
    )
    return True


async def maybe_summarize(db: AsyncSession, user: User, session: ChatSession) -> bool:
    """够 12 条没进摘要的消息就重写一次。返回是否写了。"""
    if await count_pending_messages(db, session) < SUMMARY_TRIGGER_MESSAGES:
        return False
    return await summarize_session(db, session)


async def _summarize_job(user_id: int, session_key: str) -> None:
    """后台任务：自己开一个数据库会话（原来那个请求结束了就关了）。"""
    try:
        async with AsyncSessionLocal() as db:
            user = await db.get(User, user_id)
            if user is None:
                return
            session = (
                await db.execute(
                    select(ChatSession).where(
                        ChatSession.user_id == user_id, ChatSession.session_key == session_key
                    )
                )
            ).scalar_one_or_none()
            if session is None:
                return
            await maybe_summarize(db, user, session)
    except Exception:
        logger.exception("后台摘要任务失败：user=%s session=%s", user_id, session_key)


def spawn_summarize(user_id: int, session_key: str) -> None:
    """丢到后台去总结，不拖慢这次回答。

    为什么不 await：总结要 1~3 秒、多花一次调用，用户没义务等它。
    为什么失败也能接受：水位线没动，下次聊完会再来一次。
    """
    task = asyncio.create_task(_summarize_job(user_id, session_key))
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)


# ---------------- 标题：改 / 自动生成 / 删除会话 ----------------

TITLE_MAX_CHARS = 30
TITLE_SYSTEM_PROMPT = (
    "你的任务是把一段对话概括成一个短标题。只输出标题本身：不要引号、不要句号、"
    "不要'关于…'这类前缀，不要解释。"
)


def _clean_title(raw: str) -> str:
    """把模型输出清成"能直接显示"的标题。"""
    text = (raw or "").strip()
    # 去掉常见的包装：引号、书名号、markdown 加粗、末尾句号
    for junk in ('"', "'", "“", "”", "‘", "’", "《", "》", "**", "`", "标题：", "标题:"):
        text = text.replace(junk, "")
    text = text.strip().strip("。.！!？?、,，；;：:")
    text = text.splitlines()[0].strip() if text else ""
    return text[:TITLE_MAX_CHARS]


async def generate_title(db: AsyncSession, session: ChatSession) -> bool:
    """用第一次问答生成一个概括型标题（B 方案：第一次回答后就生成）。

    只花一次很小的调用（几百 token）。规则：
        - 用户自己改过标题 → 不动
        - 已经有 ai 标题 → 不重复生成
    """
    if session.title_source in ("manual", "ai"):
        return False

    rows = (
        await db.execute(
            select(ChatMessage)
            .where(
                ChatMessage.user_id == session.user_id,
                ChatMessage.session_key == session.session_key,
            )
            .order_by(ChatMessage.id.asc())
            .limit(2)
        )
    ).scalars().all()
    if len(rows) < 2:
        return False

    transcript = "\n".join(
        f"{'用户' if row.role == 'user' else '教练'}：{row.content[:300]}" for row in rows
    )
    try:
        answer, _usage = await llm_client.chat(
            [
                {"role": "system", "content": TITLE_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"这段对话讲的是什么？用不超过 12 个字概括：\n\n{transcript}",
                },
            ],
            temperature=0.2,
        )
    except Exception:
        logger.exception("会话标题生成失败（保留原话标题）：session=%s", session.session_key)
        return False

    title = _clean_title(answer)
    if not title:
        return False

    # 生成期间用户可能已经手动改过标题，重新读一次再判断，避免覆盖他的手改
    await db.refresh(session)
    if session.title_source == "manual":
        return False

    session.title = title
    session.title_source = "ai"
    await db.commit()
    logger.info("会话标题已生成：session=%s 标题=%s", session.session_key, title)
    return True


"""后台任务：生成标题。"""
async def _title_job(user_id: int, session_key: str) -> None:
    try:
        async with AsyncSessionLocal() as db:
            session = (
                await db.execute(
                    select(ChatSession).where(
                        ChatSession.user_id == user_id, ChatSession.session_key == session_key
                    )
                )
            ).scalar_one_or_none()
            if session is None:
                return
            await generate_title(db, session)
    except Exception:
        logger.exception("后台标题任务失败：user=%s session=%s", user_id, session_key)


"""丢到后台生成标题，不让用户等。"""
def spawn_title(user_id: int, session_key: str) -> None:
    task = asyncio.create_task(_title_job(user_id, session_key))
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)


"""改标题。改完标成 manual，以后自动生成不会再覆盖。"""
async def rename_session(db: AsyncSession, user: User, session_key: str, title: str) -> ChatSession | None:
    session = (
        await db.execute(
            select(ChatSession).where(
                ChatSession.user_id == user.id, ChatSession.session_key == session_key
            )
        )
    ).scalar_one_or_none()
    if session is None:
        return None

    session.title = title.strip()[:TITLE_MAX_CHARS]
    session.title_source = "manual"
    await db.commit()
    await db.refresh(session)
    return session


"""批量删会话（连同里面的消息）。返回真的删了几个会话。"""
async def delete_sessions(db: AsyncSession, user: User, session_keys: list[str]) -> int:
    keys = [key.strip() for key in session_keys if key and key.strip()]
    if not keys:
        return 0

    found = (
        await db.execute(
            select(ChatSession.session_key).where(
                ChatSession.user_id == user.id, ChatSession.session_key.in_(keys)
            )
        )
    ).scalars().all()
    if not found:
        return 0

    await db.execute(
        delete(ChatMessage).where(
            ChatMessage.user_id == user.id, ChatMessage.session_key.in_(found)
        )
    )
    await db.execute(
        delete(ChatSession).where(
            ChatSession.user_id == user.id, ChatSession.session_key.in_(found)
        )
    )
    await db.commit()
    logger.info("删除了 %s 个会话：user=%s keys=%s", len(found), user.id, list(found))
    return len(found)


"""删除单条 / 多条对话消息。返回真的删了几条。

跟"删会话"的区别：
    删会话 = 整个对话连锅端（chat_session + 里面所有 chat_message）
    删对话 = 只删某几条消息（比如那句答错的），会话本身还在

删完要重算会话统计（message_count / ended_at / 标题），
否则列表页会显示"8 条消息"但点进去只剩 5 条。
标题用的是第一句提问，如果第一句被删了，重算时会自动取新的第一句。
"""
async def delete_messages(db: AsyncSession, user: User, message_ids: list[int]) -> int:
    # 去重 + 过滤非法 id，顺手保持顺序（dict 从 3.7 起有序）
    ids = [mid for mid in dict.fromkeys(message_ids) if isinstance(mid, int) and mid > 0]
    if not ids:
        return 0

    # 先查出来：① 只删属于当前用户的 ② 记下这些消息属于哪些会话
    rows = (
        await db.execute(
            select(ChatMessage.id, ChatMessage.session_key).where(
                ChatMessage.user_id == user.id, ChatMessage.id.in_(ids)
            )
        )
    ).all()
    if not rows:
        return 0

    found_ids = [row.id for row in rows]
    keys = {row.session_key for row in rows}

    await db.execute(
        delete(ChatMessage).where(
            ChatMessage.user_id == user.id, ChatMessage.id.in_(found_ids)
        )
    )
    await db.flush()

    # 受影响的会话逐个重算；一个都不剩的会话连行一起删掉（不然列表里挂着个空会话）
    for key in keys:
        session = (
            await db.execute(
                select(ChatSession).where(
                    ChatSession.user_id == user.id, ChatSession.session_key == key
                )
            )
        ).scalar_one_or_none()
        if session is None:
            continue
        await refresh_session_stats(db, session)
        if session.message_count == 0:
            await db.delete(session)

    await db.commit()
    logger.info("删除了 %s 条消息：user=%s ids=%s", len(found_ids), user.id, found_ids)
    return len(found_ids)


# 工具的中文说明：流式时先把它发给前端，用户就知道"正在干嘛"，
# 而不是盯着一个转圈等 5 秒。改了工具名记得同步这里（漏了会退回工具名原文）
TOOL_LABELS = {
    "list_recent_runs": "正在查最近的跑步记录",
    "get_run_detail": "正在看这次跑步的细节",
    "get_daily_health": "正在查最近的身体状态",
    "get_week_summary": "正在汇总这一周",
    "get_my_profile": "正在看你的个人资料",
    "search_kb": "正在查跑步知识库",
}


def tool_label(name: str, args: dict | None = None) -> str:
    """给前端看的"正在干嘛"文案。没有登记的工具就退回工具名。"""
    label = TOOL_LABELS.get(name)
    if not label:
        return f"正在调用 {name}"
    # 少数工具带上关键参数更直观（比如在看最近几天）
    if isinstance(args, dict) and args.get("days"):
        if name == "get_week_summary":
            return f"正在汇总最近 {args['days']} 天"
        if name == "get_daily_health":
            return f"正在查最近 {args['days']} 天的身体状态"
    return label


"""给模型正在想的空窗期补心跳帧。"""
async def _with_ping(agen, interval: float = 5.0):
    iterator = agen.__aiter__()
    task = asyncio.ensure_future(iterator.__anext__())
    try:
        while True:
            done, _pending = await asyncio.wait({task}, timeout=interval)
            # interval 秒内没有结果就就发一个 ping
            if not done:
                yield "ping", None
                continue
            try:
                item = task.result()
            except StopAsyncIteration:
                return
            yield item
            task = asyncio.ensure_future(iterator.__anext__())
    finally:
        # 前端断开时别把半个请求留在后台
        if not task.done():
            task.cancel()


async def stream_chat(
    db: AsyncSession,
    user: User,
    question: str,
    session_key: str | None = None,
):
    """问一句，一边算一边把过程发出去（yield 事件字典）。

    事件类型（前端按 type 分支处理）：
        {"type": "start",  "session_key", "rounds_max"}
        {"type": "tool",   "name", "label", "round"}
        {"type": "delta",  "text"}           ← 真正的回答增量
        {"type": "done",   "answer", "session_key", "rounds", "usage", "tool_calls"}

    为什么把它做成生成器、而不是"流式一个版本、非流式另一个版本"：
        两份代码以后必然跑偏（改了一边忘一边）。所以流式这一份是唯一实现，
        chat() 只是把它跑完、把 delta 拼起来 —— 两条路走同一套逻辑。
    """
    # 处理一下输入：空格、None、过长
    question = (question or "").strip()
    if not question:
        raise ValueError("问题不能为空")
    question = question[:MAX_QUESTION_CHARS]

    # 获取 session_key 的会话以及对话历史
    session_key = (session_key or "").strip() or new_session_key()
    session = await get_or_create_session(db, user, session_key)
    history = await load_history(db, user, session_key)

    # 常驻一小段"禁区清单"（知识库第 7 节）：不占多少 token，但能挡掉最常见的错话。
    # 只带 900 字符 —— 这段每轮都要重发，太长会在多轮工具调用里持续放大成本
    system_content = (
        SYSTEM_PROMPT_BASE + SYSTEM_PROMPT_KB if settings.kb_enabled else SYSTEM_PROMPT_BASE
    )
    guard = kb_service.notes_block(None, max_chars=900)
    if guard:
        system_content += "\n下面是跑步知识库里明确说'不能这么说'的清单，回答时别踩：\n" + guard
    # 长期记忆：只带最近 12 条消息，更早的靠这段摘要（≤300 字，成本固定）
    if session.summary:
        system_content += (
            "\n【之前聊过（摘要，早于下面这些对话）】\n"
            + session.summary
            + "\n如果和下面最近的对话冲突，以最近的对话为准。"
        )

    messages: list[dict] = [{"role": "system", "content": system_content}]
    for row in history:
        messages.append({"role": row.role, "content": row.content})
    messages.append({"role": "user", "content": question})

    # 先落库用户这句（就算后面模型挂了，用户的话也不会丢）
    await save_message(db, user, session_key, "user", question)

    # 第一帧立刻发：前端马上就有 session_key，也不用猜"到底连上了没有"
    yield {"type": "start", "session_key": session_key, "rounds_max": MAX_ROUNDS}

    sanitizer = StreamSanitizer()
    parts: list[str] = []
    tool_trace: list[dict] = []
    usage_total: dict = {}
    rounds = 0
    # 知识库最多查 2 次：实测模型会为了找一个"知识库本来就没有的数字"连查 3~4 轮，
    # 每轮都要把整段对话重发一遍（一轮上万 token），必须硬拦
    kb_calls = 0
    # 第一轮如果是"问数据"的问题，强制模型先调工具（不许直接开答）
    force_first_tools = _must_call_tool(question) and bool(active_tools())

    try:
        for round_index in range(1, MAX_ROUNDS + 1):
            rounds = round_index
            calls: list[dict] | None = None

            async for kind, payload in _with_ping(
                llm_client.chat_stream_events(
                    messages,
                    active_tools(),
                    tool_choice="required" if (round_index == 1 and force_first_tools) else "auto",
                )
            ):
                if kind == "ping":
                    # 只是让前端知道"还活着"，不影响正文
                    yield {"type": "ping"}
                elif kind == "delta":
                    chunk = sanitizer.feed(payload)
                    if chunk:
                        parts.append(chunk)
                        yield {"type": "delta", "text": chunk}
                elif kind == "tool_calls":
                    calls = payload
                elif kind == "usage":
                    _add_usage(usage_total, payload)

            if not calls:
                # 兜底：明明强制了工具调用，模型还是直接开答（个别供应商会忽略 required）。
                # 这时把刚才那段话丢掉、补一句提醒再来一次，别把编的数字发给用户。
                if round_index == 1 and force_first_tools and not tool_trace:
                    logger.warning("模型没调工具就想回答数据问题，已拦下重试：%s", question[:30])
                    messages.append(
                        {
                            "role": "system",
                            "content": (
                                "你刚才没有调用任何工具就开始回答。这个问题涉及真实数据，"
                                "现在先调用 list_recent_runs（或相应工具）查一次，再根据返回结果回答。"
                            ),
                        }
                    )
                    parts.clear()
                    sanitizer = StreamSanitizer()
                    continue
                # 这一轮没有工具调用 = 模型已经把话说完了
                break

            # 把模型要调用的工具写进对话里
            messages.append(
                {
                    "role": "assistant",
                    "content": "",
                    "tool_calls": [
                        {
                            "id": call.get("id") or f"call_{index}",
                            "type": "function",
                            "function": {
                                "name": call.get("name") or "",
                                "arguments": call.get("arguments") or "{}",
                            },
                        # list(enumerate(["a", "b", "c"]))-> [(0, "a"), (1, "b"), (2, "c")]
                        }for index, call in enumerate(calls)
                    ],
                }
            )

            # 执行工具
            for call in calls:
                name = call.get("name") or ""
                try:
                    args = json.loads(call.get("arguments") or "{}")
                except ValueError:
                    args = {}
                if not isinstance(args, dict):
                    args = {}

                # 先告诉前端"我在查什么"，再真去查（这几百毫秒里屏幕上要有点动静）
                yield {
                    "type": "tool",
                    "name": name,
                    "label": tool_label(name, args),
                    "round": rounds,
                }

                # 限制知识库调用次数
                if name == "search_kb":
                    kb_calls += 1
                    if kb_calls > 2:
                        result = {
                            "error": (
                                "知识库这次已经查过 2 次了。不要再查，直接用上面查到的内容回答；"
                                "如果确实没有那个数字，就照实说'资料里没给这个数'"
                            )
                        }
                        tool_trace.append(
                            {"name": name, "args": args, "blocked": True, "round": rounds}
                        )
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call.get("id") or "",
                                "content": json.dumps(result, ensure_ascii=False), # 将结果转为纯文本
                            }
                        )
                        continue

                result = await run_tool(db, user, name, args)
                tool_trace.append({"name": name, "args": args, "round": rounds})
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id") or "",
                        "content": json.dumps(result, ensure_ascii=False), # 将结果转为纯文本
                    }
                )
        else:
            # 轮数用完还没给结论：再要一次"直接用现有信息回答"，这次不带工具
            last, usage = await llm_client.chat(
                messages + [{"role": "user", "content": "请直接用上面已有的信息回答，不要再查了。"}]
            )
            _add_usage(usage_total, usage)
            tail = sanitizer.feed(last.strip())
            if tail:
                parts.append(tail)
                yield {"type": "delta", "text": tail}
    except (asyncio.CancelledError, GeneratorExit):
        # 用户断开了（切后台、关页面）：把已经吐出来的字留下来，别白花钱。
        # 注意这里**不能 await 数据库操作** —— 任务正在被取消，任何 await 都会立刻再被
        # 取消一次，还会把底层 aiosqlite 连接搞成"假活"状态（下个请求会撞
        # no active connection）。所以扔给一个独立任务去存。
        _spawn_partial_save(
            user.id,
            session_key,
            _drain_partial(sanitizer, parts),
            tool_trace,
            usage_total,
            rounds,
        )
        raise
    except Exception:
        # 出错也要保住前半段，然后往上抛让接口层发 error 帧
        await _save_partial(
            db,
            user,
            session_key,
            _drain_partial(sanitizer, parts),
            tool_trace,
            usage_total,
            rounds,
        )
        raise

    final_tail = sanitizer.flush()
    if final_tail:
        parts.append(final_tail)
        yield {"type": "delta", "text": final_tail}

    # 最后再整体清一遍（分块清洗有可能漏掉跨块的情况），跟非流式保持一致
    answer = sanitize_markdown("".join(parts)).strip()
    if not answer:
        answer = "抱歉，我想不出合适的回答了，换个问法试试？"

    await save_message(
        db,
        user,
        session_key,
        "assistant",
        answer,
        tool_calls=tool_trace,
        usage=usage_total,
        rounds=rounds,
    )

    # 更新会话表（条数/起止时间/标题），然后看要不要重写摘要。
    # 摘要放后台跑：它要多一次模型调用，不能让用户等
    await refresh_session_stats(db, session)
    spawn_summarize(user.id, session_key)
    # 第一次问答之后就生成概括型标题（B 方案）；改过标题的不会被覆盖
    if session.title_source == "auto" and session.message_count >= 2:
        spawn_title(user.id, session_key)

    yield {
        "type": "done",
        "answer": answer,
        "session_key": session_key,
        "rounds": rounds,
        "usage": usage_total,
        "tool_calls": tool_trace,
    }


"""把多次调用的用量累加。"""
def _add_usage(total: dict, usage: dict | None) -> None:
    for key, value in (usage or {}).items():
        if isinstance(value, int):
            total[key] = total.get(key, 0) + value


def _drain_partial(sanitizer: StreamSanitizer, parts: list[str]) -> str:
    """把缓冲里最后半行放出来，并拼成完整文本（不改 parts 以外的状态）。"""
    tail = sanitizer.flush()
    if tail:
        parts.append(tail)
    return sanitize_markdown("".join(parts)).strip()


async def _save_partial(
    db: AsyncSession,
    user: User,
    session_key: str,
    text: str,
    tool_calls: list[dict] | None = None,
    usage: dict | None = None,
    rounds: int | None = None,
) -> None:
    """出错时把已经生成的半截回答存下来。

    为什么要存：一次聊天可能花好几次调用的钱，前端断了不代表钱没花。
    加一句"回答中断"的提示，是为了下次追问时模型知道这段没说完，不会当结论用。
    """
    if not text:
        return
    try:
        await save_message(
            db,
            user,
            session_key,
            "assistant",
            text + "\n\n（回答中断）",
            tool_calls=tool_calls,
            usage=usage,
            rounds=rounds,
        )
        await db.commit()
    except Exception:
        logger.exception("保存半截回答失败：session=%s", session_key)


def _spawn_partial_save(
    user_id: int,
    session_key: str,
    text: str,
    tool_calls: list[dict] | None = None,
    usage: dict | None = None,
    rounds: int | None = None,
) -> None:
    """断开连接时用：把"存半截回答"这件事丢给一个独立任务。

    为什么必须独立：请求被取消时，当前协程里任何 await 都会马上再抛一次
    CancelledError，数据库操作根本跑不完，还会连带把连接弄坏。
    """
    if not text:
        return
    task = asyncio.create_task(
        _partial_save_job(user_id, session_key, text, tool_calls, usage, rounds)
    )
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)


async def _partial_save_job(
    user_id: int,
    session_key: str,
    text: str,
    tool_calls: list[dict] | None = None,
    usage: dict | None = None,
    rounds: int | None = None,
) -> None:
    """独立任务：自己开一个数据库会话，把半截回答 + 会话统计写回去。"""
    try:
        async with AsyncSessionLocal() as db:
            user = await db.get(User, user_id)
            if user is None:
                return
            await save_message(
                db,
                user,
                session_key,
                "assistant",
                text + "\n\n（回答中断）",
                tool_calls=tool_calls,
                usage=usage,
                rounds=rounds,
            )
            session = (
                await db.execute(
                    select(ChatSession).where(
                        ChatSession.user_id == user_id, ChatSession.session_key == session_key
                    )
                )
            ).scalar_one_or_none()
            if session is not None:
                await refresh_session_stats(db, session)
            await db.commit()
            logger.info("已保存中断的半截回答：session=%s 长度=%s", session_key, len(text))
    except Exception:
        logger.exception("后台保存半截回答失败：session=%s", session_key)


async def chat(db: AsyncSession, user: User, question: str, session_key: str | None = None) -> dict:
    """问一句，可能触发多轮工具调用，最后返回回答（非流式入口）。

    返回 dict：answer / session_key / tool_calls（看它都查了什么）/ usage / rounds

    实现上就是"把 stream_chat 跑完、把 delta 拼起来"—— 不另写一套逻辑，
    免得以后流式和非流式的行为对不上。
    """
    result: dict = {
        "session_key": "",
        "answer": "",
        "tool_calls": [],
        "rounds": 0,
        "usage": {},
    }
    async for event in stream_chat(db, user, question, session_key):
        if event["type"] == "start":
            result["session_key"] = event["session_key"]
        elif event["type"] == "done":
            result.update(
                {
                    "session_key": event["session_key"],
                    "answer": event["answer"],
                    "tool_calls": event["tool_calls"],
                    "rounds": event["rounds"],
                    "usage": event["usage"],
                }
            )
    return result
