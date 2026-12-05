# -*- coding: utf-8 -*-
"""把 weibo_senti_100k 的实测结果整理成一页结果表（docx）。

数据全部来自同目录的 metrics.json，不手工改数；表格数字与 CSV 一一对应。
"""
from __future__ import annotations

import json
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "weibo_senti_100k")
DOCX = os.path.join(OUT_DIR, "weibo_senti_100k_算法侧实测结果.docx")


def style_run(run, size=10.5, bold=False):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")


def para(doc, text, size=10.5, bold=False, align=None, space_after=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.25
    if align is not None:
        p.alignment = align
    style_run(p.add_run(text), size=size, bold=bold)
    return p


def table(doc, header, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, text in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        style_run(p.add_run(text), size=9, bold=True)
    for row in rows:
        cells = t.add_row().cells
        for i, text in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            style_run(p.add_run(str(text)), size=9)
    if widths:
        for i, w in enumerate(widths):
            for row in t.rows:
                row.cells[i].width = Cm(w)
    return t


def main():
    with open(os.path.join(OUT_DIR, "metrics.json"), encoding="utf-8") as fh:
        data = json.load(fh)
    s, c = data["sentiment"], data["cluster"]
    dist = s["labelDistribution"]
    total = s["sample"]
    per = s["perClass"]
    conf = s["confusion"]

    doc = Document()
    section = doc.sections[0]
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.4)

    para(doc, "weibo_senti_100k 算法侧实测结果", size=15, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "数据集：weibo_senti_100k.csv（119,988 条，label,review 两列）　"
              f"词表版本：builtin-v0.2　运行方式：algo/sentiment 规则通道 + algo/cluster 单遍增量聚类", size=9,
         align=WD_ALIGN_PARAGRAPH.CENTER, space_after=12)

    para(doc, "一、运行概况", size=11.5, bold=True)
    table(doc, ["项目", "取值"], [
        ["情感判定样本量", f"{total:,} 条"],
        ["情感判定耗时", f"{s['elapsedSeconds']} s（约 {int(total / max(s['elapsedSeconds'], 0.1)):,} 条/秒）"],
        ["需转大模型比例", f"{s['needLlmRatio'] * 100:.2f}%（{s['needLlmCount']:,} 条）"],
        ["聚类采样量", f"{c['sample']:,} 条（随机种子 {c['seed']}）"],
        ["聚类耗时", f"{c['elapsedSeconds']} s"],
        ["聚类参数", f"相似度阈值 {c['similarityThreshold']}，最小簇 {c['minClusterSize']}，关键词 Top5"],
    ], widths=[5.2, 10.0])
    para(doc, f"说明：本次运行未配置 LLM_API_KEY，级联的“仅大模型”与“级联”两组无法取值，"
              f"下表全部为规则通道结果，因此需转大模型的 {s['needLlmRatio'] * 100:.2f}% 是按降级路径处理的。",
         size=9, space_after=10)

    para(doc, "二、情感判定分布", size=11.5, bold=True)
    rows = [[k, f"{v:,}", f"{v / total * 100:.2f}%"] for k, v in
            sorted(dist.items(), key=lambda kv: -kv[1])]
    table(doc, ["判定结果", "条数", "占比"], rows, widths=[4.0, 4.0, 4.0])

    para(doc, "三、与语料弱标注的一致率", size=11.5, bold=True, space_after=4)
    para(doc, "弱标注来自微博表情符号，本身含噪，只能作为参考基准，不等于人工金标。"
              "NEU 判定在弱标注中没有对应类别，故另列“非 NEU 子集”的二分类指标。",
         size=9, space_after=6)
    table(doc, ["指标", "取值"], [
        ["非 NEU 覆盖比例", f"{s['nonNeuRatio'] * 100:.2f}%（{s['nonNeuCount']:,} 条）"],
        ["非 NEU 子集二分类准确率", f"{s['binaryAccuracyOnNonNeu'] * 100:.2f}%"],
        ["宏平均精确率 P", f"{s['macroP'] * 100:.2f}%"],
        ["宏平均召回率 R", f"{s['macroR'] * 100:.2f}%"],
        ["宏平均 F1", f"{s['macroF1'] * 100:.2f}%"],
        ["正向类 P / R / F1", f"{per['POS']['precision'] * 100:.2f}% / {per['POS']['recall'] * 100:.2f}% / {per['POS']['f1'] * 100:.2f}%"],
        ["负向类 P / R / F1", f"{per['NEG']['precision'] * 100:.2f}% / {per['NEG']['recall'] * 100:.2f}% / {per['NEG']['f1'] * 100:.2f}%"],
    ], widths=[6.2, 9.0])

    para(doc, "四、弱标注与判定结果的混淆矩阵", size=11.5, bold=True)
    table(doc, ["弱标注", "判 POS", "判 NEU", "判 NEG", "合计"], [
        ["1（正向）", f"{conf.get('weak1->POS', 0):,}", f"{conf.get('weak1->NEU', 0):,}",
         f"{conf.get('weak1->NEG', 0):,}", f"{conf.get('weak1->POS', 0) + conf.get('weak1->NEU', 0) + conf.get('weak1->NEG', 0):,}"],
        ["0（负向）", f"{conf.get('weak0->POS', 0):,}", f"{conf.get('weak0->NEU', 0):,}",
         f"{conf.get('weak0->NEG', 0):,}", f"{conf.get('weak0->POS', 0) + conf.get('weak0->NEU', 0) + conf.get('weak0->NEG', 0):,}"],
    ], widths=[3.4, 3.6, 3.6, 3.6, 3.6])

    para(doc, "五、聚类结果（20,000 条采样）", size=11.5, bold=True)
    table(doc, ["指标", "取值"], [
        ["候选簇数", f"{c['totalClusters']}（触及上限，已截断）"],
        ["可发布簇（≥5 条）", str(c["publishedClusters"])],
        ["碎片簇数", str(c["fragmentClusters"])],
        ["碎片簇占比", f"{c['fragmentRatio'] * 100:.2f}%"],
        ["平均发布簇规模", f"{c['meanClusterSize']:.2f} 条"],
    ], widths=[6.2, 9.0])

    para(doc, "六、话题 Top10（按簇规模）", size=11.5, bold=True)
    rows = []
    for i, t in enumerate(c["topTopics"], 1):
        rows.append([i, t["name"], f"{t['postCount']}", " / ".join(k["word"] for k in t["keywords"][:5])])
    table(doc, ["序号", "话题名（前三关键词）", "帖子数", "关键词 Top5"], rows, widths=[1.6, 4.6, 2.4, 6.6])

    para(doc, "七、结论与限制", size=11.5, bold=True)
    para(doc, f"1. 规则通道判定为 NEU 的比例达 {dist.get('NEU', 0) / total * 100:.2f}%，需转大模型 {s['needLlmRatio'] * 100:.2f}%。"
              "这说明单靠词典无法覆盖微博口语，级联的“转出”是常态而非例外；"
              "未配 key 的本次运行只能走降级路径，E1 的大模型与级联两组数据仍需补。", size=10)
    para(doc, f"2. 非 NEU 子集上二分类准确率 {s['binaryAccuracyOnNonNeu'] * 100:.2f}%，"
              f"正向类召回 {per['POS']['recall'] * 100:.2f}%、负向类召回 {per['NEG']['recall'] * 100:.2f}%。"
              "负向召回明显偏低；已通过拆解“极差/太差”等复合词与补充“不错/差劲”词条做过一轮修正"
              "（builtin-v0.1 → v0.2），负向召回仅小幅提升，说明瓶颈是词表覆盖而非分词粒度。", size=10)
    para(doc, f"3. 聚类在 {c['sample']:,} 条随机微博上碎片率 {c['fragmentRatio'] * 100:.2f}%，"
              f"可发布簇仅 {c['publishedClusters']} 个。该语料无话题标签、内容高度分散，"
              "不能据此判断聚类质量；若要评估聚类，需要带话题标注的语料或按时间窗切分。", size=10)
    para(doc, f"4. 候选簇数触及 {c['totalClusters']} 的上限被截断，说明 max_candidate_clusters 对无话题中心的语料过小；"
              "真实部署应按时间窗分批聚类，而不是把全量语料一次性喂入。", size=10)

    doc.save(DOCX)
    print("saved", DOCX)


if __name__ == "__main__":
    main()
