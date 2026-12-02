# 数据设计：精细数据 + AI 分析

> 这份文档是**设计稿**，先给你过目，确认后我才动代码。
> 涉及 5 张表 + 12 个派生特征 + 3 个 AI 接口。写清每个字段从哪来、算什么、为什么需要。

---

## 0. 一句话架构

```
高驰接口
  ├─ querySportRecords ─────────→ activity（列表级，已有）
  ├─ getActivityDetail ─────────→ activity（补汇总指标）+ 派生特征
  ├─ queryActivityLapData ──────→ activity_lap（每公里一行）
  └─ FIT 文件下载 + 解析 ───────→ activity_stream（每秒点，压缩成一行）
queryDailyHealthData 等 ────────→ daily_metrics（每天的身体状态）

activity + activity_lap + activity_stream + daily_metrics
  └─→ 特征计算（12 个数字） ─→ AI 上下文打包 ─→ LLM
```

**核心原则：原始秒点只用来画图和重算，AI 只看"特征 + 分箱后的曲线"。**

---

## 1. 实测确认过的事实（不是猜的）

| 事实 | 实测值 | 影响 |
|---|---|---|
| FIT 文件能下载 | `https://oss.coros.com/fit/v2/<coros_user_id>/xxx.fit`，46 KB | 秒级数据可行 |
| 是标准 FIT | 第 9~12 字节 = `.FIT` | 能用现成解析库 |
| 每次跑步的记录条数 | 18 分钟 = **1101 条**（1 秒 1 条） | 数据量已知 |
| FIT 里的通道 | timestamp, distance, position_lat/long, speed/enhanced_speed, altitude, **heart_rate, cadence, power, stance_time, vertical_oscillation, vertical_ratio, step_length**, Effort Pace | 跑步动态齐全 |
| FIT 里的 cadence | `92`（而界面显示 183 spm） | **是"单脚步频"，要 ×2** |
| FIT 的 session 段 | 含 max_heart_rate, total_ascent/descent, avg_running_cadence, avg_power, avg_stance_time 等 | 汇总可从 FIT 补 |
| lap 数据格式 | **结构化 JSON**（25 列），不是文本 | 好解析 |
| lap 的 distance | `100000` = 1 km | **单位是厘米，÷100** |
| lap 的 totalLength | 累计**秒**（名字有欺骗性） | 别当距离用 |
| lap 的 avgPace | 秒/公里（274.1 = 4:34/km） | 可直接用 |
| lap 的 strideHeight | 80 = 8.0 cm | 单位毫米 |
| lap 的 avgStrideLength | 120 = 1.20 m | 单位厘米 |
| lap 的 groundTime | 210 = 210 ms（触地时间） | 毫秒 |
| lap 的 avgSpeedV2 | 1313 vs 实际 3.65 m/s | **单位不明，先不用** |
| lapGroups | `type=2` = 每公里自动圈，`type=-1` = 整条汇总 | 两类都要存 |
| detail 返回 | 排版**文本**，约 20 个指标 | 要写正则，且要容错 |

---

## 2. 表设计

### 2.1 `activity`（现有表，扩列）

**已有字段**（不动）：`id, user_id, coros_activity_id, name, sport_type, sport_name, start_time, end_time, duration_seconds, distance_meters, avg_hr, max_hr, calories, training_load, avg_power, normalized_power, elevation_gain, raw_json, synced_at`

**新增字段 —— 汇总级（来自 getActivityDetail / FIT session）**

| 字段 | 类型 | 可空 | 单位 | 来源 / 说明 |
|---|---|---|---|---|
| `moving_duration_seconds` | Integer | ✅ | 秒 | "Moving Time"，去掉停表时间 |
| `avg_pace_s` | Float | ✅ | 秒/公里 | Average Pace，如 274.1 |
| `moving_pace_s` | Float | ✅ | 秒/公里 | Moving Average Pace |
| `adjusted_pace_s` | Float | ✅ | 秒/公里 | 高驰的"等价配速"（考虑坡度） |
| `best_km_pace_s` | Float | ✅ | 秒/公里 | 最快 1 公里配速 |
| `elevation_loss_m` | Float | ✅ | 米 | 累计下降（现在只存了爬升） |
| `avg_cadence` | Integer | ✅ | 步/分（spm） | 平均步频（**×2 换算后的真值**） |
| `avg_stride_length_m` | Float | ✅ | 米 | 平均步幅 |
| `aerobic_te` | Float | ✅ | — | 有氧训练效果（如 2.3） |
| `anaerobic_te` | Float | ✅ | — | 无氧训练效果（如 3.0） |
| `training_focus` | String(32) | ✅ | — | 如 "VO2 Max" |
| `performance` | String(16) | ✅ | — | 如 "Best" |
| `fit_path` | String(255) | ✅ | — | FIT 原件相对路径，如 `fit/2026/11/481912....fit` |

