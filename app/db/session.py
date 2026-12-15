from collections.abc import AsyncGenerator  # AsyncGenerator 只用于类型标注，告诉 IDE "这是异步生成器"，不影响运行

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from app.core.config import settings


'''创建异步数据库引擎'''
async_engine = create_async_engine(
    settings.database_url,  # 数据库地址
    echo=settings.sql_echo,  # True 时在控制台打印每条 SQL
    pool_size=settings.pool_size,  # 连接池常备连接数
    max_overflow=settings.max_overflow,  # 高峰期允许临时多开几个
    # 用之前先试一下这条连接还活着（SELECT 1）；死了就换一条。
    # 为什么需要：流式接口被前端断开时，正在跑的查询会被取消，底层连接可能被
    # aiosqlite 关掉但连接池还当它是好的，下个请求就会撞 "no active connection"。
    pool_pre_ping=True,
)

'''数据库会话工厂'''
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,  # 绑定异步数据库引擎
    class_=AsyncSession,  # 生产出来的对象类型
    expire_on_commit=False,  # 提交后会话不过期任然能使用，减少数据库查询次数
)

'''获取数据库方法(手动提交)'''
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


'''获取数据库方法(自动提交)'''
async def get_db_auto() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise

