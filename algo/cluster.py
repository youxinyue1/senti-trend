"""F3 话题聚类与关键词抽取。

对应表4-2 类清单中的 TopicClusterer 与 KeywordExtractor：

- TopicClusterer 做单遍增量聚类：帖子按发布时间顺序进入，逐条与已有簇质心
  比较余弦相似度，取最相似且不低于阈值的簇并入，否则新建候选簇；复杂度为
  O(帖子数 × 簇数)，不回扫全部语料，适合分钟级轮次调度。
- KeywordExtractor 按簇内累计 TF-IDF 权重产出关键词，权重相同按词条字典序
  排序，保证同一输入重复运行的名次稳定。
- 碎片簇剪枝：规模小于 min_cluster_size 的簇在发布前剔除，这些帖子留在
  未归类池中，后续若与新生簇合并仍可再次进入。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Sequence

from config import ClusterConfig
from models import Cluster, Keyword, Post, Topic, utcnow
from text import TfidfIndex, tokenize


@dataclass
class Assignment:
    """单条帖子的归属结果，便于在日志与测试中追溯。"""

    post_id: str
    cluster_id: str
    similarity: float
    created_new: bool


@dataclass
class ClusterStats:
    """一次聚类运行后的统计口径，与 6.4 节实验的指标一一对应。"""

    total_clusters: int
    published_clusters: int
    fragment_clusters: int
    mean_cluster_size: float
    largest_cluster_share: float
    unassigned_posts: int
    details: dict[str, float] = field(default_factory=dict)

    @property
    def fragment_ratio(self) -> float:
        """碎片簇占比：碎片簇数 / 簇总数。簇总数为 0 时返回 0。"""
        if self.total_clusters == 0:
            return 0.0
        return self.fragment_clusters / self.total_clusters


class KeywordExtractor:
    """关键词抽取：簇内累计 TF-IDF 降序，权重相同按词条字典序。"""

    def __init__(self, top_k: int = 10, min_keyword_len: int = 2) -> None:
        self.top_k = top_k
        self.min_keyword_len = min_keyword_len

    def extract(
        self,
        docs: Sequence[Post],
        model: TfidfIndex,
        limit: int | None = None,
    ) -> list[Keyword]:
        """按簇内成员帖累计 TF-IDF 权重产出关键词序列。"""
        top_k = limit or self.top_k
        totals: dict[str, float] = {}
        for post in docs:
            tokens = list(post.tokens) if post.tokens else tokenize(post.text)
            for term, weight in model.term_weights(tokens).items():
                totals[term] = totals.get(term, 0.0) + weight

        ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
        keywords: list[Keyword] = []
        for term, weight in ranked:
            if len(term) < self.min_keyword_len:
                continue
            keywords.append(Keyword(word=term, weight=round(weight, 6), rank=len(keywords) + 1))
            if len(keywords) >= top_k:
                break
        return keywords


class TopicClusterer:
    """单遍增量聚类器，一个实例对应一个批次。"""

    def __init__(
        self,
        config: ClusterConfig | None = None,
        model: TfidfIndex | None = None,
        extractor: KeywordExtractor | None = None,
    ) -> None:
        self.config = config or ClusterConfig()
        self.config.validate()
        self.model = model or TfidfIndex()
        self.extractor = extractor or KeywordExtractor(
            top_k=self.config.max_keywords, min_keyword_len=self.config.min_keyword_len
        )
        self._clusters: dict[str, Cluster] = {}
        self._seq = 0
        self._assignments: list[Assignment] = []
        self._unassigned: list[Post] = []

    # ------------------------------------------------------------------ 写入
    def add(self, post: Post) -> Assignment:
        """将一条帖子并入最相似簇，或为其新建候选簇。"""
        tokens = list(post.tokens) if post.tokens else tokenize(post.text)
        if not tokens:
            self._unassigned.append(post)
            return Assignment(post.post_id, "", 0.0, False)

        self.model.add_document(tokens)
        vector = self.model.vector(tokens)
        if not vector:
            self._unassigned.append(post)
            return Assignment(post.post_id, "", 0.0, False)

        best_id, best_sim = self._best_cluster(vector)
        if best_id is not None and best_sim >= self.config.similarity_threshold:
            cluster = self._clusters[best_id]
            self._merge(cluster, post, vector)
            assignment = Assignment(post.post_id, best_id, best_sim, False)
        else:
            cluster = self._create_cluster(post, vector)
            assignment = Assignment(post.post_id, cluster.cluster_id, best_sim, True)
        self._assignments.append(assignment)
        self._enforce_capacity()
        return assignment

    def cluster(self, posts: Iterable[Post]) -> list[Topic]:
        """对一批帖子执行聚类并返回可发布话题，是 /cluster 的服务入口。"""
        self.add_many(posts)
        return self.publishable_topics()

    def add_many(self, posts: Iterable[Post]) -> list[Assignment]:
        result = []
        for post in posts:
            result.append(self.add(post))
        if self.config.prune_fragments:
            self.prune_fragments()
        return result

    def _best_cluster(self, vector: dict[str, float]) -> tuple[str | None, float]:
        best_id: str | None = None
        best_sim = -1.0
        for cluster in self._clusters.values():
            if cluster.sum_norm_sq <= 0.0:
                continue
            dot = 0.0
            for term, weight in vector.items():
                other = cluster.vector_sum.get(term)
                if other is not None:
                    dot += weight * other
            if dot <= 0.0:
                continue
            sim = dot / (cluster.sum_norm_sq**0.5)
            if sim > best_sim:
                best_sim = sim
                best_id = cluster.cluster_id
        return best_id, max(best_sim, 0.0)

    def _merge(self, cluster: Cluster, post: Post, vector: dict[str, float]) -> None:
        dot = 0.0
        for term, weight in vector.items():
            dot += weight * cluster.vector_sum.get(term, 0.0)
            cluster.vector_sum[term] = cluster.vector_sum.get(term, 0.0) + weight
        # ||s + v||² = ||s||² + 2·(v·s) + ||v||²，其中 ||v|| = 1
        cluster.sum_norm_sq += 2.0 * dot + 1.0
        cluster.members.append(post)
        cluster.platform_counts[post.platform] = cluster.platform_counts.get(post.platform, 0) + 1
        published_at = post.effective_time()
        if cluster.first_published_at is None or published_at < cluster.first_published_at:
            cluster.first_published_at = published_at
        if cluster.last_published_at is None or published_at > cluster.last_published_at:
            cluster.last_published_at = published_at
        cluster.last_seen_at = utcnow()

    def _create_cluster(self, post: Post, vector: dict[str, float]) -> Cluster:
        self._seq += 1
        published_at = post.effective_time()
        cluster = Cluster(
            cluster_id=f"c_{self._seq:06d}",
            vector_sum=dict(vector),
            sum_norm_sq=1.0,
            members=[post],
            platform_counts={post.platform: 1},
            first_published_at=published_at,
            last_published_at=published_at,
        )
        self._clusters[cluster.cluster_id] = cluster
        return cluster

    # ------------------------------------------------------------------ 维护
    def prune_fragments(self) -> int:
        """剔除规模不足的候选簇，返回被剔除的簇数。"""
        removable = [
            cid for cid, cluster in self._clusters.items() if cluster.size < self.config.min_cluster_size
        ]
        for cid in removable:
            self._unassigned.extend(self._clusters[cid].members)
            del self._clusters[cid]
        return len(removable)

    def _enforce_capacity(self) -> None:
        """候选簇超过上限时，优先回收最久未更新的碎片簇。

        被回收的成员放回未归类池，不能直接丢弃：否则这些帖子既不在任何簇里，
        也不会出现在 unassigned 统计中，下一轮便再没有机会重新归簇。
        """
        limit = self.config.max_candidate_clusters
        if len(self._clusters) <= limit:
            return
        fragments = sorted(
            (c for c in self._clusters.values() if c.size < self.config.min_cluster_size),
            key=lambda c: c.last_seen_at,
        )
        overflow = len(self._clusters) - limit
        for cluster in fragments[:overflow]:
            self._unassigned.extend(cluster.members)
            del self._clusters[cluster.cluster_id]

    # ------------------------------------------------------------------ 读出
    def stats(self) -> ClusterStats:
        sizes = [cluster.size for cluster in self._clusters.values()]
        total = len(sizes)
        fragments = sum(1 for size in sizes if size < self.config.min_cluster_size)
        published_sizes = [size for size in sizes if size >= self.config.min_cluster_size]
        largest = max(sizes) if sizes else 0
        total_posts = sum(sizes)
        return ClusterStats(
            total_clusters=total,
            published_clusters=len(published_sizes),
            fragment_clusters=fragments,
            # 与 6.4 节口径一致：平均簇规模只统计发布簇，碎片簇不计入分母
            mean_cluster_size=(sum(published_sizes) / len(published_sizes)) if published_sizes else 0.0,
            largest_cluster_share=(largest / total_posts) if total_posts else 0.0,
            unassigned_posts=len(self._unassigned),
        )

    def clusters(self) -> list[Cluster]:
        return list(self._clusters.values())

    def published_clusters(self) -> list[Cluster]:
        return [c for c in self._clusters.values() if c.size >= self.config.min_cluster_size]

    def keywords_for(self, cluster: Cluster, limit: int | None = None) -> list[Keyword]:
        return self.extractor.extract(cluster.members, self.model, limit)

    def publishable_topics(self) -> list[Topic]:
        """把可发布的簇转换为 Topic（heat 由 HeatCalculator 填充）。

        话题名取权重前三个关键词以空格连接，与 4.5.1 的字段说明和种子数据
        的命名口径一致；关键词不足时退化为已有词串，全部为空才用簇编号。
        """
        topics: list[Topic] = []
        for cluster in sorted(self.published_clusters(), key=lambda c: c.cluster_id):
            keywords = self.keywords_for(cluster)
            if keywords:
                name = " ".join(item.word for item in keywords[:3])
            else:
                name = "话题" + cluster.cluster_id
            topics.append(
                Topic(
                    topic_id="",
                    name=name,
                    post_count=cluster.size,
                    first_seen=cluster.first_published_at,
                    last_seen=cluster.last_published_at,
                    keywords=keywords,
                    platform_counts=dict(cluster.platform_counts),
                    member_post_ids=[p.post_id for p in cluster.members],
                )
            )
        return topics
