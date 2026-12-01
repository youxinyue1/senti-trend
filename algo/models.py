"""senti-trend 分析服务的领域对象。

字段与仓库 db/init.sql 的 post、topic、keyword 三张表逐列对应，
差异只有两点：一是 topic.topic_id 在算法侧尚未生成，初值为空串，
由后端插入后回填；二是热度分量、窗口计数属于运行时中间量，
只随响应返回，不落库。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Sequence


def utcnow() -> datetime:
    """统一使用带时区的 UTC 时间，避免 naive/aware 混用。"""
    return datetime.now(tz=timezone.utc)


@dataclass(frozen=True)
class Post:
    """聚类输入：一条已完成清洗与去重的帖子（F2 的输出）。"""

    post_id: str
    text: str
    platform: str
    published_at: datetime
    tokens: tuple[str, ...] = field(default_factory=tuple)

    def effective_time(self) -> datetime:
        """统一时间口径。

        上游（Java 的 SchedulerService）传的是不带时区的本地墙钟时间，
        这里必须原样保留，不能补 UTC：补了会让返回给调用方的 ISO 串带上
        ``+00:00``，Java 侧 ``LocalDateTime.parse`` 会直接抛
        DateTimeParseException。带时区的输入才换算到 UTC。
        """
        if self.published_at.tzinfo is None:
            return self.published_at
        return self.published_at.astimezone(timezone.utc)


@dataclass
class Keyword:
    """关键词实体，对应 keyword 表。rank 为 SQL 保留字，落库时需加双引号。"""

    word: str
    weight: float
    rank: int
    topic_id: str = ""
    id: int | None = None


@dataclass
class Topic:
    """话题实体，对应 topic 表（9 列）。"""

    topic_id: str
    name: str
    heat: float = 0.0
    pos_ratio: float | None = None
    neg_ratio: float | None = None
    post_count: int = 0
    first_seen: datetime | None = None
    last_seen: datetime | None = None
    status: str = "ACTIVE"

    # 以下为运行时中间量，不落库
    keywords: Sequence[Keyword] = field(default_factory=tuple)
    platform_counts: dict[str, int] = field(default_factory=dict)
    recent_count: int = 0
    previous_count: int = 0
    components: dict[str, float] = field(default_factory=dict)
    member_post_ids: list[str] = field(default_factory=list)

    @property
    def platform_count(self) -> int:
        return len(self.platform_counts)

    def top_keywords(self, limit: int = 10) -> list[str]:
        return [item.word for item in self.keywords[:limit]]


@dataclass
class Cluster:
    """内部候选簇。对外只暴露转成 Topic 之后的结果。"""

    cluster_id: str
    vector_sum: dict[str, float]
    sum_norm_sq: float = 0.0
    members: list[Post] = field(default_factory=list)
    platform_counts: dict[str, int] = field(default_factory=dict)
    first_published_at: datetime | None = None
    last_published_at: datetime | None = None
    created_at: datetime = field(default_factory=utcnow)
    last_seen_at: datetime = field(default_factory=utcnow)

    @property
    def size(self) -> int:
        return len(self.members)

    def centroid(self) -> dict[str, float]:
        """质心方向（已做 L2 归一化）。范数增量维护，无需每次重算。"""
        if not self.members or self.sum_norm_sq <= 0.0:
            return {}
        norm = math.sqrt(self.sum_norm_sq)
        return {term: value / norm for term, value in self.vector_sum.items()}
