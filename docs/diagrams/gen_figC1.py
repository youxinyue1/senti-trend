# -*- coding: utf-8 -*-
"""生成附录C 图C-1 提交历史（据 git log 真实记录渲染为表格图）"""
import subprocess
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.family"] = ["SimSun"]

OUT = r"c:\Users\尤新越\Desktop\new-chat\senti-trend\docs\diagrams\figC_1_gitlog.png"
r = subprocess.run(["git", "log", "--pretty=format:%h|%an|%ad|%s", "--date=format:%Y-%m-%d %H:%M"],
                   cwd=r"c:\Users\尤新越\Desktop\new-chat\senti-trend",
                   capture_output=True, text=True, encoding="utf-8")
rows = [line.split("|", 3) for line in r.stdout.strip().splitlines() if line]
rows.reverse()

cell = [["序号", "提交号", "作者", "时间", "提交信息"]]
for i, (h, an, ad, msg) in enumerate(rows, start=1):
    # 提交信息过长时折行显示
    msg = msg if len(msg) <= 46 else msg[:44] + "…"
    cell.append([str(i), h, an, ad, msg])

fig, ax = plt.subplots(figsize=(10.2, 4.6), dpi=200)
ax.axis("off")
tb = ax.table(cellText=cell[1:], colLabels=cell[0], loc="center", cellLoc="center")
tb.auto_set_font_size(False)
tb.set_fontsize(8.5)
tb.scale(1, 1.55)
widths = [0.07, 0.1, 0.13, 0.19, 0.51]
for (row, col), c in tb.get_celld().items():
    c.set_width(widths[col])
    c.set_edgecolor("black")
    if row == 0:
        c.set_facecolor("#e8e8e8")
        c.set_text_props(fontweight="bold")
ax.set_title("图C-1　提交历史（%d 次提交）" % len(rows), fontsize=11, pad=6)
plt.savefig(OUT, bbox_inches="tight", facecolor="white")
plt.close()
print("saved:", OUT)
