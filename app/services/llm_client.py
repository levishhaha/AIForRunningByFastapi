"""调大模型的最小封装（OpenAI 兼容接口）。

为什么单独一个文件：
    换模型只改 .env 里的 LLM_BASE_URL / LLM_MODEL / LLM_API_KEY 三行，
    业务代码（ai_service、api/ai.py）一行都不用动。

这个文件只负责"发请求、把回答取出来"，不做任何业务判断：
    - 不拼提示词（那是 ai_service 的事）
    - 不解析业务格式（将来要 JSON 由调用方自己 json.loads）
"""
import json
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class LlmError(Exception):
    """调用大模型失败时抛这个。

    带 detail（给前端看的一句话）和 status_code（默认 502 = 上游出错）。
    和 project 里的 CaptchaError / CorosError 一个套路：service 抛，api 层转 HTTPException。
    """

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }


async def chat(
    messages: list[dict],
    *,
    json_mode: bool = False,
    temperature: float | None = None,
) -> tuple[str, dict]:
    """问模型一句话，返回 (回答文本, 用量信息)。

    messages 的格式和 OpenAI 一样：
        [{"role": "system", "content": "你是跑步教练…"},
         {"role": "user",   "content": "这次跑步的数据是…"}]

    json_mode=True 时会要求模型只输出 JSON 对象（response_format）。
    注意：开了它就必须在提示词里出现 "json" 这个词，否则有些服务商会报错。
    """
    if not settings.llm_configured:
        # 503 = 服务端还没准备好，不是用户的错
        raise LlmError("还没配置大模型：请在 .env 里填 LLM_API_KEY", status_code=503)

    body: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature if temperature is None else temperature,
        "max_tokens": settings.llm_max_tokens,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if settings.llm_disable_thinking:
        # MiMo 特有：不写这段它会先吐几千字"内心独白"（reasoning_content），
        # 又慢又费 token。换成别的服务商如果不认这个参数，把 LLM_DISABLE_THINKING 设成 False。
        body["thinking"] = {"type": "disabled"}

    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    # 模型偶尔会返回空 content（思考太长被挤掉 / 上游抖动）。这种错重试一次基本就好。
    for attempt in (1, 2):
        try:
            async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
                resp = await client.post(url, headers=_headers(), json=body)
        except httpx.HTTPError as exc:
            # 网络层失败（DNS / 超时 / 连不上）：详细信息进日志，前端只看到一句人话
            logger.exception("调用大模型失败（网络层）")
            raise LlmError(f"连不上大模型服务：{type(exc).__name__}") from exc

        if resp.status_code != 200:
            # 服务商报错时一般是 {"error": {"message": "..."}}，尽量把原因掏出来
            message = resp.text[:500]
            try:
                message = (resp.json().get("error") or {}).get("message") or message
            except ValueError:
                pass
            logger.error("大模型返回 %s：%s", resp.status_code, message)
            raise LlmError(f"大模型返回错误（{resp.status_code}）：{message[:200]}")

        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise LlmError("大模型没有返回任何内容")
        content = ((choices[0].get("message") or {}).get("content") or "").strip()
        if content:
            # usage 里有 prompt_tokens / completion_tokens，方便你算花了多少钱
            return content, data.get("usage") or {}

        logger.warning("大模型返回空回答（第 %s 次），finish_reason=%s", attempt, choices[0].get("finish_reason"))

    raise LlmError("大模型连续两次返回空回答，换个时间再试")


async def chat_stream(
    messages: list[dict],
    *,
    temperature: float | None = None,
    holder: dict | None = None,
):
    """流式版本：模型吐出一点，我们就 yield 一点。

    和 chat() 的区别：
        chat()      → 等模型全部写完，一次性返回（用户干等 3~10 秒）
        chat_stream → 边写边给（1 秒内就能看到第一个字）

    用法：
        holder = {}
        parts = []
        async for delta in chat_stream(messages, holder=holder):
            parts.append(delta)
            ...把 delta 发给前端...
        print(holder["usage"])   # 结束后才有用量

    holder 是个"空字典"，函数结束时会把 usage 塞进去 ——
    因为 Python 的生成器没法 return 值（yield 和 return 不能同时带东西），
    只能靠这种"传个盒子进来、我往里放结果"的办法。
    """
    if not settings.llm_configured:
        raise LlmError("还没配置大模型：请在 .env 里填 LLM_API_KEY", status_code=503)

    body: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature if temperature is None else temperature,
        "max_tokens": settings.llm_max_tokens,
        "stream": True,  # 关键：告诉服务商"别等写完，一点一点发给我"
        # 流式模式下 usage 默认不返回，要显式要一下（不支持的商会忽略这个字段）
        "stream_options": {"include_usage": True},
    }
    if settings.llm_disable_thinking:
        body["thinking"] = {"type": "disabled"}

    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
            async with client.stream("POST", url, headers=_headers(), json=body) as resp:
                if resp.status_code != 200:
                    raw = await resp.aread()
                    message = raw.decode("utf-8", "ignore")[:500]
                    try:
                        message = (json.loads(message).get("error") or {}).get("message") or message
                    except ValueError:
                        pass
                    logger.error("大模型流式返回 %s：%s", resp.status_code, message)
                    raise LlmError(f"大模型返回错误（{resp.status_code}）：{message[:200]}")

                # SSE 协议：一行一行来，每行形如  data: {"choices":[{"delta":{"content":"你"}}]}
                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        obj = json.loads(data)
                    except ValueError:
                        continue

                    if obj.get("usage"):
                        if holder is not None:
                            holder["usage"] = obj["usage"]

                    choices = obj.get("choices") or []
                    if not choices:
                        continue
                    delta = (choices[0].get("delta") or {}).get("content") or ""
                    if delta:
                        yield delta
    except httpx.HTTPError as exc:
        logger.exception("调用大模型失败（网络层，流式）")
        raise LlmError(f"连不上大模型服务：{type(exc).__name__}") from exc


