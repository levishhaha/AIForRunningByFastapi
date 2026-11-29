"""基础接口：根路径和健康检查。

【APIRouter 是什么】
把"一组相关接口"装进一个盒子，最后在 api/router.py 里统一挂到 app 上。
好处：接口多了不会全堆在 main.py 里，一个模块一个文件。

【装饰器怎么读】
    @router.get("/health", summary="健康检查")
    def health_check(): ...
读作："当有人用 GET 方法访问 /health 时，执行下面这个函数"。
函数名随便起，真正决定地址的是引号里的路径。

【为什么要有 /health】
部署到服务器后，监控工具（或负载均衡）要确认"服务还活着没"。
一个不查数据库、不干重活、永远快速返回的接口最适合干这个。
"""

from fastapi import APIRouter

# tags 只影响 /docs 文档里的分组显示，让接口按"health"、"users"分块展示
router = APIRouter(tags=["health"])


# 返回类型写成 dict，返回的字典会被 FastAPI 自动转成 JSON
@router.get("/", summary="根路径")
def read_root() -> dict:
    # 这里故意没写 async：函数里没有 await 操作（不查库、不请求外部）。
    # FastAPI 两种都支持：async def 跑在事件循环里；
    # 普通 def 会被丢到线程池里执行 —— 所以有阻塞代码（比如 requests 请求、time.sleep）
    # 千万别写成 async def，否则会把整个服务器卡住。
    return {"message": "Hello, FastAPI Runner!", "status": 200}


@router.get("/health", summary="健康检查")
def health_check() -> dict:
    return {"status": "ok"}
