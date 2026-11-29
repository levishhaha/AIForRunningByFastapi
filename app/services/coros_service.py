"""
跟高驰的官方 MCP 服务通信。
"""
from __future__ import annotations

import json
import logging
import re
from contextlib import asynccontextmanager
from typing import Any

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.core.config import settings

logger = logging.getLogger(__name__)


'''高驰数据相关的错误，交给接口层转成HTTP错误'''
class CorosError(Exception):
    def __init__(self, detail: str, status_code: int = 502):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


'''开一个MCP会话'''
@asynccontextmanager
async def mcp_session(access_token: str):
    headers = {"Authorization": f"Bearer {access_token}"}
    async with httpx2.AsyncClient(
        headers=headers, timeout=settings.coros_timeout
    ) as http_client:
        async with streamable_http_client(
            settings.coros_mcp_url, http_client=http_client
        ) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()  # 握手：确认协议版本、拿服务端能力
                yield session


'''列出高驰MCP提供的所有工具'''
async def list_tools(access_token: str) -> list[Any]:
    try:
        async with mcp_session(access_token) as session:
            result = await session.list_tools()
    except Exception as exc:
        logger.exception("连接高驰MCP失败")
        raise CorosError(f"连接高驰失败：{exc}") from exc
    return list(result.tools)


'''调用一个工具，返回它吐出来的JSON'''
async def call_tool(
    access_token: str, tool_name: str, arguments: dict[str, Any]
) -> Any:
    try:
        async with mcp_session(access_token) as session:
            result = await session.call_tool(tool_name, arguments)
    except CorosError:
        raise
    except Exception as exc:
        logger.exception("调用高驰工具失败: %s", tool_name)
        raise CorosError(f"调用高驰工具 {tool_name} 失败：{exc}") from exc

    if getattr(result, "is_error", False) or getattr(result, "isError", False):
        text = "".join(getattr(item, "text", "") for item in result.content)
        raise CorosError(f"高驰返回错误：{text[:200]}")

    # mcp 2.x 叫 structured_content，1.x 叫 structuredContent，两个都兼容一下
    structured = getattr(result, "structured_content", None) or getattr(
        result, "structuredContent", None
    )
    if structured is not None:
        return structured

    text = "".join(getattr(item, "text", "") for item in result.content)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # 官方的这几个查询工具返回的是"给人看的排版文本"，不是 JSON。
        # 别报错，原样交给上层去解析。
        return text


