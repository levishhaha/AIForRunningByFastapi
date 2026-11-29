"""
活动数据的入库和查询。
"""
from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.activity import Activity
from app.models.activity_lap import ActivityLap
from app.models.activity_stream import ActivityStream


def _to_local_datetime(value: object) -> datetime | None:
    """把高驰的unix时间戳转成本地时间。"""
    if value in (None, ""):
        return None
    try:
        return datetime.fromtimestamp(int(str(value)))
    except (ValueError, OSError, OverflowError):
        return None


'''将高驰活动数据填到ORM对象上'''
def _apply(activity: Activity, item: dict) -> None:
    activity.name = item.get("name")
    activity.sport_type = item.get("sport_type")
    activity.sport_name = item.get("sport_name")
    activity.start_time = _to_local_datetime(item.get("start_time")) or datetime.now()
    activity.end_time = _to_local_datetime(item.get("end_time"))
    activity.duration_seconds = int(item.get("duration_seconds") or 0)
    activity.distance_meters = float(item.get("distance_meters") or 0.0)
    activity.avg_hr = item.get("avg_hr")
    # 这些字段只有补齐精细数据才有，另外处理
    for field in (
        "max_hr",
        "training_load",
        "avg_power",
        "normalized_power",
        "elevation_gain",
    ):
        value = item.get(field)
        if value is not None:
            setattr(activity, field, value)
    activity.calories = item.get("calories")
    # 存一份原文，方便加新字段
    activity.raw_json = item.get("raw_json")


'''把拉回来的活动批量写进库'''
async def upsert_activities(
    db: AsyncSession, user_id: int, items: list[dict]
) -> tuple[int, int]:
    created = 0
    updated = 0

    for item in items:
        coros_id = str(item.get("activity_id") or "").strip()
        if not coros_id:  # 没有 id 的记录没法去重，直接跳过
            continue

        result = await db.execute(
            select(Activity).where(
                Activity.user_id == user_id,
                Activity.coros_activity_id == coros_id,
            )
        )
        activity = result.scalar_one_or_none()

        if activity is None:
            activity = Activity(user_id=user_id, coros_activity_id=coros_id)
            db.add(activity)
            created += 1
        else:
            updated += 1

        _apply(activity, item)

    await db.commit()
    return created, updated


'''查某个用户的活动列表，按开始时间倒序'''
async def list_activities(
    db: AsyncSession, user_id: int, limit: int = 20, offset: int = 0
) -> list[Activity]:
    result = await db.execute(
        select(Activity)
        .where(Activity.user_id == user_id)
        .order_by(Activity.start_time.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(result.scalars().all())


'''某个用户一共有多少条活动（给前端算分页用）'''
async def count_activities(db: AsyncSession, user_id: int) -> int:
    result = await db.execute(
        select(func.count()).select_from(Activity).where(Activity.user_id == user_id)
    )
    return int(result.scalar_one())


'''挑出还需要补精细数据的活动'''
async def list_activities_for_enrich(
    db: AsyncSession, user_id: int, limit: int = 10, force: bool = False
) -> list[Activity]:
    # force=True 时连补过的也重新补一遍
    stmt = select(Activity).where(Activity.user_id == user_id)
    if not force:
        stmt = stmt.where(Activity.feature_version == 0)
    stmt = stmt.order_by(Activity.start_time.desc()).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


'''还剩多少条没补精细数据'''
async def count_activities_for_enrich(
    db: AsyncSession, user_id: int, force: bool = False
) -> int:
    stmt = select(func.count()).select_from(Activity).where(Activity.user_id == user_id)
    if not force:
        stmt = stmt.where(Activity.feature_version == 0)
    result = await db.execute(stmt)
    return int(result.scalar_one())


'''按id取一条活动'''
async def get_activity(db: AsyncSession, user_id: int, activity_id: int) -> Activity | None:
    result = await db.execute(
        select(Activity).where(Activity.id == activity_id, Activity.user_id == user_id)
    )
    return result.scalar_one_or_none()


'''取一条活动的分段'''
async def list_laps(
    db: AsyncSession, activity_id: int, group_type: int = 0
) -> list[ActivityLap]:
    result = await db.execute(
        select(ActivityLap)
        .where(ActivityLap.activity_id == activity_id, ActivityLap.group_type == group_type)
        .order_by(ActivityLap.lap_index.asc())
    )
    return list(result.scalars().all())


'''取一条活动的秒级流'''
async def get_stream(db: AsyncSession, activity_id: int) -> ActivityStream | None:
    result = await db.execute(
        select(ActivityStream).where(ActivityStream.activity_id == activity_id)
    )
    return result.scalar_one_or_none()
