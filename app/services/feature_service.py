"""
把 FIT 原件变成"秒级数据"，再算出那 11 个派生特征。
"""
from __future__ import annotations

import gzip
import io
import logging
import math
import statistics
import struct
import warnings
from array import array
from typing import Any

import fitdecode

logger = logging.getLogger(__name__)

# 秒级流的通道定义：(通道名, array 类型码, 存的时候乘几)
#   H = 2 字节无符号，B = 1 字节无符号，I = 4 字节无符号，h = 2 字节有符号，i = 4 字节有符号
# 类型要选得刚好够用，不然一年 500 次跑步会白占很多空间。
CHANNELS: list[tuple[str, str, float]] = [
    ("t", "H", 1),  # 相对开始的秒数（uint16 够 18 小时）
    ("hr", "B", 1),  # 心率 bpm
    ("cad", "B", 1),  # 步频 spm（已 ×2）
    ("speed", "H", 100),  # 米/秒 → 厘米/秒
    ("dist", "I", 100),  # 米 → 厘米
    ("alt", "h", 10),  # 米 → 0.1 米
    ("lat", "i", 1e7),  # 度 → 1e-7 度（约 1 厘米，够用）
    ("lon", "i", 1e7),
    ("power", "H", 1),  # 瓦
    ("stance", "H", 1),  # 触地时间 毫秒
    ("vo", "B", 1),  # 垂直振幅 毫米
    ("sl", "H", 1),  # 步长 毫米
]

# 各类型的取值范围，超了要夹住，不然 array 直接抛 OverflowError
_LIMITS = {
    "H": (0, 65535),
    "B": (0, 255),
    "I": (0, 4294967295),
    "h": (-32768, 32767),
    "i": (-2147483648, 2147483647),
}


'''取 FIT 里的一个字段，没有就返回 None（不要让它抛异常）'''
def _fit_value(frame: fitdecode.FitDataMessage, name: str) -> Any:
    try:
        if not frame.has_field(name):
            return None
        return frame.get_value(name, fallback=None)
    except (KeyError, ValueError, AttributeError):
        return None


'''把 FIT 字节流解析成"按通道分列"的 dict'''
def decode_fit(data: bytes) -> dict[str, list[float]]:
    series: dict[str, list[float]] = {name: [] for name, _, _ in CHANNELS}
    first_ts: int | None = None

    # 高驰的 FIT 里个别"定义消息"写得不太规范（uint32 只占 1 字节），fitdecode 会喊一句
    # UserWarning: invalid field size ... 但数据照样读得出来。这只是格式瑕疵、不是数据坏了，
    # 所以把这个特定告警压掉，免得每次点"补齐精细数据"控制台都刷一堆黄字。
    warnings.filterwarnings("ignore", message="invalid field size", category=UserWarning)

    with fitdecode.FitReader(io.BytesIO(data)) as fit:
        for frame in fit:
            if not isinstance(frame, fitdecode.FitDataMessage):
                continue
            if frame.name != "record":
                continue

            ts = _fit_value(frame, "timestamp")
            if ts is None:
                continue
            if first_ts is None:
                first_ts = int(ts.timestamp()) if hasattr(ts, "timestamp") else int(ts)
            now = int(ts.timestamp()) if hasattr(ts, "timestamp") else int(ts)

            series["t"].append(now - first_ts)

            hr = _fit_value(frame, "heart_rate")
            series["hr"].append(float(hr) if hr is not None else 0.0)

            cad = _fit_value(frame, "cadence")
            if cad is None:
                cad = _fit_value(frame, "fractional_cadence")
            # ×2：FIT 存的是单脚，界面上是双脚
            series["cad"].append(float(cad) * 2 if cad is not None else 0.0)

            speed = _fit_value(frame, "enhanced_speed")
            if speed is None:
                speed = _fit_value(frame, "speed")
            series["speed"].append(float(speed) if speed is not None else 0.0)

            dist = _fit_value(frame, "distance")
            series["dist"].append(float(dist) if dist is not None else 0.0)

            alt = _fit_value(frame, "enhanced_altitude")
            if alt is None:
                alt = _fit_value(frame, "altitude")
            series["alt"].append(float(alt) if alt is not None else 0.0)

            lat = _fit_value(frame, "position_lat")
            lon = _fit_value(frame, "position_long")
            series["lat"].append(_semicircle_to_deg(lat) if lat is not None else 0.0)
            series["lon"].append(_semicircle_to_deg(lon) if lon is not None else 0.0)

            power = _fit_value(frame, "power")
            series["power"].append(float(power) if power is not None else 0.0)

            stance = _fit_value(frame, "stance_time")
            series["stance"].append(float(stance) if stance is not None else 0.0)

            vo = _fit_value(frame, "vertical_oscillation")
            series["vo"].append(float(vo) if vo is not None else 0.0)

            sl = _fit_value(frame, "step_length")
            series["sl"].append(float(sl) if sl is not None else 0.0)

    return series


