"""知识库检索：从 docs/kb_index.json 里挑出和问题相关的"卡片"。

先用大白话说清楚它在整个流程里的位置：

    用户问一句"我这次心率漂移 8% 正常吗？"
        ↓
    kb_service.search(问题)          ← 本文件：挑 2~3 个小节
        ↓
    拼成一段"【参考知识】…"
        ↓
    和用户数据一起塞进提示词 → 交给大模型

为什么不把 194 篇、73 万字全塞进去？
    1. 太贵：一次几十万 token，问一句几毛钱。
    2. 太慢：模型读 73 万字要十几秒。
    3. 反效果：上下文里 99% 是不相关内容时，模型反而抓不住重点。

为什么不用向量检索（embedding）？
    194 篇、773 个小节这个量级，"关键词 + 权重"已经够用，而且：
      - 不用装新依赖、不用调外部 API、不用建向量库
      - 命中/不命中的原因你能一眼看懂（调试友好）
    等到资料涨到几千篇、或者用户提问特别口语化时，再加向量也不迟。

它只做三件事：
    load()  读索引（比对修改时间，知识库更新了自动重读）
    search()  给一句话，返回相关小节
    build_block()  把小节拼成能塞进提示词的文本
"""

from __future__ import annotations

import json
import logging
import math
import re
from pathlib import Path

from app.core.config import KB_INDEX_FILE, KB_NOTES_FILE, settings

logger = logging.getLogger(__name__)

INDEX_FILE = KB_INDEX_FILE
NOTES_FILE = KB_NOTES_FILE

# 索引只在内存里存一份（795 KB，常驻内存没问题）
_cache: dict | None = None
_cache_mtime: float = 0.0


# ---------------------------------------------------------------- 中文别名表
# 用户大概率用中文提问，而知识库原文（现在）是英文，所以要把中文词翻译成英文关键词。
# 这份表就是"检索能不能命中"的关键 —— 以后发现某个词搜不到，往这里加一行就行。
# 键要用小写；值可以写多个（同义词都列上，命中任意一个都算）。
ALIASES: dict[str, list[str]] = {
    # 强度 / 心率
    "配速": ["pace"],
    "心率": ["heart rate", "hr"],
    "最大心率": ["maximum heart rate", "max hr"],
    "静息心率": ["resting heart rate"],
    "心率漂移": ["cardiac drift", "hr drift", "durability"],
    "心率区间": ["zone", "intensity zones"],
    "强度": ["intensity"],
    "阈值": ["threshold", "lactate threshold"],
    "乳酸": ["lactate"],
    "无氧": ["anaerobic"],
    "有氧": ["aerobic"],
    "最大摄氧量": ["vo2max", "vo₂max"],
    "跑步经济性": ["running economy"],
    # 训练方式
    "间歇": ["interval"],
    "节奏跑": ["tempo"],
    "轻松跑": ["easy run", "easy"],
    "长距离": ["long run"],
    "慢跑": ["easy", "jog"],
    "法特莱克": ["fartlek"],
    "坡": ["hill"],
    "跑量": ["volume", "mileage"],
    "加量": ["volume", "progression"],
    "减量": ["taper", "tapering"],
    "周期": ["periodisation", "periodization"],
    "训练计划": ["training plan", "periodisation"],
    "交叉训练": ["cross-training"],
    "力量训练": ["strength training"],
    "核心": ["core", "strength"],
    "热身": ["warm-up"],
    "拉伸": ["stretching", "mobility"],
    "跑姿": ["form", "biomechanics", "gait"],
    "步频": ["cadence"],
    "步幅": ["stride length"],
    "触地时间": ["ground contact time"],
    "垂直振幅": ["vertical oscillation"],
    # 身体 / 恢复
    "恢复": ["recovery"],
    "超量恢复": ["supercompensation"],
    "疲劳": ["fatigue"],
    "过度训练": ["overtraining"],
    "睡眠": ["sleep"],
    "压力": ["stress"],
    "晨脉": ["resting heart rate"],
    "酸痛": ["soreness", "doms"],
    "伤病": ["injury"],
    "受伤": ["injury"],
    "膝盖": ["knee", "patellofemoral"],
    "膝痛": ["knee", "patellofemoral"],
    "跟腱": ["achilles", "tendinopathy"],
    "足底": ["plantar", "fasciitis"],
    "小腿": ["calf", "shin"],
    "胫骨": ["shin", "tibial"],
    "髂胫束": ["iliotibial", "itb"],
    "崴脚": ["ankle", "sprain"],
    "感冒": ["illness", "immune"],
    "中暑": ["heat illness"],
    # 比赛
    "比赛": ["race", "racing"],
    "马拉松": ["marathon"],
    "半马": ["half marathon"],
    "越野": ["trail"],
    "超马": ["ultramarathon", "ultra"],
    "配速策略": ["pacing", "race pacing"],
    "撞墙": ["bonking", "glycogen"],
    "补给": ["fueling", "nutrition"],
    "能量胶": ["gel", "fueling"],
    "碳水": ["carbohydrate", "glycogen"],
    "补水": ["hydration", "fluid"],
    "电解质": ["electrolyte", "sodium"],
    "减重": ["weight loss", "body composition"],
    # 装备 / 环境
    "跑鞋": ["shoe", "footwear"],
    "碳板": ["carbon plate"],
    "跑鞋寿命": ["shoe", "mileage"],
    "跑步机": ["treadmill"],
    "天气": ["weather"],
    "高温": ["heat"],
    "低温": ["cold"],
    "热": ["heat"],
    "冷": ["cold"],
    "海拔": ["altitude"],
    "空气": ["air quality", "pollution"],
}

