
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.services import user_service
from app.utils.security import decode_token


# 这个有必要写，测试方便一点
bearer_scheme = HTTPBearer(auto_error=False, description="填入登录接口返回的 access_token")


'''提取token并解析成用户对象'''
async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    # 请求头没有token
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或缺少 token",
            # 规范写法401要加上这个，不加也能跑，所以不重要
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 解析出用户id
    user_id = decode_token(credentials.credentials)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="token 无效或已过期，请重新登录",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 查一遍数据库确认用户信息
    user = await user_service.get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user
