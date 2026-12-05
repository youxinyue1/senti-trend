# -*- coding: utf-8 -*-
"""F5 情感级联的最小回归用例：词典计分与降级路径。

覆盖三件容易回归的事：否定翻转、程度加权、以及未配置大模型时的降级。
"""

import asyncio

from sentiment import cascade, lexicon


def test_negation_flips_polarity() -> None:
    plain = lexicon.score_tokens(["满意"])
    negated = lexicon.score_tokens(["不", "满意"])
    assert plain["score"] > 0
    assert negated["score"] < 0


def test_degree_intensifies_magnitude() -> None:
    plain = lexicon.score_tokens(["满意"])
    strong = lexicon.score_tokens(["非常", "满意"])
    assert abs(strong["score"]) >= abs(plain["score"])


def test_cascade_uses_rule_when_confident() -> None:
    result = asyncio.run(cascade.analyze("食堂涨价了，学生非常不满"))
    assert result["method"] == "RULE"
    assert result["label"] == "NEG"
    assert result["needLlm"] is False
    assert result["confidence"] == "HIGH"


def test_cascade_falls_back_when_llm_unavailable(monkeypatch) -> None:
    async def boom(text: str) -> dict:
        raise cascade.llm_client.LlmUnavailable("LLM_API_KEY 未配置")

    monkeypatch.setattr(cascade.llm_client, "judge", boom)
    result = asyncio.run(cascade.analyze("今天食堂有红烧肉"))
    assert result["method"] == "RULE"
    assert result["confidence"] == "LOW"
    assert result["needLlm"] is True
    assert "降级" in result["reason"]


def test_compound_token_is_split() -> None:
    """jieba 会把“极差”“太差”切成整词，需拆回修饰词 + 情感词，否则漏判。"""
    result = lexicon.score_tokens(["太差", "极差"])
    assert result["hit_count"] == 2
    assert result["score"] < 0


def test_non_sentiment_compound_not_split() -> None:
    """“差不多”这类拆开不是情感词的，不能被误拆。"""
    assert lexicon.score_tokens(["差不多"])["hit_count"] == 0


def test_negative_idiom_kept_as_positive() -> None:
    assert lexicon.score_tokens(["不错"])["score"] > 0

