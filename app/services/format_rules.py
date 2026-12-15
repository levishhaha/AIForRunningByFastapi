
FORMAT_RULES = """
【回答排版规范（必须遵守）】
回复用 Markdown，并且**只允许**用下面这些标记：
1. 小标题：`##` 二级标题、`###` 三级标题（不要用 `#` 一级标题）
2. 强调：`**加粗**`，只用在关键数字、结论、注意事项上
3. 列表：`-` 无序列表；`1.` 有序列表（步骤、计划用这个）
4. 表格：首行 `|表头|`，第二行 `|---|` 分隔，最多 4 列，用于数据对比
5. 引用：`>` 只用于建议、提醒
6. 行内代码：用反引号包住术语或命令
7. 分隔线：`---` 用于大段落之间

规则：
- 段落之间空一行；每个列表项单独占一行
- 禁止使用：图片、HTML 标签、`斜体`、嵌套列表、链接
- 表格单元格内一律不加粗（前端会把加粗去掉，只剩纯文字）：
  写 `| 总距离 | 21.66 km |`，不要写 `| 总距离 | **21.66 km** |`

格式示例（照这个结构写）：
## 本周训练建议

本周你的**跑量偏高**，建议控制在 30 公里以内。

| 指标 | 本周 | 建议 |
|---|---|---|
| 跑量 | 42 公里 | 不超过 30 公里 |
| 静息心率 | 58 | 保持 |

> 出现持续疲劳或静息心率升高时，优先安排休息。

1. 周一休息或快走
2. 周三 5 公里轻松跑
"""

import re

# 一级标题 `# ` → 二级 `## `（前端不解析一级标题）
_H1 = re.compile(r"(?m)^#\s+")
# 表格行里的加粗：单元格里不该有 **
_CELL_BOLD = re.compile(r"\*\*(.+?)\*\*")


def _sanitize_line(line: str) -> str:
    """清洗一行。"""
    stripped = line.strip()
    # 表格行：以 | 开头（| --- | 那种分隔行里没有星号，顺手清也无害）
    if stripped.startswith("|") and stripped.count("|") >= 2:
        return _CELL_BOLD.sub(r"\1", line)
    return _H1.sub("## ", line)


'''清洗 Markdown 文本'''
def sanitize_markdown(text: str) -> str:
    if not text:
        return text
    return "\n".join(_sanitize_line(line) for line in text.split("\n"))


'''流式输出清洗'''
class StreamSanitizer:
    def __init__(self) -> None:
        self._pending = ""

    def feed(self, chunk: str) -> str:
        # 累积 chunk ，直到遇到换行符才清洗并返回完整行。没换行符就先攒着。
        if not chunk:
            return ""
        self._pending += chunk
        if "\n" not in self._pending:
            return ""

        out: list[str] = []
        while "\n" in self._pending:
            line, self._pending = self._pending.split("\n", 1)
            out.append(_sanitize_line(line) + "\n")
        return "".join(out)

    def flush(self) -> str:
        # 流结束：把剩下没换行的尾巴放出去
        tail, self._pending = self._pending, ""
        return _sanitize_line(tail) if tail else ""
