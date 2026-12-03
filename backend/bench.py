# -*- coding: utf-8 -*-
"""
senti-trend 后端接口压测脚本（报告 §6.2 数据来源）
用法: python bench.py
输出: bench_result.json + 控制台表格
"""
import argparse
import json
import os
import statistics
import threading
import time
import urllib.request

BASE = os.environ.get("SENTI_BASE", "http://127.0.0.1:8081")

# (名称, 路径, 并发数, 每线程请求数)
CASES = [
    ("health",      "/api/health",            10, 100),
    ("ranking",     "/api/dashboard/ranking", 10, 100),
    ("task_list",   "/api/collect/tasks",     10, 100),
    ("ranking_c50", "/api/dashboard/ranking", 50, 60),
]


def worker(path, n, latencies, errors, lock):
    for _ in range(n):
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(BASE + path, timeout=10) as r:
                r.read()
                ok = r.status == 200
        except Exception:
            ok = False
        dt = (time.perf_counter() - t0) * 1000
        with lock:
            if ok:
                latencies.append(dt)
            else:
                errors.append(1)


def run_case(name, path, conc, per_thread):
    latencies, errors, lock = [], [], threading.Lock()
    threads = [threading.Thread(target=worker, args=(path, per_thread, latencies, errors, lock))
               for _ in range(conc)]
    t0 = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    elapsed = time.perf_counter() - t0

    total = conc * per_thread
    ok = len(latencies)
    lat_sorted = sorted(latencies)
    p = lambda q: lat_sorted[min(int(q * len(lat_sorted)), len(lat_sorted) - 1)] if lat_sorted else 0
    return {
        "case": name, "path": path, "concurrency": conc,
        "total": total, "success": ok, "fail": len(errors),
        "elapsed_s": round(elapsed, 2),
        "qps": round(ok / elapsed, 1),
        "avg_ms": round(statistics.mean(latencies), 1) if latencies else 0,
        "p50_ms": round(p(0.50), 1), "p95_ms": round(p(0.95), 1),
        "p99_ms": round(p(0.99), 1), "max_ms": round(lat_sorted[-1], 1) if lat_sorted else 0,
    }


def _parse_args():
    global BASE
    ap = argparse.ArgumentParser(description="senti-trend 后端接口压测")
    ap.add_argument("--base", default=BASE, help="服务地址，默认取环境变量 SENTI_BASE")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                  "bench_result.json"),
                    help="结果输出路径")
    args = ap.parse_args()
    BASE = args.base.rstrip("/")
    return args


def warmup(n=10):
    """预热：剔除首次建连、线程池初始化等冷启动开销，使首轮数据可比"""
    for _ in range(n):
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=5) as r:
                r.read()
        except Exception:
            pass


def main():
    args = _parse_args()
    warmup()
    results = [run_case(*c) for c in CASES]
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    hdr = f"{'case':<14}{'conc':>5}{'total':>7}{'ok':>7}{'fail':>5}{'qps':>9}{'avg':>8}{'p50':>8}{'p95':>8}{'p99':>8}{'max':>9}"
    print(hdr)
    for r in results:
        print(f"{r['case']:<14}{r['concurrency']:>5}{r['total']:>7}{r['success']:>7}{r['fail']:>5}"
              f"{r['qps']:>9}{r['avg_ms']:>8}{r['p50_ms']:>8}{r['p95_ms']:>8}{r['p99_ms']:>8}{r['max_ms']:>9}")


if __name__ == "__main__":
    main()