# 中文同义词表：用户说的词 → 知识库里可能用的其他说法。
# 为什么需要这份表？中文没有统一用词，"膝盖疼"在库里写的是"髌股疼痛（跑者膝）"，
# 光靠关键词对不上。发现哪个词搜不准，就往这里加一行，比换检索引擎便宜得多。
ZH_SYNONYMS: dict[str, list[str]] = {
    "膝盖": ["髌股", "跑者膝", "膝"],
    "膝痛": ["髌股", "跑者膝", "膝"],
    "膝": ["髌股", "跑者膝"],
    "跟腱": ["跟腱", "阿基里斯"],
    "足底": ["足底", "跖筋"],
    "髂胫束": ["髂胫束", "髂胫"],
    "小腿": ["小腿", "胫", "腓肠"],
    "崴脚": ["踝", "扭伤"],
    "伤病": ["损伤", "受伤", "过度使用"],
    "疲劳": ["疲劳", "过度训练", "负荷"],
    "累": ["疲劳", "过度训练", "负荷"],
    "恢复": ["恢复", "主动恢复", "超量恢复"],
    "酸痛": ["酸痛", "延迟性肌肉"],
    "睡眠": ["睡眠", "失眠"],
    "热": ["高温", "热病", "中暑", "热适应", "热射"],
    "冷": ["寒冷", "低温", "失温", "冻伤"],
    "配速": ["配速", "速度"],
    "步频": ["步频", "步幅"],
    "跑姿": ["跑姿", "技术", "生物力学"],
    "间歇": ["间歇", "间歇跑"],
    "阈值": ["阈值", "乳酸阈"],
    "乳酸": ["乳酸", "乳酸阈"],
    "轻松跑": ["轻松", "有氧", "低强度"],
    "长距离": ["长距离", "耐力", "LSD"],
    "拉练": ["长距离", "耐力"],
    "跑量": ["跑量", "运动量", "周跑量"],
    "加量": ["跑量", "递增", "渐进"],
    "减量": ["减量", "赛前减量", "taper"],
    "周期": ["周期化", "训练周期"],
    "训练计划": ["训练计划", "周期化"],
    "力量": ["力量", "肌力"],
    "核心": ["核心", "躯干"],
    "热身": ["热身", "准备活动"],
    "拉伸": ["拉伸", "活动度", "灵活性"],
    "比赛": ["比赛", "赛事", "竞赛"],
    "马拉松": ["马拉松", "全马"],
    "半马": ["半程马拉松", "半马"],
    "越野": ["越野", "山地"],
    "撞墙": ["撞墙", "糖原", "低血糖"],
    "补给": ["补给", "营养", "碳水", "能量"],
    "碳水": ["碳水", "糖原"],
    "补水": ["补水", "水合", "电解质"],
    "电解质": ["电解质", "钠"],
    "减重": ["减重", "体重", "体脂"],
    "跑鞋": ["跑鞋", "鞋"],
    "碳板": ["碳板", "超级鞋"],
    "跑鞋寿命": ["跑鞋", "磨损", "寿命"],
    "跑步机": ["跑步机", "室内"],
    "海拔": ["海拔", "高原"],
    "空气": ["空气", "污染", "空气质量"],
    "acwr": ["负荷", "急慢性负荷"],
    "负荷": ["负荷", "训练负荷"],
    "心率漂移": ["心率漂移", "心血管漂移", "漂移"],
    "最大摄氧量": ["最大摄氧量", "VO₂max", "VO2max"],
    "跑步经济性": ["跑步经济性", "经济性"],
    "耐久": ["耐久性", "抗疲劳"],
}

