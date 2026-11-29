
import app.models  # import app.models会执行__init__.py，__init__.py有导入user.py的模块，user.py被加载将表注册到Base.metadata，才能create_all
from app.db.base import Base
from app.db.session import async_engine


'''建表函数'''
async def init_models() -> None:
    # begin() 表示开一个事务：成功自动提交，出错自动回滚
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
