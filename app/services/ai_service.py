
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


'''取出用户的身体数据'''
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


'''单次跑步的 payload ，用于单次分析'''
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

    # 个人身体信息
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user.id))
    ).scalar_one_or_none()
    me, gaps = _me_block(profile, activity)

    # 跑步分段数据
    laps = (
        await db.execute(
            select(ActivityLap)
            .where(ActivityLap.activity_id == activity.id, ActivityLap.group_type == 0)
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
        # 按圈号排序，AI 读起来更顺。
        uniq = {row.lap_index: row for row in laps}
        splits = {
            "laps": [_lap(uniq[key]) for key in sorted(uniq)],
            "fastest_km": fastest.lap_index if fastest else None,
            "slowest_km": slowest.lap_index if slowest else None,
        }
    else:
        gaps.append("缺分段数据")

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