# 一个词在正文里最多算几次（防止"pace"出现 30 次的文章靠刷词刷上来）
MAX_HITS_PER_TOKEN = 3

# 反向表：英文 → 中文。用户用英文提问（pace / interval），但知识库是中文版时靠它翻译过来。
# 从 ALIASES 自动倒推出来，不用手写第二份；短语还会按空格拆开单词也登记一遍
# （"easy run" 拆成 easy、run，这样问题里只写 easy 也能翻译成"轻松"）。
REVERSE_ALIASES: dict[str, list[str]] = {}
for _zh, _en_list in ALIASES.items():
    for _en in _en_list:
        for _word in {_en, *_en.split()}:
            REVERSE_ALIASES.setdefault(_word, []).append(_zh)

# 打分权重：标题/标签命中最可信，正文命中只做补充
W_TAG = 3.0
W_TITLE = 3.0
W_DESC = 2.0
W_SUMMARY = 1.5
W_HEADING = 2.0
W_TEXT = 1.0
# 整篇相关度对每个小节的加成（一篇讲配速的文章，它的每个小节都和配速有关）
PAGE_WEIGHT = 0.6

RE_ASCII_WORD = re.compile(r"[a-z][a-z\-]{2,}")
RE_CJK_RUN = re.compile(r"[\u4e00-\u9fff]{2,}")

# 中文虚词/代词。含这些字的 n-gram 片段基本是"步的""时候""能跑"这种噪音，直接不要。
CJK_STOP_CHARS = set("的了是在我你他她它很就都也不这那有和与或吗呢吧啊时侯候怎么各每个一些对要把被从而且但如果所以因为")


def load(force: bool = False) -> dict:
    """读索引。知识库重新生成过（文件修改时间变了）就自动重读，不用重启服务。"""
    global _cache, _cache_mtime

    if not INDEX_FILE.exists():
        logger.warning("知识库索引不存在：%s（跑一下 scripts/build_kb_index.py）", INDEX_FILE)
        return {"pages": [], "page_count": 0, "section_count": 0}

    mtime = INDEX_FILE.stat().st_mtime
    if _cache is not None and not force and mtime == _cache_mtime:
        return _cache

    _cache = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    _cache_mtime = mtime
    logger.info(
        "知识库索引已加载：%s 篇 / %s 节",
        _cache.get("page_count"),
        _cache.get("section_count"),
    )
    return _cache


def stats() -> dict:
    """给 /health 或者自检用：索引里到底有多少东西。"""
    index = load()
    return {
        "page_count": index.get("page_count", 0),
        "section_count": index.get("section_count", 0),
        "built_at": index.get("built_at"),
    }


def _expand_tokens(query: str) -> dict[str, float]:
    """把一句话拆成"检索用的词"，顺便给每个词一个可信度系数（1.0 = 高，0.45 = 兜底）。

    三种来源：
      1. 中文别名表 / 同义词表：问题里出现"心率漂移" → 加上 心血管漂移、漂移…
         这类词是人定的、很准，系数 1.0
      2. 英文单词：问题里直接写 pace、interval 也能用（中文版库里靠反向表翻成中文）
      3. 中文 n-gram：没进表的中文词，切成 2~3 字片段去匹配
         —— 没有分词器时的笨办法，会切出"步的""候膝"这种垃圾词，
         所以系数只有 0.45，并且含"的/了/是/时/候"等虚词的片段直接丢掉。
    """
    lowered = query.lower()
    tokens: dict[str, float] = {}

    def add(token: str, factor: float) -> None:
        # 同一个词可能被多个来源命中，取最高的那个系数
        if len(token) >= 2 and tokens.get(token, 0.0) < factor:
            tokens[token] = factor

    # 1. 中文别名（注意要用原始问题去判断"包含"，不能用小写后的英文）
    for term, english in ALIASES.items():
        if term in lowered:
            for word in english:
                add(word, 1.0)

    # 1.5 中文同义词：中文版知识库里同一个意思可能换个词写
    for term, synonyms in ZH_SYNONYMS.items():
        if term in lowered:
            for word in synonyms:
                add(word, 1.0)

    # 2. 英文单词（3 个字母以上，避免 the / of 这种噪音）
    english_words = RE_ASCII_WORD.findall(lowered)
    for word in english_words:
        add(word, 1.0)
        # 2.5 英文 → 中文（知识库是中文版时，pace 得翻译成"配速"才搜得到）
        for zh in REVERSE_ALIASES.get(word, ()):
            add(zh, 1.0)

    # 3. 中文 2~3 字片段（兜底）
    for run in RE_CJK_RUN.findall(query):
        for size in (2, 3):
            for i in range(len(run) - size + 1):
                piece = run[i : i + size]
                if any(ch in CJK_STOP_CHARS for ch in piece):
                    continue  # "步的""时候"这类虚词片段，纯噪音
                add(piece, 0.45)

    return tokens


