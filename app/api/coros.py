"""高驰相关的接口。

整个接入分三步走（跟浏览器登录第三方网站一个套路）：
    1. GET  /coros/connect     我们生成一个高驰授权页地址给你
    2. GET  /coros/callback    你在高驰页面同意后，高驰把你送回这里，我们拿授权码换 token
    3. POST /coros/sync        拿着 token 去官方 MCP 服务拉数据，存进本地库

登录要用户陪着一起完成（要输高驰账号），所以第 1、2 步是分开的两个请求。
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.activity import (
    ActivityDetailOut,
    ActivityOut,
    ActivityPageOut,
    EnrichResultOut,
    LapOut,
    RouteOut,
    StreamOut,
    SyncResultOut,
)
from app.schemas.health import DailyMetricOut, HealthSyncResultOut
from app.services import (
    activity_service,
    coros_oauth_service,
    coros_service,
    enrich_service,
    feature_service,
    health_service,
)

router = APIRouter(prefix="/coros", tags=["coros"])


'''把服务层的异常统一转成HTTP错误'''
def _to_http(exc: Exception) -> HTTPException:
    return HTTPException(
        status_code=getattr(exc, "status_code", 502),
        detail=getattr(exc, "detail", "高驰服务出错"),
    )


'''拿到高驰授权页地址，前端跳过去'''
@router.get("/connect", status_code=status.HTTP_200_OK, summary="连接高驰账号")
async def connect_coros(current_user: User = Depends(get_current_user)) -> dict:
    try:
        url = coros_oauth_service.build_authorize_url(current_user.id)
    except coros_oauth_service.CorosAuthError as exc:
        raise _to_http(exc) from exc
    return {
        "authorize_url": url,
        "detail": "在浏览器里打开这个地址，登录高驰并同意授权",
    }


'''高驰授权完成后跳回这里'''
@router.get("/callback", summary="高驰授权回调", include_in_schema=False)
async def coros_callback(
    code: str | None = Query(None),
    state: str | None = Query(None),
    error: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
) -> HTMLResponse:
    # 用户在高驰页面点了"拒绝"，高驰会把 error 带回来
    if error:
        return HTMLResponse(
            f"<h3>授权没有完成：{error}</h3><p>可以关掉这个页面，重新点一次「连接高驰」。</p>",
            status_code=400,
        )
    if not code or not state:
        return HTMLResponse("<h3>缺少参数，授权失败</h3>", status_code=400)

    try:
        user_id, token_data = await coros_oauth_service.exchange_code(code, state)
        await coros_oauth_service.save_account(db, user_id, token_data)
    except coros_oauth_service.CorosAuthError as exc:
        return HTMLResponse(f"<h3>{exc.detail}</h3>", status_code=exc.status_code)

    return HTMLResponse(
        "<h3>✅ 已成功连接高驰账号</h3>"
        "<p>现在可以关掉这个页面，回到应用里点「同步数据」了。</p>"
    )


'''查看/解除绑定'''
@router.get("/connection", summary="查看高驰绑定状态")
async def get_connection(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    account = await coros_oauth_service.get_account(db, current_user.id)
    if account is None:
        return {"connected": False}
    return {
        "connected": True,
        "coros_user_id": account.coros_user_id,
        "scope": account.scope,
        "expires_at": account.expires_at,
        "updatetime": account.updatetime,
    }


'''解除高驰绑定'''
@router.delete("/connection", summary="解除高驰绑定")
async def disconnect_coros(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    account = await coros_oauth_service.get_account(db, current_user.id)
    if account is not None:
        await db.delete(account)
        await db.commit()
    return {"code": 200, "detail": "已解除高驰绑定"}


'''将高驰的活动拉下来存进本地库'''
@router.post("/sync", response_model=SyncResultOut, status_code=status.HTTP_200_OK, summary="同步高驰活动数据")
async def sync_activities(
    days: int = Query(30, ge=1, le=365, description="回溯多少天（含今天）"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SyncResultOut:
    # 1. 先拿到有效的 token（过期了会自动用 refresh_token 续）
    try:
        token = await coros_oauth_service.get_valid_access_token(db, current_user.id)
    except coros_oauth_service.CorosAuthError as exc:
        raise _to_http(exc) from exc

    end = date.today()
    start = end - timedelta(days=days - 1)

    # 2. 一段一段地拉：高驰一次最多查 30 天，所以按 30 天切窗口
    items: list[dict] = []
    seen: set[str] = set()
    cursor = start
    try:
        while cursor <= end:
            window_end = min(cursor + timedelta(days=29), end)
            chunk = await coros_service.fetch_records(
                token, cursor.strftime("%Y%m%d"), window_end.strftime("%Y%m%d")
            )
            for item in chunk:
                # 窗口边界可能重叠（同一条活动出现在两天里），按 id 去重
                if item["activity_id"] not in seen:
                    seen.add(item["activity_id"])
                    items.append(item)
            cursor = window_end + timedelta(days=1)
    except coros_service.CorosError as exc:
        raise _to_http(exc) from exc

    # 3. 入库（同一条活动第二次同步走更新，不会重复）
    created, updated = await activity_service.upsert_activities(
        db, current_user.id, items
    )
    return SyncResultOut(
        fetched=len(items),
        created=created,
        updated=updated,
        start_day=start.strftime("%Y%m%d"),
        end_day=end.strftime("%Y%m%d"),
    )


'''把列表数据补成精细数据,获取分段数据和解析fit数据'''
@router.post("/enrich", response_model=EnrichResultOut, status_code=status.HTTP_200_OK, summary="补精细数据（详情 + 每公里 + 秒级 + 特征）")
async def enrich_activities(
    limit: int = Query(10, ge=1, le=50, description="这次最多补几条（越多越慢）"),
    force: bool = Query(False, description="true = 连补过的也重算一遍"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EnrichResultOut:
    try:
        token = await coros_oauth_service.get_valid_access_token(db, current_user.id)
    except coros_oauth_service.CorosAuthError as exc:
        raise _to_http(exc) from exc

    rows = await activity_service.list_activities_for_enrich(
        db, current_user.id, limit=limit, force=force
    )

    succeeded = 0
    failed = 0
    errors: list[str] = []
    for activity in rows:
        # 先把这条的高驰id抄出来，不然db.rollback()后session里的对象就过期了，再去读 activity.coros_activity_id会报错
        label = activity.coros_activity_id
        try:
            # 拉详情、拉分段、下载fit、算特征
            await enrich_service.enrich_activity(db, activity, token)
            succeeded += 1
        except coros_service.CorosError as exc:
            failed += 1
            await db.rollback()
            if len(errors) < 5:
                errors.append(f"{label}: {exc.detail}")
        except Exception as exc:
            failed += 1
            await db.rollback()
            if len(errors) < 5:
                errors.append(f"{label}: {exc}")

    # 再数一遍没补完的
    remaining = await activity_service.count_activities_for_enrich(
        db, current_user.id, force=force
    )
    return EnrichResultOut(
        processed=len(rows),
        succeeded=succeeded,
        failed=failed,
        remaining=remaining,
        errors=errors,
    )


'''同步每天身体状态,睡眠、HRV、负荷、恢复'''
@router.post(
    "/sync-health",
    response_model=HealthSyncResultOut,
    status_code=status.HTTP_200_OK,
    summary="同步健康数据（睡眠、HRV、负荷、恢复）",
)
async def sync_health(
    days: int = Query(30, ge=1, le=90, description="回溯多少天（含今天）"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HealthSyncResultOut:
    try:
        result = await health_service.sync_health(db, current_user.id, days=days)
    except coros_oauth_service.CorosAuthError as exc:
        raise _to_http(exc) from exc
    except coros_service.CorosError as exc:
        raise _to_http(exc) from exc
    return HealthSyncResultOut(**result)


'''看已同步的健康数据（只读本地库，前端画趋势图用）'''
@router.get(
    "/daily-metrics",
    response_model=list[DailyMetricOut],
    status_code=status.HTTP_200_OK,
    summary="每日身体状态列表",
)
async def get_daily_metrics(
    days: int = Query(30, ge=1, le=365, description="最近多少天"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DailyMetricOut]:
    rows = await health_service.list_daily_metrics(db, current_user.id, days=days)
    return [DailyMetricOut.model_validate(row) for row in rows]


'''一条活动的详情：活动本身 + 每公里分段（只读本地库）'''
@router.get(
    "/activities/{activity_id}",
    response_model=ActivityDetailOut,
    status_code=status.HTTP_200_OK,
    summary="活动详情 + 每公里分段",
)
async def get_activity_detail(
    activity_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ActivityDetailOut:
    activity = await activity_service.get_activity(db, current_user.id, activity_id)
    if activity is None:
        raise HTTPException(status_code=404, detail="找不到这条活动，或者它不属于你")
    laps = await activity_service.list_laps(db, activity_id)
    return ActivityDetailOut(
        activity=ActivityOut.model_validate(activity),
        laps=[LapOut.model_validate(lap) for lap in laps],
    )


'''秒级曲线，留着不知道用不用的上'''
@router.get(
    "/activities/{activity_id}/stream",
    response_model=StreamOut,
    status_code=status.HTTP_200_OK,
    summary="活动的秒级曲线",
)
async def get_activity_stream(
    activity_id: int,
    bins: int = Query(60, ge=5, le=600, description="每多少秒合成一个点"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamOut:
    # 先确认这条活动是他的，不然等于把别人的数据给出去
    activity = await activity_service.get_activity(db, current_user.id, activity_id)
    if activity is None:
        raise HTTPException(status_code=404, detail="找不到这条活动，或者它不属于你")

    stream = await activity_service.get_stream(db, activity_id)
    if stream is None:
        # 没补过精细数据时返回空曲线，让前端好处理，而不是直接 404
        return StreamOut(bin_seconds=bins)

    series = feature_service.decode_stream(
        stream.data, stream.channels, stream.point_count
    )
    curve = feature_service.binned_curve(series, bin_seconds=bins)
    return StreamOut(**curve)


'''一条活动的GPS，写了不知道用不用的上'''
@router.get(
    "/activities/{activity_id}/route",
    response_model=RouteOut,
    status_code=status.HTTP_200_OK,
    summary="活动的GPS轨迹",
)
async def get_activity_route(
    activity_id: int,
    max_points: int = Query(500, ge=10, le=2000, description="最多返回多少个点"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RouteOut:
    activity = await activity_service.get_activity(db, current_user.id, activity_id)
    if activity is None:
        raise HTTPException(status_code=404, detail="找不到这条活动，或者它不属于你")

    stream = await activity_service.get_stream(db, activity_id)
    if stream is None:
        # 跟曲线接口保持一致：没补过就返回空轨迹，前端不用特殊判断
        return RouteOut()

    series = feature_service.decode_stream(
        stream.data, stream.channels, stream.point_count
    )
    route = feature_service.route_points(series, max_points=max_points)
    return RouteOut(**route)


'''查看已同步的活动列表'''
@router.get(
    "/activities",
    response_model=ActivityPageOut,
    status_code=status.HTTP_200_OK,
    summary="活动列表",
)
async def get_activities(
    limit: int = Query(20, ge=1, le=100, description="每页多少条"),
    offset: int = Query(0, ge=0, description="跳过多少条"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ActivityPageOut:
    items = await activity_service.list_activities(
        db, current_user.id, limit=limit, offset=offset
    )
    total = await activity_service.count_activities(db, current_user.id)
    return ActivityPageOut(
        total=total,
        items=[ActivityOut.model_validate(item) for item in items],
    )