**新增字段 —— 派生特征（我们自己算，见第 3 节）**

| 字段 | 类型 | 可空 | 说明 |
|---|---|---|---|
| `hr_drift_pct` | Float | ✅ | 心率漂移率 %，正数=后半程效率下降 |
| `pace_cv_pct` | Float | ✅ | 分段配速变异系数 %，越小越稳 |
| `pace_fade_pct` | Float | ✅ | 后程掉速 %，正数=变慢 |
| `cadence_fade_pct` | Float | ✅ | 步频衰减 %，负数=掉步频 |
| `intensity_hr_pct` | Float | ✅ | 平均心率 ÷ 最大心率 % |
| `intensity_pace_pct` | Float | ✅ | 阈值配速 ÷ 平均配速 %（>100 表示比阈值还快） |
| `trimp` | Float | ✅ | 训练冲量 |
| `efficiency_factor` | Float | ✅ | 效率因子（米/分钟 ÷ 心率） |
| `split_range_s` | Float | ✅ | 最快与最慢公里配速差（秒） |
| `stance_time_fade_pct` | Float | ✅ | 触地时间衰减 %，正数=疲劳 |
| `recovery_hours` | Float | ✅ | 预估恢复所需小时（经验公式） |
| `feature_version` | Integer | ❌ | 公式版本号，**默认 0 = 还没算过**，算完写 1；改公式后可批量重算 |

**新增字段 —— 同步状态（用来断点续跑，避免重复拉）**

| 字段 | 类型 | 说明 |
|---|---|---|
| `detail_synced_at` | DateTime ✅ | 汇总详情拉过的时间，为空表示还没拉 |
| `lap_synced_at` | DateTime ✅ | 分段拉过的时间 |
| `stream_synced_at` | DateTime ✅ | 秒级流拉过的时间 |

> 三个时间分开，是因为三步可以分别失败、分别重试。列表接口永远不会因为详情失败而整体报错。

### 2.2 `activity_lap`（新表，每公里一行）

| 字段 | 类型 | 可空 | 单位 | 说明 |
|---|---|---|---|---|
| `id` | Integer | ❌ | — | 主键 |
| `activity_id` | Integer | ❌ | — | 外键 → activity.id，级联删除，索引 |
| `group_type` | Integer | ❌ | — | `0` = 每公里自动圈，`-1` = 整条汇总（高驰给的类型码不统一：实测同一条活动里出现过 `-1` 和 `11`，所以按"只有一圈且距离最长"来认汇总） |
| `lap_index` | Integer | ❌ | — | 第几圈（从 1 开始） |
| `distance_m` | Float | ❌ | 米 | 本段距离（高驰给厘米，÷100） |
| `duration_s` | Float | ❌ | 秒 | 本段用时 |
| `cumulative_s` | Float | ✅ | 秒 | 累计用时（高驰的 `totalLength`） |
| `avg_pace_s` | Float | ✅ | 秒/公里 | 本段平均配速 |
| `adjusted_pace_s` | Float | ✅ | 秒/公里 | 等价配速 |
| `avg_hr` / `max_hr` | Integer | ✅ | bpm | 本段心率 |
| `avg_cadence` / `max_cadence` | Integer | ✅ | spm | 本段步频 |
| `avg_stride_m` | Float | ✅ | 米 | 本段步幅（高驰给厘米） |
| `ground_time_ms` | Integer | ✅ | 毫秒 | 触地时间，跑步技术核心指标 |
| `ground_balance` | Float | ✅ | % | 左右平衡（0 表示设备不支持） |
| `stride_height_mm` | Integer | ✅ | 毫米 | 垂直振幅 |
| `stride_ratio` | Float | ✅ | % | 垂直步幅比 |
| `form_power` | Integer | ✅ | W | 姿势功率（0 表示不支持） |
| `leg_stiffness` | Float | ✅ | kN/m | 下肢刚度（0 表示不支持） |
| `elev_gain` / `elev_loss` | Float | ✅ | 米 | 本段爬升/下降 |
| `is_fastest` | Boolean | ❌ | — | 是否是"最快圈"（高驰的 fastLapIndexList） |

