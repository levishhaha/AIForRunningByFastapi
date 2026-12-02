import logging  # 只用来在启动时提醒"你还没配 JWT 密钥"
from pathlib import Path
# BaseSettings = "读取填充字段的基类"；SettingsConfigDict = 读取规则
from pydantic_settings import BaseSettings, SettingsConfigDict


# 动态数据库路径
APP_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_FILE = APP_DIR / "db" / "dbForRun.db"

# 高驰 FIT 原件存放目录
FIT_DIR = APP_DIR / "data" / "fit"

# 跑步知识库：所有生成物统一放在 docs/kb/ 下
#   index.json      = 切片索引（scripts/build_kb_index.py 生成，检索时读它）
#   coach_notes.md  = 蒸馏出的"判定标准表"（拼进提示词，不用检索就能用）
ROOT_DIR = APP_DIR.parent
KB_DIR = ROOT_DIR / "docs" / "kb"
KB_INDEX_FILE = KB_DIR / "index.json"
KB_NOTES_FILE = KB_DIR / "coach_notes.md"

# JWT 密钥的"开发占位符"。
DEV_JWT_SECRET = "dev-only-please-change-this-secret"


class Settings(BaseSettings):
    # model_config 是 pydantic 的固定写法，用来声明"去哪读配置"，会按照Settings中的值一一查找并添加（Settings中的值是默认值）。
    model_config = SettingsConfigDict(
        env_file=".env",  # 读项目根目录的 .env；文件不存在也不会报错
        env_file_encoding="utf-8",
        extra="ignore",  # .env 里有没定义的变量时忽略掉，不要报错
    )


    # 应用信息
    app_name: str = "AIForRunningByFastapi"
    app_version: str = "0.1.0"

    # 数据库连接地址
    database_url: str = f"sqlite+aiosqlite:///{DEFAULT_DB_FILE.as_posix()}"

    # 打印orm执行的sql语句以及报错
    sql_echo: bool = False

    # 链接池
    pool_size: int = 10
    max_overflow: int = 20

    # 邮件发送
    smtp_host: str = "smtp.qq.com"  # QQ 邮箱的 SMTP 服务器地址
    smtp_port: int = 465  # 465 是 SSL 加密端口
    smtp_user: str = ""  # 发件邮箱，例如 12345678@qq.com
    smtp_password: str = ""  # 授权码（留空 = 开发模式，验证码会打到控制台）

    # 验证码相关
    code_expire_minutes: int = 5  # 验证码有效期
    resend_interval_swconds: int = 60  # 发送验证码时间间隔
    max_fail_count: int = 3  # 可失败次数

    # JWT 登录令牌
    jwt_secret: str = DEV_JWT_SECRET  # 默认是开发占位符，配了 .env 后会被覆盖
    jwt_algorithm: str = "HS256"  # 签名算法：HMAC + SHA256。个人项目足够，速度快
    jwt_expire_days: int = 7  # token 有效期（天）。JWT 发出后无法提前作废，别设太长

    # 高驰 COROS 数据接入
    coros_client_id: str = ""
    coros_mcp_url: str = "https://mcpcn.coros.com/mcp"  # MCP服务地址
    coros_oauth_issuer: str = "https://mcpcn.coros.com"  # 授权服务器地址
    coros_redirect_uri: str = "http://127.0.0.1:8000/coros/callback"  # 必须和注册时一致
    coros_scope: str = "openid mcp.tools offline_access"  # offline_access = 给 refresh token
    coros_timeout: int = 60  # 单次调用超时秒数

    # 大模型
    llm_api_key: str = ""
    llm_base_url: str = "https://api.xiaomimimo.com/v1"
    llm_model: str = "mimo-v2.6-flash"
    llm_temperature: float = 0.3  # 越低越稳定
    llm_timeout: int = 120  # 单次等待上限（秒）
    llm_disable_thinking: bool = True
    llm_max_tokens: int = 4000  # 输出上限

    # 后台定时同步
    sync_enabled: bool = True  # 总开关
    sync_interval_minutes: int = 360  # 每6小时跑一次
    sync_days: int = 7  # 每次只回看最近7天
    # 每次顺手补几条精细数据。
    sync_enrich_limit: int = 5
    sync_health_days: int = 7  # 顺手补身体状态

    # 跨域
    cors_origins: str = "*"

    # 跑步知识库开关：关掉以后提示词里不再拼"判定标准"，聊天也不再给 search_kb 工具。
    # 留这个开关是为了做 A/B 对比——同一道题关掉前后各问一次，就能看出知识库到底有没有用。
    kb_enabled: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        """把 .env 里那串逗号分隔的地址，切成 Python 列表给中间件用。"""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def smtp_configured(self) -> bool:
        """邮箱和授权码都填了才算配置好，两个都没填就是开发模式。"""
        return bool(self.smtp_user and self.smtp_password)

    @property
    def llm_configured(self) -> bool:
        """没填 API Key 就说明大模型还没配置，接口应当直接报错而不是 500。"""
        return bool(self.llm_api_key)

    @property
    def coros_configured(self) -> bool:
        """没填 client_id 就说明还没配置高驰，接口应当直接报错而不是 500。"""
        return bool(self.coros_client_id)



settings = Settings()

# 启动时提醒一次：密钥还是开发占位符
# （这条是"安全兜底"——忘了配密钥也能跑，但日志里会明确告诉你）
if settings.jwt_secret == DEV_JWT_SECRET:
    logging.getLogger(__name__).warning(
        "你还在使用默认的 JWT 密钥，正式使用前请在 .env 里配置 JWT_SECRET"
    )
