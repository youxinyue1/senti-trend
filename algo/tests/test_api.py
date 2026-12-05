"""算法服务接口测试：/health、/cluster、/heat 的契约字段与参数校验。"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from main import app

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)
CORPUS = {
    "台风": ["台风", "路径", "预警", "沿海", "降雨", "应急"],
    "手机": ["手机", "发布会", "新机", "影像", "价格", "预售"],
    "演唱会": ["演唱会", "门票", "开票", "现场", "舞美", "主办方"],
}


def build_payload() -> dict:
    posts = []
    index = 0
    for core in CORPUS.values():
        for offset in range(6):
            posts.append(
                {
                    "postId": f"p{index:04d}",
                    "platform": ("weibo", "zhihu", "tieba")[(index + offset) % 3],
                    "content": " ".join(core),
                    "publishTime": (NOW - timedelta(minutes=offset * 10)).isoformat(),
                    "tokens": core,
                }
            )
            index += 1
    return {"posts": posts}


def test_health_reports_up() -> None:
    client = TestClient(app)
    body = client.get("/health").json()
    assert body["status"] == "UP"
    assert "llmConfigured" in body


def test_cluster_returns_topics_and_keywords() -> None:
    client = TestClient(app)
    body = client.post("/cluster", json=build_payload()).json()
    assert body["clusters"] >= 3
    assert body["published"] == len(body["topics"])
    assert 0.0 <= body["fragmentRatio"] <= 1.0
    first = body["topics"][0]
    for field in ("name", "postCount", "platformCount", "firstSeen", "lastSeen", "postIds", "keywords"):
        assert field in first
    assert [kw["rank"] for kw in first["keywords"]] == list(range(1, len(first["keywords"]) + 1))


def test_cluster_rejects_invalid_threshold() -> None:
    client = TestClient(app)
    payload = build_payload()
    payload["params"] = {"similarityThreshold": 1.5}
    assert client.post("/cluster", json=payload).status_code == 422


def test_heat_returns_sorted_scores() -> None:
    client = TestClient(app)
    payload = {
        "now": NOW.isoformat(),
        "windowHours": 2,
        "topics": [
            {"topicId": 1, "postCount": 40, "lastSeen": (NOW - timedelta(hours=1)).isoformat(),
             "platformCounts": {"weibo": 20, "zhihu": 12, "tieba": 8}, "recentCount": 18, "previousCount": 9},
            {"topicId": 2, "postCount": 10, "lastSeen": (NOW - timedelta(hours=6)).isoformat(),
             "platformCounts": {"weibo": 10}, "recentCount": 2, "previousCount": 3},
        ],
    }
    body = client.post("/heat", json=payload).json()
    topics = body["topics"]
    assert [t["topicId"] for t in topics] == ["1", "2"]
    assert topics[0]["heat"] == 100.0
    assert set(topics[0]["components"]) == {"volume", "growth", "diffusion", "decay"}
    assert 0.0 <= topics[1]["heat"] <= 100.0
