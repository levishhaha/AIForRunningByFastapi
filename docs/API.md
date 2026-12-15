# 前端对接说明（uni-app x）

> 这份文档只讲**怎么用**：地址、认证、错误约定、业务流程、容易踩的坑。
> 每个接口的字段明细不在这里抄一遍，看自动生成的文档（永远不会过时）：
>
> - 启动了后端：浏览器打开 `http://127.0.0.1:8000/docs`
> - 没启动后端：看仓库里的 [openapi.json](openapi.json)（由 `scripts/dump_openapi.py` 导出）
>
> 给 AI 写前端时，把 `docs/openapi.json` 丢给它比丢任何手写文档都准。

---

## 1. 服务地址

| 场景 | 前端填的地址 | 后端怎么启动 |
|---|---|---|
| 浏览器 / H5 调试 | `http://127.0.0.1:8000` | `.\myenv\Scripts\python.exe -m uvicorn app.main:app --reload` |
| 手机真机 / 平板（和电脑同一个 WiFi） | `http://电脑局域网IP:8000`（例如 `http://192.168.1.5:8000`） | `.\myenv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000` |
| 微信小程序 | 必须 `https://` + 备案域名 | 需要域名 + 证书 + 反向代理 |

查自己电脑的局域网 IP：

```powershell
ipconfig | Select-String "IPv4"
```

⚠️ 手机上的 `127.0.0.1` 指的是**手机自己**，不是你的电脑，必须换成局域网 IP。

---

## 2. 认证方式

除了注册、登录、发验证码、忘记密码、高驰回调，**所有接口都要带 token**。

```
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

流程：

```
① POST /users/captcha        发验证码到邮箱（60 秒内不能重复发）
② POST /users/register       注册（要带验证码）
③ POST /users/login          登录 → 返回 access_token + user 信息
④ 之后每个请求都带 Authorization 头
```

- token 有效期 **7 天**（`expires_in` 返回的是秒数：604800）。
- token 里没有昵称等会变的信息，所以**改了昵称不会自动更新**到本地存的 user，需要重新调 `GET /users/me` 或直接用 PATCH 的返回值更新本地。
- 收到 **401** 就清掉本地 token，跳回登录页。401 的 `detail` 有四种：
  - `未登录或缺少 token`
  - `token 无效或已过期，请重新登录`
  - `用户不存在`
  - `高驰授权已过期，请重新连接`（这个是 400，见第 5 节）

---

## 3. 统一约定

### 错误格式

普通错误（4xx/5xx）都是这个形状，前端直接显示 `detail` 即可：

```json
{ "detail": "该邮箱已注册" }
```

参数校验失败是 **422**，形状不一样（FastAPI 自动生成）：

```json
{
  "detail": [
    { "type": "string_too_short", "loc": ["body", "password"], "msg": "String should have at least 6 characters", "input": "123" }
  ]
}
```

> 前端只需要做一件事：拿 `detail` 的第一条 `msg` 显示出来就行，别把整个数组直接甩给用户。

### 单位与格式

| 字段 | 单位 / 格式 | 说明 |
|---|---|---|
| 距离 `distance_meters` | **米**（浮点，如 `6010.0`） | 显示成公里要除以 1000 并保留 2 位 |
| 时长 `duration_seconds` | **秒**（整数，如 `1622`） | 显示成 `27:02` 要自己格式化 |
| 配速 | **后端不返回** | 用 `duration_seconds / (distance_meters/1000)` 算秒/公里，再转 `4'30"` |
| 时间 `start_time` 等 | ISO 字符串，如 `2026-11-15T07:56:19` | 是**本地时间**（不是 UTC，不用再加 8 小时） |
| 生日 `birthday` | `YYYY-MM-DD` | **年龄由前端算**：今年生日没过就减 1 |
| 性别 `gender` | `male` / `female` / `other` / `null` | 枚举 |

### 分页

只有活动列表分页，用 `limit` + `offset`（不是 page）：

```
GET /coros/activities?limit=20&offset=0    # 第 1 页
GET /coros/activities?limit=20&offset=20   # 第 2 页
```

返回：

```json
{ "total": 45, "items": [ ... ] }
```

`total` 是总条数，用来算还有没有下一页（`offset + limit < total` 就还能翻）。

---

## 4. 接口清单