def _count(text: str, token: str) -> int:
    """token 在 text 里出现几次（最多算 MAX_HITS_PER_TOKEN 次）。

    ⚠️ 英文词必须按"整词"匹配，不能直接 find 子串：
        否则 run 会命中 running / runner，pace 会命中 spaces……
        实测这类误命中会把"跑团"这种毫不相关的页面顶到第一名。
        中文没法用 \\b，只能按子串算（中文没有词边界，翻好以后靠 n-gram 兜底）。
    """
    if not text:
        return 0
    lowered = text.lower()
    if token.isascii():
        pattern = r"\b" + re.escape(token) + r"\b"
        return min(len(re.findall(pattern, lowered)), MAX_HITS_PER_TOKEN)
    return min(lowered.count(token), MAX_HITS_PER_TOKEN)


def _token_weights(pages: list[dict], tokens: dict[str, float]) -> dict[str, float]:
    """给每个词算一个"稀有度权重"（IDF 的简化版）。

    为什么需要？"跑步""时候"这种词几乎每篇都有，命中它们不能说明相关；
    真正有信息量的是"髌股""心率漂移"这种很少出现的词。
    实测不加权时，问"跑步时膝盖外侧疼"会排出一堆只因为提到"跑步"的无关页面。

    算法：出现该词的页面数 df 越多，权重越低 —— 1 / (1 + ln(1 + df))。
        df=1   → 1.00（只有一篇提到，几乎肯定是它）
        df=10  → 0.41
        df=100 → 0.18
    最后再乘上词本身的系数（词表里的 1.0 / n-gram 兜底的 0.45）。
    """
    total = len(pages)
    weights: dict[str, float] = {}
    for token, factor in tokens.items():
        df = 0
        for page in pages:
            if (
                _count(page.get("title", ""), token)
                or _count(page.get("desc", ""), token)
                or _count(" ".join(page.get("tags") or []), token)
                or _count(page.get("summary", ""), token)
                or any(
                    _count(s.get("heading", ""), token) or _count(s.get("text", ""), token)
                    for s in page.get("sections") or []
                )
            ):
                df += 1
                if df >= total:  # 全都有，不用再数了
                    break
        rarity = 1.0 / (1.0 + math.log(1 + df)) if df else 0.0
        weights[token] = rarity * factor
    return weights


