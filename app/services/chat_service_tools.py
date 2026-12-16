
import logging
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.activity import Activity
from app.models.activity_lap import ActivityLap
from app.models.daily_metrics import DailyMetric
from app.models.user import User, UserProfile
from app.services import ai_service, kb_service

logger = logging.getLogger(__name__)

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
            "description": "查某一次跑步的详细数据（分段每公里、各项特征）",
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


'''按开关返回可用的工具清单。关掉知识库时，连 search_kb 这个工具都不给模型看。'''
def active_tools() -> list[dict]:
    if settings.kb_enabled:
        return TOOLS
    # 知识库关闭的情况
    result = []
    for tool in TOOLS:
        if tool["function"]["name"] != "search_kb":
            result.append(tool)
    return result


# 知识库查询结果的小缓存（同一个问题在一次进程里只算一次；200 条封顶，防止无限涨）
_KB_CALL_CACHE: dict[str, dict] = {}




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

    activity = (
        await db.execute(
            select(Activity)
            .where(Activity.id == activity_id, Activity.user_id == user.id)
        )
    ).scalar_one_or_none()
    if activity is None:
        return {"error": "找不到这条活动"}

    laps = (
        await db.execute(
            select(ActivityLap)
            .where(ActivityLap.activity_id == activity.id, ActivityLap.group_type == 0)
            .order_by(ActivityLap.lap_index.asc())
        )
    ).scalars().all()

    gaps: list[str] = []
    daily_metric = None
    body_data: dict = {}

    # 跑步分段数据
    if laps:
        laps_data = [
            {
                "lap_index": lap.lap_index,
                "distance_km": round((lap.distance_meters or 0) / 1000, 2),
                "duration_s": lap.duration_seconds,
                "avg_pace_s": lap.avg_pace_s,
                "avg_hr": lap.avg_hr,
                "max_hr": lap.max_hr,
            }for lap in laps
        ]
    else:
        gaps.append("缺分段数据")

    # 跑步当天的身体数据
    if activity.start_time:
        daily_metric = (
            await db.execute(
                select(DailyMetric)
                .where(
                    DailyMetric.user_id == user.id,
                    DailyMetric.date == activity.start_time.date(),
                )
            )
        ).scalar_one_or_none()

        if daily_metric is not None:
            body_data = {
                "sleep_total_min": daily_metric.sleep_total_min,
                "resting_hr": daily_metric.resting_hr,
                "hrv_avg": daily_metric.hrv_avg,
                "hrv_status": daily_metric.hrv_status,
                "recovery_percent": daily_metric.recovery_percent,
                "load_short": daily_metric.load_short,
                "load_long": daily_metric.load_long,
                "acwr": daily_metric.acwr,
            }
        else:
            gaps.append("缺当天身体数据")
    else:
        gaps.append("缺当天身体数据")

    signals: list[str] = []
    for field in (
        "hr_drift_pct",
        "pace_cv_pct",
        "pace_fade_pct",
        "cadence_fade_pct",
        "intensity_hr_pct",
        "intensity_pace_pct",
        "trimp",
        "efficiency_factor",
        "split_range_s",
        "stance_time_fade_pct",
        "recovery_hours",
    ):
        if getattr(activity, field, None) is not None:
            signals.append(field)
    if activity.avg_hr is not None:
        signals.append("avg_hr")
    if activity.avg_pace_s is not None:
        signals.append("avg_pace_s")
    if activity.avg_cadence is not None:
        signals.append("avg_cadence")
    if activity.training_load is not None:
        signals.append("training_load")
    for field in ("sleep_total_min", "hrv_avg", "resting_hr"):
        if body_data.get(field) is not None:
            signals.append(field)
    if body_data.get("acwr") is not None:
        signals.append("acwr")

    standards = kb_service.notes_block(signals)
    if not standards and settings.kb_enabled:
        gaps.append("知识库判定标准还没蒸馏（缺 docs/kb/coach_notes.md）")


    def _round(value, digits: int = 1):
        if value is None:
            return None
        return round(value, digits)

    return {
        "activity_id": activity.id,
        "laps": laps_data if laps else [],
        "body_data": body_data if daily_metric else {},
        "run": {
            "date": activity.start_time.date().isoformat() if activity.start_time else None,
            "sport": activity.sport_name,
            "name": activity.name,
            "distance_km": _round((activity.distance_meters or 0) / 1000, 2),
            "duration_s": activity.duration_seconds,
            "moving_s": activity.moving_duration_seconds,
            "avg_pace_s": _round(activity.avg_pace_s),
            "avg_hr": activity.avg_hr,
            "max_hr": activity.max_hr,
            "cadence": activity.avg_cadence,
            "stride_m": _round(activity.avg_stride_length_m, 2),
            "power": activity.avg_power,
            "elev_gain": activity.elevation_gain,
            "training_load": activity.training_load,
            "aerobic_te": activity.aerobic_te,
            "anaerobic_te": activity.anaerobic_te,
            "training_focus": activity.training_focus,
            "performance": activity.performance,
        },
        "features": {
            "hr_drift_pct": _round(activity.hr_drift_pct),
            "pace_cv_pct": _round(activity.pace_cv_pct),
            "pace_fade_pct": _round(activity.pace_fade_pct),
            "cadence_fade_pct": _round(activity.cadence_fade_pct),
            "intensity_hr_pct": _round(activity.intensity_hr_pct),
            "intensity_pace_pct": _round(activity.intensity_pace_pct),
            "trimp": _round(activity.trimp),
            "efficiency_factor": _round(activity.efficiency_factor, 3),
            "split_range_s": _round(activity.split_range_s),
            "stance_time_fade_pct": _round(activity.stance_time_fade_pct),
            "recovery_hours": _round(activity.recovery_hours),
        },
        "standards": standards,
        "gaps": gaps,
    }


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
    "get_my_profile": _tool_get_my_profile,
    "search_kb": _tool_search_kb,
}

'''执行一个工具。任何异常都转成 {"error": ...} 还给模型'''
async def run_tool(db: AsyncSession, user: User, name: str, args: dict) -> dict:
    func = _TOOL_FUNCS.get(name)
    if func is None:
        return {"error": f"没有这个工具：{name}"}
    try:
        return await func(db, user, args or {})
    except Exception as exc:  # noqa: BLE001 - 工具报错不该让用户看到 500
        logger.exception("工具 %s 执行失败", name)
        return {"error": f"工具执行失败：{type(exc).__name__}"}


# 工具的中文说明
TOOL_LABELS = {
    "list_recent_runs": "查看最近的跑步记录",
    "get_run_detail": "查看这次跑步的细节",
    "get_daily_health": "查看最近的身体状态",
    "get_my_profile": "查看个人资料",
    "search_kb": "查跑步知识库",
}

'''给前端看的'''
def tool_label(name: str, args: dict | None = None) -> str:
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