| 方法 | 路径 | 要登录 | 说明 |
|---|---|---|---|
| POST | `/users/captcha` | ❌ | 发邮箱验证码 |
| POST | `/users/register` | ❌ | 注册（要验证码），成功 201 |
| POST | `/users/login` | ❌ | 登录，返回 token |
| POST | `/users/reset-password` | ❌ | 忘记密码（验证码重置） |
| GET | `/users/me` | ✅ | 看自己的账号信息 |
| PATCH | `/users/me` | ✅ | 改昵称 |
| PUT | `/users/me/password` | ✅ | 改密码（要旧密码） |
| GET | `/users/me/profile` | ✅ | 看自己的身体资料 |
| PATCH | `/users/me/profile` | ✅ | 改身体资料 |
| GET | `/coros/connect` | ✅ | 拿高驰授权页地址 |
| GET | `/coros/callback` | ❌ | 高驰授权回调（浏览器访问，前端不用管） |
| GET | `/coros/connection` | ✅ | 看高驰绑没绑 |
| DELETE | `/coros/connection` | ✅ | 解除高驰绑定 |
| POST | `/coros/sync` | ✅ | 同步高驰跑步数据（要等几秒） |
| POST | `/coros/enrich` | ✅ | 补精细数据（详情/每公里/秒级/特征），慢，一次补几条 |
| POST | `/coros/sync-health` | ✅ | 同步每天身体状态（睡眠/HRV/负荷/恢复） |
| GET | `/coros/activities` | ✅ | 看已同步的跑步记录 |
| GET | `/coros/activities/{id}` | ✅ | 一条活动的详情 + 每公里分段 |
| GET | `/coros/activities/{id}/stream` | ✅ | 秒级曲线（降采样，画图用） |
| GET | `/coros/activities/{id}/route` | ✅ | GPS 轨迹（画地图用，`?max_points=500`） |
| GET | `/coros/daily-metrics` | ✅ | 每天身体状态列表 |
| GET | `/ai/run/{id}` | ✅ | AI 上下文包：单次复盘 |
| GET | `/ai/week` | ✅ | AI 上下文包：周复盘 |
| GET | `/ai/today` | ✅ | AI 上下文包：今天该不该练 |
| POST | `/ai/run/{id}/analyze` | ✅ | **真调大模型**分析这一次跑步（会花钱，带缓存） |
| POST | `/ai/run/{id}/analyze/stream` | ✅ | 同上但**流式 SSE**（首字 1~2 秒） |
| POST | `/ai/run/{id}/analyze/structured` | ✅ | 同上但返回**结构化 JSON**（画卡片用） |
| POST | `/ai/chat` | ✅ | **聊天教练**（带工具调用，可多轮追问） |
| POST | `/ai/chat/stream` | ✅ | **聊天教练·流式**（SSE，帧类型 `start/tool/ping/delta/done/error`） |
| GET | `/ai/chat/sessions` | ✅ | 我的会话列表（含 `id` 和 `session_key`，历史页面用） |
| PATCH | `/ai/chat/{session_key}` | ✅ | 改会话标题（≤30 字，改过就不再自动覆盖） |
| DELETE | `/ai/chat/sessions` | ✅ | 删会话（body 传 `session_keys`，传 1 个就是单条） |
| DELETE | `/ai/chat/messages` | ✅ | 删对话消息（body 传 `message_ids`，单条或多条都行） |
| GET | `/ai/chat/{session_key}` | ✅ | 某个会话的聊天记录 |

---

## 5. 关键接口示例

### 发验证码

```http
POST /users/captcha
{ "email": "12345678@qq.com" }
```

```json
{ "code": 200, "detail": "验证码已发送,请到邮箱查看(5分钟内有效)" }
```

失败时（后端返回 4xx，取 `detail` 显示即可）：

| 状态码 | detail 示例 | 含义 |
|---|---|---|
| 429 | `发送太频繁，请 43 秒后再试` | 60 秒内重复发 |
| 503 | `验证码发送失败，请稍后再试` | 邮件服务器出问题 |

验证码 **5 分钟**有效，输错 **3 次**作废。

### 注册

```http
POST /users/register
{ "email": "12345678@qq.com", "password": "12345678", "captcha": "001122" }
```

成功 `201`，返回用户信息（**不含密码**），昵称会自动随机生成一个 8 位字符：

```json
{ "id": 1, "email": "12345678@qq.com", "nickname": "a8Kd02Xz", "createtime": "2026-11-18T22:00:00", "auth_limit": 0, "auth_super": 0 }
```

失败：`400` 验证码错/过期，`409` 该邮箱已注册。

### 登录

```http
POST /users/login
{ "email": "12345678@qq.com", "password": "12345678" }
```

```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 604800,
  "user": { "id": 1, "email": "...", "nickname": "a8Kd02Xz", "createtime": "...", "auth_limit": 0, "auth_super": 0 }
}
```