def search(query: str, top_k: int = 3, max_per_page: int = 2) -> list[dict]:
    """给一句话，返回最相关的小节（已经排好序）。

    返回的每一项：
        {"page_id", "title", "evidence", "heading", "text", "score"}
    """
    if not query or not query.strip():
        return []
    if not settings.kb_enabled:
        # 总开关关掉时，上层（聊天工具/分析 payload）看到的就是"查不到"，
        # 于是自然退化成"没有知识库"的老行为
        return []

    index = load()
    pages = index.get("pages") or []
    if not pages:
        return []

    tokens = _expand_tokens(query)
    if not tokens:
        return []

    weights = _token_weights(pages, tokens)

    candidates: list[tuple[float, dict]] = []

    for page in pages:
        title = page.get("title", "")
        desc = page.get("desc", "")
        summary = page.get("summary", "")
        tags = " ".join(page.get("tags") or [])

        # 整篇的相关度：看标题、描述、摘要、标签
        page_score = 0.0
        for token in tokens:
            weight = weights[token]
            if not weight:
                continue
            page_score += weight * W_TAG * _count(tags, token)
            page_score += weight * W_TITLE * _count(title, token)
            page_score += weight * W_DESC * _count(desc, token)
            page_score += weight * W_SUMMARY * _count(summary, token)

        page_hit = page_score > 0

        for section in page.get("sections") or []:
            heading = section.get("heading", "")
            text = section.get("text", "")

            section_score = 0.0
            for token in tokens:
                weight = weights[token]
                if not weight:
                    continue
                section_score += weight * W_HEADING * _count(heading, token)
                section_score += weight * W_TEXT * _count(text, token)

            # 单单一个小节命中、整篇看着不相关，也算候选（比"整篇相关但小节无关"更有用）
            score = page_score * PAGE_WEIGHT + section_score
            if not page_hit and section_score == 0:
                continue
            if score <= 0:
                continue
            candidates.append(
                (
                    score,
                    {
                        "page_id": page.get("id", ""),
                        "title": title,
                        "evidence": page.get("evidence", ""),
                        "heading": heading,
                        "text": text,
                        "score": round(score, 2),
                    },
                )
            )

    # 分数高的排前面；同分时"有标题的小节"优先（开篇那种没标题的通常信息量低）
    candidates.sort(key=lambda item: (-item[0], not item[1]["heading"]))

    # 同一篇最多取 max_per_page 节，避免一段回答里全是同一篇文章
    picked: list[dict] = []
    per_page: dict[str, int] = {}
    for _score, hit in candidates:
        page_id = hit["page_id"]
        if per_page.get(page_id, 0) >= max_per_page:
            continue
        per_page[page_id] = per_page.get(page_id, 0) + 1
        picked.append(hit)
        if len(picked) >= top_k:
            break

    return picked


def build_block(hits: list[dict], max_chars: int = 2400) -> str:
    """把检索到的小节拼成"给模型看的一整段"。

    格式故意做得像资料引用（带标题、证据等级、出处），
    这样模型回答时更容易照着《标题》引用，而不是编造。
    """
    if not hits:
        return ""

    chunks: list[str] = []
    used = 0
    for idx, hit in enumerate(hits, start=1):
        heading = hit.get("heading") or "概述"
        evidence = hit.get("evidence") or "未标注"
        header = f"### {idx}.《{hit['title']}》· {heading}（证据等级：{evidence}）"
        body = hit["text"]
        footer = f"（出处：{hit['page_id']}.md）"

        remain = max_chars - used - len(header) - len(footer) - 8
        if remain <= 120:  # 剩下的地方塞不下有效内容了，收工
            break
        if len(body) > remain:
            body = body[:remain].rstrip() + "…"

        chunk = f"{header}\n{body}\n{footer}"
        chunks.append(chunk)
        used += len(chunk)

    return "\n\n".join(chunks)


def catalog_text(max_desc: int = 80) -> str:
    """把全部页面压成"目录"（一行一篇），给"让模型自己挑文章"那一步用。

    194 篇 × 每行约 100 字 ≈ 2 万字符，还能接受；
    真嫌长可以按 tags 先粗筛，或者只给某个目录（比如 techniques/）的目录。
    """
    index = load()
    lines = []
    for page in index.get("pages") or []:
        desc = (page.get("desc") or "").replace("\n", " ")
        if len(desc) > max_desc:
            desc = desc[:max_desc] + "…"
        lines.append(f"- {page['id']}｜{page['title']}｜{desc}")
    return "\n".join(lines)


# ---------------------------------------------------------------- 判定标准表
# docs/kb/coach_notes.md 是"蒸馏"出来的判定尺子（每条都带出处和证据等级）。
# 它和 search() 的区别：
#   search()  需要"问题"才能查 —— 适合聊天（用户开口了）
#   notes_block()  只要知道这次数据里有哪些指标，就能自动带对应几节 —— 适合分析（没人提问）
_notes_cache: dict[str, dict] | None = None
_notes_mtime: float = 0.0
# 节号 → 标题（读文件时顺手记下来，拼块时要用）
_section_titles: dict[str, str] = {}

