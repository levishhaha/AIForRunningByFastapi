"""把敏感文字加密后存进数据库（比如高驰的 access_token / refresh_token）。

⚠️ 先分清楚两件容易混的事：
    哈希（hash）  = 单向。只能用来"验证输入对不对"，永远变不回原文 → 存密码用这个
    加密（encrypt）= 双向。能变回原文 → 存 token 用这个（我们确实要拿它去调接口）

用的是什么：
    Fernet —— Python `cryptography` 库提供的一种对称加密。
    "对称"= 加密和解密用同一把钥匙。钥匙从 JWT_SECRET 派生出来，
    所以不用再多配一个环境变量；代价是改了 JWT_SECRET，已存的 token 就解不开了
    （那就让用户重新授权一次，不影响账号本身）。
"""
import base64
import hashlib
import logging

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger(__name__)


def _fernet() -> Fernet:
    """用 JWT_SECRET 派生出 Fernet 需要的 32 字节密钥。
    """
    digest = hashlib.sha256(settings.jwt_secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


'''加密：明文 → 一堆看不懂的字符串（可逆）'''
def encrypt(plain: str) -> str:
    if not plain:
        return ""
    return _fernet().encrypt(plain.encode("utf-8")).decode("utf-8")


'''解密：加密串 → 明文。解不开就返回空字符串，不让它把接口搞崩'''
def decrypt(cipher: str) -> str:
    if not cipher:
        return ""
    try:
        return _fernet().decrypt(cipher.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        # 常见原因：换了 JWT_SECRET，或者库里是别人塞的乱码
        logger.warning("token 解密失败，可能是 JWT_SECRET 变过了，需要重新授权高驰")
        return ""