失败：`401` + `用户密码错误`（**不区分邮箱不存在还是密码错**，这是故意的，防止别人试邮箱）。

### 改身体资料（PATCH 语义，特别注意）

```http
PATCH /users/me/profile
{ "height_cm": 178, "birthday": "2000-05-20" }
```

- **只传想改的字段**，没传的保持原样。
- **绝对不能传 `null`**（想"清空"会被 422 拒掉）：`{"height_cm": null}` → 422 `height_cm 不能改成空值`。
- 第一次调就是新建。传 `{}` 等于什么都不改。
- 字段范围：身高 50~250、最大心率 100~250、静息心率 30~150、生日不能是未来也不能早于 1900。
- `GET /users/me/profile` 在**还没填过**的时候返回 `200` + `null`（不是 404），前端要判空。

### 连接高驰（三步，注意顺序）

```
① GET /coros/connect  →  {"authorize_url": "https://mcpcn.coros.com/oauth2/authorize?...", "detail": "..."}
② 在浏览器里打开这个地址，用户输高驰账号、点授权
③ 高驰跳到 /coros/callback，页面显示"✅ 已成功连接高驰账号"
```

**App 里的坑**：第 ② 步要把用户送到系统浏览器（uni-app x 用 `plus.runtime.openURL(url)`），回调是在**浏览器里**完成的。用户从浏览器切回 App 后，App 应该立刻调一次 `GET /coros/connection`，看 `connected` 是不是变成 `true`。

```http
GET /coros/connection
```

```json
{ "connected": true, "coros_user_id": "fa25bd6c94564901935f6c040bbce119", "scope": "mcp.tools openid offline_access", "expires_at": "2026-12-16T10:00:00", "updatetime": "2026-11-16T19:00:00" }
```

没绑就是 `{"connected": false}`。

`coros_user_id` 是高驰那边的用户标识（一串哈希），前端不用管它，排查问题时能看出绑的是哪个高驰账号。

### 同步数据

```http
POST /coros/sync?days=30
```

```json
{ "fetched": 45, "created": 45, "updated": 0, "start_day": "20261003", "end_day": "20261116" }
```

- `days` = 回溯多少天（1~365），高驰一次最多查 30 天，后端会自动切窗口。
- **耗时几秒**（实测 45 天约 4.6 秒），前端要显示 loading，别以为卡死了。
- 重复同步不会产生重复数据：第二次是 `created: 0, updated: 45`。
- 没绑高驰时返回 `400` + `你还没连接高驰账号，请先调用 GET /coros/connect`。
- 高驰那边出错（网络/接口变动）返回 `502`。
- 授权过期且续期也失败返回 `401` + `高驰授权已过期，请重新连接一次高驰账号`（这时引导用户重新走连接流程）。

### 活动列表

```http
GET /coros/activities?limit=20&offset=0
```

```json
{
  "total": 45,
  "items": [
    {
      "id": 1,
      "coros_activity_id": "481772015433319004",
      "name": "湘潭市 Outdoor Run",
      "sport_type": 100,
      "sport_name": "Outdoor Run",
      "start_time": "2026-11-15T07:56:19",
      "end_time": "2026-11-15T08:23:20",
      "duration_seconds": 1622,
      "distance_meters": 6010.0,
      "avg_hr": 184,
      "max_hr": null,
      "calories": 437,
      "training_load": null,
      "avg_power": null,
      "normalized_power": null,
      "elevation_gain": null
    }
  ]
}
```

> 后面那堆 `null`（最大心率、训练负荷、功率、爬升）是**官方列表接口本来就不给**，
> 想拿得先调 `/coros/enrich` 补精细数据（见下一节），补完这些字段就会陆续有值。

### 补精细数据（慢，一条一条来）

```http
POST /coros/enrich?limit=10&force=false
```

```json
{ "processed": 10, "succeeded": 10, "failed": 0, "remaining": 35, "errors": [] }
```

- 补一条要调高驰 3 次（详情 / 每公里 / FIT 地址）再下载一次 FIT，**3~9 秒/条**。
- 所以一次只补 `limit` 条（1~50，默认 10）。前端做法：点一下按钮 → 显示 loading →
  回来把 `remaining` 显示成"还剩 35 条"，用户再点。
- `remaining` 变成 0 就说明都补完了。
- `force=true` 会把补过的也重算（改了公式、或高驰改了数据时用）。
- 失败不会影响其他条：`failed` 加一，原因放 `errors`（最多 5 条）。

### 一条活动的详情（含每公里）

