"""F4 热度计算的单元测试：分量单调性、衰减、归一化与榜单排序。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from config import HeatConfig
from heat import HeatCalculator
from models import Topic

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)


def make_topic(
    topic_id: str,
    post_count: int,
    platform_counts: dict[str, int],
    last_seen_minutes: int = 0,
    recent: int = 0,
    previous: int = 0,
) -> Topic:
    return Topic(
        topic_id=topic_id,
        name=topic_id,
        post_count=post_count,
        platform_counts=platform_counts,
        last_seen=NOW - timedelta(minutes=last_seen_minutes),
        recent_count=recent,
        previous_count=previous,
    )


def test_volume_is_log_scaled_and_capped() -> None:
    calculator = HeatCalculator(HeatConfig(volume_reference=200))
    assert calculator.volume_score(0) == 0.0
    assert calculator.volume_score(10) < calculator.volume_score(100)
    assert calculator.volume_score(500) == 1.0


def test_growth_centers_at_half() -> None:
    calculator = HeatCalculator()
    assert calculator.growth_score(10, 10) == pytest.approx(0.5)
    assert calculator.growth_score(30, 10) > 0.8
    assert calculator.growth_score(5, 10) < 0.3


def test_diffusion_rewards_cross_platform() -> None:
    calculator = HeatCalculator()
    single = calculator.diffusion_score({"weibo": 10})
    double = calculator.diffusion_score({"weibo": 10, "zhihu": 10})
    all_four = calculator.diffusion_score(
        {"weibo": 5, "zhihu": 5, "xiaohongshu": 5, "douyin": 5}
    )
    assert single < double < all_four
    assert all_four == pytest.approx(1.0)


def test_decay_halves_after_half_life() -> None:
    """默认半衰期为 24 小时，12 小时后衰减到约 0.707。"""
    calculator = HeatCalculator()
    assert calculator.config.half_life_hours == 24.0
    assert calculator.decay_factor(NOW, NOW) == pytest.approx(1.0)
    assert calculator.decay_factor(NOW - timedelta(hours=24), NOW) == pytest.approx(0.5)
    assert calculator.decay_factor(NOW - timedelta(hours=12), NOW) == pytest.approx(2**-0.5)
    assert calculator.decay_factor(None, NOW) == 0.0


def test_calc_returns_bounded_single_score() -> None:
    calculator = HeatCalculator()
    topic = make_topic("t1", 50, {"weibo": 30, "zhihu": 20}, recent=20, previous=10)
    score = calculator.calc(topic, window_hours=2, now=NOW)
    assert 0.0 <= score <= 100.0
    assert set(topic.components) == {"volume", "growth", "diffusion", "decay"}


def test_score_and_rank_within_range_and_sorted() -> None:
    calculator = HeatCalculator()
    hot = make_topic("t1", 400, {"weibo": 200, "zhihu": 80, "xiaohongshu": 70, "douyin": 50}, recent=60, previous=10)
    warm = make_topic("t2", 80, {"weibo": 50, "zhihu": 30}, last_seen_minutes=30, recent=20, previous=12)
    cold = make_topic("t3", 6, {"weibo": 6}, last_seen_minutes=300, recent=1, previous=2)
    ranked = calculator.score_and_rank([cold, hot, warm], NOW)
    assert [t.topic_id for t in ranked] == ["t1", "t2", "t3"]
    assert all(0.0 <= t.heat <= 100.0 for t in ranked)
    assert ranked[0].heat == pytest.approx(100.0)
    assert ranked[-1].heat == pytest.approx(0.0)
    assert ranked[0].heat >= ranked[1].heat >= ranked[2].heat


def test_tie_break_prefers_smaller_name() -> None:
    calculator = HeatCalculator()
    a = make_topic("t1", 20, {"weibo": 10}, recent=5, previous=5)
    b = make_topic("t2", 20, {"weibo": 10}, recent=5, previous=5)
    ranked = calculator.score_and_rank([b, a], NOW)
    assert ranked[0].topic_id == "t1"
    assert ranked[0].heat == ranked[1].heat


def test_empty_input_returns_empty() -> None:
    assert HeatCalculator().score_and_rank([], NOW) == []
