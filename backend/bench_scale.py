# -*- coding: utf-8 -*-
"""
A 专项：三档数据量压测（1万 / 5万 / 10万条）
口径：
  档1  1 万条：走完整 F1/F2 链路（CSV→适配器→清洗→SimHash去重→入库），记录采集吞吐
  档2  5 万条：在档1 基础上批量导入追加 4 万条，构造 5 万规模后压接口
  档3 10 万条：再批量导入追加 5 万条，构造 10 万规模后压接口
每档记录：入库条数、采集耗时/吞吐、接口 QPS、平均响应、P95/P99。
压测后清理 bench 数据并还原数据源端点。
用法: python bench_scale.py
"""
import csv
import json
import os
import random
import statistics
import subprocess
import sys
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))

# 以下路径均可用环境变量覆盖，默认值与开发机一致，克隆后无需改代码即可运行
PSQL = os.environ.get("SENTI_PSQL", r"D:\pgsql\bin\psql.exe")
DB_ARGS = [PSQL, "-h", "127.0.0.1", "-U", "senti", "-d", "senti_trend"]
ENV = dict(os.environ, PGPASSWORD=os.environ.get("SENTI_PGPASSWORD", "senti123"))
BASE = os.environ.get("SENTI_BASE", "http://127.0.0.1:8081")
DATA_DIR = os.environ.get("SENTI_DATA_DIR", r"D:\senti-data")
ORIG_ENDPOINT = os.environ.get("SENTI_ORIG_ENDPOINT", "D:/senti-data/seed_posts.csv")
# 输出固定写回脚本所在目录，避免写死个人桌面路径
OUT = os.environ.get("SENTI_BENCH_OUT", os.path.join(HERE, "bench_scale_result.json"))

LEVELS = [10000, 50000, 100000]
random.seed(20261108)

SUBJ = ["食堂", "校园网", "图书馆", "宿舍", "快递站", "教学楼", "体育馆", "浴室",
        "奖学金", "考研报名", "校运会", "后勤", "饮水机", "班车", "自习室", "网络报修"]
VERB = ["涨价", "断网", "占座", "排队", "报修", "维修", "停水", "延期", "公示",
        "调整", "拥堵", "翻新", "停运", "积压", "延时", "限流"]
FEEL = ["学生意见很大", "希望尽快处理", "学校暂未回应", "工作人员已到场",
        "影响日常作息", "引发集中投诉", "已在平台回复", "需要公开说明",
        "多数人表示理解", "建议优化流程", "现场秩序混乱", "整改效果不错"]


def gen_content(i):
    """随机组合差异较大的文本，避免被 SimHash 误判重复"""
    return (f"{random.choice(SUBJ)}{random.choice(VERB)}，{random.choice(FEEL)}，"
            f"{random.choice(SUBJ)}{random.choice(VERB)}的情况已持续{random.randint(1, 30)}天，"
            f"{random.choice(FEEL)}。编号{i}反馈，{random.choice(FEEL)}。")