```http
GET /coros/activities/44
```

```json
{
  "activity": { "id": 44, "name": "湘潭市 Outdoor Run", "avg_pace_s": 274.0, "feature_version": 1, "...": "..." },
  "laps": [
    { "lap_index": 1, "distance_m": 1000.0, "duration_s": 274.1, "avg_pace_s": 274.1,
      "avg_hr": 151, "max_hr": 162, "avg_cadence": 183, "ground_time_ms": 210, "is_fastest": false }
  ]
}
```

- 不属于自己的活动返回 `404`（不是 403，避免"这条到底存不存在"被试探出来）。
- 没补过精细数据时 `laps` 是空数组。

### 秒级曲线（降采样，画图用）

```http
GET /coros/activities/44/stream?bins=60
```

```json
{ "bin_seconds": 60, "t": [0, 1, 2], "pace_s": [266.8, 272.4, 272.7], "hr": [132, 149, 156], "cadence": [178, 181, 183] }
```

- `bins` = 每多少秒合成一个点（5~600，默认 60）。一次 18 分钟的跑步会变成 19 个点。
- `t` 是"第几格"，真正的秒数 = `t * bin_seconds`。
- 画图时建议心率用左轴、配速用右轴并**反转**（配速数字越小越快，不反转线会看着相反）。
- 没补过 FIT 时返回空数组（不报错）。

### GPS 轨迹（画地图用）

```http
GET /coros/activities/134/route?max_points=500
```

```json
{
  "point_count": 1913,
  "sampled": 500,
  "points": [
    { "t": 1, "lat": 27.856654, "lon": 112.925368, "distance_m": 0.0 },
    { "t": 4, "lat": 27.856622, "lon": 112.925385, "distance_m": 0.0 }
  ]
}
```

- 数据来源跟曲线是同一份秒级流（里面的 `lat` / `lon` 两个通道），不用另外去高驰要。
- 一条 3 小时的跑步有一万多个点，所以默认只抽 500 个（`max_points` 范围 10~2000），
  路线形状不变、体积可控。画全屏地图时点越多越费流量。
- 顺序就是跑步顺序，前端按数组顺序连成线（polyline）就行。
- 跑步机 / 室内训练没有 GPS：`points` 是空数组。没补过精细数据也一样返回空。
- 室内绕圈别用"把经度当 x、纬度当 y 直接画"的图，比例会歪；用地图组件的 polyline 最省事。

### 身体状态（睡眠 / HRV / 负荷 / 恢复）

```http
POST /coros/sync-health?days=30     # 同步（约 5~10 秒）
GET  /coros/daily-metrics?days=30   # 读本地库，按日期从旧到新
```

```json
{ "days": 14, "inserted": 14, "updated": 0, "acwr": null,
  "profile": { "vo2max": 59, "threshold_pace_s": 279, "resting_hr": 54 } }
```

- 同步会顺手把 VO2max / 阈值配速 / 静息心率填进 `user_profile`（只填空着的，不覆盖手填的值）。
- `acwr` 要至少 14 天负荷数据才算，不够就是 `null`（宁可空着，不给假数）。
- `GET /coros/daily-metrics` 返回的每天字段：步数、卡路里、运动分钟、睡眠各阶段、睡眠心率、
  静息心率、HRV（均值/基线/范围/状态）、恢复百分比、短期/长期负荷、acwr。

### AI 上下文包（**不调模型，只给数据 + 提示词**）

| 接口 | 场景 | 大小 |
| --- | --- | --- |
| `GET /ai/run/{activity_id}` | 单次跑步复盘 | 约 2500 token（含知识库标准） |
| `GET /ai/week?days=7` | 周复盘 | 约 2000 token |
| `GET /ai/today` | 今天该不该练 | 约 1800 token |

> 2026-12 起 payload 里多了 `standards` 字段：从中文跑步知识库（184 篇）蒸馏出的"判定标准表"，
> 按这次数据里实际有哪些指标自动挑 1~2 节（心率/配速/负荷/恢复/跑姿），再加一节"防瞎编"的禁区清单。
> 默认 3800 字符上限，想省 token 可以调 `kb_service.notes_block(max_chars=...)`。

