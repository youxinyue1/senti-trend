# -*- coding: utf-8 -*-
"""图 C-1 最终版：显式加载 simsun.ttc，避免字体名解析失效导致中文变方框。"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.font_manager import FontProperties
from datetime import datetime

FONT_PATH = r"C:\Windows\Fonts\simsun.ttc"
assert os.path.exists(FONT_PATH), "simsun.ttc 不存在"
F = FontProperties(fname=FONT_PATH)

BG, GRID, INK = "#FFFDF7", "#E4D5BD", "#4A3A2C"
COLOR = {"A": "#2F5D8C", "B": "#B8783C", "C": "#4F7A4A", "D": "#8C4A6E"}

COMMITS = [
    ("2026-11-30 21:58", "A"),
    ("2026-12-01 16:43", "B"), ("2026-12-01 16:43", "B"), ("2026-12-01 16:43", "B"),
    ("2026-12-01 16:43", "B"), ("2026-12-01 16:43", "B"), ("2026-12-01 16:43", "B"),
    ("2026-12-01 16:43", "B"), ("2026-12-01 16:43", "B"), ("2026-12-01 16:43", "B"),
    ("2026-12-01 16:43", "B"),
    ("2026-12-01 21:09", "A"),
    ("2026-12-02 10:51", "B"), ("2026-12-02 10:51", "B"),
    ("2026-12-03 19:28", "B"),
    ("2026-12-04 20:47", "C"),
    ("2026-12-05 16:16", "C"),
    ("2026-12-07 13:59", "D"),
    ("2026-12-08 17:17", "D"),
    ("2026-12-08 21:09", "A"),
]
TOTAL = len(COMMITS)
N = {"A": 3, "B": 13, "C": 2, "D": 2}

fig, ax = plt.subplots(figsize=(10.6, 5.4), dpi=200)
fig.patch.set_facecolor(BG)
ax.set_facecolor(BG)

for who in ("A", "B", "C", "D"):
    times = sorted(datetime.strptime(t, "%Y-%m-%d %H:%M") for t, w in COMMITS if w == who)
    xs = [datetime(2026, 11, 29)] + times
    ys = [0] + list(range(1, len(times) + 1))
    ax.step(xs, ys, where="post", color=COLOR[who], linewidth=2.0,
            label=f"成员 {who}（{N[who]} 次）")
    ax.scatter(times, range(1, len(times) + 1), s=26, color=COLOR[who], zorder=3)

ax.set_title(f"GitHub main 分支提交累积曲线（截至 2026-12-08，共 {TOTAL} 次提交）",
             fontproperties=F, fontsize=13, pad=12, color=INK)
ax.set_xlabel("提交时间（2026 年）", fontproperties=F, fontsize=10, color=INK)
ax.set_ylabel("累计提交次数", fontproperties=F, fontsize=10, color=INK)
ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%m-%d"))
ax.grid(axis="y", linestyle="--", alpha=0.55, color=GRID)
ax.set_ylim(0, 15)

leg = ax.legend(loc="upper left", frameon=False, fontsize=10)
for t in leg.get_texts():
    t.set_fontproperties(F)
    t.set_fontsize(10)

for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color("#B9A88F")
ax.tick_params(colors=INK)

ax.annotate("B 于 12-01 逐文件推送 10 个文件", xy=(datetime(2026, 12, 1, 16, 43), 10),
            xytext=(datetime(2026, 11, 29, 12), 12.8),
            fontproperties=F, fontsize=9.5, color=COLOR["B"],
            arrowprops=dict(arrowstyle="->", color=COLOR["B"], alpha=0.6))
ax.annotate("D：12-07、12-08 前端与预警接口", xy=(datetime(2026, 12, 8, 17, 17), 2),
            xytext=(datetime(2026, 12, 3, 8), 6.4),
            fontproperties=F, fontsize=9.5, color=COLOR["D"],
            arrowprops=dict(arrowstyle="->", color=COLOR["D"], alpha=0.6))

plt.tight_layout()
IMG = r"C:\Users\尤新越\Desktop\new-chat\_c_new\figC_1_new.png"
plt.savefig(IMG, bbox_inches="tight", facecolor=BG)
print("重绘完成:", IMG, os.path.getsize(IMG) // 1024, "KB")

# 重新嵌入 docx
from docx import Document
from docx.shared import Cm

P = r"C:\Users\尤新越\Desktop\new-chat\项目实践报告_四人整合稿_修订版_含全站截图.docx"
d = Document(P)
ps = [p for p in d.paragraphs if not p.style.name.startswith("toc")]
BLIP = ".//{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
for i, p in enumerate(ps):
    if p.text.strip().replace(" ", "").startswith("图C-1") and i > 0:
        prev = ps[i - 1]
        if prev._element.findall(BLIP):
            for r in list(prev.runs):
                r._element.getparent().remove(r._element)
            prev.add_run().add_picture(IMG, width=Cm(15.2))
            print("docx 中的图 C-1 已重新嵌入")
        break
d.save(P)
print("已保存:", P)
