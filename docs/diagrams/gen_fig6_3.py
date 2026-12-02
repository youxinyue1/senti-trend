# -*- coding: utf-8 -*-
"""生成图6-3 性能压测曲线（数据来自 backend/bench_scale_result.json 的实测结果）"""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.family"] = ["SimSun"]
plt.rcParams["axes.unicode_minus"] = False

OUT = r"c:\Users\尤新越\Desktop\new-chat\senti-trend\docs\diagrams\fig6_3_perf.png"
SRC = r"c:\Users\尤新越\Desktop\new-chat\senti-trend\backend\bench_scale_result.json"

rows = json.load(open(SRC, encoding="utf-8"))
scales = [r["post_total"] / 10000 for r in rows]
rank_qps = [r["ranking"]["qps"] for r in rows]
task_qps = [r["tasks"]["qps"] for r in rows]
rank_p95 = [r["ranking"]["p95_ms"] for r in rows]
task_p95 = [r["tasks"]["p95_ms"] for r in rows]

fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.9), dpi=200)
labels = ["1 万", "5 万", "10 万"]

# (a) 吞吐量
ax = axes[0]
ax.plot(scales, rank_qps, marker="o", color="black", lw=1.2, ms=5,
        label="榜单接口")
ax.plot(scales, task_qps, marker="s", color="black", lw=1.2, ms=5,
        ls=(0, (4, 2)), label="采集任务接口")
ax.set_xlabel("帖子总量（万条）", fontsize=10)
ax.set_ylabel("QPS", fontsize=10)
ax.set_title("(a) 吞吐量随数据规模的变化", fontsize=10.5)
ax.set_xticks(scales)
ax.set_xticklabels(labels, fontsize=9.5)
ax.set_ylim(0, 1600)
ax.grid(True, ls=":", lw=0.6, color="0.7")
ax.legend(fontsize=8.8, frameon=False, loc="lower right")

# (b) P95 响应时间
ax = axes[1]
ax.plot(scales, rank_p95, marker="o", color="black", lw=1.2, ms=5,
        label="榜单接口")
ax.plot(scales, task_p95, marker="s", color="black", lw=1.2, ms=5,
        ls=(0, (4, 2)), label="采集任务接口")
ax.set_xlabel("帖子总量（万条）", fontsize=10)
ax.set_ylabel("P95 响应时间（ms）", fontsize=10)
ax.set_title("(b) P95 响应时间随数据规模的变化", fontsize=10.5)
ax.set_xticks(scales)
ax.set_xticklabels(labels, fontsize=9.5)
ax.set_ylim(0, 100)
ax.grid(True, ls=":", lw=0.6, color="0.7")
ax.legend(fontsize=8.8, frameon=False, loc="upper right")

for ax in axes:
    ax.tick_params(labelsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

plt.tight_layout()
plt.savefig(OUT, bbox_inches="tight", facecolor="white")
print("saved:", OUT)
