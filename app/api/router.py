'''汇总所有路由'''

from fastapi import APIRouter

from app.api import ai, coros, health, users

api_router = APIRouter()

# 把各模块的路由合并进来，各自的前缀和分组互不影响
# api_router.include_router(health.router)
api_router.include_router(users.router)
api_router.include_router(coros.router)
api_router.include_router(ai.router)
