"""活动相关的请求 / 返回格式。

配速（pace）不在这里算 —— 前端拿 distance_meters 和 duration_seconds 自己算，
跟"年龄交给前端算"是一个思路：数据库只存原始事实。
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


'''返回给前端的单条活动'''
class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # 允许直接拿 ORM 对象塞进来

    id: int
    coros_activity_id: str
    name: str | None = None
    sport_type: int | None = None
    sport_name: str | None = None
    start_time: datetime
    end_time: datetime | None = None
    duration_seconds: int
    distance_meters: float
    avg_hr: int | None = None
    max_hr: int | None = None
    calories: int | None = None
    training_load: int | None = None
    avg_power: int | None = None
    normalized_power: int | None = None
    elevation_gain: int | None = None

    # ---- 下面这些是"补过详情"之后才有的，没补过就是 null ----
    moving_duration_seconds: int | None = None
    avg_pace_s: float | None = None
    moving_pace_s: float | None = None
    adjusted_pace_s: float | None = None
    best_km_pace_s: float | None = None
    elevation_loss_m: float | None = None
    avg_cadence: int | None = None
    avg_stride_length_m: float | None = None
    aerobic_te: float | None = None
    anaerobic_te: float | None = None
    training_focus: str | None = None
    performance: str | None = None

    # ---- 本地算出来的 11 个特征 ----
    hr_drift_pct: float | None = None
    pace_cv_pct: float | None = None
    pace_fade_pct: float | None = None
    cadence_fade_pct: float | None = None
    intensity_hr_pct: float | None = None
    intensity_pace_pct: float | None = None
    trimp: float | None = None
    efficiency_factor: float | None = None
    split_range_s: float | None = None
    stance_time_fade_pct: float | None = None
    recovery_hours: float | None = None

    # 0 = 还没补精细数据；1 = 补过了
    feature_version: int = 0


'''同步结果：让前端知道这次干了什么'''
class SyncResultOut(BaseModel):
    fetched: int  # 从高驰拉到几条
    created: int  # 新入库几条
    updated: int  # 已存在、更新了几条
    start_day: str  # 这次同步的时间范围，方便排查
    end_day: str


'''分页返回：total 给前端算"共几页"，items 是本页数据'''
class ActivityPageOut(BaseModel):
    total: int
    items: list[ActivityOut]


'''补精细数据的结果：让前端知道这次补了几条、还剩几条'''
class EnrichResultOut(BaseModel):
    processed: int  # 这次处理了几条
    succeeded: int  # 完全成功的
    failed: int  # 中途出错的（消息在 errors 里）
    remaining: int  # 还剩几条没补（前端可以拿它显示进度）
    errors: list[str] = []  # 出错原因，最多给前几条，别把整个响应撑爆


'''一圈（通常是一公里）的数据，单位都在 models/activity_lap.py 注释里'''
class LapOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    group_type: int = 0
    lap_index: int = 0
    distance_m: float | None = None
    # 高驰给的圈时长可能带小数（274.1），写 int 会让校验直接失败，所以用 float
    duration_s: float | None = None
    cumulative_s: float | None = None
    avg_pace_s: float | None = None
    adjusted_pace_s: float | None = None
    avg_hr: int | None = None
    max_hr: int | None = None
    avg_cadence: int | None = None
    max_cadence: int | None = None
    avg_stride_m: float | None = None
    ground_time_ms: int | None = None
    stride_height_mm: float | None = None
    elev_gain: float | None = None
    elev_loss: float | None = None
    is_fastest: bool = False


'''一条活动的详情：活动本身 + 每公里分段'''
class ActivityDetailOut(BaseModel):
    activity: ActivityOut
    laps: list[LapOut] = []


'''降采样后的曲线（bins 默认 60 秒一格）'''
class StreamOut(BaseModel):
    bin_seconds: int
    t: list[int] = []
    pace_s: list[float | None] = []
    hr: list[int | None] = []
    cadence: list[int | None] = []


'''轨迹上的一个点：第几秒、在哪、跑了多少米（给前端画地图上的点）'''
class RoutePointOut(BaseModel):
    t: int  # 相对开跑的秒数
    lat: float  # 纬度
    lon: float  # 经度
    distance_m: float | None = None  # 已经跑了多少米


'''一条活动的 GPS 轨迹（抽样过，不会把整条路线几万个点全发出去）'''
class RouteOut(BaseModel):
    point_count: int = 0  # 原始点数（每秒一个）
    sampled: int = 0  # 这次实际返回了几个点
    points: list[RoutePointOut] = []