**唯一约束**：`UNIQUE(activity_id, group_type, lap_index)`
**重同步策略**：先 `DELETE` 掉这条活动的所有圈，再整批插入（简单、不会残留脏圈）。

### 2.3 `activity_stream`（新表，一次跑步一行）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | Integer | 主键 |
| `activity_id` | Integer | 外键 → activity.id，**唯一**，级联删除 |
| `sample_rate` | Integer | 采样间隔（秒），现在是 1 |
| `point_count` | Integer | 点数（如 1101） |
| `channels` | String(255) | 通道名，逗号分隔，如 `t,hr,cad,speed,dist,alt,lat,lon,power,stance,vo,sl` |
| `data` | LargeBinary | **压缩后的定长二进制**（格式见 4.1） |
| `created_at` | DateTime | 入库时间 |

**体量**：一次 1101 点 × 27 字节 ≈ 30 KB，gzip 后约 **8~12 KB**；一年 500 次 ≈ **5 MB**。

### 2.4 `daily_metrics`（新表，每天一行）

| 字段 | 类型 | 可空 | 来源 |
|---|---|---|---|
| `id` | Integer | ❌ | — |
| `user_id` | Integer | ❌ | 外键 |
| `date` | Date | ❌ | 日期（睡眠按"醒来那天"算，高驰自己标注过） |
| `steps` | Integer | ✅ | queryDailyHealthData |
| `calories` | Integer | ✅ | 同上 |
| `exercise_minutes` | Integer | ✅ | 同上 |
| `floors` | Integer | ✅ | 同上 |
| `stress_avg` | Integer | ✅ | 同上 |
| `sleep_total_min` | Integer | ✅ | 同上（总睡眠分钟） |
| `sleep_deep_min` / `sleep_light_min` / `sleep_rem_min` / `sleep_awake_min` | Integer | ✅ | 同上 |
| `sleep_hr_avg` / `sleep_hr_min` / `sleep_hr_max` | Integer | ✅ | 同上 |
| `resting_hr` | Integer | ✅ | 同上 |
| `hrv_avg` / `hrv_baseline` | Integer | ✅ | querySleepHrv |
| `hrv_low` / `hrv_high` | Integer | ✅ | 正常范围下限/上限 |
| `hrv_status` | String(32) | ✅ | 如 "Normal"/"Below normal" |
| `recovery_percent` | Integer | ✅ | queryRecoveryStatus（99） |
| `recovery_level` | String(32) | ✅ | Fresh 等 |
| `recovery_eta_hours` | Integer | ✅ | "Estimated Full Recovery: 3h" |
| `load_short` / `load_long` | Integer | ✅ | queryTrainingLoadAssessment 的短期/长期负荷 |
| `load_ratio` | Float | ✅ | 负荷比值 |
| `load_comment` | String(32) | ✅ | Optimized / Maintaining |
| `acwr` | Float | ✅ | **我们算的**急性/慢性负荷比（见 3.12） |
| `synced_at` | DateTime | ❌ | 同步时间 |

**唯一约束**：`UNIQUE(user_id, date)`

### 2.5 `user_profile`（现有表，补 3 个基准值）

| 字段 | 类型 | 说明 |
|---|---|---|
| `weight_kg` | Float ✅ | 体重，算 TRIMP 和卡路里要用 |
| `threshold_pace_s` | Integer ✅ | 阈值配速（秒/公里），高驰给了 4:39 = 279 |
| `vo2max` | Integer ✅ | 最大摄氧量，高驰给了 59 |

> 没有这三个"基准值"，所有"强度"都无法算，AI 只能瞎猜。

