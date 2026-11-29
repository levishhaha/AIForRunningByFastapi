
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import (
    CaptchaRequest,
    PasswordChange,
    PasswordReset,
    ProfileOut,
    ProfileUpdate,
    TokenOut,
    UserCreate,
    UserLogin,
    UserOut,
    UserUpdate,
)
from app.services import captcha_service, user_service
from app.utils import security

# prefix="/users"：本文件所有接口地址自动加上 /users 前缀。
# 所以下面写 "" 就是 /users，写 "/{user_id}" 就是 /users/{user_id}
router = APIRouter(prefix="/users", tags=["users"])


'''获取邮箱验证码'''
@router.post("/captcha", status_code=status.HTTP_200_OK, summary="发送邮箱验证码")
async def send_captcha(data: CaptchaRequest, db: AsyncSession = Depends(get_db)) -> dict:
    # 调用方法发送验证码
    try:
        await captcha_service.create_and_send(db, data.email)
    except captcha_service.CaptchaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return {"code": 200, "detail": "验证码已发送,请到邮箱查看(5分钟内有效)"}


'''注册'''
@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="创建用户")
async def create_user(data: UserCreate, db: AsyncSession = Depends(get_db)) -> UserOut:
    # 先校验验证码，避免不太可能的情况?有可能被别人刷脚本，反复查询账号密码，占用服务器资源。小细节
    try:
        await captcha_service.verify(db, data.email, data.captcha)
    except captcha_service.CaptchaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    # 验证邮箱和密码
    if await user_service.get_user_by_email(db, data.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="该邮箱已注册")
    return await user_service.create_user(db, data)


'''登录'''
@router.post("/login", response_model=TokenOut, status_code=status.HTTP_200_OK, summary="用户登录")
async def login_user(data: UserLogin, db: AsyncSession = Depends(get_db)) -> TokenOut:
    # 验证邮箱和密码
    result = await user_service.get_user_by_email(db, data.email)
    if not (result and security.verify_password(data.password, result.password_hash)):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户密码错误")

    # 生成token
    access_token = security.create_access_token(result.id)

    return TokenOut(
        access_token=access_token,
        expires_in=settings.jwt_expire_days * 24 * 60 * 60,
        user=UserOut.model_validate(result),
    )


'''查询自己,刷新状态'''
@router.get("/me", response_model=UserOut, status_code=status.HTTP_200_OK, summary="获取当前登录用户")
async def read_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return current_user


'''修改我的昵称'''
@router.patch("/me", response_model=UserOut, status_code=status.HTTP_200_OK, summary="修改昵称")
async def update_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    return await user_service.update_user_nickname(db, current_user, data.nickname)


'''查看我的基本信息'''
@router.get("/me/profile", response_model=ProfileOut | None, status_code=status.HTTP_200_OK, summary="获取我的基本信息")
async def read_my_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileOut | None:
    profile = await user_service.get_user_profile(db, current_user)
    if profile is None:
        return None
    return ProfileOut.model_validate(profile)


'''修改我的基本信息'''
@router.patch("/me/profile", response_model=ProfileOut, status_code=status.HTTP_200_OK, summary="修改我的基本信息")
async def update_my_profile(
    data: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ProfileOut:
    profile = await user_service.save_user_profile(db, current_user, data)
    return ProfileOut.model_validate(profile)


'''修改密码，要登录，必须知道旧密码'''
@router.put("/me/password", status_code=status.HTTP_200_OK, summary="修改密码，输入旧密码")
async def change_my_password(data: PasswordChange, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> dict:
    # 验证旧密码
    if not security.verify_password(data.old_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="旧密码不正确")

    # 新旧密码不能一致
    if data.new_password == data.old_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="新密码不能和旧密码相同")

    await user_service.set_user_password(db, current_user, data.new_password)

    return {"code": 200, "detail": "密码已修改，请用新密码重新登录"}


'''忘记密码：用邮箱验证码重置（不需要登录）'''
@router.post("/reset-password", status_code=status.HTTP_200_OK, summary="忘记密码（验证码重置）")
async def reset_password(data: PasswordReset, db: AsyncSession = Depends(get_db)) -> dict:
    # 校验验证码
    try:
        await captcha_service.verify(db, data.email, data.captcha)
    except captcha_service.CaptchaError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    # 用户是否存在
    user = await user_service.get_user_by_email(db, data.email)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该邮箱未注册")

    await user_service.set_user_password(db, user, data.new_password)
    return {"code": 200, "detail": "密码已重置，请用新密码登录"}