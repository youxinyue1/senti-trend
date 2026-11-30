# -*- coding: utf-8 -*-
"""生成图4-1 系统架构图 与 图4-2 系统设计类图（学术风格，黑白为主）"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon

plt.rcParams["font.family"] = ["SimSun"]
plt.rcParams["axes.unicode_minus"] = False

OUT = r"c:\Users\尤新越\Desktop\new-chat\senti-trend\docs\diagrams"


def rect(ax, x, y, w, h, fc="white", ec="black", lw=1.0, ls="-", r=0.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle=f"round,pad=0.1,rounding_size={r}",
                                fc=fc, ec=ec, lw=lw, linestyle=ls))


def arrow(ax, x1, y1, x2, y2, ls="-", lw=1.0, style="-|>", ms=11, fc="black", ec="black"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle=style,
                                 mutation_scale=ms, lw=lw, color=ec,
                                 linestyle=ls, shrinkA=0, shrinkB=0, fc=fc))


# ================= 图4-1 系统架构图 =================
fig, ax = plt.subplots(figsize=(9.0, 6.2), dpi=200)
ax.set_xlim(0, 112); ax.set_ylim(0, 100); ax.axis("off")


def layer(y, h, title, boxes, fs=9.2):
    rect(ax, 2, y, 16, h, fc="#ececec", lw=1.1, r=1.0)
    ax.text(10, y + h / 2, title, ha="center", va="center",
            fontsize=11.5, fontweight="bold")
    rect(ax, 20, y, 86, h, fc="white", lw=1.3, r=0.8)
    for bx, bw, txt in boxes:
        rect(ax, bx, y + (h - 10) / 2, bw, 10, fc="white", lw=1.0)
        ax.text(bx + bw / 2, y + h / 2, txt, ha="center", va="center",
                fontsize=fs, linespacing=1.45)


# 展示层
layer(80, 14, "展示层", [
    (21.5, 19.5, "看板页面\n（榜单 / 情感分布）"),
    (42.9, 19.5, "话题详情页\n（趋势 / 词云）"),
    (64.3, 19.5, "预警中心页\n（未读预警）"),
    (85.7, 19.5, "数据源配置页\n（类型 / 端点）"),
])
# 应用层
layer(58, 14, "应用层", [
    (21.5, 15.3, "Dashboard\nController\n«边界»"),
    (38.4, 15.3, "Collection\nController\n«边界»"),
    (55.3, 15.3, "Health\nController\n«边界»"),
    (72.2, 15.3, "Scheduler\nService\n«控制»"),
    (89.1, 15.3, "Alert\nEvaluator\n«控制»"),
])
# 分析层
layer(36, 14, "分析层", [
    (21.5, 19.5, "文本预处理\n分词 / 规范化 / 判重"),
    (42.9, 19.5, "话题聚类\nθ=0.6，最小簇 5"),
    (64.3, 19.5, "情感判定\n规则 → 大模型"),
    (85.7, 19.5, "关键词与热度\nTF-IDF / 衰减"),
], fs=8.4)
# 数据层
layer(14, 14, "数据层", [
    (21.5, 26, "PostgreSQL 16\n八张表持久化"),
    (49.75, 26, "游标与内存缓存\n增量位点 / 榜单快照"),
    (78, 26, "数据库连接池\nJDBC"),
])

# 层间接口
arrow(ax, 30, 80, 30, 72, style="<|-|>", ms=10)
ax.text(31.5, 76, "REST / JSON（HTTPS）", ha="left", va="center", fontsize=9.2)
arrow(ax, 30, 58, 30, 50, style="<|-|>", ms=10)
ax.text(31.5, 54, "HTTP / JSON（8081 → 8000）", ha="left", va="center", fontsize=9.2)

# 应用层 → 数据层的 JDBC 侧向通道
ax.plot([106, 109.5], [65, 65], color="black", lw=1.0)
ax.plot([109.5, 109.5], [65, 21], color="black", lw=1.0)
arrow(ax, 109.5, 21, 106, 21, ms=10)
ax.text(111, 43, "JDBC", ha="center", va="center", fontsize=9.5, rotation=90)

ax.text(56, 8, "依赖方向：上层只能调用下层，同层内边界类调用控制类；",
        ha="center", va="center", fontsize=9.8)
ax.text(56, 4, "任一层异常只影响其下游，禁止反向依赖。",
        ha="center", va="center", fontsize=9.8)

plt.savefig(OUT + r"\fig4_1_arch.png", bbox_inches="tight", facecolor="white")
plt.close()


# ================= 图4-2 系统设计类图 =================
fig, ax = plt.subplots(figsize=(9.2, 7.0), dpi=200)
ax.set_xlim(0, 112); ax.set_ylim(0, 100); ax.axis("off")


def package(x, y, w, h, title):
    rect(ax, x, y, w, h, fc="#f5f5f5", ec="black", lw=1.2, r=0.8)
    ax.text(x + 2, y + h - 3, title, ha="left", va="center",
            fontsize=10.5, fontweight="bold")


def cbox(x, y, w, name, stereo, h=9):
    rect(ax, x, y, w, h, fc="white", lw=1.0, r=0.3)
    ax.text(x + w / 2, y + h - 3.2, name, ha="center", va="center", fontsize=10)
    ax.text(x + w / 2, y + 2.4, stereo, ha="center", va="center", fontsize=8.2)


# --- 采集包 ---
package(2, 50, 54, 48, "采集包（8 个类）")
cbox(4, 83.5, 24, "DataSource", "«实体»")
cbox(4, 72.5, 24, "CrawlTask", "«实体»")
cbox(4, 61.5, 24, "SchedulerService", "«控制»")
cbox(4, 51.5, 24, "Deduplicator", "«控制»")
cbox(30, 83.5, 24, "DataSourceAdapter", "«接口»")
cbox(30, 72.5, 24, "FileAdapter", "«控制»")
cbox(30, 61.5, 24, "MockAdapter", "«控制»")
cbox(30, 51.5, 24, "TextPreprocessor", "«控制»")

# 泛化：FileAdapter / MockAdapter → DataSourceAdapter
arrow(ax, 38, 81.5, 40, 83.5, style="-|>", ms=12, fc="white", ec="black", lw=1.0)
ax.plot([54, 55.2, 55.2, 52], [66, 66, 82.8, 82.8], color="black", lw=1.0)
arrow(ax, 52, 82.8, 52, 83.5, style="-|>", ms=12, fc="white", ec="black", lw=1.0)

# 依赖：SchedulerService → DataSourceAdapter / Deduplicator
arrow(ax, 28, 66, 30, 66, ls=(0, (3, 2)), lw=0.9, ms=9)
arrow(ax, 16, 61.5, 16, 60.7, ls=(0, (3, 2)), lw=0.9, ms=9)

# --- 分析包 ---
package(58, 50, 52, 48, "分析包（7 个类）")
cbox(60, 83.5, 24, "KeywordExtractor", "«控制»")
cbox(60, 72.5, 24, "TopicClusterer", "«控制»")
cbox(60, 61.5, 24, "HeatCalculator", "«控制»")
cbox(60, 51.5, 24, "SentimentAnalyzer", "«控制»")
cbox(86, 72.5, 22, "SentimentResult", "«实体»")
cbox(86, 61.5, 22, "LlmAnalyzer", "«控制»")
cbox(86, 51.5, 22, "LexiconAnalyzer", "«控制»")

arrow(ax, 84, 56, 86, 56, ls=(0, (3, 2)), lw=0.9, ms=9)
arrow(ax, 84, 59.6, 86, 61.2, ls=(0, (3, 2)), lw=0.9, ms=9)

# --- 内容包 ---
package(2, 0, 38, 44, "内容包（3 个类）")
cbox(5, 30, 32, "Post", "«实体»")
cbox(5, 18.5, 32, "Topic", "«实体»")
cbox(5, 7, 32, "Keyword", "«实体»")
# Post * — 1 Topic；Topic 1 — 1..* Keyword
ax.plot([21, 21], [30, 27.5], color="black", lw=1.0)
ax.text(19.4, 28.75, "*", fontsize=9.5, ha="right", va="center")
ax.text(22, 28.75, "1", fontsize=9.5, ha="left", va="center")
ax.plot([21, 21], [18.5, 16], color="black", lw=1.0)
ax.text(19.4, 17.25, "1", fontsize=9.5, ha="right", va="center")
ax.text(22, 17.25, "1..*", fontsize=9.5, ha="left", va="center")

# --- 预警包 ---
package(42, 0, 34, 44, "预警包（3 个类）")
cbox(44, 30, 30, "AlertEvaluator", "«控制»")
cbox(44, 18.5, 30, "AlertRule", "«实体»")
cbox(44, 7, 30, "AlertRecord", "«实体»")
arrow(ax, 59, 30, 59, 27.5, ls=(0, (3, 2)), lw=0.9, ms=9)
ax.plot([59, 59], [18.5, 16], color="black", lw=1.0)
ax.text(57.4, 17.25, "1", fontsize=9.5, ha="right", va="center")
ax.text(60, 17.25, "1..*", fontsize=9.5, ha="left", va="center")

# --- 展示包 ---
package(78, 0, 32, 44, "展示包（1 个类）")
cbox(82, 18.5, 24, "DashboardController", "«边界»")

# 跨包依赖
arrow(ax, 16, 50, 16, 39, ls=(0, (3, 2)), lw=0.9, ms=9)
ax.text(18.5, 47.2, "写入帖子", ha="left", va="center", fontsize=8.6)
ax.plot([60, 60, 40], [50, 48.1, 48.1], color="black", lw=0.9, linestyle=(0, (3, 2)))
arrow(ax, 40, 48.1, 40, 44, ls=(0, (3, 2)), lw=0.9, ms=9)
ax.text(50, 46.1, "读写话题与情感", ha="center", va="center", fontsize=8.4)
arrow(ax, 44, 24, 38, 24, ls=(0, (3, 2)), lw=0.9, ms=9)
arrow(ax, 82, 23, 76, 23, ls=(0, (3, 2)), lw=0.9, ms=9)

plt.savefig(OUT + r"\fig4_2_class.png", bbox_inches="tight", facecolor="white")
plt.close()

print("done")
