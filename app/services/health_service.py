"""
把高驰的"每天身体状态"搬进本地库。
"""
import json
import logging
import re
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.daily_metrics import DailyMetric
from app.models.user import UserProfile
from app.services import coros_oauth_service, coros_service

logger = logging.getLogger(__name__)

# 高驰那边的日期都长这样：2026-11-22 或 20261122，解析时统一处理
_DATE_DASH = re.compile(r"(\d{4})-(\d{2})-(\d{2})")


'''把 "1h 1min" / "42 min" / "0 min" 都换算成分钟数'''
def _to_minutes(text: str | None) -> int | None:
    if not text:
        return None
    hours = re.search(r"(\d+)\s*h", text)
    minutes = re.search(r"(\d+)\s*min", text)
    if not hours and not minutes:
        return None
    total = 0
    if hours:
        total += int(hours.group(1)) * 60
    if minutes:
        total += int(minutes.group(1))
    return total


'''高驰偶尔可能直接回 JSON 对象，统一转成文本再解析'''
def _as_text(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return ""


'''去掉千分位逗号再转 int（"5,050" → 5050）'''
def _to_int(text: str | None) -> int | None:
    if text is None:
        return None
    cleaned = text.replace(",", "").strip()
    try:
        return int(float(cleaned))
    except ValueError:
        return None


'''"4:39" 这种配速换成秒（279），方便参与计算'''
def _pace_to_seconds(text: str | None) -> int | None:
    if not text:
        return None
    found = re.match(r"(\d+):(\d+)", text.strip())
    if not found:
        return None
    return int(found.group(1)) * 60 + int(found.group(2))


'''解析 queryDailyHealthData 的原文。'''
def parse_daily_health(text: str) -> dict[date, dict]:
    result: dict[date, dict] = {}
    # 按 "--- 20261116 ---" 切成一块一块，第一块是表头（Resting HR/HRV Baseline），不要
    blocks = re.split(r"(?m)^---\s*(\d{8})\s*---\s*$", text)
    for i in range(1, len(blocks) - 1, 2):
        raw_date, body = blocks[i], blocks[i + 1]
        day = datetime.strptime(raw_date, "%Y%m%d").date()
        row: dict = {}

        found = re.search(r"Steps:\s*([\d,]+)", body)
        if found:
            row["steps"] = _to_int(found.group(1))
        found = re.search(r"Calories:\s*([\d,]+)", body)
        if found:
            row["calories"] = _to_int(found.group(1))
        found = re.search(r"Exercise:\s*([\d]+\s*h\s*[\d]+\s*min|[\d,]+\s*min)", body)
        if found:
            row["exercise_minutes"] = _to_minutes(found.group(1))
        found = re.search(r"Floors:\s*([\d,]+)", body)
        if found:
            row["floors"] = _to_int(found.group(1))
        found = re.search(r"Stress:\s*Avg\s*(\d+)", body)
        if found:
            row["stress_avg"] = _to_int(found.group(1))

        # 睡眠总时长和各阶段：一行里用 | 隔开
        found = re.search(r"Total:\s*([^|\n]+)", body)
        if found:
            row["sleep_total_min"] = _to_minutes(found.group(1))
        found = re.search(r"Deep:\s*([^|\n]+)", body)
        if found:
            row["sleep_deep_min"] = _to_minutes(found.group(1))
        found = re.search(r"Light:\s*([^|\n]+)", body)
        if found:
            row["sleep_light_min"] = _to_minutes(found.group(1))
        found = re.search(r"REM:\s*([^|\n]+)", body)
        if found:
            row["sleep_rem_min"] = _to_minutes(found.group(1))
        found = re.search(r"Awake:\s*([^|\n]+)", body)
        if found:
            row["sleep_awake_min"] = _to_minutes(found.group(1))

        found = re.search(
            r"Sleep HR:\s*Avg\s*(\d+)\s*bpm\s*\|\s*Min\s*(\d+)\s*bpm\s*\|\s*Max\s*(\d+)", body
        )
        if found:
            row["sleep_hr_avg"] = _to_int(found.group(1))
            row["sleep_hr_min"] = _to_int(found.group(2))
            row["sleep_hr_max"] = _to_int(found.group(3))

        if row:
            result[day] = row
    return result


'''解析 querySleepHrv 的原文（只看前半段"HRV Assessment"，后面的时间序列不要）。'''
def parse_sleep_hrv(text: str) -> dict[date, dict]:
    result: dict[date, dict] = {}
    # 时间序列那一节的日期格式是 "2026-11-16:" 后跟 timestamp 行，容易被误匹配，所以先切掉
    head = text.split("Sleep HRV Time Series")[0]
    pattern = re.compile(
        r"(?m)^(\d{4})-(\d{2})-(\d{2}):\s*$\s*"
        r"HRV Avg:\s*(\d+)\s*ms(?:\s*[—\-]+\s*([^\n]+))?\s*$\s*"
        r"Normal Range:\s*(\d+)\s*-\s*(\d+)\s*ms\s*$\s*"
        r"Baseline:\s*(\d+)\s*ms"
    )
    for found in pattern.finditer(head):
        day = date(int(found.group(1)), int(found.group(2)), int(found.group(3)))
        result[day] = {
            "hrv_avg": _to_int(found.group(4)),
            "hrv_status": (found.group(5) or "").strip() or None,
            "hrv_low": _to_int(found.group(6)),
            "hrv_high": _to_int(found.group(7)),
            "hrv_baseline": _to_int(found.group(8)),
        }
    return result


'''解析 queryRecoveryStatus（只有当天一条）'''
def parse_recovery(text: str) -> dict:
    row: dict = {}
    found = re.search(r"Recovery:\s*(\d+)\s*%", text)
    if found:
        row["recovery_percent"] = _to_int(found.group(1))
    found = re.search(r"Level:\s*([^\n]+)", text)
    if found:
        row["recovery_level"] = found.group(1).strip()
    found = re.search(r"Estimated Full Recovery:\s*([^\n]+)", text)
    if found:
        minutes = _to_minutes(found.group(1))
        if minutes is not None:
            row["recovery_eta_hours"] = round(minutes / 60)
    return row


'''解析 queryTrainingLoadAssessment（每天的短期/长期负荷）'''
def parse_training_load(text: str) -> dict[date, dict]:
    result: dict[date, dict] = {}
    pattern = re.compile(
        r"(?m)^(\d{4})-(\d{2})-(\d{2})\s*$\s*"
        r"Comment:\s*([^\n]*)\s*$\s*"
        r"Short-Term Load:\s*(\d+)\s*$\s*"
        r"Long-Term Load:\s*(\d+)\s*$\s*"
        r"Load Ratio:\s*([\d.]+)"
    )
    for found in pattern.finditer(text):
        day = date(int(found.group(1)), int(found.group(2)), int(found.group(3)))
        result[day] = {
            "load_comment": found.group(4).strip() or None,
            "load_short": _to_int(found.group(5)),
            "load_long": _to_int(found.group(6)),
            "load_ratio": float(found.group(7)),
        }
    return result


'''解析 queryRestingHeartRate（每天一个静息心率）'''
def parse_resting_hr(text: str) -> dict[date, int]:
    result: dict[date, int] = {}
    pattern = re.compile(r"(?m)^(\d{4})-(\d{2})-(\d{2}):\s*(\d+)\s*bpm")
    for found in pattern.finditer(text):
        day = date(int(found.group(1)), int(found.group(2)), int(found.group(3)))
        result[day] = int(found.group(4))
    return result


'''解析 queryFitnessAssessmentOverview（能力基准值，用来填 user_profile）'''
def parse_fitness(text: str) -> dict:
    row: dict = {}
    found = re.search(r"VO2max:\s*(\d+)", text)
    if found:
        row["vo2max"] = _to_int(found.group(1))
    found = re.search(r"Threshold Pace:\s*(\d+:\d+)", text)
    if found:
        row["threshold_pace_s"] = _pace_to_seconds(found.group(1))
    return row


'''算 ACWR（急慢性负荷比）'''
async def _compute_acwr(db: AsyncSession, user_id: int, days: int = 28) -> float | None:
    rows = (
        await db.execute(
            select(DailyMetric.load_short)
            .where(DailyMetric.user_id == user_id, DailyMetric.load_short.is_not(None))
            .order_by(DailyMetric.date.desc())
            .limit(days)
        )
    ).scalars().all()
    if len(rows) < 14:
        return None
    chronic = sum(rows) / len(rows)
    acute = sum(rows[:7]) / min(7, len(rows))
    if not chronic:
        return None
    return round(acute / chronic, 2)


'''主流程：拉四类健康数据 → 按日期合并 → 一天一行写进 daily_metrics。返回同步概况，给接口直接回给前端。'''
async def sync_health(db: AsyncSession, user_id: int, days: int = 30) -> dict:
    token = await coros_oauth_service.get_valid_access_token(db, user_id)

    # 1. 各拉一份（串行，跟 enrich 一样，只是这里次数少，3~5 次请求就够）
    daily_text = await coros_service.call_tool(
        token, "queryDailyHealthData", {"days": days}
    )
    hrv_text = await coros_service.call_tool(token, "querySleepHrv", {})
    recovery_text = await coros_service.call_tool(token, "queryRecoveryStatus", {})
    load_text = await coros_service.call_tool(token, "queryTrainingLoadAssessment", {})
    resting_text = await coros_service.call_tool(token, "queryRestingHeartRate", {})
    fitness_text = await coros_service.call_tool(
        token, "queryFitnessAssessmentOverview", {}
    )

    daily = parse_daily_health(_as_text(daily_text))
    hrv = parse_sleep_hrv(_as_text(hrv_text))
    load = parse_training_load(_as_text(load_text))
    resting = parse_resting_hr(_as_text(resting_text))

    # 恢复只在"今天"有意义，所以只写今天那一行
    today = date.today()
    recovery = parse_recovery(_as_text(recovery_text))
    if recovery:
        daily.setdefault(today, {}).update(recovery)

    # 2. 按日期合并：同一天可能被好几个接口各提供一部分字段
    merged: dict[date, dict] = {}
    for source in (daily, hrv, load):
        for day, row in source.items():
            merged.setdefault(day, {}).update(row)
    for day, value in resting.items():
        merged.setdefault(day, {})["resting_hr"] = value

    logger.warning(
        "健康数据条数：daily=%d hrv=%d load=%d resting=%d merged=%d",
        len(daily),
        len(hrv),
        len(load),
        len(resting),
        len(merged),
    )

    # 3. 一天一行：有就更新、没有就插入
    inserted = 0
    updated = 0
    for day, row in merged.items():
        existing = (
            await db.execute(
                select(DailyMetric).where(
                    DailyMetric.user_id == user_id, DailyMetric.date == day
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(DailyMetric(user_id=user_id, date=day, **row))
            inserted += 1
        else:
            for key, value in row.items():
                setattr(existing, key, value)
            updated += 1
    await db.commit()

    # 4. 顺手把 ACWR 算到今天那一行上
    acwr = await _compute_acwr(db, user_id)
    if acwr is not None:
        target = (
            await db.execute(
                select(DailyMetric)
                .where(DailyMetric.user_id == user_id)
                .order_by(DailyMetric.date.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if target is not None:
            target.acwr = acwr
            await db.commit()

    # 5. 能力基准值同步到 user_profile（方案 C：高驰有就自动填，没有留给用户手填）
    fitness = parse_fitness(_as_text(fitness_text))
    header = re.search(r"Resting HR:\s*(\d+)\s*bpm", _as_text(daily_text))
    if header:
        fitness.setdefault("resting_hr", _to_int(header.group(1)))
    if fitness:
        profile = (
            await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
        ).scalar_one_or_none()
        if profile is None:
            profile = UserProfile(user_id=user_id)
            db.add(profile)
        # 只填空着的：用户自己填过的数值不动，避免同步把他手改的值覆盖掉
        for key, value in fitness.items():
            if value is not None and getattr(profile, key, None) is None:
                setattr(profile, key, value)
        await db.commit()

    return {
        "days": len(merged),
        "inserted": inserted,
        "updated": updated,
        "acwr": acwr,
        "profile": fitness,
    }


'''读本地库里的每日身体状态（按日期从旧到新，方便前端直接画折线图）'''
async def list_daily_metrics(
    db: AsyncSession, user_id: int, days: int = 30
) -> list[DailyMetric]:
    since = date.today() - timedelta(days=days - 1)
    result = await db.execute(
        select(DailyMetric)
        .where(DailyMetric.user_id == user_id, DailyMetric.date >= since)
        .order_by(DailyMetric.date.asc())
    )
    return list(result.scalars().all())
