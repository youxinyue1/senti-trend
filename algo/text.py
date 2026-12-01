"""中文分词、停用词与 TF-IDF 向量化（F3 的预处理部分）。

设计取舍：

1. 分词优先使用 jieba；若运行环境未安装 jieba，退化为“中文二元组 + 英文单词”的
   切分方式，保证模块在最小依赖下仍可运行、单元测试不需要外部词典。
2. TF-IDF 使用增量维护的文档频率（DF），IDF 采用平滑公式
   ``log((1 + N) / (1 + df)) + 1``，避免新词被零概率截断。
3. 向量在产出时即做 L2 归一化，余弦相似度退化为点积，稀疏字典之间求交即可，
   单条帖子与数百个簇比较的复杂度可控。
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from typing import Iterable, Sequence

try:  # pragma: no cover - 取决于运行环境是否安装 jieba
    import jieba  # type: ignore

    _HAS_JIEBA = True
except ImportError:  # pragma: no cover
    jieba = None  # type: ignore
    _HAS_JIEBA = False


# 停用词只保留对热点话题无区分度的高频成分，规模刻意控制在 60 个以内，
# 便于在报告附录中直接列出，也避免把“官方”“回应”等话题信号词过滤掉。
STOPWORDS: frozenset[str] = frozenset(
    """
    的 了 是 在 我 你 他 她 它 我们 你们 他们 这 那 这个 那个 这些 那些
    和 与 及 以及 或 或者 而 而且 但 但是 因为 所以 如果 虽然 然后 就是
    一个 一些 什么 怎么 怎样 如何 为什么 可以 可能 已经 还是 还有 没有 不是
    自己 大家 现在 今天 昨天 明天 时候 感觉 觉得 真的 非常 特别 比较 有点
    啊 吧 呢 吗 呀 哦 嗯 啦 着 过 地 得 都 也 就 又 很 太 更 最
    http https www com cn html
    """.split()
)

_ENTITY_PATTERN = re.compile(r"@[\w\u4e00-\u9fa5]+|#|\[[^\]]{1,6}\]")
_URL_PATTERN = re.compile(r"https?://\S+|www\.\S+")
_CJK_RUN = re.compile(r"[\u4e00-\u9fa5]+")
_LATIN_WORD = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{1,}")


def normalize_text(text: str) -> str:
    """统一全半角、去 URL 与话题符号，保留中文、字母与数字。"""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _URL_PATTERN.sub(" ", text)
    text = _ENTITY_PATTERN.sub(" ", text)
    return text.lower()


def _fallback_tokens(text: str) -> list[str]:
    """无 jieba 时的退化切分：英文按词、中文按二元组。"""
    tokens: list[str] = []
    for word in _LATIN_WORD.findall(text):
        tokens.append(word)
    for run in _CJK_RUN.findall(text):
        if len(run) == 1:
            tokens.append(run)
            continue
        tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
    return tokens


def tokenize(text: str) -> list[str]:
    """分词主入口，返回去停用词后的词序列（保留重复，供 TF 统计）。"""
    cleaned = normalize_text(text)
    if not cleaned:
        return []
    if _HAS_JIEBA:
        raw = [token.strip() for token in jieba.lcut(cleaned)]
    else:
        raw = _fallback_tokens(cleaned)
    return [
        token
        for token in raw
        if token
        and token not in STOPWORDS
        and not token.isdigit()
        and not all(unicodedata.category(ch).startswith("P") for ch in token)
    ]


class TfidfIndex:
    """增量维护的 TF-IDF 模型。

    只保存文档频率与文档总数，不缓存每篇文档的向量：话题数量增长时内存占用
    与词表规模成正比，而不是与帖子总量成正比。
    """

    def __init__(self) -> None:
        self._df: Counter[str] = Counter()
        self._n_docs: int = 0

    @property
    def n_docs(self) -> int:
        return self._n_docs

    @property
    def vocabulary_size(self) -> int:
        return len(self._df)

    def idf(self, term: str) -> float:
        df = self._df.get(term, 0)
        return math.log((1.0 + self._n_docs) / (1.0 + df)) + 1.0

    def add_document(self, tokens: Iterable[str]) -> None:
        """登记一篇文档，更新 DF 与文档总数。"""
        unique = set(tokens)
        if not unique:
            return
        self._n_docs += 1
        for term in unique:
            self._df[term] += 1

    def term_weights(self, tokens: Sequence[str]) -> dict[str, float]:
        """返回未归一化的 TF-IDF 权重表，供关键词聚合使用。"""
        if not tokens:
            return {}
        counts = Counter(tokens)
        total = float(sum(counts.values()))
        return {
            term: (count / total) * self.idf(term)
            for term, count in counts.items()
            if term in self._df
        }

    def vector(self, tokens: Sequence[str]) -> dict[str, float]:
        """返回 L2 归一化后的稀疏向量。"""
        weights = self.term_weights(tokens)
        norm = math.sqrt(sum(value * value for value in weights.values()))
        if norm == 0.0:
            return {}
        return {term: value / norm for term, value in weights.items()}
