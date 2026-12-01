"""F4 热度计算：帖子量、增速、跨平台扩散度加权 + 时间衰减 + 0—100 归一化。

口径与 5.2.2 的参数说明、6.4 的标定实验保持一致：

- 帖子量分量：log1p(n) / log1p(reference)，取对数压缩头部话题，超过参考值时截断为 1。
- 增速分量：比较当前窗与前一窗的帖子量，相对增速经 tanh 压缩到 0—1，
  零增长对应 0.5，负增长低于 0.5。
- 扩散分量：覆盖平台数占平台全集的比例（权重 0.7）与平台分布熵的归一化值
  （权重 0.3）加权，反映“同一话题是否跨平台外溢”。
- 时间衰减：0.5 ** (距最后一条帖子的小时数 / 半衰期)，半衰期默认 24 小时。
- 归一化：衰减后原始分在候选集内做 min—max 映射到 0—100；极差为 0 时
  退化为原始分乘 100。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Mapping, Sequence

from config import HeatConfig
from models import Topic


@dataclass
class HeatBreakdown:
    """单个话题的打分明细，便于日志与答辩时解释分数构成。"""

    volume: float
    growth: float
    diffusion: float
    decay: float
    raw: float


def _aware(value: datetime) -> datetime:
    """把时间统一成「同一坐标系」的 aware 值。

    naive 时间按墙钟直接标注为 UTC，而不是用 ``astimezone()`` 按系统时区换算：
    后者会让结果依赖容器 TZ（容器默认 UTC、Windows 本机为 UTC+8），同一批
    数据在不同环境下算出不同的衰减因子。这里把输入的 naive 时间与 now 都做
    同样处理，两者的差值恒等于墙钟差。
    """
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class HeatCalculator:
    def __init__(self, config: HeatConfig | None = None) -> None:
        self.config = config or HeatConfig()
        self.config.validate()

    # ------------------------------------------------------------------ 分量
    def volume_score(self, post_count: int) -> float:
        if post_count <= 0:
            return 0.0
        reference = max(self.config.volume_reference, 2)
        return min(1.0, math.log1p(post_count) / math.log1p(reference))

    def growth_score(self, recent: int, previous: int) -> float:
        """相对增速映射到 0—1；previous 为 0 时按 recent 是否出现区分。"""
        if previous <= 0:
            return 0.5 if recent <= 0 else min(1.0, 0.5 + 0.5 * math.tanh(recent / 10.0))
        rate = (recent - previous) / float(previous)
        return 0.5 * (1.0 + math.tanh(rate))

    def diffusion_score(self, platform_counts: Mapping[str, int]) -> float:
        total = sum(platform_counts.values())
        if total <= 0:
            return 0.0
        universe = max(len(self.config.platforms), 1)
        covered = len(platform_counts)
        coverage = min(1.0, covered / universe)
        entropy = 0.0
        for count in platform_counts.values():
            share = count / total
            if share > 0:
                entropy -= share * math.log(share)
        if covered <= 1 or universe <= 1:
            entropy_term = 0.0
        else:
            entropy_term = entropy / math.log(universe)
        return 0.7 * coverage + 0.3 * entropy_term

    def decay_factor(self, last_published_at: datetime | None, now: datetime) -> float:
        if last_published_at is None:
            return 0.0
        last = _aware(last_published_at)
        current = _aware(now)
        age_hours = max(0.0, (current - last).total_seconds() / 3600.0)
        return 0.5 ** (age_hours / self.config.half_life_hours)

    # ------------------------------------------------------------------ 打分
    def breakdown(
        self,
        post_count: int,
        platform_counts: Mapping[str, int],
        recent: int,
        previous: int,
        last_published_at: datetime | None,
        now: datetime,
    ) -> HeatBreakdown:
        volume = self.volume_score(post_count)
        growth = self.growth_score(recent, previous)
        diffusion = self.diffusion_score(platform_counts)
        decay = self.decay_factor(last_published_at, now)
        raw = (
            self.config.weight_volume * volume
            + self.config.weight_growth * growth
            + self.config.weight_diffusion * diffusion
        ) * decay
        return HeatBreakdown(volume=volume, growth=growth, diffusion=diffusion, decay=decay, raw=raw)

    def calc(self, topic: Topic, window_hours: int | None = None, now: datetime | None = None) -> float:
        """单话题热度，返回 0—100，一位小数。

        window_hours 仅用于日志与口径核对，窗口计数由调用方预先写入
        topic.recent_count 与 topic.previous_count，算法侧不查库。
        """
        now = _aware(now or datetime.now(tz=timezone.utc))
        scores = self.breakdown(
            post_count=topic.post_count,
            platform_counts=topic.platform_counts,
            recent=topic.recent_count,
            previous=topic.previous_count,
            last_published_at=topic.last_seen,
            now=now,
        )
        self._fill_components(topic, scores)
        return round(scores.raw * self.config.max_score, 1)

    def score_and_rank(self, topics: Sequence[Topic], now: datetime | None = None) -> list[Topic]:
        """写入 heat 并生成榜单，返回按热度降序排列的话题列表。"""
        if not topics:
            return []
        now = _aware(now or datetime.now(tz=timezone.utc))

        breakdowns: dict[str, HeatBreakdown] = {}
        for index, topic in enumerate(topics):
            scores = self.breakdown(
                post_count=topic.post_count,
                platform_counts=topic.platform_counts,
                recent=topic.recent_count,
                previous=topic.previous_count,
                last_published_at=topic.last_seen,
                now=now,
            )
            breakdowns[str(index)] = scores
            self._fill_components(topic, scores)

        raw_values = [breakdowns[str(i)].raw for i in range(len(topics))]
        low, high = min(raw_values), max(raw_values)
        span = high - low
        for index, topic in enumerate(topics):
            raw = breakdowns[str(index)].raw
            normalized = (raw - low) / span if span > 1e-9 else raw
            topic.heat = round(
                self.config.min_score + normalized * (self.config.max_score - self.config.min_score), 1
            )

        ranked = sorted(topics, key=lambda t: (-t.heat, -t.post_count, t.name))
        return ranked

    def _fill_components(self, topic: Topic, scores: HeatBreakdown) -> None:
        topic.components = {
            "volume": round(scores.volume, 4),
            "growth": round(scores.growth, 4),
            "diffusion": round(scores.diffusion, 4),
            "decay": round(scores.decay, 4),
        }
