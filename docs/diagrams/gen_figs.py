# -*- coding: utf-8 -*-
"""生成图3-1 核心业务流程图 与 图4-3 数据采集与去重时序图（学术风格，黑白为主）"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import matplotlib.font_manager as fm

plt.rcParams["font.family"] = ["SimSun"]
plt.rcParams["axes.unicode_minus"] = False

OUT = r"c:\Users\尤新越\Desktop\new-chat\senti-trend\docs\diagrams"

# ================= 图3-1 核心业务流程图 =================
fig, ax = plt.subplots(figsize=(9.6, 7.2), dpi=200)
ax.set_xlim(0, 100); ax.set_ylim(0, 80); ax.axis("off")

def box(x, y, w, h, text, fc="white", fs=10.5, style="round,pad=0.15,rounding_size=0.6"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style,
                                fc=fc, ec="black", lw=1.1))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=fs)

def diamond(cx, cy, w, h, text, fs=9.5):
    ax.add_patch(plt.Polygon([(cx-w/2,cy),(cx,cy+h/2),(cx+w/2,cy),(cx,cy-h/2)],
                             fc="white", ec="black", lw=1.1))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs)

def arrow(x1, y1, x2, y2, label=None, lx=0, ly=1.3, ls="-"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=13, lw=1.0, color="black",
                                 linestyle=ls, shrinkA=0, shrinkB=0))
    if label:
        ax.text((x1+x2)/2 + lx, (y1+y2)/2 + ly, label, ha="center",
                va="center", fontsize=9)

# 主流程（中列 x中心=38）
box(28, 74, 20, 4.4, "开始（手动/定时触发）", style="round,pad=0.15,rounding_size=2")
box(28, 65, 20, 4.8, "F1 多源数据采集\nFile / Mock 适配器")
diamond(38, 55.5, 18, 7.5, "拉取成功?")
box(28, 43.5, 20, 4.8, "F2 文本清洗与规范化")
diamond(38, 34.5, 18, 7.5, "长度>=5?")
diamond(38, 22.5, 24, 8, "postId已存在或\nSimHash汉明<=3?")
box(28, 10.5, 20, 4.8, "帖子入库（post表）")

# 右侧异常出口（x=66..92）
box(66, 53.5, 28, 4.6, "retryCount+1，指数退避后重试")
box(66, 45.5, 28, 4.6, "重试超过3次：任务置FAILED\n记录error_msg", fc="#f2f2f2")
box(66, 32.5, 28, 4.6, "噪声过滤，丢弃不入库", fc="#f2f2f2")
box(66, 20.5, 28, 4.6, "判定为重复，丢弃不入库", fc="#f2f2f2")

# 底部分析流水线（虚线框，B/C/D职责）
ax.add_patch(plt.Rectangle((4, 1.5), 92, 5.5, fc="#fafafa", ec="black",
                           lw=1.0, linestyle=(0, (4, 3))))
ax.text(50, 4.2, "分析流水线（入库后触发）：F3 话题聚类 → F4 热度榜单 → F5 情感判定 → F6 看板展示 / 超阈值预警",
        ha="center", va="center", fontsize=9.5)

# 主流程箭头
arrow(38, 74, 38, 70.3)
arrow(38, 65, 38, 59.6)
arrow(38, 51.8, 38, 48.8, "是", lx=2.5)
arrow(38, 43.5, 38, 38.7)
arrow(38, 30.8, 38, 27, "是", lx=2.5)
arrow(38, 18.5, 38, 15.8, "否", lx=2.5)
# 异常分支
arrow(47, 55.5, 66, 55.8, "否")
arrow(80, 53.5, 80, 50.6)
ax.add_patch(FancyArrowPatch((66, 55.8), (47.5, 60.5), arrowstyle="-|>",
                             mutation_scale=13, lw=1.0, color="black",
                             connectionstyle="arc3,rad=0.25"))
ax.text(60, 61.5, "重试<=3次，重新拉取", fontsize=9, ha="center")
arrow(47, 34.5, 66, 34.8, "否")
arrow(50, 22.5, 66, 22.8, "是")
# 入库 -> 分析流水线
arrow(38, 10.5, 38, 7.2, ls=(0, (4, 3)))

ax.text(50, 79.2, "", ha="center")
plt.savefig(OUT + r"\fig3_1_flow.png", bbox_inches="tight", facecolor="white")
plt.close()

# ================= 图4-3 数据采集与去重时序图 =================
fig, ax = plt.subplots(figsize=(10.5, 7.0), dpi=200)
ax.set_xlim(0, 100); ax.set_ylim(0, 78); ax.axis("off")

objs = ["定时调度器/\n管理员", "SchedulerService", "DataSourceAdapter", "数据源平台",
        "Deduplicator", "TextPreprocessor", "CrawlTask"]
xs = [6, 22, 40, 57, 71, 84, 96]
top = 72
for x, name in zip(xs, objs):
    ax.add_patch(FancyBboxPatch((x-5.5, top), 11, 4.4, boxstyle="round,pad=0.1",
                                fc="white", ec="black", lw=1.1))
    ax.text(x, top+2.2, name, ha="center", va="center", fontsize=9.5)
    ax.plot([x, x], [4, top], color="black", lw=0.9, linestyle=(0, (4, 3)))

def msg(y, i, j, text, num, ret=False, self_msg=False):
    x1, x2 = xs[i], xs[j]
    st = "-|>"
    ls = (0, (4, 3)) if ret else "-"
    ax.add_patch(FancyArrowPatch((x1, y), (x2, y), arrowstyle=st,
                                 mutation_scale=12, lw=1.0, color="black", linestyle=ls))
    ax.text((x1+x2)/2, y+1.1, f"{num}: {text}", ha="center", fontsize=9)

y = 66
msg(y, 0, 1, "trigger(sourceId, keyword)", 1); y -= 5
msg(y, 1, 2, "fetch(keyword, since)", 2); y -= 5
msg(y, 2, 3, "请求增量数据", 3); y -= 5
msg(y, 3, 2, "返回原始帖子列表", 4, ret=True); y -= 5
msg(y, 2, 1, "List<RawPost>", 5, ret=True); y -= 5.6

# loop 片段框
ax.add_patch(plt.Rectangle((15, y-15.5), 74, 16.5, fc="none", ec="black", lw=1.0))
ax.text(16, y-0.4, "loop [每条原始帖子]", fontsize=9, fontweight="bold")
msg(y-3.4, 1, 4, "isDuplicate(raw)", 6); 
msg(y-6.8, 4, 1, "true / false", 7, ret=True)
msg(y-10.2, 1, 5, "segment(content)", 8)
msg(y-13.6, 5, 1, "List<Token>", 9, ret=True)
y -= 19.5

msg(y, 1, 6, "updateStatus(SUCCESS, fetchCount)", 10); y -= 6.5

# alt 片段框
ax.add_patch(plt.Rectangle((15, y-6.5), 74, 7.5, fc="none", ec="black", lw=1.0))
ax.text(16, y+0.3, "alt [采集异常]", fontsize=9, fontweight="bold")
ax.add_patch(FancyArrowPatch((xs[1], y-3.6), (xs[6], y-3.6), arrowstyle="-|>",
                             mutation_scale=12, lw=1.0, color="black"))
ax.text((xs[1]+xs[6])/2, y-2.5, "11: retryCount+1；<3则退避重试，否则置FAILED并记录error_msg",
        ha="center", fontsize=9)

ax.text(50, 0.5, "图4-3　数据采集与去重时序图", ha="center", fontsize=12)
plt.savefig(OUT + r"\fig4_3_seq.png", bbox_inches="tight", facecolor="white")
plt.close()
print("OK: fig3_1_flow.png, fig4_3_seq.png")