# 哪种数据出现了，就该带上哪一节（第 7 节"防瞎编"永远带）
_SECTIONS_BY_SIGNAL: dict[str, tuple[str, ...]] = {
    "hr_drift_pct": ("1", "4"),
    "intensity_hr_pct": ("1",),
    "avg_hr": ("1",),
    "efficiency_factor": ("1", "2"),
    "pace_cv_pct": ("2",),
    "pace_fade_pct": ("2",),
    "split_range_s": ("2",),
    "avg_pace_s": ("2",),
    "trimp": ("3", "4"),
    "acwr": ("3",),
    "training_load": ("3",),
    "recovery_hours": ("4",),
    "sleep_total_min": ("4",),
    "hrv_avg": ("4",),
    "resting_hr": ("4",),
    "avg_cadence": ("5",),
    "cadence_fade_pct": ("5",),
    "stance_time_fade_pct": ("5",),
    "avg_stride_length_m": ("5",),
    "heat": ("6",),
}

ANTI_HALLUCINATION_SECTION = "7"


def load_notes(force: bool = False) -> dict[str, dict]:
    """读 docs/kb/coach_notes.md，按 `## ` 切成 {节号: {title, text}}。

    用"文件修改时间"判断要不要重读 —— 你把表改了，服务不用重启。
    """
    global _notes_cache, _notes_mtime

    if not NOTES_FILE.exists():
        logger.warning("判定标准表不存在：%s（第 2 步蒸馏产物）", NOTES_FILE)
        return {}

    mtime = NOTES_FILE.stat().st_mtime
    if _notes_cache is not None and not force and mtime == _notes_mtime:
        return _notes_cache

    text = NOTES_FILE.read_text(encoding="utf-8")
    sections: dict[str, dict] = {}
    current_no: str | None = None
    buffer: list[str] = []

    for line in text.splitlines():
        if line.startswith("## "):
            if current_no is not None:
                sections[current_no] = {
                    "title": _section_titles.get(current_no, ""),
                    "text": "\n".join(buffer).strip(),
                }
            title = line[3:].strip()
            # 标题长这样："1. 心率与强度" / "7. 什么样的话不能说（防瞎编）"
            head, _, rest = title.partition(".")
            current_no = head.strip() if head.strip().isdigit() else None
            if current_no is not None:
                _section_titles[current_no] = rest.strip()
            buffer = []
        elif current_no is not None:
            buffer.append(line)

    if current_no is not None:
        sections[current_no] = {
            "title": _section_titles.get(current_no, ""),
            "text": "\n".join(buffer).strip(),
        }

    _notes_cache = sections
    _notes_mtime = mtime
    logger.info("判定标准表已加载：%s 节", len(sections))
    return sections


def notes_block(signals=None, max_chars: int = 3800) -> str:
    """按"这次数据里有哪些指标"，挑若干节判定标准，拼成一段能塞进提示词的文本。

    signals：特征名 / 数据字段名的列表（比如 ["hr_drift_pct", "acwr", "trimp"]）。
             传 None 表示"不知道有啥"，那就只给第 7 节（防瞎编）。
    返回 ""：说明还没蒸馏（文件不存在）或者知识库总开关关了，调用方要能接受空字符串。
    """
    if not settings.kb_enabled:
        return ""

    sections = load_notes()
    if not sections:
        return ""

    wanted: list[str] = []
    for signal in signals or ():
        for no in _SECTIONS_BY_SIGNAL.get(signal, ()):
            if no in sections and no not in wanted:
                wanted.append(no)

    chunks: list[str] = []
    used = 0
    budget = max_chars

    def push(no: str, cap: int) -> None:
        """塞一节进来：header + 正文，正文最多 cap 字，整体不能超 budget。"""
        nonlocal used, budget
        section = sections.get(no)
        if not section or not section["text"]:
            return
        header = f"### {no}. {section['title']}"
        room = min(cap, budget) - len(header) - 2
        if room <= 80:
            return
        body = section["text"]
        if len(body) > room:
            body = body[:room].rstrip() + "…"
        chunk = f"{header}\n{body}"
        chunks.append(chunk)
        used += len(chunk) + 2
        budget -= len(chunk) + 2

    # 给第 7 节（防瞎编）预留位置，不然前面几节会把预算吃光
    reserve = 1600 if ANTI_HALLUCINATION_SECTION in sections else 0

    # 先按"命中信号→节"的顺序塞，预算用完就停（永远给第 7 节留出 reserve）
    for no in wanted:
        push(no, budget - reserve)

    # 第 7 节永远带（这是"别瞎编"的护栏）
    if reserve:
        push(ANTI_HALLUCINATION_SECTION, min(reserve, budget))

    return "\n\n".join(chunks)

