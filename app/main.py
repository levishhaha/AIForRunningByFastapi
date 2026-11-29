'''contextlib 是 Python 自带的标准库；asynccontextmanager 是装饰器，
   作用是把"带 yield 的函数"变成能配合 async with 使用的生命周期管理器。'''
import logging
from contextlib import asynccontextmanager


from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# 模块导入
from app.api.router import api_router
from app.core.config import settings
from app.db.init_db import init_models
from app.services import sync_task

'''日志：让 logger.info(...) / logger.warning(...) 真的能打印到终端。

    不加这行的话，logger.info 会被静默丢掉（Python 默认只显示 WARNING 及以上），
    排查后台定时同步时会以为"任务没跑"，其实是日志没开。
    同时把 httpx / httpcore 调回 WARNING：它们每次请求都喊一句，太吵。
'''
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


'''“生命周期钩子”，用来在应用启动时和应用关闭时执行一些一次性操作。'''
@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_models()  # 初始数据库
    # 开一个后台任务，每隔几小时自己去高驰拉一次数据（见 services/sync_task.py）
    sync_job = sync_task.start()
    yield  # 服务启动后，该函数会执行到这段。服务停止，函数会执行yield后面部分
    await sync_task.stop(sync_job)  # 关服务时把后台任务停掉，不然会留个孤儿任务



app = FastAPI(
    title=settings.app_name,  # 文档页面标题，值来自 core/config.py
    version=settings.app_version,  # 显示在文档里的版本号
    lifespan=lifespan,  # 挂上刚才定义的生命周期
)


'''挂载路由'''
app.include_router(api_router)


'''跨域（CORS）：让浏览器里的前端（比如 uni-app x 的 H5 调试页面）能直接调这个后端。

    不加这个的话，前端请求会直接被浏览器拦下来，控制台报
    "blocked by CORS policy: No 'Access-Control-Allow-Origin' header"。
    打包成 App 后是原生请求，没有同源策略，这层配置就用不上了（但留着没坏处）。
'''
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,  # 允许哪些来源，来自 .env 的 CORS_ORIGINS
    allow_credentials=False,  # 我们用的是 Authorization 头里的 token，不用 Cookie，所以关掉
    allow_methods=["*"],  # 允许 GET/POST/PUT/PATCH/DELETE 全部方法
    allow_headers=["*"],  # 允许前端带 Authorization、Content-Type 等自定义头
)