'''FIT 的经纬度单位"半圆"转成度数'''
def _semicircle_to_deg(value: Any) -> float:
    return float(value) * (180.0 / 2147483648.0)


'''把"按通道分列"的 dict 压成一块二进制（格式见 docs/DATA_DESIGN.md 4.1）'''
def encode_stream(series: dict[str, list[float]]) -> tuple[bytes, str, int]:
    point_count = len(series.get("t") or [])
    # 只保留真有数据的通道：全 0 的通道（比如没功率计）不存，省空间
    used = [
        (name, code, scale)
        for name, code, scale in CHANNELS
        if any(v for v in series.get(name) or [])
    ]
    payload = b""
    for name, code, scale in used:
        low, high = _LIMITS[code]
        values = series.get(name) or []
        converted = array(code)
        for raw in values[:point_count]:
            v = int(round(float(raw) * scale))
            converted.append(min(max(v, low), high)) if v else converted.append(0)
        # 字节序统一成小端，换机器读才不会乱（array 默认跟本机一致，x86 就是小端）
        if array("H", [1]).tobytes() != b"\x01\x00":
            converted.byteswap()
        payload += converted.tobytes()

    header = struct.pack("<BBHI", 1, len(used), 0, point_count)
    blob = gzip.compress(header + payload, compresslevel=6)
    channels = ",".join(name for name, _, _ in used)
    return blob, channels, point_count


'''把 encode_stream 存下来的二进制还原成"按通道分列"的 dict'''
def decode_stream(blob: bytes, channels: str, point_count: int) -> dict[str, list[float]]:
    raw = gzip.decompress(blob)
    version, channel_count, _, count = struct.unpack("<BBHI", raw[:8])
    if version != 1:
        raise ValueError(f"不认识的流格式版本：{version}")
    if count != point_count:
        logger.warning("流点数对不上：头里 %d，列里 %d", count, point_count)

    names = [c for c in channels.split(",") if c]
    scales = {name: scale for name, _, scale in CHANNELS}
    codes = {name: code for name, code, _ in CHANNELS}

    series: dict[str, list[float]] = {}
    offset = 8
    for name in names[:channel_count]:
        code = codes.get(name)
        if code is None:
            logger.warning("流里出现不认识的通道 %s，跳过", name)
            break
        item_size = struct.calcsize(code)
        chunk = raw[offset : offset + item_size * count]
        offset += len(chunk)
        values = array(code)
        values.frombytes(chunk)
        if array("H", [1]).tobytes() != b"\x01\x00":
            values.byteswap()
        scale = scales[name]
        series[name] = [v / scale if scale else float(v) for v in values]
    return series


'''把秒级流按时间切成前后两半，返回 (前半, 后半) 两个下标'''
def _half_split(times: list[float]) -> int:
    if not times:
        return 0
    mid = times[0] + (times[-1] - times[0]) / 2
    for index, value in enumerate(times):
        if value >= mid:
            return index
    return len(times) // 2


'''算"平均"时自动跳过 0（0 是我们用来表示缺失的）'''
def _mean(values: list[float]) -> float | None:
    kept = [v for v in values if v]
    return sum(kept) / len(kept) if kept else None


def _pct_change(first: float | None, second: float | None) -> float | None:
    if not first or second is None:
        return None
    return round((second - first) / first * 100, 2)


