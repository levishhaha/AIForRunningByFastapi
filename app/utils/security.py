
import bcrypt  # 专门给密码做哈希的库：自带随机盐，而且故意算得慢
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings


# --------------------用户密码加密-----------------------------------------------------
_BCRYPT_MAX_BYTES = 72  # bcrypt 只认前72字节

'''把明文密码转成bcrypt哈希'''
def hash_password(raw_password: str) -> str:
    raw = raw_password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    # gensalt() 现场生成随机盐并掺进结果；hashpw 返回 bytes，decode 成 str 才能存进数据库
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("utf-8")


'''校验密码是否正确'''
def verify_password(raw_password: str, password_hash: str) -> bool:
    raw = raw_password.encode("utf-8")[:_BCRYPT_MAX_BYTES]
    try:
        return bcrypt.checkpw(raw, password_hash.encode("utf-8"))
    except ValueError:
        return False



# -------------------JWT--------------------------------------------------------------
'''把用户id打包成一段签过名的字符串token'''
def create_access_token(user_id: int) -> str:
    # 时间统一用 UTC（带时区）。为什么？jwt只认时间戳，而时间戳带时区，所以这里获得的时间要带时区，统一计算标准
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(days=settings.jwt_expire_days),
    }

    # 加密
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


'''解析token成id,失败返回None'''
def decode_token(token: str) -> int | None:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],  # PyJWT 2.x强制要求传列表
        )
    except jwt.PyJWTError:
        return None

    # sub 是字符串（见上面 encode 的注释），转回 int 才能去查数据库主键
    sub = payload.get("sub")
    if sub is None:
        return None
    try:
        return int(sub)
    except (TypeError, ValueError):
        return None
