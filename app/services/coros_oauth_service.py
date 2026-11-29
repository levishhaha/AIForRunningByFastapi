"""
高驰官方 OAuth 2.0 授权流程。
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import secrets
import time
from urllib.parse import urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.coros_account import CorosAccount
from app.utils import crypto

logger = logging.getLogger(__name__)


'''高驰授权相关错误'''
class CorosAuthError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


# 正在授权中的请求：{ state: {"user_id":…, "verifier":…, "expire":…} }
_PENDING: dict[str, dict] = {}
_PENDING_TTL = 600  # 10 分钟内必须完成授权


'''清除已经过期的key'''
def _clean_expired() -> None:
    now = time.time()
    for key in [k for k, v in _PENDING.items() if v["expire"] < now]:
        _PENDING.pop(key, None)


def _b64url(raw: bytes) -> str:
    """base64url 编码，并去掉末尾的 '='（PKCE 要求不带填充）。"""
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


'''生成高驰的授权页地址'''
def build_authorize_url(user_id: int) -> str:
    if not settings.coros_configured:
        raise CorosAuthError("还没配置 COROS_CLIENT_ID，请先在 .env 里填上", 503)

    _clean_expired()

    verifier = _b64url(secrets.token_bytes(48))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    state = secrets.token_urlsafe(24)

    # 记住"这次授权是哪个用户点的、verifier 是什么"
    _PENDING[state] = {
        "user_id": user_id,
        "verifier": verifier,
        "expire": time.time() + _PENDING_TTL,
    }

    params = {
        "response_type": "code",
        "client_id": settings.coros_client_id,
        "redirect_uri": settings.coros_redirect_uri,
        "scope": settings.coros_scope,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        # resource 告诉高驰"这个 token 是给哪个服务用的"，换 token 时还要再带一次
        "resource": settings.coros_mcp_url,
    }
    #                                           urlencode(params)将字典拼接成key=value&key=value
    return f"{settings.coros_oauth_issuer}/oauth2/authorize?{urlencode(params)}"


'''查一下 state 对应的是哪个用户并删除 state'''
def pop_pending(state: str) -> dict:
    _clean_expired()
    item = _PENDING.pop(state, None)
    if item is None:
        raise CorosAuthError("授权状态已失效，请重新点一次「连接高驰」")
    return item


async def _post_token(payload: dict) -> dict:
    """向高驰换 token """
    url = f"{settings.coros_oauth_issuer}/oauth2/token"
    async with httpx.AsyncClient(timeout=settings.coros_timeout) as client:
        resp = await client.post(url, data=payload)

    if resp.status_code != 200:
        logger.error("高驰换 token 失败 %s: %s", resp.status_code, resp.text[:300])
        raise CorosAuthError(f"高驰授权失败：{resp.text[:200]}", 502)

    data = resp.json()
    if not data.get("access_token"):
        logger.error("高驰返回里没有 access_token: %s", data)
        raise CorosAuthError("高驰授权失败：没有拿到 token", 502)
    return data


'''用户授权回来后，用 code 换 token'''
async def exchange_code(code: str, state: str) -> tuple[int, dict]:
    """返回 (user_id, token 响应)。"""
    pending = pop_pending(state)

    data = await _post_token(
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings.coros_redirect_uri,
            "client_id": settings.coros_client_id,
            "code_verifier": pending["verifier"],
            "resource": settings.coros_mcp_url,
        }
    )
    return pending["user_id"], data


'''把 token 存起来（加密后入库，一个用户一条，有就更新）'''
async def save_account(db: AsyncSession, user_id: int, token_data: dict) -> CorosAccount:
    result = await db.execute(
        select(CorosAccount).where(CorosAccount.user_id == user_id)
    )
    account = result.scalar_one_or_none()
    if account is None:
        account = CorosAccount(user_id=user_id)
        db.add(account)

    account.access_token = crypto.encrypt(token_data["access_token"])
    if token_data.get("refresh_token"):
        account.refresh_token = crypto.encrypt(token_data["refresh_token"])
    account.scope = token_data.get("scope")
    account.expires_at = _expire_at(token_data.get("expires_in"))

    # 记一下这是"高驰的哪个用户"（刷新 token 时也顺手更新；新 token 里没有 sub 就保留旧值）
    coros_user_id = _jwt_subject(token_data["access_token"])
    if coros_user_id:
        account.coros_user_id = coros_user_id

    await db.commit()
    await db.refresh(account)
    return account


def _expire_at(expires_in: object):
    """把"多少秒后过期"换成具体时间点。"""
    from datetime import datetime, timedelta

    try:
        seconds = int(expires_in)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    return datetime.now() + timedelta(seconds=seconds)


def _jwt_subject(token: str) -> str | None:
    """从 access_token 里读出高驰那边的用户标识"""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)  # base64 少了补位就解不了
        claims = json.loads(base64.urlsafe_b64decode(payload))
    except (IndexError, ValueError):
        return None
    sub = claims.get("sub")
    return str(sub) if sub else None


async def get_account(db: AsyncSession, user_id: int) -> CorosAccount | None:
    result = await db.execute(
        select(CorosAccount).where(CorosAccount.user_id == user_id)
    )
    return result.scalar_one_or_none()


'''拿一个还能用的 access_token，快过期了就自动刷新'''
async def get_valid_access_token(db: AsyncSession, user_id: int) -> str:
    from datetime import datetime, timedelta

    account = await get_account(db, user_id)
    if account is None:
        raise CorosAuthError("未连接高驰账号", 400)

    still_valid = (
        # 判断60秒后是否过期(提前60秒，避免使用中途过期)
        account.expires_at is not None
        and account.expires_at > datetime.now() + timedelta(seconds=60)
    )
    if still_valid:
        token = crypto.decrypt(account.access_token)
        if token:
            return token

    refresh_token = crypto.decrypt(account.refresh_token or "")
    if not refresh_token:
        raise CorosAuthError("高驰授权已过期", 401)

    data = await _post_token(
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": settings.coros_client_id,
            "resource": settings.coros_mcp_url,
        }
    )
    await save_account(db, user_id, data)
    return data["access_token"]
