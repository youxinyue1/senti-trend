"""F3 聚类与关键词抽取的单元测试。

覆盖点与 6.4 节实验口径一致：阈值生效、最小簇规模、碎片簇剪枝、
关键词数量上限与名次稳定性。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from cluster import KeywordExtractor, TopicClusterer
from config import ClusterConfig
from models import Post

BASE = datetime(2026, 11, 10, 8, 0, tzinfo=timezone.utc)


def make_post(index: int, tokens: list[str], platform: str = "weibo") -> Post:
    return Post(
        post_id=f"p{index:03d}",
        text=" ".join(tokens),
        platform=platform,
        published_at=BASE + timedelta(minutes=index),
        tokens=tuple(tokens),
    )


def build_corpus() -> list[Post]:
    """两个主题各 6 条，词元高度重叠，另加 4 条孤立帖子。"""
    typhoon = ["台风", "路径", "预报", "登陆", "沿海", "大风"]
    phone = ["手机", "发布会", "影像", "价格", "预售", "续航"]
    posts: list[Post] = []
    for i in range(6):
        posts.append(make_post(i, typhoon + [f"词{i}"]))
    for i in range(6, 12):
        posts.append(make_post(i, phone + [f"词{i}"]))
    outliers = [
        ["咖啡", "门店", "排队"],
        ["地铁", "延时", "运营"],
        ["图书馆", "闭馆", "整修"],
        ["宠物", "医院", "排队"],
    ]
    for i, tokens in enumerate(outliers, start=12):
        posts.append(make_post(i, tokens))
    return posts


def test_two_topics_are_clustered_together() -> None:
    clusterer = TopicClusterer(ClusterConfig(similarity_threshold=0.6, min_cluster_size=5))
    clusterer.add_many(build_corpus())
    published = clusterer.published_clusters()
    sizes = sorted((c.size for c in published), reverse=True)
    assert len(published) == 2
    assert sizes == [6, 6]


def test_threshold_controls_granularity() -> None:
    """提高阈值应使簇数量增加或持平，不会减少。"""
    corpus = build_corpus()
    low = TopicClusterer(ClusterConfig(similarity_threshold=0.5, min_cluster_size=1))
    high = TopicClusterer(ClusterConfig(similarity_threshold=0.9, min_cluster_size=1))
    low.add_many(corpus)
    high.add_many(corpus)
    assert high.stats().total_clusters >= low.stats().total_clusters


def test_fragments_are_pruned() -> None:
    clusterer = TopicClusterer(
        ClusterConfig(similarity_threshold=0.6, min_cluster_size=5, prune_fragments=True)
    )
    clusterer.add_many(build_corpus())
    assert clusterer.stats().fragment_clusters == 0
    assert all(c.size >= 5 for c in clusterer.published_clusters())


def test_fragment_ratio_reported_before_pruning() -> None:
    clusterer = TopicClusterer(
        ClusterConfig(similarity_threshold=0.6, min_cluster_size=5, prune_fragments=False)
    )
    clusterer.add_many(build_corpus())
    stats = clusterer.stats()
    assert stats.total_clusters == 6
    assert stats.fragment_clusters == 4
    assert stats.fragment_ratio == pytest.approx(4 / 6, rel=1e-6)


def test_keywords_are_limited_and_ranked() -> None:
    clusterer = TopicClusterer(ClusterConfig(min_cluster_size=1, max_keywords=3))
    clusterer.add_many(build_corpus())
    cluster = max(clusterer.published_clusters(), key=lambda c: c.size)
    keywords = clusterer.keywords_for(cluster)
    assert len(keywords) == 3
    assert [k.rank for k in keywords] == [1, 2, 3]
    assert keywords[0].weight >= keywords[1].weight >= keywords[2].weight


def test_keyword_extractor_is_deterministic() -> None:
    """同一批帖子重复抽取，名次与权重完全一致。"""
    clusterer = TopicClusterer(ClusterConfig(min_cluster_size=1, max_keywords=5))
    clusterer.add_many(build_corpus())
    cluster = max(clusterer.published_clusters(), key=lambda c: c.size)
    first = clusterer.keywords_for(cluster)
    second = KeywordExtractor(top_k=5).extract(cluster.members, clusterer.model)
    assert [(k.word, k.weight, k.rank) for k in first] == [
        (k.word, k.weight, k.rank) for k in second
    ]


def test_empty_post_is_not_assigned() -> None:
    clusterer = TopicClusterer(ClusterConfig(min_cluster_size=1))
    post = Post(post_id="empty", text="   ", platform="weibo", published_at=BASE)
    assignment = clusterer.add(post)
    assert assignment.cluster_id == ""
    assert clusterer.stats().unassigned_posts == 1


def test_publishable_topics_have_bounded_fields() -> None:
    clusterer = TopicClusterer(ClusterConfig(min_cluster_size=5))
    topics = clusterer.cluster(build_corpus())
    assert topics
    for topic in topics:
        assert 1 <= topic.platform_count <= 4
        assert topic.post_count >= 5
        assert topic.first_seen is not None and topic.last_seen is not None
        assert topic.first_seen <= topic.last_seen
        assert topic.member_post_ids
