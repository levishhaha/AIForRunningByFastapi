"""给 AI 准备"上下文包"。

这里**不调用任何大模型**——我们只负责把数据整理成模型能读的小 JSON + 提示词。
真正调模型的地方在别处（前端接的 AI、或者以后加一个 LLM 接口），
这样换模型不用动数据层。

三条原则（都是踩过的坑）：
    1. 能少给就少给：1100 个秒级点缩成 18 个 60 秒平均值，AI 更容易抓住趋势。
    2. 算不出来就写进 gaps，让它自己说"这部分我判断不了"，而不是编。
    3. 只给"前 2 圈 + 后 3 圈 + 最快 + 最慢"，不给全部圈（不然光数字就占满预算）。
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.activity import Activity
from app.models.activity_lap import ActivityLap
from app.models.activity_stream import ActivityStream
from app.models.ai_report import AiReport
from app.models.daily_metrics import DailyMetric
from app.models.user import User, UserProfile
from app.services import feature_service, kb_service
from app.services.format_rules import FORMAT_RULES

logger = logging.getLogger(__name__)

# 提示词版本号：改了提示词就把它 +1，这样以后能知道"这条分析是哪个版本问出来的"
# run-v3：加入了统一的回答排版规范（app/services/format_rules.py），前端按那套标记渲染
PROMPT_VERSION = "run-v3"
# 结构化输出的版本号单独一个：这样"文字版"和"JSON 版"的缓存互不干扰
PROMPT_VERSION_JSON = "run-json-v2"

PROMPT_RUN = """你是专业跑步教练。请基于下面的数据给出分析，要求：
1. 先说结论（1~2 句），再说依据（引用具体数字）
2. 指出最值得改进的 1~2 个点，给出下一次可执行的具体建议
3. 数据里没有的东西不要猜；如果 gaps 里有缺项，明确说"因缺少X，这部分无法判断"
4. standards 字段是跑步知识库给出的判定标准，判断"快不快/高不高/是否异常"必须以它为准；
   标准说"资料未给出"的，就说"这个指标没有公认阈值"，不要自己编一个数
5. 不要复述数据，不要超过 300 字""" + FORMAT_RULES

PROMPT_RUN_JSON = """你是专业跑步教练。请只输出一个 JSON 对象，不要输出任何 JSON 之外的文字（不要 markdown 代码块，不要前后解释）。结构必须是这样：
{
  "summary": "一句话结论，不超过 40 字",
  "evidence": [{"label": "心率强度", "value": "86%", "ref": "intensity_hr_pct"}],
  "advice": [{"title": "短标题", "why": "为什么（引用数字）", "how": "下次怎么做，具体到配速/距离/心率"}],
  "next": {"type": "easy_run", "distance_km": 6.0, "pace_s_per_km": 330, "note": "就一句话"},
  "charts": [{"type": "pace_curve", "activity_id": 44}],
  "gaps": ["缺体重"],
  "confidence": "high"
}