def gen_csv(path, start, count):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["post_id", "platform", "content", "publish_time", "like_count"])
        for i in range(start, start + count):
            hh = (16 + i // 3600) % 24
            mm = (i // 60) % 60
            ss = i % 60
            w.writerow([f"b{i:06d}", ("weibo", "zhihu", "tieba")[i % 3], gen_content(i),
                        f"2026-11-08 {hh:02d}:{mm:02d}:{ss:02d}", random.randint(0, 500)])
    return path


def psql(sql):
    r = subprocess.run(DB_ARGS + ["-t", "-A", "-c", sql], env=ENV,
                       capture_output=True, text=True, encoding="gbk", errors="replace")
    if r.returncode != 0:
        print("PSQL ERROR:", (r.stderr or "")[:400])
    return (r.stdout or "").strip()


def copy_in(path):
    """批量导入追加数据（仅压测构造规模用）"""
    sql = (f"\\copy post(post_id,platform,content,publish_time,like_count) "
           f"FROM '{path}' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')")
    r = subprocess.run(DB_ARGS + ["-c", sql], env=ENV,
                       capture_output=True, text=True, encoding="gbk", errors="replace")
    if r.returncode != 0:
        print("COPY ERROR:", (r.stderr or "")[:400])


def trigger():
    url = f"{BASE}/api/collect/trigger?sourceId=1&keyword="
    req = urllib.request.Request(url, method="POST")
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=1800) as r:
        body = json.loads(r.read().decode("utf-8"))
    return time.perf_counter() - t0, body


def stress(path, conc, per_thread):
    lat, err, lock = [], [], threading.Lock()

    def w():
        for _ in range(per_thread):
            t0 = time.perf_counter()
            try:
                with urllib.request.urlopen(BASE + path, timeout=20) as r:
                    r.read()
                    ok = r.status == 200
            except Exception:
                ok = False
            dt = (time.perf_counter() - t0) * 1000
            with lock:
                (lat if ok else err).append(dt)

    th = [threading.Thread(target=w) for _ in range(conc)]
    t0 = time.perf_counter()
    for t in th:
        t.start()
    for t in th:
        t.join()
    el = time.perf_counter() - t0
    lat.sort()
    p = lambda q: lat[min(int(q * len(lat)), len(lat) - 1)] if lat else 0
    return {
        "qps": round(len(lat) / el, 1), "avg_ms": round(statistics.mean(lat), 1) if lat else 0,
        "p95_ms": round(p(0.95), 1), "p99_ms": round(p(0.99), 1),
        "success": len(lat), "fail": len(err),
    }


def cleanup():
    psql("DELETE FROM post WHERE post_id LIKE 'b%';")
    psql(f"UPDATE data_source SET endpoint='{ORIG_ENDPOINT}' WHERE id=1;")


def main():
    results = []
    cleanup()

    total = int(psql("SELECT count(*) FROM post;"))
    print("基线帖子数:", total)

    # ---- 档1：1 万条完整采集链路 ----
    csv1 = gen_csv(os.path.join(DATA_DIR, "bench_10000.csv"), 0, 10000)
    psql(f"UPDATE data_source SET endpoint='{csv1}' WHERE id=1;")
    dur, body = trigger()
    stored = body.get("fetch_count", 0)
    n_now = int(psql("SELECT count(*) FROM post;"))
    r1 = stress("/api/dashboard/ranking", 10, 100)
    r2 = stress("/api/collect/tasks", 10, 100)
    rec = {"level": total + 10000, "mode": "完整采集链路",
           "collect_s": round(dur, 1), "stored": stored,
           "post_total": n_now, "ingest_per_s": round(stored / dur, 2),
           "status": body.get("status"), "ranking": r1, "tasks": r2}
    results.append(rec)
    print(json.dumps(rec, ensure_ascii=False, indent=1))

    # ---- 档2：追加至 5 万 ----
    csv2 = gen_csv(os.path.join(DATA_DIR, "add_40000.csv"), 10000, 40000)
    copy_in(csv2)
    n5 = int(psql("SELECT count(*) FROM post;"))
    r1 = stress("/api/dashboard/ranking", 10, 100)
    r2 = stress("/api/collect/tasks", 10, 100)
    rec = {"level": n5, "mode": "批量导入构造规模",
           "collect_s": None, "stored": 40000, "post_total": n5,
           "ingest_per_s": None, "status": None, "ranking": r1, "tasks": r2}
    results.append(rec)
    print(json.dumps(rec, ensure_ascii=False, indent=1))

    # ---- 档3：追加至 10 万 ----
    csv3 = gen_csv(os.path.join(DATA_DIR, "add_50000.csv"), 50000, 50000)
    copy_in(csv3)
    n10 = int(psql("SELECT count(*) FROM post;"))
    r1 = stress("/api/dashboard/ranking", 10, 100)
    r2 = stress("/api/collect/tasks", 10, 100)
    rec = {"level": n10, "mode": "批量导入构造规模",
           "collect_s": None, "stored": 50000, "post_total": n10,
           "ingest_per_s": None, "status": None, "ranking": r1, "tasks": r2}
    results.append(rec)
    print(json.dumps(rec, ensure_ascii=False, indent=1))

    cleanup()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("\nsaved:", OUT)


if __name__ == "__main__":
    main()
