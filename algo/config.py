"""F3/F4 的可调参数集中定义。

阈值与权重只在此处出现一次，报告 5.2.2 的参数说明、6.4 的标定实验
与运行时默认值取自同一份定义，避免正文、图表与代码三处口径不一致。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ClusterConfig:
    """F3 话题聚类的参数。"""

    similarity_threshold: float = 0.6
    min_cluster_size: int = 5
    max_keywords: int = 10
    min_keyword_len: int = 2
    prune_fragments: bool = True
    max_candidate_clusters: int = 500

    def validate(self) -> None:
        if not 0.0 < self.similarity_threshold < 1.0:
            raise ValueError("similarity_threshold 必须落在 (0, 1) 区间")
        if self.min_cluster_size < 1:
            raise ValueError("min_cluster_size 必须为正整数")
        if self.max_keywords < 1:
            raise ValueError("max_keywords 必须为正整数")


@dataclass(frozen=True)
class HeatConfig:
    """F4 热度计算的参数：三项权重之和必须为 1，半衰期单位为小时。"""

    weight_volume: float = 0.50
    weight_growth: float = 0.35
    weight_diffusion: float = 0.15
    volume_reference: int = 200
    half_life_hours: float = 24.0
    growth_window_hours: int = 2
    platforms: tuple[str, ...] = ("weibo", "zhihu", "xiaohongshu", "douyin")
    min_score: float = 0.0
    max_score: float = 100.0

    def validate(self) -> None:
        total = self.weight_volume + self.weight_growth + self.weight_diffusion
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"三个权重之和必须为 1，当前为 {total}")
        if self.half_life_hours <= 0:
            raise ValueError("half_life_hours 必须为正数")
        if self.volume_reference < 1:
            raise ValueError("volume_reference 必须为正整数")