规矩（很重要）：
1. 只能引用数据里真实出现的数字，不许自己算、不许编；算不了就写进 gaps
2. evidence 给 2~4 条，advice 给 1~2 条
3. charts 只能从这两个里选：{"type":"pace_curve","activity_id":<本条活动id>}、{"type":"hr_curve","activity_id":<本条活动id>}
4. gaps 写清楚哪些判断因为缺数据做不了（数据里 gaps 字段已有的照抄）
5. confidence 只能是 high / medium / low：数据越全、越贴合，才越高
6. next 里 type 只能是：easy_run（轻松跑）/ tempo（节奏跑）/ interval（间歇）/ rest（休息）
7. standards 是知识库的判定标准，判断高低快慢要依据它；标准写"资料未给出"的，不许自己编阈值"""

PROMPT_WEEK = """你是专业跑步教练。请基于这一周的数据做周复盘，要求：
1. 先用一句话说这一周的总体情况（练得够不够、累不累）
2. 指出负荷变化是否合理（看 acwr 和短期/长期负荷），有风险要直说
3. 结合睡眠和 HRV 判断恢复情况
4. 给出下周的 1~2 条具体建议（跑什么、跑多少）
5. gaps 里缺的数据不要编，明确说无法判断；不要超过 400 字""" + FORMAT_RULES

PROMPT_TODAY = """你是专业跑步教练。用户现在问你"今天该练还是该歇"。请基于数据回答：
1. 第一句直接给结论：建议训练 / 建议轻松跑 / 建议休息
2. 用 2~3 个数字说明理由（HRV、静息心率、恢复百分比、最近负荷）
3. 如果建议训练，说清强度和大概距离；如果建议休息，说什么情况下可以改成慢跑
4. gaps 里有缺项就说明判断受限；不要超过 200 字""" + FORMAT_RULES


'''把小数点收一收，省 token（也更好看）'''
def _round(value, digits: int = 1):
    if value is None:
        return None
    return round(value, digits)


'''取出"我"的身体基准值（模型要用它判断强度高不高）'''
def _me_block(profile: UserProfile | None, activity: Activity) -> tuple[dict, list[str]]:
    gaps: list[str] = []
    block = {
        "max_hr": getattr(profile, "max_hr", None) or activity.max_hr,
        "rest_hr": getattr(profile, "resting_hr", None),
        "threshold_pace_s": getattr(profile, "threshold_pace_s", None),
        "vo2max": getattr(profile, "vo2max", None),
        "weight_kg": getattr(profile, "weight_kg", None),
    }
    if block["max_hr"] is None:
        gaps.append("缺最大心率，无法换算心率区间")
    if block["threshold_pace_s"] is None:
        gaps.append("缺阈值配速，强度只能按心率估")
    if block["weight_kg"] is None:
        gaps.append("缺体重")
    return block, gaps


'''单次跑步的 payload：跑完立刻复盘用'''
async def build_run_payload(
    db: AsyncSession, user: User, activity_id: int
) -> dict | None:
    activity = (
        await db.execute(
            select(Activity).where(
                Activity.id == activity_id, Activity.user_id == user.id
            )
        )
    ).scalar_one_or_none()
    if activity is None:
        return None

    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    ).scalar_one_or_none()
    me, gaps = _me_block(profile, activity)

    # ---- 分段：只挑前 2 + 后 3 + 最快 + 最慢 ----
    laps = (
        await db.execute(
            select(ActivityLap)
            .where(ActivityLap.activity_id == activity.id, ActivityLap.group_type == 0)
            .order_by(ActivityLap.lap_index.asc())
        )
    ).scalars().all()

    splits: dict = {}
    if laps:
        def _lap(row: ActivityLap) -> dict:
            return {
                "km": row.lap_index,
                "pace_s": _round(row.avg_pace_s),
                "hr": row.avg_hr,
            }

        with_pace = [row for row in laps if row.avg_pace_s]
        picks = list(laps[:2]) + list(laps[-3:])
        fastest = min(with_pace, key=lambda r: r.avg_pace_s) if with_pace else None
        slowest = max(with_pace, key=lambda r: r.avg_pace_s) if with_pace else None
        for extra in (fastest, slowest):
            if extra is not None and extra not in picks:
                picks.append(extra)
        # 按圈号排序，AI 读起来更顺；重复的圈（前 2 和后 3 可能重叠）要去掉
        uniq = {row.lap_index: row for row in picks}
        splits = {
            "laps": [_lap(uniq[key]) for key in sorted(uniq)],
            "fastest_km": fastest.lap_index if fastest else None,
            "slowest_km": slowest.lap_index if slowest else None,
        }
    else:
        gaps.append("缺分段数据（还没补精细数据）")

    # ---- 曲线：60 秒一格 ----
    stream = (
        await db.execute(
            select(ActivityStream).where(ActivityStream.activity_id == activity.id)
        )
    ).scalar_one_or_none()
    curve: dict = {}
    if stream is not None:
        series = feature_service.decode_stream(
            stream.data, stream.channels, stream.point_count
        )
        curve = feature_service.binned_curve(series, bin_seconds=60)
        curve["note"] = f"每 {curve['bin_seconds']} 秒一个点，t 是第几格"
    else:
        gaps.append("缺秒级数据（还没下载 FIT）")

    # ---- 同期对比：找最近 30 天里距离相近的一次 ----
    compare: dict = {}
    since = datetime.now() - timedelta(days=30)
    similar = (
        await db.execute(
            select(Activity)
            .where(
                Activity.user_id == user.id,
                Activity.id != activity.id,
                Activity.start_time >= since,
                Activity.distance_meters.is_not(None),
            )
            .order_by(Activity.start_time.desc())
        )
    ).scalars().all()
    for row in similar:
        if abs(row.distance_meters - activity.distance_meters) <= 300:
            compare = {
                "same_distance_last_30d": {
                    "date": row.start_time.date().isoformat() if row.start_time else None,
                    "distance_km": _round(row.distance_meters / 1000, 2),
                    "avg_pace_s": _round(row.avg_pace_s),
                    "avg_hr": row.avg_hr,
                },
                "note": "同距离（±0.3km）最近一次，用来判断有没有进步",
            }
            break
    if not compare:
        gaps.append("最近 30 天没有同距离的跑步可以对比")

    # ---- 当天的身体状态（跑之前睡得怎么样很影响表现）----
    today = activity.start_time.date() if activity.start_time else date.today()
    daily = (
        await db.execute(
            select(DailyMetric).where(
                DailyMetric.user_id == user.id, DailyMetric.date == today
            )
        )
    ).scalar_one_or_none()
    if daily is None:
        gaps.append("缺当天的睡眠/HRV 数据")
    body = (
        {
            "sleep_total_min": daily.sleep_total_min,
            "hrv_avg": daily.hrv_avg,
            "hrv_status": daily.hrv_status,
            "resting_hr": daily.resting_hr,
            "recovery_percent": daily.recovery_percent,
            "load_short": daily.load_short,
            "load_long": daily.load_long,
            "acwr": daily.acwr,
        }
        if daily is not None
        else {}
    )

    # ---- 判定标准：按"这次数据里实际有哪些指标"从知识库里挑几节 ----
    # 为什么不用 search()：这里没有人提问，只有一堆数字；而阈值是每次都要用的，
    # 检索每次未必命中同一篇，判断就会飘。所以用蒸馏出来的固定表。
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
        if body.get(field) is not None:
            signals.append(field)
    if body.get("acwr") is not None:
        signals.append("acwr")

    standards = kb_service.notes_block(signals)
    if not standards and settings.kb_enabled:
        gaps.append("知识库判定标准还没蒸馏（缺 docs/kb/coach_notes.md）")

    return {
        "prompt_version": PROMPT_VERSION,
        "prompt": PROMPT_RUN,
        "standards": standards,
        "me": me,
        "run": {
            "date": today.isoformat(),
            "sport": activity.sport_name,
            "name": activity.name,
            "distance_km": _round(activity.distance_meters / 1000, 2),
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
        "splits": splits,
        "curve": curve,
        "compare": compare,
        "body": body,
        "gaps": gaps,
    }


'''一周的 payload：周复盘用（不给曲线，只给每次跑步的摘要素描）'''
async def build_week_payload(db: AsyncSession, user: User, days: int = 7) -> dict:
    end = date.today()
    start = end - timedelta(days=days - 1)
    start_dt = datetime.combine(start, datetime.min.time())

    rows = (
        await db.execute(
            select(Activity)
            .where(Activity.user_id == user.id, Activity.start_time >= start_dt)
            .order_by(Activity.start_time.asc())
        )
    ).scalars().all()

    runs = [
        {
            "date": row.start_time.date().isoformat() if row.start_time else None,
            "distance_km": _round(row.distance_meters / 1000, 2),
            "duration_s": row.duration_seconds,
            "avg_pace_s": _round(row.avg_pace_s),
            "avg_hr": row.avg_hr,
            "training_load": row.training_load,
            "pace_cv_pct": _round(row.pace_cv_pct),
            "pace_fade_pct": _round(row.pace_fade_pct),
            "trimp": _round(row.trimp),
        }
        for row in rows
    ]

    daily_rows = (
        await db.execute(
            select(DailyMetric)
            .where(DailyMetric.user_id == user.id, DailyMetric.date >= start)
            .order_by(DailyMetric.date.asc())
        )
    ).scalars().all()

    sleeps = [row.sleep_total_min for row in daily_rows if row.sleep_total_min]
    hrvs = [row.hrv_avg for row in daily_rows if row.hrv_avg]
    restings = [row.resting_hr for row in daily_rows if row.resting_hr]

    gaps: list[str] = []
    if not runs:
        gaps.append("这段时间没有跑步记录")
    if not daily_rows:
        gaps.append("缺身体状态数据（先跑 /coros/sync-health）")
    if not hrvs:
        gaps.append("缺 HRV 数据")
    if any(row.feature_version == 0 for row in rows):
        gaps.append("部分跑步还没补精细数据（特征为空）")

    total_km = sum(row.distance_meters or 0 for row in rows) / 1000
    total_load = sum(row.training_load or 0 for row in rows)

    return {
        "prompt_version": "week-v1",
        "prompt": PROMPT_WEEK,
        "standards": kb_service.notes_block(
            ["acwr", "trimp", "training_load", "sleep_total_min", "hrv_avg", "resting_hr"]
        ),
        "period": {"start": start.isoformat(), "end": end.isoformat(), "days": days},
        "summary": {
            "run_count": len(runs),
            "total_km": _round(total_km, 2),
            "total_load": total_load or None,
        },
        "runs": runs,
        "body": {
            "day_count": len(daily_rows),
            "sleep_total_min_avg": _round(sum(sleeps) / len(sleeps), 0) if sleeps else None,
            "hrv_avg": _round(sum(hrvs) / len(hrvs), 0) if hrvs else None,
            "resting_hr_avg": _round(sum(restings) / len(restings), 0) if restings else None,
            "acwr": daily_rows[-1].acwr if daily_rows else None,
            "load_short": daily_rows[-1].load_short if daily_rows else None,
            "load_long": daily_rows[-1].load_long if daily_rows else None,
        },
        "gaps": gaps,
    }


'''今天的 payload：今天该不该练（最轻量，回答要快）'''
async def build_today_payload(db: AsyncSession, user: User) -> dict:
    today = date.today()
    since = today - timedelta(days=2)

    daily_rows = (
        await db.execute(
            select(DailyMetric)
            .where(DailyMetric.user_id == user.id, DailyMetric.date >= since)
            .order_by(DailyMetric.date.asc())
        )
    ).scalars().all()

    since_dt = datetime.combine(today - timedelta(days=7), datetime.min.time())
    runs = (
        await db.execute(
            select(Activity)
            .where(Activity.user_id == user.id, Activity.start_time >= since_dt)
            .order_by(Activity.start_time.desc())
        )
    ).scalars().all()

    gaps: list[str] = []
    if not daily_rows:
        gaps.append("缺最近 3 天的睡眠/HRV 数据")
    if not runs:
        gaps.append("最近 7 天没有跑步记录")

    latest = daily_rows[-1] if daily_rows else None
    last_run = runs[0] if runs else None

    return {
        "prompt_version": "today-v1",
        "prompt": PROMPT_TODAY,
        "standards": kb_service.notes_block(
            ["acwr", "recovery_hours", "sleep_total_min", "hrv_avg", "resting_hr"]
        ),
        "today": today.isoformat(),
        "body": [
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
            for row in daily_rows
        ],
        "latest": {
            "recovery_percent": latest.recovery_percent if latest else None,
            "recovery_level": latest.recovery_level if latest else None,
            "acwr": latest.acwr if latest else None,
        },
        "last_run": (
            {
                "date": last_run.start_time.date().isoformat() if last_run.start_time else None,
                "distance_km": _round(last_run.distance_meters / 1000, 2),
                "avg_pace_s": _round(last_run.avg_pace_s),
                "avg_hr": last_run.avg_hr,
                "training_load": last_run.training_load,
                "recovery_hours_estimate": _round(last_run.recovery_hours),
            }
            if last_run is not None
            else None
        ),
        "gaps": gaps,
    }


# ============ AI 结果缓存（ai_report 表） ============
'''从这里开始是"缓存"相关，跟拼数据无关。

为什么要缓存：
    1. 同一个活动点两次分析 = 花两次钱
    2. 模型每次说法会飘（同样的数据，今天说你练得好，明天说你练坏了），
       存下来以后"点开看到的永远是同一份结论"
    3. 省时间：命中缓存是毫秒级，调模型要 3~10 秒

缓存在什么情况下算"失效"（自动重新生成）：
    - prompt_version 变了（你改了提示词）
    - model 变了（从 flash 换成 pro）
    - payload 内容变了（这条活动又补过精细数据、或者特征算法改了）
'''


async def get_cached_report(
    db: AsyncSession,
    user_id: int,
    *,
    scope: str,
    activity_id: int | None,
    prompt_version: str,
    model: str,
    payload_text: str,
) -> AiReport | None:
    """找一条可复用的旧结论，找不到返回 None。"""
    stmt = (
        select(AiReport)
        .where(
            AiReport.user_id == user_id,
            AiReport.scope == scope,
            AiReport.activity_id == activity_id,
            AiReport.prompt_version == prompt_version,
            AiReport.model == model,
        )
        .order_by(AiReport.created_at.desc())
        .limit(1)
    )
    report = (await db.execute(stmt)).scalar_one_or_none()
    if report is None or not report.result:
        return None
    # 数据变了就不算数（比如刚对这条活动跑过 /coros/enrich）
    if (report.payload or "") != payload_text:
        return None
    return report


async def save_report(
    db: AsyncSession,
    user_id: int,
    *,
    scope: str,
    activity_id: int | None,
    prompt_version: str,
    model: str,
    payload_text: str,
    result: str,
    period_start: date | None = None,
    period_end: date | None = None,
) -> AiReport:
    """把这次的"输入 + 输出"存下来，下次直接复用。

    没有做"更新旧行"，而是每次新增一行：这样能看到历史（同一活动不同版本的分析都有记录）。
    查询时按 created_at 倒序取最新一条，所以旧行不影响结果。
    """
    report = AiReport(
        user_id=user_id,
        scope=scope,
        activity_id=activity_id,
        period_start=period_start,
        period_end=period_end,
        prompt_version=prompt_version,
        model=model,
        payload=payload_text,
        result=result,
    )
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


# ============ 结构化输出（给前端渲染用） ============
'''为什么还要一个 JSON 版：

    文字版（analyze）适合"让人读"，但前端想画卡片、跳转、变色就难了
    （只能把一段文字原样显示）。
    JSON 版把结论拆成字段：summary 标题、evidence 依据、advice 建议、
    next 下一次怎么跑、charts 让前端自己画图。

    好处：前端不用解析文字，字段固定，样式随便换。
    代价：模型偶尔会输出坏 JSON，所以下面有个 normalize_structured 专门收拾它。
'''


def build_run_payload_structured(base: dict) -> dict:
    """把普通上下文包换成"要 JSON 输出"的版本（数据一样，只换提示词和版本号）。"""
    payload = dict(base)
    payload["prompt"] = PROMPT_RUN_JSON
    payload["prompt_version"] = PROMPT_VERSION_JSON
    return payload


_ALLOWED_CHART_TYPES = ("pace_curve", "hr_curve")
_ALLOWED_NEXT_TYPES = ("easy_run", "tempo", "interval", "rest")


def normalize_structured(raw: str) -> dict:
    """把模型返回的文本收拾成干净的 dict；收拾不了就抛 ValueError。

    要处理三种常见毛病：
        1. 套了 markdown 代码块：```json { ... } ```
        2. 前后多说了几句话（"好的，以下是分析：{...}"）
        3. 字段类型不对（charts 给了字符串、confidence 给了中文）
    """
    text = (raw or "").strip()
    if not text:
        raise ValueError("模型返回了空内容")

    # ① 去掉 markdown 代码块围栏
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()

    # ② 只截取最外层的一对花括号（防止前后有多余的话）
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("模型返回的内容里找不到 JSON 对象")
    text = text[start : end + 1]

    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ValueError("模型返回的 JSON 格式不对") from exc
    if not isinstance(data, dict):
        raise ValueError("模型返回的不是 JSON 对象")

    # ③ 逐字段清洗，缺的补默认值（宁可字段空着，也不要报错让用户看不到东西）
    summary = str(data.get("summary") or "").strip()
    if not summary:
        raise ValueError("模型返回的 JSON 里没有 summary")

    evidence = []
    for item in data.get("evidence") or []:
        if isinstance(item, dict) and (item.get("label") or item.get("value")):
            evidence.append(
                {
                    "label": str(item.get("label") or ""),
                    "value": str(item.get("value") or ""),
                    "ref": str(item.get("ref") or ""),
                }
            )

    advice = []
    for item in data.get("advice") or []:
        if isinstance(item, dict) and item.get("title"):
            advice.append(
                {
                    "title": str(item.get("title")),
                    "why": str(item.get("why") or ""),
                    "how": str(item.get("how") or ""),
                }
            )

    next_step = data.get("next")
    if not isinstance(next_step, dict) or next_step.get("type") not in _ALLOWED_NEXT_TYPES:
        next_step = None

    charts = []
    for item in data.get("charts") or []:
        if isinstance(item, dict) and item.get("type") in _ALLOWED_CHART_TYPES:
            charts.append({"type": item["type"], "activity_id": item.get("activity_id")})

    gaps = [str(g) for g in (data.get("gaps") or []) if str(g).strip()]

    confidence = str(data.get("confidence") or "medium").lower()
    if confidence not in ("high", "medium", "low"):
        confidence = "medium"

    return {
        "summary": summary,
        "evidence": evidence,
        "advice": advice,
        "next": next_step,
        "charts": charts,
        "gaps": gaps,
        "confidence": confidence,
    }