```json
{
  "prompt_version": "run-v2",
  "prompt": "你是专业跑步教练……",
  "standards": "### 2. 配速与比赛\n| 指标 | 正常范围 | 异常 |……",
  "me": { "max_hr": 194, "rest_hr": 54, "threshold_pace_s": 279, "vo2max": 59, "weight_kg": null },
  "run": { "date": "2026-11-21", "distance_km": 4.02, "avg_pace_s": 274.0, "avg_hr": 167, "...": "..." },
  "features": { "pace_cv_pct": 1.1, "pace_fade_pct": -0.9, "intensity_hr_pct": 86.1, "...": "..." },
  "splits": { "laps": [], "fastest_km": 3, "slowest_km": 2 },
  "curve": { "bin_seconds": 60, "t": [], "pace_s": [], "hr": [], "cadence": [] },
  "compare": { "same_distance_last_30d": { "avg_pace_s": 281, "avg_hr": 165 } },
  "body": { "sleep_total_min": 619, "hrv_avg": 57, "acwr": 0.88 },
  "gaps": ["缺体重", "最近 30 天没有同距离的跑步可以对比"]
}
```

**怎么用**：把 `prompt` + 剩下的内容（或整个 JSON）一起发给任意大模型，就能拿到分析。
前端也可以只做展示，把 `features` 里的数字画成图表。

- `gaps` 一定要给模型看：它明确告诉模型"哪部分没数据"，避免编。
- `standards` 也要给模型看，并在提示词里要求"以它为准"；标准写"资料未给出"的指标，
  模型应该说"没有公认阈值"，而不是自己编一个数。
- 特征是 `null` 不是 0（0 会被模型当成"真的是 0"）。短跑算不出心率漂移是正常的。
- `activity_id` 不属于自己 → `404`。

### AI 分析（**真的调用大模型，会花钱**）

`POST /ai/run/{activity_id}/analyze`

不用传任何参数（数据后端自己查库拼）。请求头带 token 就行。

```json
{
  "activity_id": 44,
  "prompt_version": "run-v1",
  "model": "mimo-v2.6-flash",
  "answer": "**结论**：这是一次高质量的渐进跑……\n\n**依据**：……\n\n**最值得改进的两点**：……",
  "usage": { "prompt_tokens": 1140, "completion_tokens": 406, "total_tokens": 1546 }
}
```

- `answer` 是**普通文字**（Markdown 风格），不是 JSON。前端用富文本组件显示即可。
- **回答只使用白名单里的 7 种 Markdown 标记**（`##`/`###` 标题、`**加粗**`、`-`/`1.` 列表、
  最多 4 列的表格、`>` 引用、`` `行内代码` ``、`---` 分隔线）。不用图片、HTML、斜体、链接、嵌套列表；
  表格单元格里也没有加粗（后端返回前会统一清掉，前端不用再处理）。
  解析规则见 `README-AI.md` 的「回答排版」一节。
- `usage` 仅用于观察花了多少 token，不用展示给用户。
- **带缓存**：同样的数据第二次调用会直接返回 `"cached": true`、`usage` 为空（毫秒级、不花钱）。
  想强制重算加 `?refresh=true`。
- 耗时：4km 约 3~5 秒，30km 约 6~10 秒。
- 失败时：`502` 表示上游模型出错（detail 里有原因），`503` 表示还没配 API Key。
- ⚠️ 每点一次就真的花一次钱，前端建议**加个确认按钮或次数限制**，别做成"划一下就自动分析"。

### AI 分析 · 流式版（首字 1~2 秒）

`POST /ai/run/{activity_id}/analyze/stream?refresh=false`

响应头是 `content-type: text/event-stream`，body 是一帧一帧的 SSE：

```
data: {"delta": "**结论**"}
data: {"delta": "：这是一次"}
...
data: {"done": true, "cached": false, "usage": {"completion_tokens": 335}}
```

- 每帧自带 `data: ` 前缀，帧之间用两个换行分隔。
- 三种帧：`delta`（追加显示）、`done`（结束，带 usage）、`error`（出错，已无法改状态码）。
- 命中缓存时只推一帧 `delta`（整段文字）然后 `done`，前端看起来是"瞬间写完"。
- uni-app x 用 `uni.request({ enableChunked: true })` + `onChunkReceived` 接收。

### AI 分析 · 结构化版（前端画卡片）

`POST /ai/run/{activity_id}/analyze/structured?refresh=false`

```json
{
  "activity_id": 44,
  "prompt_version": "run-json-v1",
  "model": "mimo-v2.6-flash",
  "cached": false,
  "data": {
    "summary": "4公里VO2max课，后段心率飙到191，HRV偏低需控制强度",
    "evidence": [{"label": "心率强度", "value": "86.1%", "ref": "intensity_hr_pct"}],
    "advice": [{"title": "压住后段心率", "why": "末段191接近最大201", "how": "下次维持265-270s/km"}],
    "next": {"type": "easy_run", "distance_km": 6.0, "pace_s_per_km": 330, "note": "心率压到150以内"},
    "charts": [{"type": "hr_curve", "activity_id": 44}],
    "gaps": ["缺体重"],
    "confidence": "medium"
  },
  "usage": {"prompt_tokens": 1414, "completion_tokens": 427}
}
```

