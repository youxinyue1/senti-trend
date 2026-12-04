"""senti-trend 算法服务（FastAPI）。

对应报告分析层的四项能力：分词、话题聚类、热度计算、情感判定。
/health、/segment 为仓库原有接口；/cluster、/heat 由 F3/F4 提供；
/sentiment 与 /sentiment/batch 由 F5 提供（规则先行、低置信转大模型、失败降级）。
算法不直接访问数据库，输入输出全部为 JSON，便于单独测试与替换。
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from cluster import KeywordExtractor, TopicClusterer
from config import ClusterConfig, HeatConfig
from heat import HeatCalculator
from models import Post, Topic
from sentiment import cascade, lexicon, llm_client
from text import tokenize

app = FastAPI(title="senti-trend-algo", version="0.3.0")

LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_CONFIGURED = llm_client.is_configured()


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "UP",
        "llmModel": LLM_MODEL,
        "llmConfigured": LLM_CONFIGURED,
        "sentimentReady": True,
        "lexicon": lexicon.lexicon_summary(),
    }


# --------------------------------------------------------------------- 分词
class SegmentRequest(BaseModel):
    text: str


@app.post("/segment")
def segment(req: SegmentRequest) -> dict[str, Any]:
    """中文分词接口（jieba），供文本清洗链路调用。"""
    import jieba

    tokens = [t for t in jieba.lcut(req.text) if t.strip()]
    return {"tokens": tokens, "count": len(tokens)}


# --------------------------------------------------------------------- 情感
class SentimentRequest(BaseModel):
    text: str
    postId: str | None = None


class BatchSentimentRequest(BaseModel):
    items: list[SentimentRequest] = Field(default_factory=list)


@app.post("/sentiment")
async def sentiment(req: SentimentRequest) -> dict[str, Any]:
    """F5 情感级联判定：规则通道先行，低置信转大模型，失败降级规则。"""
    result = await cascade.analyze(req.text)
    if req.postId:
        result["postId"] = req.postId
    return result


@app.post("/sentiment/batch")
async def sentiment_batch(req: BatchSentimentRequest) -> dict[str, Any]:
    """批量情感判定。

    后端按批（默认 50 条）调用，避免逐条 HTTP 往返；批次内部顺序执行，
    以免未配 key 时的降级路径与配 key 后的限流同时压到上游。
    """
    results = []
    for item in req.items:
        result = await cascade.analyze(item.text)
        result["postId"] = item.postId
        results.append(result)
    return {"count": len(results), "items": results}


# --------------------------------------------------------------------- 聚类
class PostIn(BaseModel):
    postId: str
    platform: str = "weibo"
    content: str = ""
    publishTime: datetime | None = None
    tokens: list[str] = Field(default_factory=list)


class ClusterParams(BaseModel):
    similarityThreshold: float = Field(0.6, gt=0.0, lt=1.0)
    minClusterSize: int = Field(5, ge=1)
    maxKeywords: int = Field(10, ge=1)


class ClusterRequest(BaseModel):
    posts: list[PostIn] = Field(default_factory=list)
    params: ClusterParams | None = None


def _to_post(item: PostIn) -> Post:
    tokens = tuple(item.tokens) if item.tokens else tuple(tokenize(item.content))
    return Post(
        post_id=item.postId,
        text=item.content,
        platform=item.platform,
        # 与上游保持一致：缺发布时间时用不带时区的本地墙钟，避免同一批次里
        # naive 与 aware 混用导致簇内时间比较抛 TypeError
        published_at=item.publishTime or datetime.now(),
        tokens=tokens,
    )


@app.post("/cluster")
def cluster(req: ClusterRequest) -> dict[str, Any]:
    """对窗口内帖子执行单遍增量聚类，返回可发布话题与关键词。"""
    params = req.params or ClusterParams()
    config = ClusterConfig(
        similarity_threshold=params.similarityThreshold,
        min_cluster_size=params.minClusterSize,
        max_keywords=params.maxKeywords,
    )
    clusterer = TopicClusterer(
        config,
        extractor=KeywordExtractor(
            top_k=params.maxKeywords, min_keyword_len=config.min_keyword_len
        ),
    )
    clusterer.add_many(_to_post(item) for item in req.posts)
    topics = clusterer.publishable_topics()
    stats = clusterer.stats()
    return {
        "clusters": stats.total_clusters,
        "published": stats.published_clusters,
        "fragmentRatio": round(stats.fragment_ratio, 4),
        "unassigned": stats.unassigned_posts,
        "topics": [
            {
                "name": topic.name,
                "postCount": topic.post_count,
                "platformCount": topic.platform_count,
                "platformCounts": topic.platform_counts,
                "firstSeen": topic.first_seen.isoformat() if topic.first_seen else None,
                "lastSeen": topic.last_seen.isoformat() if topic.last_seen else None,
                "postIds": topic.member_post_ids,
                "keywords": [
                    {"word": kw.word, "weight": kw.weight, "rank": kw.rank}
                    for kw in topic.keywords
                ],
            }
            for topic in topics
        ],
    }


# --------------------------------------------------------------------- 热度
class TopicIn(BaseModel):
    topicId: int | str
    postCount: int = 0
    lastSeen: datetime | None = None
    platformCounts: dict[str, int] = Field(default_factory=dict)
    recentCount: int = 0
    previousCount: int = 0


class HeatRequest(BaseModel):
    now: datetime | None = None
    windowHours: int = 2
    topics: list[TopicIn] = Field(default_factory=list)


@app.post("/heat")
def heat(req: HeatRequest) -> dict[str, Any]:
    """对一批话题计算热度并排序，返回 0—100 的 heat 与四项分量。"""
    calculator = HeatCalculator(HeatConfig(growth_window_hours=req.windowHours))
    topics = [
        Topic(
            topic_id=str(item.topicId),
            name=str(item.topicId),
            post_count=item.postCount,
            last_seen=item.lastSeen,
            platform_counts=dict(item.platformCounts),
            recent_count=item.recentCount,
            previous_count=item.previousCount,
        )
        for item in req.topics
    ]
    ranked = calculator.score_and_rank(topics, req.now or _utcnow())
    return {
        "windowHours": req.windowHours,
        "topics": [
            {
                "topicId": topic.topic_id,
                "heat": topic.heat,
                "components": topic.components,
            }
            for topic in ranked
        ],
    }