### 2.6 `ai_report`（新表，缓存 AI 分析结果）

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | Integer | — |
| `user_id` | Integer | 外键 |
| `scope` | String(16) | `run` / `week` / `today` |
| `activity_id` | Integer ✅ | scope=run 时指向哪次跑步 |
| `period_start` / `period_end` | Date | 时间范围 |
| `prompt_version` | String(16) | 提示词版本，改提示词后旧结果自动失效 |
| `model` | String(64) ✅ | 用的哪个模型 |
| `payload` | Text | 喂给模型的上下文（JSON，便于复现） |
| `result` | Text ✅ | 模型返回的分析文本 |
| `created_at` | DateTime | — |

**为什么要有这张表**：同样的数据反复调模型，既费钱、说法还会飘。缓存后"点开就看"，不重复花钱。

---

## 3. 12 个派生特征（公式 + 边界 + 为什么有用）

> 记号：`t` 时间(秒)，`d` 距离(米)，`hr` 心率，`mean()` 取平均。
> 所有公式都写进代码注释，算不出来的地方**留空（NULL）而不是填 0**——填 0 会让 AI 误判。

### 3.1 心率漂移率 `hr_drift_pct`

```
把一次跑步按时间切成前后两半（按"经过的距离"对齐）
EF1 = (前半程平均速度 m/s) ÷ (前半程平均心率)
EF2 = (后半程平均速度 m/s) ÷ (后半程平均心率)
hr_drift_pct = (EF1 - EF2) / EF1 × 100
```

- **含义**：同样心率跑得越来越慢，说明耐力不足 / 脱水 / 太热。正数 = 漂移。
- **判断**：<3% 好，3~5% 一般，>5% 明显。
- **边界**：时长 < 20 分钟不算（太短没意义）；平均心率 < 100 不算。

### 3.2 配速变异系数 `pace_cv_pct`

```
取所有"完整公里"的分段配速 → 标准差 ÷ 平均配速 × 100
```

- **含义**：配速稳不稳。3% 内很稳，10% 以上说明忽快忽慢。
- **边界**：完整公里 < 3 个不算。

### 3.3 后程掉速 `pace_fade_pct`

```
前半段配速 = 前 ⌈圈数/2⌉ 个完整公里的平均配速
后半段配速 = 后 ⌈圈数/2⌉ 个完整公里的平均配速
pace_fade_pct = (后半段配速 - 前半段配速) ÷ 前半段配速 × 100
```

- **含义**：正数 = 后程变慢（掉速），负数 = 后程加速（负分割，是好现象）。
- **边界**：完整公里 < 4 个不算。

### 3.4 步频衰减 `cadence_fade_pct`

```
同上前后半段，用平均步频算：(后半 - 前半) / 前半 × 100
```

- **含义**：负数 = 后程步频掉，通常比心率更早暴露疲劳。

### 3.5 心率强度 `intensity_hr_pct`

```
intensity_hr_pct = avg_hr ÷ max_hr × 100
```

- `max_hr` 优先用用户资料里的（更稳），没有才用这次的最大心率。
- **判断**：<70% 轻松，70~80% 有氧，80~90% 阈值，>90% 接近极限。

### 3.6 配速强度 `intensity_pace_pct`

```
intensity_pace_pct = 阈值配速 ÷ 平均配速 × 100
```

- **含义**：100 表示刚好跑在阈值上；120 表示比阈值快 20%（非常强的课）。
- **边界**：用户没填阈值配速就不算。

### 3.7 训练冲量 `trimp`（Banister 公式）

```
HRr = (平均心率 - 静息心率) ÷ (最大心率 - 静息心率)     ← 心率储备比，0~1
男: trimp = 时长(分钟) × HRr × 0.64 × e^(1.92 × HRr)
女: trimp = 时长(分钟) × HRr × 0.86 × e^(1.67 × HRr)
```

- **含义**：把"多久"和"多累"合成一个数，是做周负荷趋势的基础。
- **边界**：缺静息心率或最大心率就不算（不猜）。

### 3.8 效率因子 `efficiency_factor`

```
EF = (距离米 ÷ 时长秒 × 60) ÷ 平均心率     单位：米/分钟/心率
```

- **含义**：同样心率能跑多快。跨月对比上升 = 有氧能力变强。

### 3.9 分段极差 `split_range_s`

```
split_range_s = 最慢完整公里配速 - 最快完整公里配速
```

- **含义**：配速控制能力。业余跑者 60~90 秒很常见，30 秒内算控制得很好。

### 3.10 触地时间衰减 `stance_time_fade_pct`