async def chat_with_tools(
    messages: list[dict],
    tools: list[dict],
    *,
    temperature: float | None = None,
) -> tuple[dict, dict]:
    """带工具（function calling）的一次调用，返回 (模型这条消息, usage)。

    返回的 message 可能是两种：
        1. {"role":"assistant","content":"答案"}  → 模型觉得不用查数据，直接答
        2. {"role":"assistant","tool_calls":[...]} → 模型要你先去查点东西

    tools 的格式是 OpenAI 那一套：
        [{"type":"function","function":{"name":"...","description":"...","parameters":{...}}}]
    """
    if not settings.llm_configured:
        raise LlmError("还没配置大模型：请在 .env 里填 LLM_API_KEY", status_code=503)

    body: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto",  # 让模型自己决定要不要查
        "temperature": settings.llm_temperature if temperature is None else temperature,
        "max_tokens": settings.llm_max_tokens,
    }
    if settings.llm_disable_thinking:
        body["thinking"] = {"type": "disabled"}

    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
            resp = await client.post(url, headers=_headers(), json=body)
    except httpx.HTTPError as exc:
        logger.exception("调用大模型失败（网络层，带工具）")
        raise LlmError(f"连不上大模型服务：{type(exc).__name__}") from exc

    if resp.status_code != 200:
        message = resp.text[:500]
        try:
            message = (resp.json().get("error") or {}).get("message") or message
        except ValueError:
            pass
        logger.error("大模型返回 %s：%s", resp.status_code, message)
        raise LlmError(f"大模型返回错误（{resp.status_code}）：{message[:200]}")

    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        raise LlmError("大模型没有返回任何内容")
    return choices[0].get("message") or {}, data.get("usage") or {}


async def chat_stream_events(
    messages: list[dict],
    tools: list[dict] | None = None,
    *,
    temperature: float | None = None,
    tool_choice: str | None = None,
):
    """流式 + 工具：边吐字边告诉你要调哪些工具。

    为什么不用现成的 chat_stream：它只会 yield 文本，工具调用全被丢掉了。

    这个函数 yield 三种事件（元组，第一个元素是类型）：
        ("delta", "一段文字")                    → 前端立刻显示
        ("tool_calls", [{id,name,arguments},…])  → 模型要查数据，你先去查
        ("usage", {"prompt_tokens": …})          → 结束时给一次

    顺序保证：delta 可能很多次，tool_calls 最多一次且在流末尾，usage 最后。
    一次调用里要么"有 tool_calls 没内容"，要么"有内容没 tool_calls"，
    两种都正常（模型要么回答，要么查数据）。

    工具参数的坑（这是流式最麻烦的地方）：
        非流式时 arguments 是一个完整 JSON 字符串；流式时它被切成好几段发过来，
        每段都带一个 index（第几个工具调用）。所以必须按 index 累积字符串，
        等流结束再 json.loads，不能每来一段就解析。
    """
    if not settings.llm_configured:
        raise LlmError("还没配置大模型：请在 .env 里填 LLM_API_KEY", status_code=503)

    body: dict = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature if temperature is None else temperature,
        "max_tokens": settings.llm_max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tools:
        body["tools"] = tools
        # tool_choice 默认 "auto"（模型自己决定查不查）；
        # 传 "required" 就是强制它必须先调一个工具 —— 用来治"忘了查就编数据"
        body["tool_choice"] = tool_choice or "auto"
    if settings.llm_disable_thinking:
        body["thinking"] = {"type": "disabled"}

    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    # 按 index 攒工具调用；键是 index，值是 {id,name,arguments}
    slots: dict[int, dict] = {}
    usage: dict = {}

    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout) as client:
            async with client.stream("POST", url, headers=_headers(), json=body) as resp:
                if resp.status_code != 200:
                    raw = await resp.aread()
                    message = raw.decode("utf-8", "ignore")[:500]
                    try:
                        message = (json.loads(message).get("error") or {}).get("message") or message
                    except ValueError:
                        pass
                    logger.error("大模型流式返回 %s：%s", resp.status_code, message)
                    raise LlmError(f"大模型返回错误（{resp.status_code}）：{message[:200]}")

                async for line in resp.aiter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        obj = json.loads(data)
                    except ValueError:
                        continue

                    if obj.get("usage"):
                        usage = obj["usage"]

                    choices = obj.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}

                    text = delta.get("content") or ""
                    if text:
                        yield ("delta", text)

                    for piece in delta.get("tool_calls") or []:
                        index = piece.get("index")
                        if index is None:
                            index = 0
                        slot = slots.setdefault(index, {"id": "", "name": "", "arguments": ""})
                        if piece.get("id"):
                            slot["id"] = piece["id"]
                        function = piece.get("function") or {}
                        if function.get("name"):
                            slot["name"] = function["name"]
                        if function.get("arguments"):
                            slot["arguments"] += function["arguments"]
    except httpx.HTTPError as exc:
        logger.exception("调用大模型失败（网络层，流式+工具）")
        raise LlmError(f"连不上大模型服务：{type(exc).__name__}") from exc

    if slots:
        calls = [slots[i] for i in sorted(slots)]
        yield ("tool_calls", calls)
    if usage:
        yield ("usage", usage)
