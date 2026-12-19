"""Build the final Word report (and cover art) from the published artifacts.

Run with the bundled Office Python:
    python tools/build_report.py
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "code" / "artifacts"
FIG = ROOT / "deliverables" / "figures"
SHOT = ROOT / "deliverables" / "screenshots"
OUT = ROOT / "deliverables" / "report"
OUT.mkdir(parents=True, exist_ok=True)

INK = RGBColor(0x17, 0x25, 0x1F)
INK_SOFT = RGBColor(0x42, 0x54, 0x4A)
TEAL = RGBColor(0x0B, 0x6A, 0x5E)
COPPER = RGBColor(0xC2, 0x5A, 0x2E)
MUTED = RGBColor(0x6B, 0x76, 0x6E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

PAPER = "F3EDDF"
PAPER_BRIGHT = "FCF9F1"
PAPER_DEEP = "E7DFCC"
LINE = "D6CBB7"

SERIF = "Noto Serif SC"
SANS = "Noto Sans SC"
MONO = "Consolas"

STATE = {"fig": 0, "table": 0}


# ---------------------------------------------------------------------------
# low-level docx helpers
# ---------------------------------------------------------------------------

def set_run_font(run, name=SANS, size=10.5, bold=False, color=INK, italic=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def set_style_font(style, name, size, color=INK, bold=False):
    style.font.name = name
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = color
    rpr = style.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def shade_cell(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = tcpr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcpr.append(shd)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)


def cell_margins(cell, top=50, bottom=50, left=80, right=80):
    tcpr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for name, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcpr.append(mar)


def table_borders(table, color=LINE, sz=4):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tblpr.append(borders)


def add_bottom_border(paragraph, color=LINE, sz="8", space="4"):
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), sz)
    bottom.set(qn("w:space"), space)
    bottom.set(qn("w:color"), color)
    pbdr.append(bottom)
    ppr.append(pbdr)


def shade_paragraph(paragraph, fill=PAPER_BRIGHT):
    ppr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    ppr.append(shd)


TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`)")


def add_rich(paragraph, text, size=10.5, color=INK, font=SANS):
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            set_run_font(run, font, size, True, color)
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            set_run_font(run, MONO, size - 1, False, TEAL)
        else:
            run = paragraph.add_run(part)
            set_run_font(run, font, size, False, color)
    return paragraph


def para(doc, text="", *, size=10.5, color=INK, bold=False, align=None,
         space_before=0, space_after=6, first_indent=True, line=1.55):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(space_before)
    pf.space_after = Pt(space_after)
    pf.line_spacing = line
    if first_indent:
        pf.first_line_indent = Cm(0.74)
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    if text:
        add_rich(p, text, size, color)
        if bold:
            for run in p.runs:
                run.font.bold = True
    return p


def bullet(doc, text, *, size=10.5, color=INK):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.45
    add_rich(p, text, size, color)
    return p


def numbered(doc, text, *, size=10.5, color=INK):
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.45
    add_rich(p, text, size, color)
    return p


def heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    if level == 1:
        add_bottom_border(h, "B7A98D", "8", "5")
    return h


def figure(doc, filename, caption, width=16.0, space_after=10):
    STATE["fig"] += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(FIG / filename if (FIG / filename).exists() else SHOT / filename),
                    width=Cm(width))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(space_after)
    add_rich(cap, f"图 {STATE['fig']}　{caption}", 8.8, MUTED)
    return p


def table(doc, caption, headers, rows, widths, *, font_size=9, header_fill="0B6A5E",
          align=None, first_col_bold=False):
    STATE["table"] += 1
    cap = doc.add_paragraph()
    cap.paragraph_format.space_before = Pt(6)
    cap.paragraph_format.space_after = Pt(3)
    cap.paragraph_format.keep_with_next = True
    add_rich(cap, f"表 {STATE['table']}　{caption}", 8.8, MUTED)
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    table_borders(t)
    hdr = t.rows[0]
    trpr = hdr._tr.get_or_add_trPr()
    tblheader = OxmlElement("w:tblHeader")
    tblheader.set(qn("w:val"), "true")
    trpr.append(tblheader)
    for i, text in enumerate(headers):
        cell = hdr.cells[i]
        cell.width = Cm(widths[i])
        shade_cell(cell, header_fill)
        cell_margins(cell)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_rich(p, text, font_size, WHITE)
        for run in p.runs:
            run.font.bold = True
    for r, row in enumerate(rows):
        tr = t.add_row()
        for i, text in enumerate(row):
            cell = tr.cells[i]
            cell.width = Cm(widths[i])
            cell_margins(cell)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            shade_cell(cell, PAPER_BRIGHT if r % 2 == 0 else PAPER)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            if align and i < len(align):
                p.alignment = {"l": WD_ALIGN_PARAGRAPH.LEFT, "c": WD_ALIGN_PARAGRAPH.CENTER,
                               "r": WD_ALIGN_PARAGRAPH.RIGHT}.get(align[i], WD_ALIGN_PARAGRAPH.LEFT)
            add_rich(p, str(text), font_size, INK)
            if first_col_bold and i == 0:
                for run in p.runs:
                    run.font.bold = True
    gap = doc.add_paragraph()
    gap.paragraph_format.space_after = Pt(5)
    return t


def callout(doc, title, text, *, fill=PAPER_BRIGHT, accent="C25A2E"):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    table_borders(t, accent, 6)
    cell = t.rows[0].cells[0]
    cell.width = Cm(16.2)
    shade_cell(cell, fill)
    cell_margins(cell, 120, 120, 160, 160)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    add_rich(p, title, 9.6, TEAL)
    for run in p.runs:
        run.font.bold = True
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.line_spacing = 1.45
    add_rich(p2, text, 9.6, INK_SOFT)
    gap = doc.add_paragraph()
    gap.paragraph_format.space_after = Pt(4)
    return t


def code_block(doc, lines):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.25)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.15
    shade_paragraph(p, "EFE8D9")
    for i, line in enumerate(lines):
        if i:
            p.add_run().add_break()
        run = p.add_run(line)
        set_run_font(run, MONO, 8.6, False, INK_SOFT)
    return p


def page_break(doc):
    doc.add_page_break()


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("第 ")
    set_run_font(run, SANS, 8, False, MUTED)
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "end")
    run2 = paragraph.add_run()
    run2._r.append(fld1)
    run2._r.append(instr)
    run2._r.append(fld2)
    set_run_font(run2, SANS, 8, False, MUTED)
    run3 = paragraph.add_run(" 页")
    set_run_font(run3, SANS, 8, False, MUTED)


def add_header_footer(doc):
    section = doc.sections[0]
    section.different_first_page_header_footer = True
    hp = section.header.paragraphs[0]
    hp.paragraph_format.space_after = Pt(0)
    add_rich(hp, "STEAM 独立游戏 · 发售前定价与发行决策", 7.8, MUTED)
    add_bottom_border(hp, LINE, "4", "3")
    add_page_number(section.footer.paragraphs[0])


# ---------------------------------------------------------------------------
# cover art
# ---------------------------------------------------------------------------

def make_cover(path):
    W, H = 1600, 2263
    img = Image.new("RGB", (W, H), "#F3EDDF")
    draw = ImageDraw.Draw(img)
    for x in range(0, W, 80):
        draw.line([(x, 0), (x, H)], fill="#EAE2D1", width=1)
    for y in range(0, H, 80):
        draw.line([(0, y), (W, y)], fill="#EAE2D1", width=1)
    draw.rectangle([0, 1830, W, H], fill="#0A2F28")
    draw.rectangle([0, 1830, W, 1836], fill="#C2A24A")
    serif = ImageFont.truetype(r"C:\Windows\Fonts\STSONG.TTF", 118)
    serif_small = ImageFont.truetype(r"C:\Windows\Fonts\STSONG.TTF", 72)
    sans = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 38)
    sans_small = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 28)
    sans_bold = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 36)
    mono = ImageFont.truetype(r"C:\Windows\Fonts\bahnschrift.ttf", 30)
    numfont = ImageFont.truetype(r"C:\Windows\Fonts\georgia.ttf", 220)
    draw.text((120, 118), "STATISTICAL MODELLING  ·  2026", font=mono, fill="#C25A2E")
    draw.line([(120, 180), (1480, 180)], fill="#B7A98D", width=2)
    draw.text((120, 250), "STEAM 独立游戏", font=mono, fill="#6B766E")
    draw.text((120, 330), "付费独立游戏的", font=serif, fill="#17251F")
    draw.text((120, 470), "发售前定价", font=serif, fill="#17251F")
    draw.text((120, 610), "与发行决策", font=serif, fill="#17251F")
    draw.text((120, 805), "从 28,400 款商店快照到可解释的双任务模型与发行模拟系统",
              font=sans, fill="#42544A")
    draw.line([(120, 905), (1480, 905)], fill="#B7A98D", width=2)
    # key numbers
    draw.text((120, 980), "28,400", font=numfont, fill="#0B6A5E")
    draw.text((120, 1215), "款研究样本", font=sans_small, fill="#42544A")
    draw.text((610, 980), "2,788", font=numfont, fill="#C25A2E")
    draw.text((610, 1215), "款破圈正例", font=sans_small, fill="#42544A")
    draw.text((1000, 980), "0.768", font=numfont, fill="#0B6A5E")
    draw.text((1000, 1215), "Logit 保留集 ROC-AUC", font=sans_small, fill="#42544A")
    draw.text((120, 1405), "五页 Streamlit 原型  ·  共享 AppID 切分  ·  敏感性分析  ·  可复现产物",
              font=sans_small, fill="#42544A")
    # subtle data line art
    points = [(120, 1630), (360, 1550), (600, 1515), (840, 1460), (1080, 1395), (1320, 1320), (1480, 1250)]
    draw.line(points, fill="#B9CFC4", width=8)
    for x, y in points:
        draw.ellipse((x - 10, y - 10, x + 10, y + 10), fill="#0B6A5E")
    draw.text((120, 1900), "统计分析与建模（2026） · 课程项目报告", font=sans_bold, fill="#F6F0E2")
    draw.text((120, 1975), "成员 1  onnisama     成员 B  togetstar     成员 C  3984450675q-code",
              font=sans_small, fill="#D8D1C2")
    draw.text((120, 2075), "2026 年 12 月", font=sans_small, fill="#C2A24A")
    draw.text((120, 2150), "github.com/onnisama/steam-indie-stat-modeling", font=mono,
              fill="#9EB7AE")
    img.save(path)


# ---------------------------------------------------------------------------
# document build
# ---------------------------------------------------------------------------

def setup_document():
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.25)
    section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(2.2)
    section.header_distance = Cm(1.05)
    section.footer_distance = Cm(1.0)

    styles = doc.styles
    normal = styles["Normal"]
    set_style_font(normal, SANS, 10.5, INK)
    normal.paragraph_format.line_spacing = 1.55
    normal.paragraph_format.space_after = Pt(6)
    for name, size, color, before, after in (
        ("Heading 1", 21, TEAL, 24, 10),
        ("Heading 2", 15.5, INK, 16, 6),
        ("Heading 3", 12.5, COPPER, 10, 4),
    ):
        st = styles[name]
        set_style_font(st, SERIF, size, color, bold=True)
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
    for name in ("List Bullet", "List Number"):
        set_style_font(styles[name], SANS, 10.5, INK)
    doc.core_properties.title = "Steam 付费独立游戏的发售前定价与发行决策"
    doc.core_properties.author = "统计分析与建模（2026）· Steam 独立游戏研究小组"
    doc.core_properties.subject = "课程项目报告"
    doc.core_properties.keywords = "Steam, 独立游戏, 定价, 评论量, Logit, OLS, 发行决策"
    return doc


def load_artifacts():
    prep = json.loads((ART / "preprocessing_summary.json").read_text(encoding="utf-8"))
    reg = json.loads((ART / "regression_metrics.json").read_text(encoding="utf-8"))
    clf = json.loads((ART / "classification_metrics.json").read_text(encoding="utf-8"))
    sens = json.loads((ART / "sensitivity_metrics.json").read_text(encoding="utf-8"))
    with (ART / "classification_thresholds.csv").open(encoding="utf-8") as f:
        thresholds = list(csv.DictReader(f))
    with (ART / "logit_coefficients.csv").open(encoding="utf-8") as f:
        logit = {r["term"]: r for r in csv.DictReader(f)}
    with (ART / "regression_price_effects.csv").open(encoding="utf-8") as f:
        price_effects = list(csv.DictReader(f))
    return prep, reg, clf, sens, thresholds, logit, price_effects


def build():
    prep, reg, clf, sens, thresholds, logit, price_effects = load_artifacts()
    cover = OUT / "cover.png"
    make_cover(cover)

    doc = setup_document()
    add_header_footer(doc)

    # ----- cover ---------------------------------------------------------
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.add_run().add_picture(str(cover), width=Cm(16.0))
    page_break(doc)

    # ----- abstract ------------------------------------------------------
    heading(doc, "摘要", 1)
    para(doc, "本文面向准备上线 Steam 的付费独立游戏团队，研究发售前的价格、本地化、题材与功能组合"
              "同累计评论热度和破圈概率之间的关系。样本为 2018–2025 年发行、商店快照价不超过 60 美元、"
              "累计评论至少 10 条的 28,400 款付费独立游戏。我们以累计评论数的自然对数为连续目标，"
              "以“累计评论 ≥ 500 条且好评率 ≥ 80%”为破圈标签，在按 AppID 固定分层的 80/20 切分上"
              "比较 OLS、Ridge、Lasso、随机森林与 Logit、LDA、决策树、随机森林等模型。扩展 OLS 的"
              "保留集 R² 为 0.244，默认 Logit 的 ROC-AUC 为 0.768、AP 为 0.285。控制其他变量后，"
              "列有中文与破圈胜算约为未列中文的 3.67 倍相关；价格与多人模式存在正向交互。"
              "我们进一步构建五页 Streamlit 原型，把模型评估、参数解读、价格扫描和历史样本支持约束"
              "整合为可复现的发行模拟器，并对十条评论门槛做了敏感性分析。结果表明，评论门槛会显著"
              "改变基准率与部分指标；结论应理解为商店快照上的条件性关联，而非因果效应。")
    para(doc, "**关键词：** 独立游戏；Steam；定价；累计评论；破圈；Logit；OLS；发行决策",
         first_indent=False, color=INK_SOFT)

    # KPI band
    kpi = doc.add_table(rows=1, cols=4)
    kpi.alignment = WD_TABLE_ALIGNMENT.CENTER
    kpi.autofit = False
    for i, (big, small) in enumerate([("28,400", "款付费独立游戏"), ("2,788", "款破圈正例"),
                                       ("0.768", "Logit 保留集 ROC-AUC"), ("3.67×", "中文支持 OR")]):
        cell = kpi.rows[0].cells[i]
        cell.width = Cm(4.05)
        shade_cell(cell, PAPER_BRIGHT if i % 2 == 0 else PAPER)
        cell_margins(cell, 100, 100, 80, 80)
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(big)
        set_run_font(run, SERIF, 21, True, TEAL if i % 2 == 0 else COPPER)
        p2 = cell.add_paragraph()
        p2.paragraph_format.space_after = Pt(0)
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run2 = p2.add_run(small)
        set_run_font(run2, SANS, 8, False, INK_SOFT)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)

    # ----- contents ------------------------------------------------------
    heading(doc, "目录", 1)
    toc = [
        "1　研究背景与问题定义",
        "2　数据来源与预处理",
        "3　探索性分析",
        "4　建模设计",
        "5　结果与分析",
        "6　模型应用：五页发行模拟系统",
        "7　团队协作与过程管理",
        "8　反思与改进方向",
        "9　结论",
        "参考文献",
        "附录 A　复现命令与数据指纹",
        "附录 B　交付文件与系统入口",
    ]
    for item in toc:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.left_indent = Cm(0.4)
        add_rich(p, item, 10.5, INK_SOFT)

    page_break(doc)

    # ----- 1 -------------------------------------------------------------
    heading(doc, "1　研究背景与问题定义", 1)
    para(doc, "对于准备上线 Steam 的独立团队，发售前可调整的变量很多：价格、语言覆盖、平台、"
              "多人或手柄等功能，以及题材定位。这些选择共同影响曝光、评论积累和玩家口碑。"
              "Steam 的累计评论数常被用作热度代理；Boxleiter 经验法则用“评论数 × 倍率”粗略估计"
              "销量，但倍率会随年份、游戏规模和热度变化。因此，本项目保留评论数尺度，并把结论"
              "限定为商店快照上的条件性关联。")
    para(doc, "我们回答四个问题：")
    for q in [
        "在 2018–2025 年发行、快照价不超过 60 美元、累计评论至少 10 条的付费独立游戏中，价格、语言、题材与功能如何分布？",
        "在固定其他变量后，哪些因素与累计评论热度相关？",
        "哪些因素与“破圈”概率相关？模型的区分度、校准和阈值表现如何？",
        "能否把模型变成可供发行团队使用的交互式情景工具，并说明其适用边界？",
    ]:
        numbered(doc, q)
    para(doc, "本文的贡献主要有四点。第一，建立可复现的数据清洗、固定切分和模型产物体系，"
              "让同一组 AppID 同时驱动回归与分类。第二，以课程统计模型为基准，比较正则化、"
              "树模型和类别加权策略，并用 HC3 稳健标准误和 Youden J 阈值处理推断与决策口径。"
              "第三，用十条评论门槛做敏感性分析，显式呈现样本选择对基准率和模型指标的影响。"
              "第四，构建五页 Streamlit 原型，把评估、解释、模拟和历史样本支持约束连成一条"
              "可操作的发行决策路径。")

    # ----- 2 -------------------------------------------------------------
    heading(doc, "2　数据来源与预处理", 1)
    heading(doc, "2.1　数据来源与样本口径", 2)
    para(doc, "数据来自 FronkonGames 的 Steam Games Dataset 快照（MIT 标注）。原始 CSV 共 154,221 条"
              "AppID、46 列，文件大小 526,170,188 字节；源站以 MIT 标注，分发时保留来源署名和许可声明。"
              "预处理脚本先修复可能的表头粘连，再按研究问题依次筛选：独立游戏、发行年份、付费、"
              "价格上限和评论门槛。所有筛选步骤都在终端打印剔除量与剩余量，清洗结果与原始前五行"
              "可以在“质量校验”页复核。")
    rows = [[str(s["stage"]), f"{s['removed']:,}", f"{s['remaining']:,}"] for s in prep["funnel"]]
    table(doc, "样本清洗漏斗（从 154,221 条原始记录到 28,400 款建模样本）",
          ["步骤", "本步剔除", "剩余"], rows, [8.6, 3.6, 3.8],
          align=["l", "r", "r"], first_col_bold=True)
    para(doc, f"最终建模表为 {prep['output']['rows']:,} 行 × {prep['output']['columns']} 列，"
              f"{prep['output']['bytes']:,} 字节，零缺失单元格。"
              f"SHA-256 为 `{prep['output']['sha256']}`，与预处理摘要逐字节一致。"
              "清洗掉 247 款价格高于 60 美元的游戏后，最高价由 999.98 降至 59.99 美元，"
              "99% 分位数由 29.99 降至 24.99 美元；这一上限界定了研究的价格区间。")
    figure(doc, "funnel.png", "样本清洗漏斗。每个步骤的剔除量与剩余量均可在预处理摘要中复核。", 15.8)

    heading(doc, "2.2　变量与标签", 2)
    para(doc, "建模使用 15 项基础特征：价格、是否列有中文、语言数、抢先体验、多人、手柄、成就、"
              "Mac/Linux 跨平台、六类可重叠题材以及发行年限。扩展设计矩阵再追加价格平方和"
              "价格 × 多人两项。全部数值特征均为有限值，类别变量使用 0/1 编码。")
    var_rows = [
        ["价格", "`Price`、`Price_Sq`、`Price_x_Multiplayer`", "美元；训练取值 0.49–59.99；扩展项由基础字段即时生成"],
        ["本地化", "`Has_Chinese`、`Language_Count`", "任一简体或繁体中文即记为 1；语言数为去重计数，0 表示未列"],
        ["发行与功能", "`Is_Early_Access`、`Has_Multiplayer`、`Has_Controller`、`Has_Achievements`、`Cross_Platform`", "取自商店 Genres、Tags、Categories 与平台字段"],
        ["题材", "`Genre_Adventure` … `Genre_Strategy`", "六类可多选；全为 0 表示六类均未列出"],
        ["时间", "`Game_Age`", "2026 − 发行年份，训练取值 1–8；同一比较中保持固定"],
        ["连续目标", "`Log_Reviews`", "ln(Total_Reviews)；取自然对数后右尾明显收敛"],
        ["分类目标", "`Is_Hit`", "累计评论 ≥ 500 且好评率 ≥ 80% 时为 1，否则为 0"],
    ]
    table(doc, "变量与标签口径", ["组别", "字段", "口径"], var_rows, [2.4, 6.2, 7.4],
          align=["l", "l", "l"], first_col_bold=True, font_size=8.4)

    heading(doc, "2.3　快照口径与质量核验", 2)
    para(doc, "最终样本 28,400 款，其中 31 款的 Categories 为空、21 款的 Genres 为空、"
              "25 款的支持语言列表为空，相应哑变量按“商店未列出”编码为 0。原始数据中只有 "
              "2,223 款（7.83%）有 `Initial price`，其中 306 款与建模价格不同；14,823 款有折扣记录。"
              "`Last updated` 同样只覆盖 2,223 款。")
    para(doc, "这些覆盖差异意味着快照不能完整回溯首发状态。例如 Hades 在 Steam 抢先体验开启时的"
              "官方公告标价为 $24.99，数据采用正式发行日期与快照价 $7.49，且当时已无抢先体验标记。"
              "因此，本文把结论限定为“商店快照中累计评论至少 10 条的付费独立游戏”的条件性分析，"
              "而不是对真实首发时点的因果预测。")
    para(doc, "两个目标的分布如下：累计评论中位数 43 条、均值约 1,153 条、最大值 1,187,798 条；"
              "原始偏度为 44.203，取自然对数后降至 1.334。破圈正例 2,788 款（9.82%），"
              "负例 25,612 款；正例比例落在预设的 8%–35% 区间内。")

    # ----- 3 -------------------------------------------------------------
    heading(doc, "3　探索性分析", 1)
    para(doc, "本节全部基于 28,400 款纳入样本。图形与结论均由 `code/eda_module.py` 的同一次计算"
              "生成，关键统计量保存在 `code/artifacts/eda_summary.json`。")
    figure(doc, "distribution.png", "累计评论数的长尾与对数变换。原尺度最右柱合并长尾，两幅图均计入全部样本。")
    para(doc, "取对数前，评论数呈强右偏；取对数后偏度降至 1.334，中等热度游戏之间的差异更容易分辨。"
              "后续回归以 `Log_Reviews` 为目标，但这不改变评论数作为热度代理而非销量的事实。")

    heading(doc, "3.1　“叫好不叫座”四象限", 2)
    para(doc, "以好评率 80% 和累计评论 500 条为阈值，把全部样本分成四个象限。"
              "14,215 款（50.05%）好评率达到 80% 但累计评论不足 500 条，属于“叫好不叫座”；"
              "2,788 款（9.82%）同时达到两个门槛，与 `Is_Hit` 标签逐行一致；"
              "10,361 款两项均未达标；1,036 款评论规模较高但好评率不足 80%。"
              "四象限计数加总为 28,400 款。")
    figure(doc, "quadrants.png", "好评率 × 累计评论量四象限。占比以全部纳入游戏为分母；“叫座”仅指评论规模。", 16.0)
    callout(doc, "读图提示",
            "“叫座”在本项目中只表示累计评论规模，不等同于销量或收入；评论不足 10 条的游戏已在纳入前筛除。")

    heading(doc, "3.2　价格、本地化与题材", 2)
    para(doc, "逐款价格与对数评论数的 Spearman ρ = 0.222（双侧 p ≈ 2.64 × 10⁻³¹⁵）。"
              "按 5 美元分箱后，平均对数评论数从 (0, 2] 美元组的 3.784（9,829 款）升至 "
              "(30, 40] 美元组的 6.419（47 款），再降至 (40, 60] 美元组的 4.609（26 款）。"
              "最高两个价格组样本很少，因此峰值更适合提出非线性假设，不能据此推荐“黄金售价”。")
    figure(doc, "price_heat.png", "不同价格区间的平均评论热度与样本量。误差线为分箱均值的 95% 区间。")
    para(doc, "支持简体中文的 11,723 款与未列简体中文的 16,677 款相比，评论数中位数为 97 与 29 条；"
              "对数中位数分别为 4.5747 与 3.3673。双侧 Mann–Whitney U = 135,340,523"
              "（p ≈ 8.976 × 10⁻⁶⁶⁶），Welch t = 57.282（p ≈ 5.346 × 10⁻⁶⁶⁰）。"
              "两组差异在统计上显著，但其中包含预算、题材、发行年限等共同作用。"
              "若采用“支持任一中文”口径，两组中位数为 95 与 29 条。")
    figure(doc, "chinese.png", "简体中文支持与评论热度。箱线图显示中位数和四分位距，检验比较的是秩与均值。")
    para(doc, "题材分布中，冒险类覆盖最多（13,439 款）；角色扮演类平均对数评论数最高（4.649），"
              "破圈率为 12.98%（776/5,980），也居六类首位。题材可重叠，各组数量不能相加。"
              "相关热力图显示，与对数评论数和破圈标签绝对相关最强的输入都是“支持任一中文”"
              "（r 分别为 0.339 与 0.199）；这些是未调整的双变量关系。")
    figure(doc, "genre.png", "六类题材的规模、平均热度与破圈率。误差线为 Wilson 95% 区间。")
    figure(doc, "heatmap.png", "15 项基础特征与两个结果指标的 Pearson 相关热力图。")

    # ----- 4 -------------------------------------------------------------
    heading(doc, "4　建模设计", 1)
    heading(doc, "4.1　共用切分与防泄漏", 2)
    para(doc, "按数值 AppID 排序后，以 `Is_Hit` 分层、随机种子 42、测试比例 20% 做一次固定切分，"
              "得到训练集 22,720 款、保留集 5,680 款；保留集含 558 个正例，基准破圈率为 9.82%。"
              "两个任务、全部比较模型以及分类阈值都使用同一组训练/测试 AppID，避免不同模型"
              "在不同划分上比较。特征、目标和标签的构造在 `code/modeling_data.py` 中集中定义。")
    para(doc, "所有预处理、正则化强度、树模型参数和分类阈值都在训练侧拟合或选择；保留集只用于"
              "最终评估。缺失值在清洗阶段已按“未列出”编码，没有用测试集统计量填补。"
              "模型产物记录列顺序、截距、阈值来源、数据指纹与文件哈希，可在“模型评估”页回载核对。")

    heading(doc, "4.2　回归模型", 2)
    para(doc, "回归目标为累计评论数的自然对数。基础 OLS 使用 15 项特征；扩展 OLS 追加价格平方"
              "和价格 × 多人两项，以检验价格的非线性边际变化。Ridge、Lasso 和随机森林回归器"
              "在同一训练集上做 5 折交叉验证调参。指标包括测试 R²、RMSE、MAE；对可比的 OLS "
              "报告训练调整 R²、AIC、BIC，并输出 Breusch–Pagan 检验、Q-Q 数据和 HC3 稳健标准误。")
    para(doc, "扩展模型的推断使用 HC3 协方差和 t 分布。价格效应按“同一多人状态、加价 1 美元”的"
              "离散情景计算：价格平方项增量为 2P + 1，交互项增量为 0 或 1，再按 "
              "100 × (exp(对数预测差) − 1) 换算为典型评论量的百分比变化。")

    heading(doc, "4.3　分类模型与阈值", 2)
    para(doc, "分类目标为 `Is_Hit`。比较 Logit、LDA、决策树和随机森林；对决策树与随机森林"
              "再训练 `class_weight='balanced'` 版本。阈值比较两种策略：固定 0.5，以及在训练集"
              "五折折外预测上选出的 Youden J 阈值。报告 ROC-AUC、平均精确率 AP、Brier、"
              "准确率、精确率、召回率、F1、混淆矩阵与等频校准曲线。")
    para(doc, "默认模拟器使用未加权 Logit：它采用自然类别比例拟合，系数可以直接转成优势比，"
              "概率含义清晰。随机森林的区分度略高，但输出是未校准分数，不能直接当作概率。")

    # ----- 5 -------------------------------------------------------------
    heading(doc, "5　结果与分析", 1)
    heading(doc, "5.1　回归模型对比", 2)
    reg_rows = []
    for key, label in [("ols_base", "基础 OLS"), ("ols_extended", "扩展 OLS"), ("ridge", "Ridge"),
                       ("lasso", "Lasso"), ("random_forest_regressor", "随机森林")]:
        m = reg[key]["test"]
        reg_rows.append([label, f"{m['r2']:.3f}", f"{m['rmse']:.3f}", f"{m['mae']:.3f}"])
    table(doc, "回归模型保留集表现（目标为 ln(Total_Reviews)）",
          ["模型", "测试 R²", "测试 RMSE", "测试 MAE"], reg_rows,
          [4.6, 3.4, 3.6, 3.6], align=["l", "r", "r", "r"], first_col_bold=True)
    figure(doc, "regression_models.png", "回归模型保留集 R² 与 RMSE。随机森林的 RMSE 最低。")
    para(doc, "随机森林的测试 RMSE 最低（1.400，R² = 0.324），但扩展 OLS 的 R² 为 0.244，"
              "仅比基础 OLS 的 0.241 略高。扩展 OLS 的训练调整 R² 从 0.2401 升至 0.2414，"
              "AIC 从 83,061.1 降至 83,023.2，BIC 从 83,189.5 降至 83,167.7。"
              "两版 OLS 的 Breusch–Pagan LM 分别为 1,775.4 与 1,782.0，p 值低于浮点可表示范围，"
              "说明残差异方差明显；因此扩展模型的推断使用 HC3 标准误，且解释以方向与区间为主。")
    para(doc, "扩展模型中，价格平方项为 −0.000877（HC3 95% CI −0.001216 至 −0.000538），"
              "在控制其他变量后呈现向下的曲率。无多人模式与有多人模式的转折点约为 $44.95 和 "
              "$54.01，但参数模拟的 95% 区间分别为 $34.98–$66.83 与 $40.72–$82.01，均越过"
              "训练价格上限（$59.99）。因此无法据此确定“最优价格”。")
    pe_rows = []
    for r in price_effects:
        pe_rows.append([
            "$" + r["from_usd"], "有" if r["has_multiplayer"] == "1" else "无",
            f"{float(r['typical_reviews_pct']):+.2f}%",
            f"[{float(r['pct_ci_low']):+.2f}%, {float(r['pct_ci_high']):+.2f}%]",
        ])
    table(doc, "固定其他输入，加价 1 美元的典型评论量变化（HC3 95% CI）",
          ["起始价", "多人模式", "百分比变化", "95% 区间"], pe_rows,
          [2.8, 2.4, 3.4, 6.6], align=["l", "c", "r", "r"], font_size=8.6)
    figure(doc, "price_curve.png", "起始价每加 $1 的典型评论量变化。阴影为逐点 HC3 95% 区间；橙色为起始价。")
    para(doc, "例如，价格从 $9.99 升到 $10.99 时，无多人模式的典型评论量估计高 6.23%"
              "（95% CI 5.71%–6.76%），有多人模式高 7.93%（6.70%–9.18%）。"
              "这些百分比是模型关联，不是“提价就能多卖”的因果效果。")

    heading(doc, "5.2　分类模型与阈值", 2)
    clf_rows = []
    label_map = {"logit": "Logit", "lda": "LDA", "decision_tree": "决策树",
                 "random_forest_classifier": "随机森林", "decision_tree_balanced": "决策树（加权）",
                 "random_forest_classifier_balanced": "随机森林（加权）"}
    for key in ["logit", "lda", "decision_tree", "random_forest_classifier",
                "decision_tree_balanced", "random_forest_classifier_balanced"]:
        m = clf["models"][key]
        clf_rows.append([label_map[key], f"{m['roc_auc']:.3f}", f"{m['average_precision']:.3f}",
                         f"{m['brier']:.3f}"])
    table(doc, "分类模型保留集表现（自然分布测试集，正例 558 款）",
          ["模型", "ROC-AUC", "平均精确率 AP", "Brier"], clf_rows,
          [4.6, 3.2, 4.0, 2.6], align=["l", "r", "r", "r"], first_col_bold=True)
    figure(doc, "roc.png", "六个分类模型的测试集 ROC 曲线。对角虚线为随机猜测。")
    para(doc, "默认 Logit 的 ROC-AUC 为 0.768、AP 为 0.285、Brier 为 0.080；"
              "未加权随机森林的 AUC 为 0.798，略高。始终预测未破圈的准确率为 90.18%，"
              "说明在不均衡分类中只看准确率会掩盖正例识别能力。")
    thr_rows = []
    for r in thresholds:
        if r["model"] != "logit":
            continue
        thr_rows.append([
            "0.5" if r["strategy"] == "fixed_0_5" else "0.1004（训练侧 Youden J）",
            f"{float(r['accuracy']):.2%}", f"{float(r['precision']):.2%}",
            f"{float(r['recall']):.2%}", f"{float(r['f1']):.3f}",
            f"{r['tp']} / {r['fp']} / {r['fn']} / {r['tn']}",
        ])
    table(doc, "默认 Logit 在两种阈值下的测试集表现（TP / FP / FN / TN）",
          ["阈值", "准确率", "精确率", "召回率", "F1", "TP / FP / FN / TN"], thr_rows,
          [3.8, 1.9, 1.9, 1.9, 1.6, 4.1], align=["l", "r", "r", "r", "r", "c"], font_size=8.4)
    para(doc, "阈值从 0.5 降到训练侧 Youden J 的 0.1004 后，召回率从 3.94% 升到 70.79%，"
              "精确率降到 20.59%，F1 为 0.319。阈值影响的是分类标记，不改变 Logit 的概率本身。"
              "校准曲线显示，未加权 Logit 的概率在等频分箱下与经验破圈率接近；"
              "加权模型虽然召回率提高，但 Brier 明显变差，不能直接当作概率使用。")
    figure(doc, "calibration.png", "保留集等频分箱校准曲线。对角线表示完美校准。")

    heading(doc, "5.3　系数解读与优势比", 2)
    or_rows = []
    for term, label in [("Has_Chinese", "列有中文"), ("Has_Multiplayer", "多人或合作"),
                        ("Has_Controller", "手柄"), ("Has_Achievements", "成就"),
                        ("Cross_Platform", "Mac / Linux"), ("Is_Early_Access", "抢先体验"),
                        ("Price", "价格 +$1"), ("Game_Age", "发行年限 +1 年")]:
        r = logit[term]
        or_rows.append([label, f"{float(r['odds_ratio']):.2f}",
                        f"{float(r['or_ci_low']):.2f}–{float(r['or_ci_high']):.2f}",
                        f"{float(r['estimate']):.3f}"])
    table(doc, "默认 Logit 的选定优势比（其他变量固定）",
          ["变量", "OR", "95% CI", "Logit 系数"], or_rows,
          [4.2, 2.3, 3.8, 3.0], align=["l", "r", "c", "r"], first_col_bold=True)
    figure(doc, "odds_forest.png", "Logit 优势比森林图。空心点表示 95% 区间包含 1。", 15.5)
    para(doc, "在其他变量固定时，列有中文的游戏破圈胜算是未列中文的 3.67 倍"
              "（95% CI 3.30–4.09）。优势（odds）是 p/(1−p)，不是概率本身；"
              "若未列中文时的假设破圈概率为 10%，按该 OR 换算为约 28.97%。"
              "多人、手柄、成就与跨平台也有正向关联；抢先体验的 OR 为 0.94，"
              "95% 区间跨过 1，方向不明确。")
    figure(doc, "ols_forest.png", "扩展 OLS 的典型评论量百分比效应。空心点表示 HC3 区间包含 0。", 15.5)

    heading(doc, "5.4　十条评论门槛的敏感性分析", 2)
    scopes = sens["scopes"]
    sc1 = scopes["at_least_10_reviews"]
    sc2 = scopes["includes_0_to_9_reviews"]
    sens_rows = [
        ["累计评论 ≥ 10 条", f"{sc1['n']:,}", f"{sc1['positives']:,}", f"{sc1['positive_rate']:.2%}",
         f"{sc1['roc_auc']:.3f}", f"{sc1['average_precision']:.3f}", f"{sc1['brier']:.3f}"],
        ["含 0–9 条评论", f"{sc2['n']:,}", f"{sc2['positives']:,}", f"{sc2['positive_rate']:.2%}",
         f"{sc2['roc_auc']:.3f}", f"{sc2['average_precision']:.3f}", f"{sc2['brier']:.3f}"],
    ]
    table(doc, "评论门槛敏感性：两种样本口径的保留集指标",
          ["样本口径", "总样本", "正例", "破圈率", "ROC-AUC", "AP", "Brier"], sens_rows,
          [3.2, 1.8, 1.6, 1.7, 1.8, 1.5, 1.5], align=["l", "r", "r", "r", "r", "r", "r"], font_size=8.3)
    figure(doc, "sensitivity.png", "加入 0–9 条评论样本后，基准率与指标的变化。")
    para(doc, "加入 0–9 条评论的 32,537 款游戏后，总样本从 28,400 增至 60,937，正例仍为 2,788，"
              "破圈率从 9.82% 降到 4.58%。共有 AppID 的切分归属不变；新增样本全部为负例，"
              "其中 15,017 款尚无评论。ROC-AUC 从 0.768 升至 0.831，AP 从 0.285 降至 0.227，"
              "Brier 从 0.080 降至 0.039。指标变化说明：扩大样本会引入更多低评论负例，"
              "改变基准率、排序难度与概率尺度，不能简单说“样本越多模型越好”。")

    # ----- 6 -------------------------------------------------------------
    heading(doc, "6　模型应用：五页发行模拟系统", 1)
    para(doc, "原型系统使用 Streamlit 实现，入口为 `code/app.py`，以“纸面研究笔记”为视觉方向："
              "暖纸背景、深松绿侧栏、宋体标题和铜色强调。五个页面共享同一套主题与数据产物，"
              "从数据、评估到发行模拟形成一条连续路径。")
    page_rows = [
        ["01 数据探索", "样本 KPI、四象限、价格/中文/题材/相关性图", "eda_module 的图表与结论，四象限可下载离线 HTML"],
        ["02 质量校验", "清洗漏斗、表头核验、价格上限、对数变换、VIF", "预处理摘要与 VIF 表"],
        ["03 模型评估", "回归/分类对比表、Q-Q、ROC、阈值混淆矩阵、校准", "模型产物与保留集指标"],
        ["04 参数与定价效应", "Logit OR 森林图、OLS 百分比效应、价格边际曲线", "真实模型参数与 HC3 区间"],
        ["05 发行模拟器", "15 项输入、评论量/破圈概率/销量情景、价格扫描、样本支持约束", "扩展 OLS + Logit + 历史样本支持"],
    ]
    table(doc, "五页原型的功能与数据来源", ["页面", "主要内容", "数据/模型来源"], page_rows,
          [2.8, 7.0, 5.2], align=["l", "l", "l"], first_col_bold=True, font_size=8.2)
    figure(doc, "01_explore.png", "数据探索页：四象限开场图、KPI 与下载入口。", 15.2)
    figure(doc, "05_simulator.png", "发行模拟器：情景输入、预测结果、价格扫描与方案对比。", 15.2)

    heading(doc, "6.1　发行模拟器的工作方式", 2)
    para(doc, "模拟器让用户输入价格（$1–50）、观察年限（1–8 年）、中文支持、语言总数、题材多选、"
              "多人、手柄、抢先体验、成就和跨平台。模型按 `config.py` 的 15 项基础特征与 17 项"
              "扩展特征重新计算，不把价格平方和交互项交给用户手填。中文选项明确区分“仅简体”"
              "“仅繁体”“简繁都有”“未列中文”，并在语言总数不足时给出提示。")
    para(doc, "预测结果包括：典型累计评论量、破圈概率、Boxleiter 销量情景（每条评论 20–55 份）、"
              "未破圈风险分档，以及 $1–50 内按 $0.01 扫描的两条曲线。典型评论量是扩展 OLS 的"
              "对数预测取指数；破圈概率来自未加权 Logit，风险分档使用训练集五折折外 Youden J "
              "阈值（10.04%）与 50% 两个分界。销量情景只是把评论量按经验倍率换算，不是统计置信区间。")
    para(doc, "价格扫描同时显示每个 5 美元价格档的历史样本量；不足 30 款的档被标为稀疏并排除出"
              "候选价。默认年龄 3 年的样本中，(5, 10] 与 (10, 15] 档分别有 862 与 307 款，"
              "(45, 50] 档仅 3 款。当前默认情景下，两个目标的候选价均为 $20.00；"
              "$9.99 与 $14.99 的对比显示典型评论量差 +43.7 条、破圈概率差 +4.44 个百分点。"
              "这些数字来自模型的条件预测，且依赖用户设置的其余输入。")
    para(doc, "系统同时保留不确定性：$9.99 的典型评论量 95% CI 为 123.1–142.9 条，"
              "$14.99 为 161.6–192.2 条；概率的对应区间为 10.44%–13.78% 与 14.25%–18.93%。"
              "页面明确标注这些是逐点区间，不是两方案差值区间，也不是单款游戏的实际表现范围。")

    heading(doc, "6.2　可复现性与质量保证", 2)
    para(doc, "仓库提供 23 项自动化测试，覆盖数据表头、固定切分、模型回载、价格情景、"
              "阈值切换、中文映射、缺产物提示、四象限统计与离线 HTML。测试从任意工作目录执行，"
              "可在干净解压目录中复跑。预处理、建模、界面和报告共用同一套产物；"
              "模型索引记录数据集 SHA-256、切分标识、列顺序、阈值来源与文件哈希，"
              "页面在加载时会检查切分与数据指纹。")
    para(doc, "数据体积 3,405,090 字节（约 3.25 MiB），低于课程的 10 MB 上限。"
              "最终 Canvas 包只包含精简数据、完整源代码与运行所需产物，不包含 `raw_data/`、"
              "`.venv/`、`.git/`；原始快照通过 GitHub Release 单独下载。")

    # ----- 7 -------------------------------------------------------------
    heading(doc, "7　团队协作与过程管理", 1)
    heading(doc, "7.1　分工", 2)
    team_rows = [
        ["成员 1（onnisama）", "研究定义、数据清洗与 EDA、四象限、报告与最终整合", "清洗脚本、数据底座、EDA 图、交接文档、最终报告"],
        ["成员 B（togetstar）", "回归/分类建模、评估、阈值与敏感性分析", "`02_modeling.py`、`02_regression.py`、`03_classification.py`、`04_sensitivity.py`、模型产物"],
        ["成员 C（3984450675q-code）", "五页原型、发行模拟器、参数解读、交互与视觉", "`app.py`、`effects.py`、`simulator.py`、`price_support.py`、界面测试"],
    ]
    table(doc, "三人分工与主要交付", ["成员", "负责内容", "主要交付"], team_rows,
          [3.1, 5.6, 6.5], align=["l", "l", "l"], first_col_bold=True, font_size=8.3)
    heading(doc, "7.2　时间线与协作证据", 2)
    tl_rows = [
        ["12-12", "数据底座与清洗核验", "提交 `ce85eda`、`496ce20`；Issue #1 验收评论"],
        ["12-13", "双任务建模与敏感性分析", "提交 `f24394c`；PR #12 关联 #2/#3/#4/#10"],
        ["12-15", "合并建模 PR", "Merge commit `60e1992`；#2/#3/#4/#10 关闭"],
        ["12-18", "五页原型与模拟器五个 PR", "PR #13–#17；Issue #5/#6/#7/#9/#11"],
        ["12-19", "合并前审查与合并", "逐 PR 复核代码与测试；按 #13→#17 顺序合并至 `fa15f48`"],
        ["12-19", "Issue 收口与最终材料", "关闭 #1/#5/#6/#7/#9/#11；整理 #8 报告、PPT、视频与 Canvas ZIP"],
    ]
    table(doc, "从数据底座到最终交付的关键节点", ["日期（2026）", "事件", "证据"], tl_rows,
          [1.9, 4.3, 9.0], align=["c", "l", "l"], font_size=8.2)
    para(doc, "所有问题、提交和合并记录都在公开仓库中可查。Issue #1 记录了数据口径与试打包验收，"
              "Issue #5–#7、#9、#11 对应五个 PR 的验收条目；每个 PR 都附有专项测试与全量测试结果。"
              "最终材料在 Issue #8 中统一收口。")
    heading(doc, "7.3　AI 工具使用说明", 2)
    para(doc, "成员 1 使用 Codex 协助编写数据清洗脚本、生成图表、运行核验与起草早期文字。"
              "定稿阶段使用 DeepSeek Harness 完成 PR 复核与合并、界面文案清理和视觉重构，"
              "并生成报告、答辩幻灯片与视频脚本。所有统计数值均来自仓库中的模型产物，"
              "生成过程不引入外部数据；成员 1 负责核对口径、运行测试并对最终提交负责。")
    para(doc, "AI 工具没有替代模型假设、变量口径和结论边界的判断：样本选择、快照限制、"
              "HC3 推断、阈值来源和敏感性分析均由仓库脚本与产物明确记录，答辩时可逐项复核。")

    # ----- 8 -------------------------------------------------------------
    heading(doc, "8　反思与改进方向", 1)
    heading(doc, "8.1　局限", 2)
    for text in [
        "**观察性数据。** 模型系数是控制部分变量后的条件关联，不能解释为提价、加中文或加多人功能的因果效果。营销投入、制作质量、发行商资源等未观测因素可能同时影响价格、功能和评论。",
        "**商店快照口径。** 价格、语言、题材、抢先体验和标签都是快照值；只有 7.83% 的样本有 Initial price。Hades 案例说明首发状态和价格无法完整回溯，模型更适合“此刻可见的商店快照”而非首发预测。",
        "**样本选择。** 主分析要求累计评论至少 10 条，排除了 32,537 款低评论游戏；这提高了信息量，却改变了基准率。敏感性分析显示加入 0–9 条评论后 AUC 上升、AP 下降、Brier 下降，说明样本口径会改变结论。",
        "**评论数不是销量。** Boxleiter 倍率随年份、规模和热度变化，20–55 份只是情景换算；本项目不估计收入或利润。",
        "**阈值与模型不确定性。** 破圈标签的 500 条 / 80% 是项目定义，不是行业标准；价格平方的转折点区间跨出训练支持范围，模型不能确定最优价。",
        "**外部效度。** 样本限定在 2018–2025 年、付费独立游戏和 60 美元以内；不同年份、平台、类型或地区的团队使用时需要重新校准。",
    ]:
        bullet(doc, text)
    heading(doc, "8.2　改进方向", 2)
    for text in [
        "接入带日期的首发快照和统一观察窗口，区分首发状态、价格与后续折扣，减少时点错配。",
        "引入营销投入、开发成本、团队规模、发行商等变量，并尝试面板模型、双重差分或工具变量等因果设计。",
        "把评论量换成销量、收入或利润时，需要单独建模成本与价格弹性；当前的 Boxleiter 只保留为情景换算。",
        "对高价和稀缺题材使用层次贝叶斯或更强正则化，报告参数不确定性；把分类阈值与业务成本函数联动。",
        "在时间外样本、不同平台或新一批游戏上做外部验证；上线后监控数据漂移并定期重训。",
    ]:
        bullet(doc, text)

    # ----- 9 -------------------------------------------------------------
    heading(doc, "9　结论", 1)
    para(doc, "本项目把 Steam 独立游戏的定价与发行讨论拆成两个可检验的任务：累计评论量的回归与"
              "破圈的分类。在 28,400 款商店快照上，价格、中文支持、多人、成就、手柄、平台、"
              "题材和发行年限与热度存在稳定的条件关联；扩展 OLS 的 R² 为 0.244，默认 Logit 的"
              "ROC-AUC 为 0.768，中文支持的破圈优势比为 3.67（95% CI 3.30–4.09）。"
              "随机森林的区分度略高，但 Logit 的可解释性更适合作为发行讨论的入口。")
    para(doc, "我们把这些结果做成五页 Streamlit 原型：数据探索、质量校验、模型评估、参数解读和"
              "发行模拟器。模拟器把 15 项输入映射到评论量、破圈概率、销量情景和风险分档，"
              "并用 5 美元价格档的 30 款最低支持规则约束候选价。所有数字均可由仓库脚本复现，"
              "23 项测试覆盖关键口径。")
    para(doc, "最重要的限制是口径：这是商店快照上的条件性分析，不是因果实验，也不是首发预测。"
              "把模型用于真实发行决策时，应结合成本、团队能力、市场时机和外部数据，"
              "把它当作比较发行方案的情景工具，而不是自动给出“最优价格”的预言机。")

    # ----- references ----------------------------------------------------
    heading(doc, "参考文献", 1)
    refs = [
        "[1] FronkonGames. Steam Games Dataset [DB/OL]. Hugging Face. https://huggingface.co/datasets/FronkonGames/steam-games-dataset",
        "[2] Carless S. Steam sales estimates: why game popularity matters! GameDiscoverCo, 2022-11-14. https://newsletter.gamediscover.co/p/steam-sales-estimates-why-game-popularity",
        "[3] GameDiscoverCo. Help needed: what's the real Steam review-to-sales multiplier? https://newsletter.gamediscover.co/p/help-needed-whats-the-real-steam",
        "[4] Valve. Steamworks Documentation: Tags. https://partner.steamgames.com/doc/store/tags",
        "[5] Supergiant Games. Hades now available on Steam Early Access; Hades now out of Early Access. https://www.supergiantgames.com/blog/hades-now-available-on-steam-early-access/ ; https://www.supergiantgames.com/blog/hades-now-out-of-early-access/",
        "[6] statsmodels Developers. statsmodels: statistical models in Python. https://www.statsmodels.org/",
        "[7] scikit-learn Developers. scikit-learn: machine learning in Python. https://scikit-learn.org/",
        "[8] Streamlit. Streamlit documentation. https://docs.streamlit.io/",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.35
        add_rich(p, ref, 9.2, INK_SOFT)
        p.paragraph_format.left_indent = Cm(0.0)

    # ----- appendix ------------------------------------------------------
    heading(doc, "附录 A　复现命令与数据指纹", 1)
    para(doc, "在仓库根目录的 Windows PowerShell 中执行：", first_indent=False)
    code_block(doc, [
        "py -3.13 -m venv .venv",
        ".venv\\Scripts\\python -m pip install -r requirements.txt",
        ".venv\\Scripts\\python -m streamlit run code/app.py",
        "",
        "# 可选：从原始快照重建数据与模型",
        ".venv\\Scripts\\python code\\01_data_prep.py",
        ".venv\\Scripts\\python code\\02_modeling.py --raw raw_data/games.csv",
        "",
        "# 全量测试",
        ".venv\\Scripts\\python -m unittest discover -s tests -v",
    ])
    para(doc, f"精简数据：`data/steam_indie_clean.csv`，{prep['output']['rows']:,} 行 × "
              f"{prep['output']['columns']} 列，{prep['output']['bytes']:,} 字节。")
    para(doc, f"SHA-256：`{prep['output']['sha256']}`。")
    para(doc, f"原始快照：526,170,188 字节，SHA-256 `{prep['source_sha256']}`；"
              "下载地址见 README 的 GitHub Release 链接。")
    para(doc, "切分：训练 22,720 款 / 保留 5,680 款；随机种子 42；按 `Is_Hit` 分层；"
              "切分标识 `cf5760c8dc15f3dbccd54f9d4da484cef943e4457d1c4069ab8339a654c6024e`。")

    heading(doc, "附录 B　交付文件与系统入口", 1)
    items = [
        "五页系统：`code/app.py`（主入口）、`code/ui.py`（主题）、`code/effects.py`、`code/simulator.py`、`code/price_support.py`。",
        "数据处理：`code/01_data_prep.py`、`code/config.py`、`code/eda_module.py`。",
        "建模：`code/02_modeling.py`、`code/02_regression.py`、`code/03_classification.py`、`code/04_sensitivity.py`。",
        "报告：`deliverables/report/Steam独立游戏定价与发行决策_项目报告.docx` 与同名 PDF。",
        "答辩：`deliverables/slides/Steam独立游戏定价与发行决策_答辩.pptx`。",
        "视频：`deliverables/video/Steam独立游戏定价与发行决策_VideoAbstract.mp4`。",
        "截图：`deliverables/screenshots/01_explore.png` … `05_simulator.png`。",
        "说明：`README.md`、`REPORT_NOTES.md`、`HANDOFF_GUIDE.md`、`MODELING_RESULTS.md`。",
    ]
    for item in items:
        bullet(doc, item, size=9.6)
    para(doc, "公开仓库：https://github.com/onnisama/steam-indie-stat-modeling", first_indent=False)

    out = OUT / "Steam独立游戏定价与发行决策_项目报告.docx"
    doc.save(out)
    print(out, out.stat().st_size)


if __name__ == "__main__":
    build()
