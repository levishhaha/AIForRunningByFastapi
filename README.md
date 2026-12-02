# FastAPI 运行记录后端（AIForRunningByFastapi）

一个自用的跑步数据后端：从高驰（COROS）同步跑步记录和身体状态，存进本地 SQLite，
再用大模型做单次复盘、周复盘和聊天教练。

| 项目 | 说明 |
| --- | --- |
| 语言 | Python 3.11 |
| 框架 | FastAPI |
| ORM | SQLAlchemy 2.x（异步），驱动 aiosqlite |
| 数据库 | SQLite（`app/db/dbForRun.db`，启动时自动建表） |
| 配置 | pydantic-settings（`.env` 覆盖，见 `.env.example`） |
| 虚拟环境 | 项目根目录 `myenv/` |

## 快速开始

```powershell
# 1. 进入项目根目录（必须，代码用的是从根目录算起的绝对导入）
cd D:\MyProjects\AIForRunningByFastapi

# 2. 装依赖
.\myenv\Scripts\python.exe -m pip install -r requirements.txt

# 3. 准备配置（首次一次）
copy .env.example .env
#    打开 .env 填：SMTP_USER / SMTP_PASSWORD（QQ 邮箱授权码）、JWT_SECRET、
#    LLM_API_KEY / LLM_BASE_URL / LLM_MODEL（大模型）
#    生成 JWT_SECRET：.\myenv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"

# 4. 启动（--reload 改代码自动重启）
.\myenv\Scripts\python.exe -m uvicorn app.main:app --reload
```

- 服务地址：http://127.0.0.1:8000
- 接口文档（可直接点着调）：http://127.0.0.1:8000/docs
- 手机调试：加 `--host 0.0.0.0 --port 8000`，前端填电脑的局域网 IP

## 目录结构

```
app/
├─ main.py          # 入口：创建 app、挂路由、启动时建表
├─ core/config.py   # 全局配置（数据库、开关、连接池）
├─ db/              # 异步引擎、Session、建表
├─ models/          # 表结构定义（user、activity、daily_metrics、ai_report、chat_session…）
├─ schemas/         # 接口进出参校验
├─ services/        # 业务逻辑（高驰同步、特征计算、AI 分析、聊天）
├─ api/             # 路由（users、coros、ai）
└─ utils/           # 密码哈希/JWT、对称加密、验证码、邮件
```

分层约定：`api` 只收参数调 service，`service` 负责读写库和业务规则，
`models` 只定义表，`schemas` 只校验字段。新增模块按
model → schema → service → router 的顺序加。

## 接口一览

| 方法 | 路径 | 登录 | 说明 |
| --- | --- | :---: | --- |
| POST | `/users/captcha` | | 发邮箱验证码 |
| POST | `/users/register` | | 注册（邮箱+密码+验证码） |
| POST | `/users/login` | | 登录，返回 token（7 天） |
| GET / PATCH | `/users/me` | ✅ | 查看 / 修改昵称 |
| GET / PATCH | `/users/me/profile` | ✅ | 查看 / 修改个人资料（生日、身高、心率…） |
| PUT | `/users/me/password` | ✅ | 改密码（要旧密码） |
| POST | `/users/reset-password` | | 忘记密码（要邮箱验证码） |
| GET | `/coros/connect` | ✅ | 拿高驰授权页地址 |
| POST | `/coros/sync` | ✅ | 同步最近 N 天活动，`?days=30` |
| POST | `/coros/enrich` | ✅ | 补精细数据（分段/秒级/特征），慢，一次几条 |
| POST | `/coros/sync-health` | ✅ | 同步每日身体状态（睡眠/HRV/恢复） |
| GET | `/coros/activities` | ✅ | 活动列表 |
| GET | `/coros/activities/{id}` | ✅ | 活动详情 + 每公里分段 |
| GET | `/coros/activities/{id}/stream` | ✅ | 秒级曲线（降采样） |
| GET | `/coros/activities/{id}/route` | ✅ | GPS 轨迹（画地图） |
| GET | `/coros/daily-metrics` | ✅ | 每日身体状态列表 |
| GET | `/ai/run/{id}` / `/ai/week` / `/ai/today` | ✅ | AI 上下文包（不调模型，不花钱） |
| POST | `/ai/run/{id}/analyze` | ✅ | 大模型分析（文字 / 流式 SSE / 结构化 JSON） |
| POST | `/ai/chat` | ✅ | 聊天教练（带 5 个只读数据工具） |

> 登录接口返回 `access_token`，之后在请求头带 `Authorization: Bearer <token>`。
> 每个接口的完整请求/响应示例，直接在 http://127.0.0.1:8000/docs 上点着看最方便。

## 数据流一览

```
高驰 App ──OAuth──> /coros/sync（列表） → /coros/enrich（分段/秒级/FIT/11 个特征）
                  → /coros/sync-health（睡眠/HRV/负荷）
                  → 后台 sync_task.py 每 6 小时自动跑一轮
本地库  ──> /ai/* 上下文包 ──> 大模型（MiMo，兼容 OpenAI 接口，换家只改 .env 三行）
```

## 安全提醒

- **不要把服务暴露到公网**（单用户自用，本地没有 HTTPS）。
- `.env`（SMTP 授权码、JWT_SECRET、LLM key）已进 `.gitignore`，不要提交、不要截图外发。
  `JWT_SECRET` 泄露 = 别人可伪造任意用户登录状态；改它会让所有高驰授权作废。
- 密码用 bcrypt 哈希存储，验证码 5 分钟有效、错 3 次作废、一次性。
- 没配 SMTP 时验证码会打印到控制台（开发模式），上线前必须配好。
