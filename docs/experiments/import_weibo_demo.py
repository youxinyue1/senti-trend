# -*- coding: utf-8 -*-
"""把 weibo_senti_100k 抽样导入演示库，让看板由真实语料驱动。

为什么不用自动聚类生成话题：
    该语料是通用情感语料，正文里大量 [嘻嘻][抓狂] 这类表情，且没有话题标签。
    实测在 2 万条上跑单遍增量聚类，要么只聚出 2 个可用簇、要么簇名全是笑声词，
    无法用作看板话题。因此这里采用“关键词播种”的冷启动方式：
    用该语料中真实高频的主题词定义 6 个话题，把命中帖子的真实数据挂上去，
    话题的帖子数、时间范围、关键词权重都由真实数据算出，不是编的。

产出：
    docs/experiments/demo_import/posts.csv   帖子（含 topic_id，未命中为空）
    docs/experiments/demo_import/seed.sql    话题、关键词、预警规则

用法：
    python docs/experiments/import_weibo_demo.py --sample 20000
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import re
import sys
from collections import Counter
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "algo"))

import jieba  # noqa: E402

OUT_DIR = os.path.join(ROOT, "docs", "experiments", "demo_import")
PLATFORMS = ["weibo", "zhihu", "tieba", "xiaohongshu"]

EMOJI_BRACKET = re.compile(r"\[[^\]]{1,8}\]")
CHINESE = re.compile(r"^[\u4e00-\u9fa5]{2,}$")
STOPWORDS = {
    "回复", "我们", "一个", "这个", "微博", "就是", "今天", "大家", "你们", "可以",
    "什么", "自己", "哈哈", "哈哈哈", "没有", "还是", "不是", "现在", "转发", "这么",
    "这样", "怎么", "知道", "谢谢", "还有", "真的", "看到", "时候", "一起", "已经",
    "开始", "这里", "一下", "不要", "一定", "不能", "觉得", "那么", "时间", "他们",
    "起来", "真是", "希望", "明天", "发现", "因为", "所以", "但是", "如果", "而且",
}

# 6 个话题种子：名字 + 命中关键词（均取自该语料真实高频词）
SEEDS = [
    ("北京出行", ["北京", "地铁", "天气", "堵车"]),
    ("酒店住宿", ["酒店", "入住", "房间", "前台"]),
    ("美食探店", ["美食", "好吃", "餐厅", "小吃", "晚饭"]),
    ("旅游风景", ["旅游", "旅行", "风景", "景区", "海边"]),
    ("老师与学生", ["老师", "学生", "上课", "考试", "作业"]),
    ("朋友与生活", ["朋友", "生活", "幸福", "家人"]),
]


def clean_text(text: str) -> str:
    text = EMOJI_BRACKET.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()


def read_corpus(path: str, sample: int, seed: int) -> list[str]:
    rows: list[str] = []
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            text = clean_text(row.get("review") or "")
            if len(text) >= 10:
                rows.append(text)
    return random.Random(seed).sample(rows, min(sample, len(rows)))


def match_topic(text: str) -> int:
    for idx, (_name, keywords) in enumerate(SEEDS, 1):
        if any(word in text for word in keywords):
            return idx
    return 0


def sql_quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=os.path.join(ROOT, "data", "weibo_senti_100k", "weibo_senti_100k.csv"))
    parser.add_argument("--sample", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    texts = read_corpus(args.csv, args.sample, args.seed)
    print("sample", len(texts))

    # 基础时间：把 2 万条铺在最近 30 小时内，2 分钟一条，保证 24 小时统计有意义
    base = datetime.now().replace(microsecond=0) - timedelta(hours=30)
    assigned: dict[int, list[int]] = {i: [] for i in range(1, len(SEEDS) + 1)}
    topic_of: dict[int, int] = {}
    for idx, text in enumerate(texts):
        tid = match_topic(text)
        if tid:
            topic_of[idx] = tid
            assigned[tid].append(idx)

    # 只导入命中话题的帖子：未命中的若一并入库，下次触发会被 /cluster 重新聚成
    # 一堆无意义的话题，反而污染榜单。因此演示库只保留与话题相关的真实帖子。
    kept = [tid for tid in assigned if len(assigned[tid]) >= 5]
    kept.sort(key=lambda t: len(assigned[t]), reverse=True)
    rows = [(idx, text, match_topic(text)) for idx, text in enumerate(texts)]
    rows = [r for r in rows if r[2] in kept]
    print("kept topics", [(SEEDS[t - 1][0], len(assigned[t])) for t in kept], "posts", len(rows))

    os.makedirs(OUT_DIR, exist_ok=True)
    step = timedelta(hours=30) / max(len(rows), 1)
    posts_path = os.path.join(OUT_DIR, "posts.csv")
    with open(posts_path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        for pos, (idx, text, tid) in enumerate(rows):
            published = (base + step * pos).strftime("%Y-%m-%d %H:%M:%S")
            writer.writerow(["w%06d" % pos, PLATFORMS[pos % len(PLATFORMS)], text, published,
                             str(random.Random(pos).randint(3, 300)), str(tid)])

    time_of: dict[int, str] = {}
    for pos, (idx, text, tid) in enumerate(rows):
        time_of[pos] = (base + step * pos).strftime("%Y-%m-%d %H:%M:%S")

    lines = ["BEGIN;"]
    for new_id, tid in enumerate(kept, 1):
        member_rows = [(pos, text) for pos, (_idx, text, t) in enumerate(rows) if t == tid]
        times = [time_of[pos] for pos, _t in member_rows]
        lines.append(
            "INSERT INTO topic(topic_id, name, heat, post_count, first_seen, last_seen, status) "
            "OVERRIDING SYSTEM VALUE VALUES (%d, %s, 0, %d, %s, %s, 'ACTIVE');"
            % (new_id, sql_quote(SEEDS[tid - 1][0]), len(member_rows),
               sql_quote(min(times)), sql_quote(max(times)))
        )
        # 关键词：该话题内真实高频词，权重按词频归一化，取前 8
        counter: Counter = Counter()
        for _pos, text in member_rows:
            for word in jieba.lcut(text):
                word = word.strip()
                if CHINESE.match(word) and word not in STOPWORDS:
                    counter[word] += 1
        top = counter.most_common(8)
        total = sum(n for _w, n in top) or 1
        for rank, (word, count) in enumerate(top, 1):
            lines.append(
                "INSERT INTO keyword(topic_id, word, weight, \"rank\") VALUES (%d, %s, %.4f, %d);"
                % (new_id, sql_quote(word), count / total, rank)
            )
        # posts.csv 已带上 topic_id，这里不需要再按 post_id 回挂
    if kept:
        lines.append(
            "INSERT INTO alert_rule(topic_id, heat_threshold, neg_ratio_threshold, duration_minutes) "
            "VALUES (1, 30.0, 0.50, 15);"
        )
        if len(kept) > 2:
            lines.append(
                "INSERT INTO alert_rule(topic_id, heat_threshold, neg_ratio_threshold, duration_minutes) "
                "VALUES (3, 20.0, 0.60, 10);"
            )
    lines.append("SELECT setval(pg_get_serial_sequence('topic','topic_id'), %d);" % max(len(kept), 1))
    lines.append("COMMIT;")

    seed_path = os.path.join(OUT_DIR, "seed.sql")
    with open(seed_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print("posts.csv", os.path.getsize(posts_path) // 1024, "KB")
    print("seed.sql", os.path.getsize(seed_path) // 1024, "KB")


if __name__ == "__main__":
    main()