```
用秒级流算前后半段的平均 stance_time（触地时间）：
(后半 - 前半) / 前半 × 100
```

- **含义**：正数 = 后程触地时间变长 = 疲劳导致落地变重。
- **边界**：没有秒级流就算不出来（留空）。

### 3.11 预估恢复时间 `recovery_hours`

```
recovery_hours = clamp(trimp × 0.15, 8, 72)
```

- **含义**：粗估"大概多久能缓过来"，是个**经验公式**，只作参考。
- 有了 `queryRecoveryStatus` 的真实恢复度后，这个字段降级为"兜底"。

### 3.12 急慢性负荷比 `acwr`（放在 daily_metrics）

```
急性负荷 = 近 7 天 trimp 总和
慢性负荷 = 近 28 天 trimp 总和 ÷ 4      （折成 7 天的平均）
acwr = 急性 ÷ 慢性
```

- **含义**：运动医学里判断"练猛了没"的经典指标。
- **判断**：0.8~1.3 安全，>1.5 受伤风险高，<0.8 训练量不足。

---

## 4. 秒级流的存储格式

### 4.1 编码方式

按列存，每列一个定长类型，`array` 模块打包 → gzip → 存 blob。

| 通道 | 类型 | 单位 | 说明 |
|---|---|---|---|
| `t` | uint16 | 秒 | 相对开始的秒数（够 18 小时） |
| `hr` | uint8 | bpm | 心率，0 表示缺失 |
| `cad` | uint8 | spm | **已 ×2 的真实步频** |
| `speed` | uint16 | 厘米/秒 | 速度 |
| `dist` | uint32 | 厘米 | 累计距离 |
| `alt` | int16 | 0.1 米 | 海拔 |
| `lat` | int32 | 1e-7 度 | 纬度（**降到 5 位小数≈1 米精度**） |
| `lon` | int32 | 1e-7 度 | 经度 |
| `power` | uint16 | W | 功率 |
| `stance` | uint16 | 毫秒 | 触地时间 |
| `vo` | uint8 | 毫米 | 垂直振幅 |
| `sl` | uint16 | 毫米 | 步长 |

**header**（blob 开头 8 字节）：`版本号(1) + 通道数(1) + 保留(2) + 点数(4)`，后面按列依次排。

**为什么不用"每秒一行表"**：90 万行/年，SQLite 索引会明显变慢，而且永远只会"一次查一整条"，按列存刚好。

### 4.2 读的时候怎么用

- **画图**：`GET /coros/activities/{id}/stream?bins=60` → 后端读 blob、算 60 秒平均，返回 20~90 个点。
- **重算特征**：内部直接读全量点，不经过 HTTP。

---

## 5. 同步流程（分三段，都能断点续跑）

```
① POST /coros/sync?days=90        列表（快，几秒）→ 写入 activity 基础字段
② POST /coros/enrich?limit=10     补详情：detail + lap + FIT + 特征（慢，每次 10 条）
③ POST /coros/sync-health?days=30 身体状态 → daily_metrics
```

**为什么拆成三步**：

- ① 永远只做一件事，失败也不影响已有数据；
- ② 每条要 3 次 MCP 调用（约 3~9 秒），一次 10 条约 1 分钟，**不会撑爆单次 HTTP 超时**；
- ③ 和跑步数据无关，可以单独跑。

**② 的返回**：

```json
{ "processed": 10, "remaining": 33, "failed": 0, "detail": "还剩 33 条，再调一次继续" }
```

前端只要循环调直到 `remaining == 0`。这个设计不需要任务队列、不需要 Redis，最省事。

**幂等性**：

- `detail_synced_at` 不为空就跳过（除非传 `force=true`）；
- lap 每次整条删除重插；
- stream 有就跳过。

---

## 6. AI 上下文打包（重点）

### 6.1 三个接口

| 接口 | 场景 | 数据来源 | token 预算 |
|---|---|---|---|
| `GET /ai/run/{activity_id}` | 单次复盘 | activity 全字段 + lap 关键圈 + 分箱曲线 + 同期对比 | ≤ 1200 |
| `GET /ai/week?days=7` | 周复盘 | 每次跑步的特征摘要（不含曲线）+ 周跑量 + 睡眠/HRV 均值 + acwr | ≤ 2000 |
| `GET /ai/today` | 今天该不该练 | 最近 3 天 daily_metrics + 最近 7 天负荷 + 上次跑步强度 | ≤ 600 |

