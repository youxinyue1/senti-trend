# -*- coding: utf-8 -*-
"""两级级联调度：规则先行，低置信转大模型，大模型不可用降级兜底。

转出条件（满足其一即转）：
  - 有效情感词少于 2 个；
  - 规则置信度低于 0.4。
降级口径：大模型未配置或调用失败时，保留规则通道结果，
method=RULE、confidence=LOW、reason 填降级说明，批次继续执行。
"""
from __future__ import annotations

import jieba

from . import lexicon, llm_client

CONF_THRESHOLD = 0.4
MIN_HITS = 2


def _rule_label(score: float) -> str:
    if score > 0.1:
        return 'POS'
    if score < -0.1:
        return 'NEG'
    return 'NEU'


async def analyze(text: str) -> dict:
    """对单条文本做级联情感判定。

    返回字段：label、score、confidence、method、reason、ruleHits、needLlm。
    """
    tokens = [t for t in jieba.lcut(text) if t.strip()]
    rule = lexicon.score_tokens(tokens)
    need_llm = rule['hit_count'] < MIN_HITS or rule['confidence'] < CONF_THRESHOLD

    # 规则通道可直接采用
    if not need_llm:
        return {
            'label': _rule_label(rule['score']),
            'score': rule['score'],
            'confidence': 'HIGH' if rule['confidence'] >= CONF_THRESHOLD else 'LOW',
            'method': 'RULE',
            'reason': '',
            'ruleHits': rule['hits'],
            'needLlm': False,
        }

    # 转大模型通道
    try:
        llm = await llm_client.judge(text)
        return {
            'label': llm['label'],
            'score': llm['score'],
            'confidence': 'HIGH',
            'method': 'LLM',
            'reason': llm['reason'],
            'ruleHits': rule['hits'],
            'needLlm': True,
        }
    except llm_client.LlmUnavailable:
        # 降级：保留规则结果，标注低置信与降级原因
        return {
            'label': _rule_label(rule['score']),
            'score': rule['score'],
            'confidence': 'LOW',
            'method': 'RULE',
            'reason': '大模型不可用，规则降级',
            'ruleHits': rule['hits'],
            'needLlm': True,
        }