- `next.type` 只会是 `easy_run` / `tempo` / `interval` / `rest`。
- `charts` 只是"让前端画什么"，图还得前端自己调 `/coros/activities/{id}/stream` 画。
- `gaps` 是"因为缺数据判断不了的部分"，建议在 UI 上小声提示，别当错误。
- `confidence` 三档：`high` / `medium` / `low`。
- 模型偶尔输出坏 JSON → 后端会尽量修（去代码块、截取花括号、清洗字段）；
  实在修不了返回 `502`，detail 里带原文前 200 字。

### 聊天教练（会自己查数据，可多轮）

`POST /ai/chat`

```json
{ "message": "我最近跑得怎么样？", "session_key": null }
```

第一次 `session_key` 传 null，响应里会给一个；之后追问要带同一个 `session_key`（默认只带最近 12 条消息）。

```json
{
  "session_key": "a1b2c3d4e5f6",
  "answer": "最近 10 次里最长的是 11月14日的 30 公里长跑……",
  "tool_calls": [{"name": "list_recent_runs", "args": {"days": 30}, "round": 1},
                 {"name": "search_kb", "args": {"query": "心率漂移"}, "round": 2}],
  "rounds": 3,
  "usage": {"prompt_tokens": 1420, "completion_tokens": 380}
}
```

- 后端最多让模型查 4 轮（`rounds` 就是实际轮数），防止无限花钱。
- 问**数据类**问题（提到跑步、距离、心率、活动、日期、id 等）时，第一轮会强制模型先调工具
  （`tool_choice=required`），所以这类问题的 `rounds` 至少是 2 —— 这是为了防止它顺着上一轮的表格
  凭空编数据（实测过：不强制时会自己补一张 id 对不上的表）。闲聊（"你好"）不受影响，仍是 1 轮。
- `tool_calls` 可以忽略，也可以拿来显示"它查了什么"（透明度好，用户更信）。
- 一次聊天通常是 2~4 次模型调用，比 analyze 贵 2~3 倍。
- **它现在能查知识库**：第 6 个工具 `search_kb(query)`，问"心率漂移多少算正常""周跑量涨多少安全"
  这类标准问题时它会先去查那 184 篇跑步资料，再回答。同一次对话最多真查 2 次
  （第 3 次后端直接拦住，让它用已有信息回答），实测"心率漂移 8% 正常吗"= `rounds: 2`、`prompt_tokens: 3959`。
- 历史记录：`GET /ai/chat/{session_key}` → `{session_key, total, items:[{id, role, content, tool_calls, usage, rounds, created_at}]}`。
  其中 `tool_calls / usage / rounds` 只有 assistant 消息有值（前端可以画成"本次查询：最近跑步记录 → 这次跑步细节"）：
  ```json
  {
    "role": "assistant",
    "content": "## 最近 5 次跑步……",
    "tool_calls": [{"name": "list_recent_runs", "args": {"limit": 5}, "round": 1},
                   {"name": "get_run_detail", "args": {"activity_id": 141}, "round": 2}],
    "usage": {"prompt_tokens": 10200, "completion_tokens": 401, "total_tokens": 10601},
    "rounds": 3
  }
  ```
  `usage` 是这次回答**所有轮次累加**的消耗（工具调用每轮都算钱）；`rounds` 是模型查了几轮。
  每条 `tool_calls` 都带 `round`（第几轮调用的）：模型一次回复可以**并行**要好几个工具，
  同一个 `round` 就是同一批，前端可以按 `round` 分组显示。
  老记录没有 `round` 这个键（当时还没存），前端按可选字段处理。
- **想要"边想边说"用 `POST /ai/chat/stream`**（body 完全一样），见下面流式一节。

### 聊天教练（流式：边查边说）

`POST /ai/chat/stream`，body 和 `/ai/chat` 一样。返回 `text/event-stream`，每帧 `data: {json}\n\n`。

| `type` | 说明 | 关键字段 |
| --- | --- | --- |
| `start` | 立刻发（~50ms），用来拿到 `session_key` | `session_key`、`rounds_max` |
| `tool` | 每次查数据前发，用来显示"正在干嘛" | `name`、`label`（中文）、`round` |
| `ping` | 静默超过 5 秒发一次，只用来保活 | —— |
| `delta` | 回答正文的增量 | `text` |
| `done` | 结束，`answer` 是完整文本（用它覆盖气泡做保底） | `answer`、`rounds`、`usage`、`tool_calls` |
| `error` | 出错 | `message` |