'''算 11 个派生特征（acwr 在 daily_metrics 那边算，不在这里）'''
def compute_features(
    activity: Any,
    laps: list[dict[str, Any]],
    stream: dict[str, list[float]] | None,
    profile: Any = None,
) -> dict[str, Any]:
    features: dict[str, Any] = {}

    avg_hr = activity.avg_hr
    duration = activity.moving_duration_seconds or activity.duration_seconds or 0
    distance = activity.distance_meters or 0.0

    # ---------- 3.5 心率强度 ----------
    # 分母优先用用户资料里的最大心率（更稳），没有再退回这次跑步的最大心率
    max_hr = getattr(profile, "max_hr", None) or activity.max_hr
    if avg_hr and max_hr:
        features["intensity_hr_pct"] = round(avg_hr / max_hr * 100, 1)

    # ---------- 3.6 配速强度 ----------
    threshold_pace = getattr(profile, "threshold_pace_s", None)
    avg_pace = activity.avg_pace_s
    if threshold_pace and avg_pace:
        features["intensity_pace_pct"] = round(threshold_pace / avg_pace * 100, 1)

    # ---------- 3.8 效率因子 ----------
    if distance and duration and avg_hr:
        features["efficiency_factor"] = round(distance / duration * 60 / avg_hr, 3)

    # ---------- 3.7 训练冲量 TRIMP ----------
    resting_hr = getattr(profile, "resting_hr", None)
    if avg_hr and max_hr and resting_hr and duration and max_hr > resting_hr:
        reserve = (avg_hr - resting_hr) / (max_hr - resting_hr)
        gender = (getattr(profile, "gender", None) or "").lower()
        # Banister 公式：男 0.64 / 1.92，女 0.86 / 1.67
        k, exponent = (0.86, 1.67) if gender == "female" else (0.64, 1.92)
        features["trimp"] = round(
            duration / 60 * reserve * k * math.exp(exponent * reserve), 1
        )

    # ---------- 3.11 预估恢复时间 ----------
    if features.get("trimp"):
        features["recovery_hours"] = round(
            min(max(features["trimp"] * 0.15, 8.0), 72.0), 1
        )

    # ---------- 分段类：只用"完整公里"（最后一圈经常只有几百米，会拉偏统计）----------
    full_laps = [
        lap
        for lap in laps
        if lap.get("group_type") == 0 and (lap.get("distance_m") or 0) >= 990
    ]
    paces = [lap["avg_pace_s"] for lap in full_laps if lap.get("avg_pace_s")]
    cadences = [lap["avg_cadence"] for lap in full_laps if lap.get("avg_cadence")]

    # ---------- 3.2 配速变异系数 ----------
    if len(paces) >= 3:
        mean_pace = statistics.fmean(paces)
        if mean_pace:
            features["pace_cv_pct"] = round(
                statistics.pstdev(paces) / mean_pace * 100, 2
            )

    # ---------- 3.9 分段极差 ----------
    if len(paces) >= 3:
        features["split_range_s"] = round(max(paces) - min(paces), 1)

    # ---------- 3.3 后程掉速 ----------
    if len(paces) >= 4:
        half = math.ceil(len(paces) / 2)
        first = statistics.fmean(paces[:half])
        second = statistics.fmean(paces[-half:])
        features["pace_fade_pct"] = _pct_change(first, second)

    # ---------- 3.4 步频衰减 ----------
    if len(cadences) >= 4:
        half = math.ceil(len(cadences) / 2)
        first = statistics.fmean(cadences[:half])
        second = statistics.fmean(cadences[-half:])
        features["cadence_fade_pct"] = _pct_change(first, second)

    # ---------- 秒级流相关的两个 ----------
    if stream and len(stream.get("t") or []) > 10:
        times = stream["t"]
        split = _half_split(times)

        # 3.1 心率漂移：用"经过的距离"对齐前后半程，比较 速度/心率 的变化
        dist = stream.get("dist") or []
        hrs = stream.get("hr") or []
        if duration >= 1200 and avg_hr and avg_hr >= 100 and dist and hrs:
            ef_front = _efficiency(dist[:split], times[:split], hrs[:split])
            ef_back = _efficiency(dist[split:], times[split:], hrs[split:])
            if ef_front and ef_back:
                features["hr_drift_pct"] = round(
                    (ef_front - ef_back) / ef_front * 100, 2
                )

        # 3.10 触地时间衰减：后半段触地时间变长 = 落地变重
        stances = stream.get("stance") or []
        if stances and any(stances):
            front = _mean(stances[:split])
            back = _mean(stances[split:])
            features["stance_time_fade_pct"] = _pct_change(front, back)

    return features


'''算半程的效率因子（米/秒 ÷ 心率）'''
def _efficiency(
    dist: list[float], times: list[float], hrs: list[float]
) -> float | None:
    if len(dist) < 2 or len(times) < 2:
        return None
    moved = dist[-1] - dist[0]
    seconds = times[-1] - times[0]
    hr = _mean(hrs)
    if moved <= 0 or seconds <= 0 or not hr:
        return None
    return (moved / seconds) / hr


