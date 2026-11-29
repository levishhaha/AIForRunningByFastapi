"""用户相关的数据库操作。"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserProfile
from app.schemas.user import ProfileUpdate, UserCreate
from app.utils.security import hash_password


'''按邮箱查用户'''
async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


'''按主键查用户'''
async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    return await db.get(User, user_id)


'''设置新密码（内部负责转哈希）'''
async def set_user_password(db: AsyncSession, user: User, new_password: str) -> None:
    """改密码、重置密码都调它，所以只写一处。

    为什么不直接在接口里写 user.password_hash = hash_password(...)？
        1. 两处共用，规则不会跑偏（以后加"不能和最近 3 次相同"只改这里）
        2. 以后想把 SHA-256 换成 bcrypt，也只改这一行
    """
    user.password_hash = hash_password(new_password)
    await db.commit()


'''分页查询用户列表。'''
async def list_users(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[User]:
    result = await db.execute(select(User).order_by(User.id).offset(skip).limit(limit))
    return list(result.scalars().all())  # scalars().all(),把结果集里那一列全部取出来，变成一个列表


'''创建用户，密码先转哈希再入库。'''
async def create_user(db: AsyncSession, data: UserCreate) -> User:
    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)  # 提交后查询，拿到用户信息
    return user


'''修改昵称'''
async def update_user_nickname(db: AsyncSession, user: User, nickname: str) -> User:
    user.nickname = nickname
    await db.commit()
    await db.refresh(user)  # 提交后查询，拿到用户信息
    return user


'''取用户基本资料'''
async def get_user_profile(db: AsyncSession, user: User) -> UserProfile | None:
    return user.profile


'''保存用户基本资料，有就改，没有就新建'''
async def save_user_profile(db: AsyncSession, user: User, data: ProfileUpdate) -> UserProfile:
    # model_dump方法把data变为字典，exclude_unset=True去掉前端没有上传的值。
    fields = data.model_dump(exclude_unset=True)

    profile = user.profile
    # 没有表就建表
    if profile is None:
        profile = UserProfile()
        user.profile = profile

    for key, value in fields.items():
        # 逐一传值。setattr方法还挺便捷的，就是没听过这个方法，孤陋寡闻了
        setattr(profile, key, value)

    await db.commit()
    await db.refresh(profile)
    return profile


    