```
data: {"type": "start", "session_key": "7bcb654b55e2", "rounds_max": 4}

data: {"type": "tool", "name": "list_recent_runs", "label": "正在查最近的跑步记录", "round": 1}

data: {"type": "delta", "text": "## 最近 10 次跑步\n"}

data: {"type": "done", "answer": "……", "session_key": "7bcb654b55e2",
       "rounds": 3, "usage": {"prompt_tokens": 11234, "completion_tokens": 624},
       "tool_calls": [{"name": "list_recent_runs", "args": {}, "round": 1}]}
```

- `tool_calls` 里也带 `round`，和上面的 `tool` 帧一致（同一 `round` = 模型同一批并行要的工具）。

- 实测：首帧 0.05s，`tool` 帧 2.2s / 3.3s，第一个字 6.1s，共 21 段 delta。
- 前端：`EventSource` 带不了 `Authorization` 头，H5 用 `fetch` + `body.getReader()` 按 `\n\n` 切帧；
  原生 App 端 `uni.request({enableChunked:true})` + `onChunkReceived` **未在本项目实测**，
  建议先用 `/ai/run/{id}/analyze/stream` 验证能否收到多帧。
- 断开也安全：后端会把已经吐出来的半截存进库（末尾带"（回答中断）"），下次追问能接上。

### 会话列表（做"历史对话"页面必须先调它）

`GET /ai/chat/sessions?limit=20`（`limit` 1~100，默认 20，新的排前面）

```json
{
  "total": 3,
  "items": [
    {
      "id": 12,
      "session_key": "2461eda490aa",
      "title": "我跑步心率漂移8%，这样算正常吗？",
      "summary": "目标：日常训练咨询，暂无比赛日期\n已确认：心率漂移8%属中等水平…\n注意：静息心率无诊断阈值…",
      "total": 8,
      "last_message": "之前聊了三件事：你的心率漂移 8% 属于中等水平、静息心率 58 在运动员正常区间……",
      "last_role": "assistant",
      "started_at": "2026-12-01T20:35:41.311921",
      "ended_at": "2026-12-02T13:09:06.004510",
      "updated_at": "2026-12-02T13:09:06.004510"
    }
  ]
}
```

- `session_key` 只在发消息时返回过一次，**前端要做历史列表就必须先调这个接口**，
  否则关掉页面就再也找不到它。
- `title` = 会话标题：`title_source=manual`（你改过）或 `ai`（模型概括，≤12 字）时就是它；
  还没生成时是"第一条提问截 30 字"；`last_message` = 最后一条（超 60 字截断）；
  `total` 是消息条数（一问一答算 2 条）。够渲染侧边栏，不用再补请求。
- `started_at` / `ended_at` = 这个会话第一句、最后一句的时间（前端可以直接显示"12月1日–12月2日"）。
- `summary` = **对话概要**，见下一节。
- 打开某个会话：拿 `session_key` 去 `GET /ai/chat/{session_key}`；继续追问：
  `POST /ai/chat` 时把同一个 `session_key` 带上。

### 改标题 / 删会话 / 删对话

```http
PATCH /ai/chat/{session_key}
{ "title": "半马备赛计划" }
```

```json
{ "session_key": "2461eda490aa", "title": "半马备赛计划", "detail": "标题已更新" }
```

| 状态码 | 情况 |
|---|---|
| 200 | 改好了（改过之后系统不会再自动覆盖这个标题） |
| 404 | `找不到这个会话` |
| 422 | 标题为空、全是空格、或超过 30 字 |

**删会话**（整个对话连消息一起删）：

```http
DELETE /ai/chat/sessions
{ "session_keys": ["2461eda490aa", "8f3c1b7d2e11"] }
```

```json
{ "deleted": 2 }
```

- 一次最多 50 个；只传 1 个就是删单条会话。
- `deleted` 只算**真的删掉**的（传了不存在的 key 不报错、也不计数）。
- 删的是"会话 + 里面所有消息"两份数据，删完 `GET /ai/chat/{session_key}` 返回 `total: 0`。
- 只能删自己的；删别人的 key 会返回 `{"deleted": 0}`。

**删对话消息**（只删某几条，会话还在）：

```http
DELETE /ai/chat/messages
{ "message_ids": [128, 129] }
```

```json
{ "deleted": 2 }
```