'''
把秒级流降采样成"每 bin_seconds 秒一个点"，给 AI 看曲线用。

为什么必须降采样：一条 18 分钟跑步有 1100 个点，原样塞给 AI 又贵又没用
（模型看 1100 个数字会失焦）。平均成 60 秒一格，18 分钟就只剩 18 个点，
趋势一点没丢。跑得越久格子越粗，保证曲线最多 ~70 个点（30 公里那种
两三个小时的跑步会变成 3 分钟一格），否则光曲线就能把 token 预算吃光。
'''
def binned_curve(series: dict, bin_seconds: int = 60) -> dict:
    times = series.get("t") or []
    if not times:
        return {"bin_seconds": bin_seconds, "t": [], "pace_s": [], "hr": [], "cadence": []}

    total = int(times[-1])
    # 选"能让总格数不超过 70 的最细格子"
    for candidate in (60, 120, 180, 300):
        if total // candidate <= 70:
            bin_seconds = max(bin_seconds, candidate)
            break
    else:
        bin_seconds = max(bin_seconds, 300)

    hrs = series.get("hr") or []
    speeds = series.get("speed") or []
    cads = series.get("cad") or []

    buckets: dict[int, dict] = {}
    for i, second in enumerate(times):
        index = int(second) // bin_seconds
        bucket = buckets.setdefault(index, {"hr": [], "speed": [], "cad": []})
        if i < len(hrs) and hrs[i]:
            bucket["hr"].append(hrs[i])
        if i < len(speeds) and speeds[i]:
            bucket["speed"].append(speeds[i])
        if i < len(cads) and cads[i]:
            bucket["cad"].append(cads[i])

    t_out: list[int] = []
    pace_out: list[float | None] = []
    hr_out: list[int | None] = []
    cad_out: list[int | None] = []
    for index in sorted(buckets):
        bucket = buckets[index]
        t_out.append(index)
        # 配速 = 1000 ÷ 速度(米/秒)，速度是 0 就给 None，别给一个假的 0 配速
        avg_speed = sum(bucket["speed"]) / len(bucket["speed"]) if bucket["speed"] else 0
        pace_out.append(round(1000 / avg_speed, 1) if avg_speed else None)
        hr_out.append(round(sum(bucket["hr"]) / len(bucket["hr"])) if bucket["hr"] else None)
        cad_out.append(
            round(sum(bucket["cad"]) / len(bucket["cad"])) if bucket["cad"] else None
        )

    return {
        "bin_seconds": bin_seconds,
        "t": t_out,  # 第几格（乘 bin_seconds 就是秒）
        "pace_s": pace_out,
        "hr": hr_out,
        "cadence": cad_out,
    }


'''
把秒级流里的 GPS 抽成一条轨迹，给前端画地图用。

为什么不能像 binned_curve 那样取平均：地图要的是"点在哪"。
经纬度一平均，路线就被抹平了（绕操场跑几圈，平均下来可能只剩一个点，
地图上看着像没动过）。所以这里只做抽样——隔几个点取一个，
起点和终点一定保留，形状基本不变。
'''
def route_points(series: dict, max_points: int = 500) -> dict:
    lats = series.get("lat") or []
    lons = series.get("lon") or []
    times = series.get("t") or []
    dists = series.get("dist") or []  # 单位：米

    raw: list[dict] = []
    for i, (lat, lon) in enumerate(zip(lats, lons)):
        # 值为 0 表示这一秒没抓到 GPS：跑步机、隧道、刚开始搜星。
        # 留着会把地图缩到"整个地球"，因为 (0,0) 在非洲西边的海里。
        if not lat or not lon:
            continue
        raw.append(
            {
                "t": int(times[i]) if i < len(times) else i,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "distance_m": round(dists[i], 1) if i < len(dists) else None,
            }
        )

    total = len(raw)
    if total <= max_points:
        sampled = raw
    else:
        # 等间隔取样。用小数步长，不能整除也不会越界。
        # 先取 max_points - 1 个，最后一点单独补上（否则轨迹断在半路，
        # 而且补完正好是 max_points 个，不会多出一点）。
        step = total / max_points
        indexes = {int(i * step) for i in range(max_points - 1)}
        indexes.add(total - 1)
        sampled = [raw[i] for i in sorted(indexes)]
    return {"point_count": total, "sampled": len(sampled), "points": sampled}