'''把 "27:02" 或 "2:53:54" 这种时长转成秒'''
def _duration_to_seconds(value: str) -> int:
    parts = [int(p) for p in value.split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return 0


'''从 querySportRecords 的排版文本里，把每条活动抠成一个 dict'''
def parse_sport_records(text: str) -> list[dict[str, Any]]:
    """官方 MCP 返回的是长这样的一段文字（不是 JSON）：

        1. Outdoor Run — 2026-11-15
           Location: 湘潭市
           Time Window: startTimestamp=1794738979 | endTimestamp=1794740600
           Duration: 27:02 | Distance: 6.01 km
           Average Pace: 4:30 /km | Avg HR: 184 bpm | Calories: 437 kcal
           LabelId: 481772015433319004 | SportType: 100

    所以只能按标签一行行抠。好处是格式很规整；坏处是高驰哪天改文案就得跟着改，
    所以每项都写成"匹配不到就跳过"，别让它整体崩掉。
    """
    if not isinstance(text, str):
        return []

    # 每条记录都以 "\n数字. " 开头，按这个切开
    blocks = re.split(r"(?m)^\d+\.\s+", text)[1:]
    items: list[dict[str, Any]] = []

    for block in blocks:
        first_line = block.split("\n", 1)[0].strip()
        title_match = re.match(r"(.+?)\s+—\s+(\d{4}-\d{2}-\d{2})", first_line)
        if not title_match:
            continue
        sport_name = title_match.group(1).strip()

        def grab(pattern: str) -> re.Match[str] | None:
            return re.search(pattern, block)

        label = grab(r"LabelId:\s*(\d+)")
        sport = grab(r"SportType:\s*(\d+)")
        if not label:
            continue  # 没有 id 没法去重，这条不要

        window = grab(r"startTimestamp=(\d+)\s*\|\s*endTimestamp=(\d+)")
        duration = grab(r"Duration:\s*([\d:]+)")
        distance = grab(r"Distance:\s*([\d.]+)\s*km")
        hr = grab(r"Avg HR:\s*(\d+)\s*bpm")
        calories = grab(r"Calories:\s*(\d+)\s*kcal")
        location = grab(r"Location:\s*(.+)")

        items.append(
            {
                "activity_id": label.group(1),
                "sport_type": int(sport.group(1)) if sport else None,
                "sport_name": sport_name,
                "name": f"{location.group(1).strip()} {sport_name}"
                if location
                else sport_name,
                "start_time": window.group(1) if window else None,
                "end_time": window.group(2) if window else None,
                "duration_seconds": _duration_to_seconds(duration.group(1))
                if duration
                else 0,
                "distance_meters": round(float(distance.group(1)) * 1000, 1)
                if distance
                else 0.0,
                "avg_hr": int(hr.group(1)) if hr else None,
                "calories": int(calories.group(1)) if calories else None,
                "raw_json": first_line + "\n" + block.strip(),
            }
        )
    return items


'''按日期窗口拉活动（高驰要求 yyyyMMdd，窗口别超过 30 天）'''
async def fetch_records(
    access_token: str, start_day: str, end_day: str, limit: int = 100
) -> list[dict[str, Any]]:
    data = await call_tool(
        access_token,
        "querySportRecords",
        {"startDate": start_day, "endDate": end_day, "limit": limit},
    )
    if isinstance(data, dict):
        text = json.dumps(data, ensure_ascii=False)
    else:
        text = str(data)

    items = parse_sport_records(text)
    if len(items) >= limit:
        # 拉满了说明可能还有更多，这个窗口的数据不完整
        logger.warning("窗口 %s-%s 拉满 %d 条，可能被截断", start_day, end_day, limit)
    return items


'''把 "4:34" 这种配速转成秒（每公里）'''
def _pace_to_seconds(value: str) -> float:
    parts = [float(p) for p in value.split(":")]
    if len(parts) == 2:
        return round(parts[0] * 60 + parts[1], 1)
    if len(parts) == 3:
        return round(parts[0] * 3600 + parts[1] * 60 + parts[2], 1)
    return 0.0


'''解析 getActivityDetail 的排版文本 -> 汇总字段'''
def parse_activity_detail(text: str) -> dict[str, Any]:
    """这段文本长这样（英文标签，格式很稳定）：

        Workout Time: 18:20
        Distance: 4.02 km
        Average Pace: 4:34 /km
        Average Heart Rate: 167 bpm
        Average Cadence: 183 spm
        Average Stride Length: 1.20 m
        Elevation Gain / Loss: 8 m / 8 m
        Aerobic TE: 2.3

    和 parse_sport_records 一样，匹配不到就给 None，绝不填 0。
    """
    if not isinstance(text, str):
        return {}

    def find(pattern: str) -> re.Match[str] | None:
        return re.search(pattern, text)

    result: dict[str, Any] = {}

    m = find(r"Workout Time:\s*([\d:]+)")
    if m:
        result["moving_duration_seconds"] = _duration_to_seconds(m.group(1))
    m = find(r"^Distance:\s*([\d.]+)\s*km")
    if m:
        result["distance_meters"] = round(float(m.group(1)) * 1000, 1)
    m = find(r"Average Pace:\s*([\d:]+)")
    if m:
        result["avg_pace_s"] = _pace_to_seconds(m.group(1))
    m = find(r"Moving Average Pace:\s*([\d:]+)")
    if m:
        result["moving_pace_s"] = _pace_to_seconds(m.group(1))
    m = find(r"Adjusted Pace:\s*([\d:]+)")
    if m:
        result["adjusted_pace_s"] = _pace_to_seconds(m.group(1))
    m = find(r"Best Kilometer:\s*([\d:]+)")
    if m:
        result["best_km_pace_s"] = _pace_to_seconds(m.group(1))
    m = find(r"Average Heart Rate:\s*(\d+)")
    if m:
        result["avg_hr"] = int(m.group(1))
    m = find(r"Average Cadence:\s*(\d+)")
    if m:
        result["avg_cadence"] = int(m.group(1))
    m = find(r"Average Stride Length:\s*([\d.]+)\s*m")
    if m:
        result["avg_stride_length_m"] = float(m.group(1))
    m = find(r"Average Power:\s*(\d+)\s*W")
    if m:
        result["avg_power"] = int(m.group(1))
    m = find(r"Elevation Gain / Loss:\s*(\d+)\s*m\s*/\s*(\d+)\s*m")
    if m:
        result["elevation_gain"] = int(m.group(1))
        result["elevation_loss"] = int(m.group(2))
    m = find(r"Calories:\s*(\d+)")
    if m:
        result["calories"] = int(m.group(1))
    m = find(r"Training Load:\s*(\d+)")
    if m:
        result["training_load"] = int(m.group(1))
    m = find(r"Aerobic TE:\s*([\d.]+)")
    if m:
        result["aerobic_te"] = float(m.group(1))
    m = find(r"Anaerobic TE:\s*([\d.]+)")
    if m:
        result["anaerobic_te"] = float(m.group(1))
    m = find(r"Training Focus:\s*(.+)")
    if m:
        result["training_focus"] = m.group(1).strip()
    m = find(r"Performance:\s*(.+)")
    if m:
        result["performance"] = m.group(1).strip()
    return result


'''解析 queryActivityLapData 的结构化 JSON -> 每公里一行'''
def parse_laps(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except json.JSONDecodeError as exc:
            raise CorosError(f"分段数据不是合法 JSON：{data[:120]}") from exc
    if not isinstance(data, dict):
        return []

    rows: list[dict[str, Any]] = []
    # 高驰有时候会给好几组分段（每公里自动圈、手动分段、整条汇总……），它们的 lapIndex
    # 各自从 1 开始，如果全都塞进表里就会撞 (activity_id, group_type, lap_index) 唯一约束。
    # 所以：只留"每公里自动圈"和"整条汇总"两种，同一种只取第一组，同一个圈号只留一次。
    groups = [g for g in (data.get("lapGroups") or []) if g.get("laps")]
    # 整条汇总的特征：只有一圈，而且这一圈的距离是所有圈里最大的（≈总距离）。
    max_cm = max(
        (float(lp.get("distance") or 0) for g in groups for lp in g["laps"]), default=0.0
    )

    seen_types: set[int] = set()
    seen_laps: set[tuple[int, int]] = set()

    for group in groups:
        raw_type = group.get("type")
        laps_in_group = group["laps"]
        if raw_type == 2:  # 高驰用 type=2 表示"每公里自动圈"
            group_type = 0
        elif len(laps_in_group) == 1 and float(laps_in_group[0].get("distance") or 0) >= max_cm - 0.5:
            group_type = -1  # 整条汇总（有的活动它的 type 不是 -1，所以按"只有一圈且最长"来认）
        else:
            continue  # 手动分段之类的暂时不用

        if group_type in seen_types:
            continue
        seen_types.add(group_type)
        fast_set = set(group.get("fastLapIndexList") or [])

        for lap in laps_in_group:
            lap_index = int(lap.get("lapIndex") or 0)
            if (group_type, lap_index) in seen_laps:
                continue
            seen_laps.add((group_type, lap_index))
            distance_cm = float(lap.get("distance") or 0)
            duration = float(lap.get("time") or 0)
            distance_m = round(distance_cm / 100, 1)

            # 有的组不给 avgPace，用 时长/(距离/1000) 自己算，免得空着
            pace = lap.get("avgPace")
            if pace is None and duration > 0 and distance_m > 0:
                pace = round(duration * 1000 / distance_m, 1)

            rows.append(
                {
                    "group_type": group_type,
                    "lap_index": lap_index,
                    "distance_m": distance_m,
                    "duration_s": round(duration, 1),
                    "cumulative_s": lap.get("totalLength"),
                    "avg_pace_s": pace,
                    "adjusted_pace_s": lap.get("adjustedPace"),
                    "avg_hr": lap.get("avgHr"),
                    "max_hr": lap.get("maxHr"),
                    "avg_cadence": lap.get("avgCadence"),
                    "max_cadence": lap.get("maxCadence"),
                    "avg_stride_m": round(float(lap["avgStrideLength"]) / 100, 2)
                    if lap.get("avgStrideLength")
                    else None,
                    "ground_time_ms": lap.get("groundTime"),
                    "ground_balance": lap.get("groundBalance"),
                    "stride_height_mm": lap.get("strideHeight"),
                    "stride_ratio": lap.get("strideRatio"),
                    "form_power": lap.get("formPower"),
                    "leg_stiffness": lap.get("legStiffness"),
                    "elev_gain": lap.get("elevGain"),
                    "elev_loss": lap.get("totalDescent"),
                    "is_fastest": lap_index in fast_set,
                }
            )
    return rows


'''解析 FIT 下载地址（返回的是文本，不是 JSON）'''
def parse_fit_urls(text: Any) -> list[str]:
    if not isinstance(text, str):
        return []
    return re.findall(r"https?://\S+\.fit", text)


'''拉一次活动的详情（汇总字段）'''
async def fetch_activity_detail(
    access_token: str, label_id: str, sport_type: int | None
) -> dict[str, Any]:
    data = await call_tool(
        access_token,
        "getActivityDetail",
        {"labelId": label_id, "sportType": sport_type},
    )
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return parse_activity_detail(text)


'''拉一次活动的分段（每公里一行）'''
async def fetch_laps(
    access_token: str, label_id: str, sport_type: int | None
) -> list[dict[str, Any]]:
    data = await call_tool(
        access_token,
        "queryActivityLapData",
        {"labelId": label_id, "sportType": sport_type},
    )
    return parse_laps(data)


'''拉一次活动的 FIT 下载地址'''
async def fetch_fit_urls(
    access_token: str, label_id: str, sport_type: int | None
) -> list[str]:
    data = await call_tool(
        access_token,
        "queryActivityFitFileDownloadUrls",
        {"labelId": label_id, "sportType": sport_type},
    )
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return parse_fit_urls(text)


'''下载 FIT 原件（这个地址是公开直链，不用带 token）'''
async def download_fit(url: str) -> bytes:
    try:
        async with httpx2.AsyncClient(timeout=settings.coros_timeout) as client:
            response = await client.get(url)
    except Exception as exc:
        logger.exception("下载 FIT 失败: %s", url)
        raise CorosError(f"下载 FIT 失败：{exc}") from exc
    if response.status_code != 200:
        raise CorosError(f"下载 FIT 失败：HTTP {response.status_code}")
    return response.content