- `message_ids` 来自 `GET /ai/chat/{session_key}` 返回的 `items[].id`；一个就是单条，多个最多 200 个。
- 删完后端会自动重算这个会话的 `total` / `ended_at`，列表页不会出现"显示 8 条其实只剩 5 条"。
- 一个会话的消息被删光后，会话本身也会自动消失（列表里不再出现）。
- 只能删自己的消息；别人的 id 会返回 `{"deleted": 0}`。

> ⚠️ 旧的 `POST /ai/chat/delete` 已下线（改成 `DELETE /ai/chat/sessions`），前端记得改。

### 对话概要（`summary`）是什么

聊天时后端只喂给模型最近 12 条消息，更早的会掉出窗口。
为了不让它"失忆"，后端每攒够 12 条新消息，就把【旧摘要 + 这 12 条】重写成一段
**不超过 300 字**的新摘要，存进 `chat_session.summary`，之后每轮都随 system 一起发给模型。

对前端的含义：

- `summary` 是**会话级的压缩记忆**，可以直接显示在列表页当"这段聊了什么"（比 `last_message` 更有信息量）。
- 它由后端自动生成，**不需要也不应该由前端写**；刚建的新会话 `summary` 是空字符串
  （还没攒够 12 条），属正常。
- 生成是后台任务，不占聊天响应时间；失败会自动重试，前端不用管。
- 摘要只记"聊过什么方向 + 关键数字"，具体某次跑步的明细仍然要调接口查。

---

## 6. uni-app x 里怎么发请求

推荐先写一个统一封装，所有接口都走它（自动带 token、自动处理 401）：

```ts
// uts 里不能直接用 any，这里用 UTSJSONObject 承载请求体/返回体
const BASE_URL = 'http://192.168.1.5:8000' // 真机调试改成自己电脑的局域网 IP

export function request(
  method: string,
  path: string,
  data?: UTSJSONObject | null,
  needToken: boolean = true
): Promise<UTSJSONObject> {
  return new Promise((resolve, reject) => {
    const header: UTSJSONObject = { 'Content-Type': 'application/json' }
    const token = uni.getStorageSync('token') as string
    if (needToken && token != '') {
      header['Authorization'] = `Bearer ${token}`
    }
    uni.request({
      url: BASE_URL + path,
      method: method as RequestMethod,
      data: data,
      header: header,
      success: (res) => {
        const code = res.statusCode
        if (code >= 200 && code < 300) {
          resolve(res.data as UTSJSONObject)
        } else if (code == 401) {
          uni.removeStorageSync('token')
          uni.reLaunch({ url: '/pages/login/login' })
          reject('登录已过期，请重新登录')
        } else {
          // 统一把后端的 detail 抠出来
          const body = res.data as UTSJSONObject
          const detail = body['detail']
          reject(detail != null ? detail.toString() : `请求失败（${code}）`)
        }
      },
      fail: (err) => reject('网络错误：' + err.errMsg),
    })
  })
}
```

> 用 AI 生成时，让它按你的 uni-app x 版本和目标平台（Android / Web / 小程序）把这段的类型补全；
> 这段是**思路模板**，不是能直接编译通过的最终代码。

---

## 7. 会踩的坑（踩过的都在这）

1. **PATCH 传 null 一定 422**，想清空某个资料目前做不到（以后会加专门的清空接口）。
2. **`GET /users/me/profile` 可能返回 `null`**，别当成登录失效。
3. **手机连不上后端**：九成是 (a) 用了 `127.0.0.1`，(b) 后端没用 `--host 0.0.0.0`，(c) 电脑防火墙拦了 8000 端口。
4. **Android 9 以上默认禁止明文 http**：如果打包后所有请求都失败、报 cleartext 相关错误，需要在 `manifest.json` 里允许 http（配置项名字各版本略有差异，配的时候一起确认）。开发期用真机跑 HBuilderX 通常不受影响。
5. **H5 端跨域**：后端已经加了 CORS 中间件（`app/main.py`），`.env` 的 `CORS_ORIGINS` 默认 `*`。上线前要改成具体域名。
6. **微信小程序**：要求 https + 域名白名单，`http://192.168.x.x` 一律不通。
7. **高驰授权必须在系统浏览器里做**，App 内嵌 webview 可能被高驰拒绝。
8. **同步要等几秒**，记得 loading；别在页面 `onLoad` 里自动同步（每次进页面都等 5 秒很难受）。
9. **改完密码，旧 token 还能用 7 天**（JWT 的固有限制），前端只能引导用户重新登录。
10. **时间都是本地时间**，别再手动加 8 小时。