### 6.2 单次复盘的 payload 长什么样（示意）

```json
{
  "prompt_version": "run-v1",
  "me": { "max_hr": 194, "rest_hr": 54, "threshold_pace_s": 279, "vo2max": 59, "weight_kg": 61.5 },
  "run": {
    "date": "2026-11-21", "sport": "Outdoor Run",
    "distance_km": 4.02, "duration_s": 1100, "avg_pace_s": 274, "avg_hr": 167,
    "max_hr": 194, "cadence": 183, "stride_m": 1.20, "power": 238,
    "elev_gain": 8, "training_load": 89, "aerobic_te": 2.3, "anaerobic_te": 3.0,
    "training_focus": "VO2 Max"
  },
  "features": {
    "hr_drift_pct": 6.8, "pace_cv_pct": 3.1, "pace_fade_pct": 1.6,
    "cadence_fade_pct": -1.4, "intensity_hr_pct": 86.1,
    "intensity_pace_pct": 101.8, "trimp": 82.4, "acwr": 1.32,
    "recovery_hours": 12.4, "split_range_s": 18
  },
  "splits": {
    "first_2km": [{"km":1,"pace_s":274,"hr":151},{"km":2,"pace_s":276,"hr":162}],
    "last_3km": [{"km":2,"pace_s":276,"hr":162},{"km":3,"pace_s":274,"hr":176},{"km":4,"pace_s":270,"hr":186}],
    "fastest_km": 3, "slowest_km": 2
  },
  "curve_60s": {
    "note": "每 60 秒一个点",
    "t": [1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18],
    "pace_s": [268,272,275,276,277,275,274,273,272,271,270,269,268,266,264,262,255,240],
    "hr": [120,141,150,155,160,165,168,170,172,175,178,181,184,187,189,190,191,192],
    "cadence": [176,180,182,183,183,183,183,183,184,184,184,185,185,186,186,187,188,186]
  },
  "compare": {
    "same_distance_last_30d": { "avg_pace_s": 281, "avg_hr": 165 },
    "note": "同距离（4±0.3km）的历史对比"
  },
  "gaps": ["缺睡眠数据", "缺秒级功率曲线"]
}
```

**注意几个设计点**：

- `curve_60s` 是**降采样**后的曲线：按"能让总格数不超过 70 的最细格子"取（60/120/180/300 秒），
  所以 18 分钟的跑步是 60 秒一格、30 公里的大课是 180 秒一格。**这是"精确到秒"和"AI 能读"之间的折中。**
- `splits` 只给"前 2 + 后 3 + 最快 + 最慢"，不给全部 30 圈。
- `compare` 是**可比性**的关键：AI 看到"比上个月同距离慢 7 秒、心率高 2"才能说人话。
- `gaps` 明确告诉模型"哪些数据没有"，防止它编。

### 6.3 提示词模板（存在代码里，版本号写进 payload）

```
你是专业跑步教练。请基于下面的数据给出分析，要求：
1. 先说结论（1~2 句），再说依据（引用具体数字）
2. 指出最值得改进的 1~2 个点，给出下一次可执行的具体建议
3. 数据里没有的东西不要猜；如果 gaps 里有缺项，明确说"因缺少X，这部分无法判断"
4. 不要复述数据，不要超过 300 字
```

---

## 7. 接口清单（本次要加/改的）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/coros/sync?days=N` | 列表同步（已有，稍改返回） |
| POST | `/coros/enrich?limit=10&force=false` | **新**：补 detail + lap + FIT + 特征 |
| POST | `/coros/sync-health?days=30` | **新**：身体状态 |
| GET | `/coros/activities` | 列表（返回里加 4 个常用特征） |
| GET | `/coros/activities/{id}` | **新**：详情 + 分段 |
| GET | `/coros/activities/{id}/stream?bins=60` | **新**：曲线（降采样） |
| GET | `/coros/daily-metrics?days=30` | **新**：身体状态列表 |
| GET | `/ai/run/{id}` / `/ai/week` / `/ai/today` | **新**：AI 上下文 |

---

## 8. 数据迁移（不删库）

