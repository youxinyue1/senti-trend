"""F3→F4 流水线测试：一次“聚类—关键词—热度—出榜”的端到端校验。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from cluster import TopicClusterer
from config import ClusterConfig
from heat import HeatCalculator
from models import Post

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)
PLATFORMS = ("weibo", "zhihu", "xiaohongshu", "douyin")

CORPUS = {
    "台风": ["台风", "路径", "预警", "沿海", "降雨", "应急", "渔船", "气象台"],
    "手机": ["手机", "发布会", "新机", "影像", "价格", "预售", "旗舰", "性能"],
    "演唱会": ["演唱会", "门票", "开票", "现场", "舞美", "主办方", "观众", "场馆"],
    "电价": ["电价", "调整", "阶梯", "分时", "听证会", "用电", "成本", "政策"],
}


def build_posts() -> list[Post]:
    posts: list[Post] = []
    index = 0
    for core in CORPUS.values():
        for offset in range(6):
            posts.append(
                Post(
                    post_id=f"p{index:04d}",
                    text=" ".join(core),
                    platform=PLATFORMS[(index + offset) % len(PLATFORMS)],
                    published_at=NOW - timedelta(minutes=5 + offset * 20),
                    tokens=tuple(core) + (f"扩展{index}",),
                )
            )
            index += 1
    return posts


def test_cluster_then_heat_produces_ranked_topics() -> None:
    clusterer = TopicClusterer(ClusterConfig(min_cluster_size=5))
    topics = clusterer.cluster(build_posts())
    assert len(topics) >= 4
    assert all(topic.post_count >= 5 for topic in topics)
    assert all(topic.member_post_ids for topic in topics)

    for topic in topics:
        topic.recent_count = topic.post_count
        topic.previous_count = max(1, topic.post_count // 2)
    ranked = HeatCalculator().score_and_rank(topics, NOW)

    heats = [topic.heat for topic in ranked]
    assert heats == sorted(heats, reverse=True)
    assert all(0.0 <= heat <= 100.0 for heat in heats)
    # 同一批话题的分量完全一致时极差为 0，归一化退化为原始分乘 100
    assert ranked[0].heat == max(heats)


def test_keywords_are_attached_to_topics() -> None:
    clusterer = TopicClusterer(ClusterConfig(min_cluster_size=5, max_keywords=5))
    topics = clusterer.cluster(build_posts())
    for topic in topics:
        assert 1 <= len(topic.keywords) <= 5
        assert topic.keywords[0].rank == 1
        # 话题名取权重前三个关键词以空格连接，与 4.5.1 的命名口径一致
        assert topic.name == " ".join(kw.word for kw in topic.keywords[:3])
        assert [kw.rank for kw in topic.keywords] == list(range(1, len(topic.keywords) + 1))


def test_heat_components_are_explainable() -> None:
    clusterer = TopicClusterer(ClusterConfig(min_cluster_size=5))
    topics = clusterer.cluster(build_posts())
    for topic in topics:
        topic.recent_count = 6
        topic.previous_count = 3
    ranked = HeatCalculator().score_and_rank(topics, NOW)
    for topic in ranked:
        assert 0.0 <= topic.components["volume"] <= 1.0
        assert 0.0 <= topic.components["growth"] <= 1.0
        assert 0.0 <= topic.components["diffusion"] <= 1.0
        assert 0.0 <= topic.components["decay"] <= 1.0
