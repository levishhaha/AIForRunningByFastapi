"""
补齐精细数据
"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import APP_DIR, FIT_DIR
from app.models.activity import Activity
from app.models.activity_lap import ActivityLap
from app.models.activity_stream import ActivityStream
from app.models.user import UserProfile
from app.services import coros_service, feature_service

logger = logging.getLogger(__name__)


'''取用户资料（算特征要用体重/最大心率/静息心率/阈值配速/性别）'''
async def _get_profile(db: AsyncSession, user_id: int) -> UserProfile | None:
    result = await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    return result.scalar_one_or_none()


'''把详情里拿到的汇总字段写到 activity 上'''
def _apply_detail(activity: Activity, detail: dict) -> None:
    for field, value in detail.items():
        if value is None:
            continue
        if hasattr(activity, field):
            setattr(activity, field, value)


'''保存 FIT 原件，返回相对路径（相对于项目根目录）'''
def _save_fit(activity: Activity, data: bytes) -> str:
    FIT_DIR.mkdir(parents=True, exist_ok=True)
    path = FIT_DIR / f"{activity.coros_activity_id}.fit"
    path.write_bytes(data)
    return str(path.relative_to(APP_DIR)).replace("\\", "/")


'''补一条活动的精细数据'''
async def enrich_activity(
    db: AsyncSession, activity: Activity, access_token: str
) -> dict[str, bool]:
    """返回一个"哪几步成功了"的字典，方便接口层告诉用户补到哪了。"""
    label = activity.coros_activity_id
    sport = activity.sport_type
    profile = await _get_profile(db, activity.user_id)
    done = {"detail": False, "lap": False, "stream": False, "feature": False}

    # 汇总
    detail = await coros_service.fetch_activity_detail(access_token, label, sport)
    if detail:
        _apply_detail(activity, detail)
        done["detail"] = True
    activity.detail_synced_at = datetime.now()

    # 每公里分段
    laps = await coros_service.fetch_laps(access_token, label, sport)
    if laps:
        # 先删再插
        await db.execute(delete(ActivityLap).where(ActivityLap.activity_id == activity.id))
        for row in laps:
            db.add(ActivityLap(activity_id=activity.id, **row))
        done["lap"] = True

        lap_max_hr = max((row.get("max_hr") or 0) for row in laps)
        if lap_max_hr and (activity.max_hr or 0) < lap_max_hr:
            activity.max_hr = lap_max_hr
        lap_cadence = [row["avg_cadence"] for row in laps if row.get("avg_cadence")]
        if not activity.avg_cadence and lap_cadence:
            activity.avg_cadence = round(sum(lap_cadence) / len(lap_cadence))
    activity.lap_synced_at = datetime.now()

    # 秒级数据
    stream_series: dict[str, list[float]] | None = None
    try:
        urls = await coros_service.fetch_fit_urls(access_token, label, sport)
    except coros_service.CorosError as exc:
        urls = []
        logger.warning("取不到 FIT 下载地址，跳过秒级数据: activity=%s %s", label, exc.detail)
    if urls:
        try:
            data = await coros_service.download_fit(urls[0])
        except coros_service.CorosError as exc:
            data = b""
            logger.warning("FIT 下载失败，跳过秒级数据: activity=%s %s", label, exc.detail)
        if data[:12].find(b".FIT") >= 0:
            try:
                stream_series = feature_service.decode_fit(data)
                blob, channels, point_count = feature_service.encode_stream(stream_series)
                existing = (
                    await db.execute(
                        select(ActivityStream).where(
                            ActivityStream.activity_id == activity.id
                        )
                    )
                ).scalar_one_or_none()
                if existing is None:
                    existing = ActivityStream(activity_id=activity.id)
                    db.add(existing)
                existing.sample_rate = 1
                existing.point_count = point_count
                existing.channels = channels
                existing.data = blob
                activity.fit_path = _save_fit(activity, data)
                activity.stream_synced_at = datetime.now()
                done["stream"] = True
            except Exception:  # FIT 格式变了不该让整条失败，记日志继续
                logger.exception("秒级数据处理失败（已跳过）: activity=%s", label)
        elif data:
            logger.warning("下载到的不是 FIT 文件: activity=%s", label)
    activity.stream_synced_at = activity.stream_synced_at or datetime.now()

    # 算派生特征
    features = feature_service.compute_features(activity, laps, stream_series, profile)
    for field, value in features.items():
        setattr(activity, field, value)
    activity.feature_version = 1
    done["feature"] = bool(features)

    await db.commit()
    return done
