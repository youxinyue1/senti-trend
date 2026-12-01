# -*- coding: utf-8 -*-
"""补跑档2（5万）与档3（10万）：批量导入构造规模后压接口，合并档1 真实采集结果"""
import json
import os

from bench_scale import DATA_DIR, OUT, cleanup, copy_in, gen_csv, psql, stress

results = []

# 档1 结果（完整采集链路，已实测完成）
with open(OUT, encoding="utf-8") as f:
    results.append(json.load(f)[0])

cleanup()
gen_csv(os.path.join(DATA_DIR, "bench_10000.csv"), 0, 10000)
gen_csv(os.path.join(DATA_DIR, "add_40000.csv"), 10000, 40000)
gen_csv(os.path.join(DATA_DIR, "add_50000.csv"), 50000, 50000)

# ---- 档2：构造 5 万规模 ----
copy_in(os.path.join(DATA_DIR, "bench_10000.csv"))
copy_in(os.path.join(DATA_DIR, "add_40000.csv"))
n5 = int(psql("SELECT count(*) FROM post;"))
r1 = stress("/api/dashboard/ranking", 10, 100)
r2 = stress("/api/collect/tasks", 10, 100)
results.append({"level": n5, "mode": "批量导入构造规模", "collect_s": None,
                "stored": 50000, "post_total": n5, "ingest_per_s": None,
                "status": None, "ranking": r1, "tasks": r2})
print(json.dumps(results[-1], ensure_ascii=False, indent=1))

# ---- 档3：构造 10 万规模 ----
copy_in(os.path.join(DATA_DIR, "add_50000.csv"))
n10 = int(psql("SELECT count(*) FROM post;"))
r1 = stress("/api/dashboard/ranking", 10, 100)
r2 = stress("/api/collect/tasks", 10, 100)
results.append({"level": n10, "mode": "批量导入构造规模", "collect_s": None,
                "stored": 100000, "post_total": n10, "ingest_per_s": None,
                "status": None, "ranking": r1, "tasks": r2})
print(json.dumps(results[-1], ensure_ascii=False, indent=1))

cleanup()
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print("saved:", OUT)
