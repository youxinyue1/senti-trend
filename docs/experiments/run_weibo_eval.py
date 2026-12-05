# -*- coding: utf-8 -*-
"""用 weibo_senti_100k 跑算法侧实测（情感 + 聚类）。

情感：走 algo/sentiment 的规则通道计分，并统计“需要转大模型”的比例。
      未配置 LLM_API_KEY 时级联退化为规则通道，因此本脚本只记规则结果与转出率，
      不把弱标签当作人工金标，报告时用“与语料弱标注的一致率”这一表述。
聚类：单遍增量聚类是 O(n×k)，全量 12 万会非常慢，故按 --cluster-limit 采样，
      并固定随机种子，结果可复现。

用法：
    python docs/experiments/run_weibo_eval.py --limit 0 --cluster-limit 20000
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys
import time
from collections import Counter
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BASE_TIME = datetime(2026, 1, 1, 0, 0, 0)
sys.path.insert(0, os.path.join(ROOT, "algo"))

import jieba  # noqa: E402

from cluster import KeywordExtractor, TopicClusterer  # noqa: E402
from config import ClusterConfig  # noqa: E402
from models import Post  # noqa: E402
from sentiment import cascade, lexicon  # noqa: E402


def load_rows(path: str, limit: int) -> list[tuple[int, str]]:
    """读取语料；limit>0 时随机抽样而不是取前 N 条。

    该语料按标签成段排列（前半正向、后半负向），直接取前 N 条会让抽样
    只剩单一类别，二分类指标失去意义，因此限定条数时按固定种子打乱。
    """
    rows: list[tuple[int, str]] = []
    with open(path, encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            text = (row.get("review") or "").strip()
            if not text:
                continue
            try:
                label = int(row.get("label", ""))
            except ValueError:
                continue
            rows.append((label, text))
    if limit and limit < len(rows):
        rows = random.Random(42).sample(rows, limit)
    return rows


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 4), round(r, 4), round(f, 4)


def evaluate_sentiment(rows: list[tuple[int, str]]) -> dict:
    counts = Counter()
    confusion = Counter()          # (weak, pred)
    binary_tp = {"POS": 0, "NEG": 0}
    binary_fp = {"POS": 0, "NEG": 0}
    binary_fn = {"POS": 0, "NEG": 0}
    scored = 0
    need_llm = 0
    start = time.time()

    for weak, text in rows:
        tokens = [t for t in jieba.lcut(text) if t.strip()]
        rule = lexicon.score_tokens(tokens)
        label = cascade._rule_label(rule["score"])
        counts[label] += 1
        confusion[(weak, label)] += 1
        if rule["hit_count"] < cascade.MIN_HITS or rule["confidence"] < cascade.CONF_THRESHOLD:
            need_llm += 1
        if label != "NEU":
            scored += 1
            truth = "POS" if weak == 1 else "NEG"
            if label == truth:
                binary_tp[truth] += 1
            else:
                binary_fp[label] += 1
                binary_fn[truth] += 1

    total = len(rows)
    correct_binary = binary_tp["POS"] + binary_tp["NEG"]
    metrics = {}
    for cls in ("POS", "NEG"):
        metrics[cls] = prf(binary_tp[cls], binary_fp[cls], binary_fn[cls])
    macro_p = round((metrics["POS"][0] + metrics["NEG"][0]) / 2, 4)
    macro_r = round((metrics["POS"][1] + metrics["NEG"][1]) / 2, 4)
    macro_f = round((metrics["POS"][2] + metrics["NEG"][2]) / 2, 4)

    return {
        "sample": total,
        "elapsedSeconds": round(time.time() - start, 1),
        "labelDistribution": dict(counts),
        "labelRatio": {k: round(v / total, 4) for k, v in counts.items()},
        "needLlmCount": need_llm,
        "needLlmRatio": round(need_llm / total, 4),
        "nonNeuCount": scored,
        "nonNeuRatio": round(scored / total, 4),
        "binaryAccuracyOnNonNeu": round(correct_binary / scored, 4) if scored else 0.0,
        "binaryAccuracyOnAll": round(correct_binary / total, 4),
        "macroP": macro_p,
        "macroR": macro_r,
        "macroF1": macro_f,
        "perClass": {k: {"precision": v[0], "recall": v[1], "f1": v[2]} for k, v in metrics.items()},
        "confusion": {f"weak{weak}->{pred}": c for (weak, pred), c in sorted(confusion.items())},
    }


def evaluate_clusters(rows: list[tuple[int, str]], cluster_limit: int, seed: int = 42) -> dict:
    sample = rows if not cluster_limit else random.Random(seed).sample(rows, min(cluster_limit, len(rows)))
    config = ClusterConfig()
    clusterer = TopicClusterer(config, extractor=KeywordExtractor(top_k=10, min_keyword_len=config.min_keyword_len))
    start = time.time()
    for idx, (_weak, text) in enumerate(sample):
        tokens = tuple(t.strip() for t in jieba.lcut(text) if t.strip())
        clusterer.add(Post(post_id="w%06d" % idx, text=text, platform="weibo",
                           tokens=tokens,
                           # 该语料没有时间字段；按行序造等间隔时间，仅用于簇的
                           # 首末时间与热度排序，不影响相似度与聚类结果
                           published_at=BASE_TIME + timedelta(seconds=idx)))
    topics = clusterer.publishable_topics()
    stats = clusterer.stats()
    top = sorted(topics, key=lambda t: t.post_count, reverse=True)[:10]
    return {
        "sample": len(sample),
        "seed": seed,
        "elapsedSeconds": round(time.time() - start, 1),
        "similarityThreshold": config.similarity_threshold,
        "minClusterSize": config.min_cluster_size,
        "totalClusters": stats.total_clusters,
        "publishedClusters": stats.published_clusters,
        "fragmentClusters": stats.fragment_clusters,
        "fragmentRatio": round(stats.fragment_ratio, 4),
        "meanClusterSize": round(stats.mean_cluster_size, 2),
        "topTopics": [
            {
                "name": t.name,
                "postCount": t.post_count,
                "platformCount": t.platform_count,
                "keywords": [{"word": k.word, "weight": k.weight} for k in t.keywords[:5]],
            }
            for t in top
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=os.path.join(ROOT, "data", "weibo_senti_100k", "weibo_senti_100k.csv"))
    parser.add_argument("--limit", type=int, default=0, help="0 表示全量")
    parser.add_argument("--cluster-limit", type=int, default=20000)
    parser.add_argument("--out", default=os.path.join(ROOT, "docs", "experiments", "weibo_senti_100k"))
    args = parser.parse_args()

    rows = load_rows(args.csv, args.limit)
    print("loaded", len(rows))
    os.makedirs(args.out, exist_ok=True)

    sentiment = evaluate_sentiment(rows)
    print("sentiment done", sentiment["elapsedSeconds"], "s")
    clusters = evaluate_clusters(rows, args.cluster_limit)
    print("cluster done", clusters["elapsedSeconds"], "s")

    result = {"dataset": os.path.basename(args.csv), "sentiment": sentiment, "cluster": clusters}
    with open(os.path.join(args.out, "metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    with open(os.path.join(args.out, "sentiment_distribution.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["label", "count", "ratio"])
        for label, count in sentiment["labelDistribution"].items():
            writer.writerow([label, count, round(count / sentiment["sample"], 4)])

    with open(os.path.join(args.out, "confusion.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["weakLabel", "predicted", "count"])
        for key, count in sentiment["confusion"].items():
            weak, pred = key.replace("weak", "").split("->")
            writer.writerow([weak, pred, count])

    with open(os.path.join(args.out, "topic_top10.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["rank", "topicName", "postCount", "topKeywords"])
        for idx, topic in enumerate(clusters["topTopics"], 1):
            writer.writerow([idx, topic["name"], topic["postCount"],
                             " / ".join(k["word"] for k in topic["keywords"])])

    print(json.dumps({"sentiment": {k: v for k, v in sentiment.items() if k not in ("confusion",)},
                      "cluster": {k: v for k, v in clusters.items() if k != "topTopics"}},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
