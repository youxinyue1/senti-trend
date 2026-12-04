# -*- coding: utf-8 -*-
"""规则通道：内置情感词典计分。

词典版本：builtin-v0.1（课程演示版，随代码提交，不依赖外部词表文件）。
规模：正向词 {pos_n} 个、负向词 {neg_n} 个、程度副词 {deg_n} 个、否定词 {negation_n} 个。
口径与报告 §5.2.3、UC06 一致：
  - 程度副词按强/弱两档加权；
  - 否定词只翻转其后第一个情感词的极性；
  - 置信度 = |归一化得分| / 有效情感词数。
"""
from __future__ import annotations

# 正向情感词（演示词表，E1 复算时以本文件词表为准）
POS_WORDS = {
    '好', '棒', '赞', '喜欢', '满意', '开心', '高兴', '快乐', '优秀', '出色',
    '精彩', '靠谱', '放心', '感谢', '支持', '推荐', '舒服', '方便', '实惠', '划算',
    '漂亮', '成功', '进步', '努力', '热情', '周到', '贴心', '划算', '值得', '惊喜',
    '感动', '幸福', '满意', '认可', '好评', '优秀', '美味', '新鲜', '整洁', '安静',
    '顺利', '及时', '稳定', '流畅', '清晰', '友好', '亲切', '实惠', '耐用', '划算',
    '不错',  # 否定式固定搭配，整体为正向，不能按“不 + 错”拆分
}

# 负向情感词
NEG_WORDS = {
    '差', '烂', '坏', '讨厌', '不满', '生气', '难过', '伤心', '失望', '糟糕',
    '垃圾', '坑爹', '坑人', '投诉', '差评', '后悔', '后悔', '难吃', '难吃', '贵',
    '涨价', '排队', '拥挤', '嘈杂', '脏乱', '破旧', '卡顿', '崩溃', '烦躁', '焦虑',
    '愤怒', '委屈', '无奈', '敷衍', '冷漠', '拖沓', '破损', '虚假', '骗人', '欺骗',
    '麻烦', '麻烦', '浪费', '浪费', '失败', '落后', '难看', '难吃', '冷淡', '敷衍',
    '差劲',  # jieba 常把“差劲”切成整词，需显式入表
}

# 程度副词：强档权重 2.0，弱档权重 0.5
DEGREE_STRONG = {'很', '非常', '极其', '特别', '十分', '格外', '超级', '太', '最', '极'}
DEGREE_WEAK = {'有点', '稍微', '略微', '稍', '略', '还算', '还行'}

# 否定词：翻转其后第一个情感词极性
NEGATIONS = {'不', '没', '无', '别', '未', '莫', '非', '没有', '不是'}

LEXICON_VERSION = 'builtin-v0.2'


def _degree_weight(token: str) -> float:
    if token in DEGREE_STRONG:
        return 2.0
    if token in DEGREE_WEAK:
        return 0.5
    return 1.0


# 按长度倒序，保证“非常”先于“非”被匹配
_DEGREE_TOKENS = sorted(DEGREE_STRONG | DEGREE_WEAK, key=len, reverse=True)
_NEGATION_TOKENS = sorted(NEGATIONS, key=len, reverse=True)


def _split_compound(token: str) -> list[str]:
    """把“极差”“太差”“不好”这类被 jieba 合并的 token 拆回 修饰词 + 情感词。

    词典是精确匹配，而 jieba 会把“极差”切成一个词，导致单字情感词“差”漏判。
    这里只做保守拆分：修饰前缀本身在词表里，且去掉前缀后**完整等于**一个情感词。
    像“差不多”“好处”这种拆完不是情感词的一律原样返回，避免误判。
    """
    for prefix in _DEGREE_TOKENS:
        if token.startswith(prefix) and len(token) > len(prefix):
            rest = token[len(prefix):]
            if rest in POS_WORDS or rest in NEG_WORDS:
                return [prefix, rest]
    for prefix in _NEGATION_TOKENS:
        if token.startswith(prefix) and len(token) > len(prefix):
            rest = token[len(prefix):]
            if rest in POS_WORDS or rest in NEG_WORDS:
                return [prefix, rest]
    return [token]


def score_tokens(tokens: list[str]) -> dict:
    """对分词后的 token 序列做规则计分。

    返回：
        score: 归一化分值 = 加权原始分 / (有效情感词数 × 2.0)，裁剪到 [-1, 1]
        confidence: 方向一致度 = |加权原始分| / 权重总和（无有效词时为 0），
                    同向多词趋近 1，正负混杂趋近 0
        hit_count: 有效情感词数
        hits: 命中的情感词列表（供 reason 与调试）
    """
    raw = 0.0
    weight_sum = 0.0
    hit_count = 0
    hits: list[str] = []
    pending_negation = False
    pending_degree = 1.0

    for raw_tok in tokens:
        if not raw_tok:
            continue
        # 先拆复合词，再逐个子 token 计分；同一 token 内保持先后顺序，
        # 以便“很不满意”这类连续修饰仍然按顺序生效
        for tok in _split_compound(raw_tok.strip()):
            if not tok:
                continue
            if tok in NEGATIONS:
                pending_negation = True
                continue
            if tok in DEGREE_STRONG or tok in DEGREE_WEAK:
                pending_degree = _degree_weight(tok)
                continue

            polarity = 0
            if tok in POS_WORDS:
                polarity = 1
            elif tok in NEG_WORDS:
                polarity = -1
            if polarity == 0:
                continue

            if pending_negation:
                polarity = -polarity
                pending_negation = False

            raw += polarity * pending_degree
            weight_sum += pending_degree
            hit_count += 1
            hits.append(tok)
            pending_degree = 1.0

    if hit_count == 0:
        return {'score': 0.0, 'confidence': 0.0, 'hit_count': 0, 'hits': []}

    # 归一化得分：分母为有效词数 × 强档权重 2.0，裁剪到 [-1, 1]
    denom = hit_count * 2.0
    score = max(-1.0, min(1.0, raw / denom))
    # 置信度：方向一致度 = |加权得分| / 权重总和，同向多词趋近 1，正负混杂趋近 0
    confidence = abs(raw) / weight_sum if weight_sum > 0 else 0.0
    return {
        'score': round(score, 4),
        'confidence': round(confidence, 4),
        'hit_count': hit_count,
        'hits': hits,
    }


def lexicon_summary() -> dict:
    """返回词表版本与规模，供 /health 与报告 6.4 复算口径核对。"""
    return {
        'lexiconVersion': LEXICON_VERSION,
        'posWords': len(POS_WORDS),
        'negWords': len(NEG_WORDS),
        'degreeWords': len(DEGREE_STRONG) + len(DEGREE_WEAK),
        'negations': len(NEGATIONS),
    }
