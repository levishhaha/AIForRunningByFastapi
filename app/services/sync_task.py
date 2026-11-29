"""
后台定时同步：让服务自己隔一段时间去高驰拉一次数据。
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.coros_account import CorosAccount
from app.services import (
    activity_service,
    coros_oauth_service,
    coros_service,
    enrich_service,
    health_service,
)

logger = logging.getLogger(__name__)

# 启动后先等这么久再跑第一轮：刚启动时数据库连接、导入都在忙，别跟它抢
WARMUP_SECONDS = 120


'''同步一个用户：列表 → 精细数据 → 身体状态。每一步单独 try，互不牵连。'''
async def sync_user(db: AsyncSession, account: CorosAccount) -> dict:
    user_id = account.user_id
    result = {
        "user_id": user_id,
        "fetched": 0,
        "created": 0,
        "updated": 0,
        "enriched": 0,
        "health": False,
        "error": None,
    }

    # 0. 拿 token（过期会自动用 refresh_token 续）。拿不到就整个用户跳过
    try:
        token = await coros_oauth_service.get_valid_access_token(db, user_id)
    except coros_oauth_service.CorosAuthError as exc:
        result["error"] = exc.detail
        return result

    # ① 活动列表
    try:
        end = date.today()
        start = end - timedelta(days=max(settings.sync_days, 1) - 1)
        items = await coros_service.fetch_records(
            token, start.strftime("%Y%m%d"), end.strftime("%Y%m%d")
        )
        created, updated = await activity_service.upsert_activities(db, user_id, items)
        result.update(fetched=len(items), created=created, updated=updated)
    except coros_service.CorosError as exc:
        logger.warning("定时同步·列表失败 user=%s: %s", user_id, exc.detail)
        await db.rollback()
    except Exception:
        logger.exception("定时同步·列表异常 user=%s", user_id)
        await db.rollback()

    # ② 精细数据（只补没补过的，最新的优先）
    try:
        rows = await activity_service.list_activities_for_enrich(
            db, user_id, limit=max(settings.sync_enrich_limit, 0)
        )
        for activity in rows:
            label = activity.coros_activity_id  # rollback 之后就别再碰 ORM 属性了
            try:
                await enrich_service.enrich_activity(db, activity, token)
                result["enriched"] += 1
            except Exception:
                logger.warning("定时同步·补精细数据失败 activity=%s", label, exc_info=True)
                await db.rollback()
    except Exception:
        logger.exception("定时同步·补精细数据异常 user=%s", user_id)
        await db.rollback()

    # ③ 身体状态（HRV / 静息心率 / 训练负荷 / 睡眠）
    try:
        await health_service.sync_health(
            db, user_id, days=max(settings.sync_health_days, 1)
        )
        result["health"] = True
    except coros_service.CorosError as exc:
        logger.warning("定时同步·身体状态失败 user=%s: %s", user_id, exc.detail)
        await db.rollback()
    except Exception:
        logger.exception("定时同步·身体状态异常 user=%s", user_id)
        await db.rollback()

    return result


'''跑一轮：把所有绑定了高驰的用户都同步一遍'''
async def run_once() -> list[dict]:
    async with AsyncSessionLocal() as db:
        accounts = (await db.execute(select(CorosAccount))).scalars().all()
        if not accounts:
            logger.info("定时同步：还没有用户绑定高驰，跳过")
            return []
        results = []
        for account in accounts:
            results.append(await sync_user(db, account))
        return results


async def _loop() -> None:
    interval_minutes = max(settings.sync_interval_minutes, 5)
    logger.info("定时同步已启动：每 %d 分钟一次（启动后先等 %d 秒）", interval_minutes, WARMUP_SECONDS)
    await asyncio.sleep(WARMUP_SECONDS)
    while True:
        try:
            results = await run_once()
            for item in results:
                logger.info(
                    "定时同步完成 user=%s 拉取=%s 新增=%s 更新=%s 补精细=%s 身体状态=%s 错误=%s",
                    item["user_id"],
                    item["fetched"],
                    item["created"],
                    item["updated"],
                    item["enriched"],
                    item["health"],
                    item["error"],
                )
        except asyncio.CancelledError:
            raise  # 收到关闭信号要老实退出，不能吞掉
        except Exception:
            logger.exception("定时同步这一轮整体失败，等下一轮")
        await asyncio.sleep(interval_minutes * 60)


'''在 FastAPI 启动时调用：开一个后台任务'''
def start() -> asyncio.Task | None:
    if not settings.sync_enabled:
        logger.info("定时同步已关闭（SYNC_ENABLED=false）")
        return None
    return asyncio.create_task(_loop(), name="coros-sync")


'''在 FastAPI 关闭时调用：取消后台任务'''
async def stop(task: asyncio.Task | None) -> None:
    if task is None:
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    logger.info("定时同步已停止")