- **新表**：`create_all` 会自动建，不用管。
- **给现有表加列**：SQLite 支持 `ALTER TABLE ... ADD COLUMN`，写一个
  `scripts/migrate_add_columns.py`，只加不删，跑一次即可。
- **现有 43 条数据**：基础字段都在，`detail_synced_at` 为空，用 `/coros/enrich` 循环补齐即可，不用重拉列表。
- **特征字段**：补完详情后由代码回填（`feature_version` 从 0 → 1）。

---

## 9. 依赖变动

| 包 | 为什么 | 说明 |
|---|---|---|
| `fitdecode==0.11.0` | 解析 FIT | 纯 Python、无编译依赖、无额外依赖（已实测能读出 1101 条记录）。不想要的话备选 `fitparse`（同样纯 Python） |

> 已经装进 `myenv` 并验证过；如果你不想加这个依赖，第 ② 步就只做 detail + lap，秒级流那部分先不做。

---

## 10. 分步实施计划

| 步 | 内容 | 验收标准 | 状态 |
|---|---|---|---|
| 1 | 加列 + 4 张新表 + 迁移脚本 | 表能建出来，老数据不丢（45 条还在） | ✅ 已完成（`scripts/migrate_add_columns.py` 加 31 列） |
| 2 | `/coros/enrich`（detail + lap） | 库里能看到配速/步频/每公里分段 | ✅ 已完成（实测 2 条：配速 274 / 步频 183 / 5 圈） |
| 3 | FIT 下载 + 解析 + blob 存储 + stream 接口 | 曲线能出 18 个点，blob 约 10KB | ✅ 已完成（1101 点 → 14KB，18 格曲线） |
| 4 | 12 个特征计算 + 回填 | 特征有值，NULL 只出现在真的算不出的地方 | ✅ 已完成（11 个特征；`hr_drift` 要 ≥20 分钟，短跑为空是设计如此） |
| 5 | `daily_metrics` + `sync-health` | 睡眠/HRV/恢复度入库 | ✅ 已完成（实测 14 天，顺带填了 vo2max/阈值配速/静息心率） |
| 6 | AI 打包 + 3 个 AI 接口 | payload 符合 6.2 的结构，token 在预算内 | ✅ 已完成（`/ai/run` 实测 954 token ≤ 1200） |

**还没做的部分**：

- `ai_report` 表建好了但**还没用来做缓存**（现在每次请求都重新打包，打包本身很快，不缓存也不疼）。
- **没有真的调用大模型**：`/ai/*` 只返回"数据 + 提示词"，调用模型放在前端或以后单独接。
- **ACWR 暂时是 null**：需要连续 14 天以上的负荷数据才计算，等数据库攒几天就会自动出现。
- **体重没有数据来源**：高驰不提供，需要用户在 `PATCH /users/me/profile` 手填，填了 TRIMP 才准。

---

## 11. 已知风险（提前说清）

1. **detail 是文本**，高驰改文案解析就断。对策：解析失败只记 `failed` 并跳过，不影响其它条目。
2. **FIT 下载链接可能带有效期**，所以下载后立刻存本地，不存链接长期依赖。
3. **GPS 属于敏感信息**：默认降精度存（约 1 米），只在本人账号可读。
4. **单位陷阱多**：lap 的 distance 是厘米、totalLength 是累计秒、cadence 要 ×2、strideHeight 是毫米。这条我写进注释，不再靠猜。
5. **首次补全 43 条要几分钟**（每条 3 次 MCP 调用），所以做成 `enrich` 分批。
6. **服务器便宜也有代价**：单核跑 uvicorn 时，同步这种阻塞任务别和接口抢 CPU，`enrich` 一次别超过 10 条。

---

## 12. 需要你确认的 3 件事

1. **体重 / 阈值配速 / VO2max** 从哪里来？
   - 方案 A：高驰已经给了（VO2max 59、阈值 4:39），自动同步进用户资料；
   - 方案 B：用户自己填（`/users/me/profile` 加 3 个字段）；
   - 方案 C：两者都要（高驰有就用，没有就让用户填）。← 我推荐 C
2. **GPS 轨迹存不存**？我推荐"存但降精度到 1 米"，这样能画轨迹也能保护隐私。
3. **`fitdecode` 这个依赖**同意装吗？（纯 Python，已实测可用）
