"""Build the 17-slide defense deck with a paper-and-pine editorial theme."""
from __future__ import annotations

import re
from pathlib import Path

from lxml import etree
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "deliverables" / "figures"
SHOT = ROOT / "deliverables" / "screenshots"
OUT = ROOT / "deliverables" / "slides"
OUT.mkdir(parents=True, exist_ok=True)
BG = OUT / "assets"
BG.mkdir(parents=True, exist_ok=True)

INK = RGBColor(0x17, 0x25, 0x1F)
INK_SOFT = RGBColor(0x42, 0x54, 0x4A)
TEAL = RGBColor(0x0B, 0x6A, 0x5E)
COPPER = RGBColor(0xC2, 0x5A, 0x2E)
GOLD = RGBColor(0xC2, 0xA2, 0x4A)
MUTED = RGBColor(0x6B, 0x76, 0x6E)
PAPER = RGBColor(0xF3, 0xED, 0xDF)
PAPER_BRIGHT = RGBColor(0xFC, 0xF9, 0xF1)
PAPER_DEEP = RGBColor(0xE7, 0xDF, 0xCC)
DEEP = RGBColor(0x0A, 0x2F, 0x28)
CREAM = RGBColor(0xF6, 0xF0, 0xE2)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xD6, 0xCB, 0xB7)
LINE_LIGHT = RGBColor(0xE6, 0xDC, 0xC7)

SERIF = "Noto Serif SC"
SANS = "Noto Sans SC"
MONO = "Bahnschrift"
NUM = "Georgia"

TOTAL = 17


def make_backgrounds():
    W, H = 1600, 900
    light = Image.new("RGB", (W, H), "#F3EDDF")
    d = ImageDraw.Draw(light)
    for x in range(0, W, 80):
        d.line([(x, 0), (x, H)], fill="#EAE2D1", width=1)
    for y in range(0, H, 80):
        d.line([(0, y), (W, y)], fill="#EAE2D1", width=1)
    d.ellipse([1180, -280, 1900, 440], outline="#E4D9C2", width=3)
    d.ellipse([1280, -180, 1800, 340], outline="#E9DFCB", width=2)
    light.save(BG / "bg_light.png")
    dark = Image.new("RGB", (W, H), "#0A2F28")
    d = ImageDraw.Draw(dark)
    for x in range(0, W, 100):
        d.line([(x, 0), (x, H)], fill="#0E372E", width=1)
    for y in range(0, H, 100):
        d.line([(0, y), (W, y)], fill="#0E372E", width=1)
    d.ellipse([900, -360, 1900, 640], outline="#15463B", width=3)
    d.ellipse([1040, -220, 1760, 500], outline="#164A3E", width=2)
    d.line([(0, 760), (420, 690), (760, 700), (1100, 590), (1600, 480)], fill="#1A5145", width=5)
    for x, y in [(0, 760), (420, 690), (760, 700), (1100, 590), (1600, 480)]:
        d.ellipse([x - 8, y - 8, x + 8, y + 8], fill="#C2A24A")
    dark.save(BG / "bg_dark.png")


# ---------------------------------------------------------------------------
# text helpers
# ---------------------------------------------------------------------------

def set_run(run, name=SANS, size=16, bold=False, color=INK, italic=False):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    rpr = run._r.get_or_add_rPr()
    latin = rpr.find(qn("a:latin"))
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = etree.Element(qn("a:ea"))
        if latin is not None:
            latin.addnext(ea)
        else:
            rpr.append(ea)
    ea.set("typeface", name)


TOKEN = re.compile(r"(\*\*.+?\*\*)")


def add_runs(p, line, size, color, name, bold=False, italic=False):
    for part in TOKEN.split(line):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            r = p.add_run()
            r.text = part[2:-2]
            set_run(r, name, size, True, color, italic)
        else:
            r = p.add_run()
            r.text = part
            set_run(r, name, size, bold, color, italic)


def text(slide, content, left, top, width, height, *, size=16, color=INK, font=SANS,
         bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing=1.12,
         space_after=5, italic=False):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    lines = content if isinstance(content, list) else [content]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        add_runs(p, line, size, color, font, bold, italic)
    return tb


def rect(slide, left, top, width, height, fill, line=None, *, radius=False, line_width=1.0):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(line_width)
    s.shadow.inherit = False
    if radius:
        try:
            s.adjustments[0] = 0.12
        except Exception:
            pass
    return s


def rule(slide, left, top, width, color=LINE, height=0.012):
    return rect(slide, left, top, width, height, color)


def pic(slide, path, left, top, width=None, height=None, border=False):
    path = Path(path)
    if not path.is_absolute():
        path = FIG / path if (FIG / path).exists() else SHOT / path
    iw, ih = Image.open(path).size
    if width is None and height is None:
        width = 6.0
    if width is None:
        width = height * iw / ih
    if height is None:
        height = width * ih / iw
    if border:
        rect(slide, left - .04, top - .04, width + .08, height + .08, PAPER_BRIGHT, LINE, line_width=.8)
    return slide.shapes.add_picture(str(path), Inches(left), Inches(top), Inches(width), Inches(height))


def new_slide(prs, dark=False):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_picture(str(BG / ("bg_dark.png" if dark else "bg_light.png")),
                             0, 0, width=prs.slide_width, height=prs.slide_height)
    return slide


def page(slide, number, dark=False):
    c_line = RGBColor(0x2A, 0x55, 0x4A) if dark else LINE
    c_text = RGBColor(0x9F, 0xB9, 0xB0) if dark else MUTED
    rule(slide, 0.72, 7.03, 11.9, c_line, 0.008)
    text(slide, "STEAM 独立游戏 · 定价与发行研究", 0.72, 7.1, 7.0, 0.25, size=8, color=c_text, font=MONO)
    text(slide, f"{number:02d} / {TOTAL:02d}", 11.1, 7.1, 1.5, 0.25, size=8, color=c_text,
         font=MONO, align=PP_ALIGN.RIGHT)


def header(slide, kicker, title_text, number, dark=False):
    c_k = GOLD if dark else COPPER
    c_t = CREAM if dark else INK
    text(slide, kicker, 0.72, 0.38, 8.0, 0.3, size=11, color=c_k, font=MONO)
    text(slide, title_text, 0.72, 0.72, 10.9, 0.8, size=29, color=c_t, font=SERIF, bold=True)
    text(slide, f"{number:02d}", 11.55, 0.34, 1.0, 0.7, size=40, color=(RGBColor(0x1D,0x4A,0x40) if dark else LINE_LIGHT),
         font=SERIF, bold=True, align=PP_ALIGN.RIGHT)
    rule(slide, 0.72, 1.56, 11.9, RGBColor(0x2A,0x55,0x4A) if dark else LINE, 0.01)


def notes(slide, content):
    slide.notes_slide.notes_text_frame.text = content


def add_table(slide, rows, left, top, width, col_widths, *, height=None, header=True,
              font_size=10.5, header_fill=TEAL, header_color=WHITE, row_fill=PAPER_BRIGHT,
              alt_fill=PAPER, first_col_bold=False, align=None, row_height=0.34):
    nrows, ncols = len(rows), len(rows[0])
    h = height if height else row_height * nrows
    shape = slide.shapes.add_table(nrows, ncols, Inches(left), Inches(top), Inches(width), Inches(h))
    table = shape.table
    for i, w in enumerate(col_widths):
        table.columns[i].width = Inches(w)
    for r in range(nrows):
        table.rows[r].height = Inches(row_height)
        for c in range(ncols):
            cell = table.cell(r, c)
            cell.margin_left = Inches(.07)
            cell.margin_right = Inches(.06)
            cell.margin_top = Inches(.03)
            cell.margin_bottom = Inches(.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if header and r == 0:
                cell.fill.fore_color.rgb = header_fill
            else:
                cell.fill.fore_color.rgb = row_fill if (r % 2 == 1) else alt_fill
            tf = cell.text_frame
            tf.clear()
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.space_after = Pt(0)
            p.line_spacing = 1.0
            if align:
                p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}.get(align[c], PP_ALIGN.LEFT)
            add_runs(p, str(rows[r][c]), font_size,
                     header_color if (header and r == 0) else INK,
                     SANS, bold=(header and r == 0) or (first_col_bold and c == 0))
    return table


def callout(slide, title_text, body_text, left, top, width, height, *,
            fill=PAPER_BRIGHT, accent=COPPER, title_size=12, body_size=15, title_color=None):
    rect(slide, left, top, width, height, fill, LINE, radius=True, line_width=.8)
    rect(slide, left, top, 0.08, height, accent)
    text(slide, title_text, left + .28, top + .16, width - .45, .3,
         size=title_size, color=title_color or TEAL, font=MONO, bold=True)
    text(slide, body_text, left + .28, top + .52, width - .45, height - .62,
         size=body_size, color=INK_SOFT, font=SANS, line_spacing=1.2)


# ---------------------------------------------------------------------------
# slides
# ---------------------------------------------------------------------------

def build():
    make_backgrounds()
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # 1 cover -------------------------------------------------------------
    s = new_slide(prs, dark=True)
    text(s, "STATISTICAL MODELLING  ·  2026", .92, .78, 8.0, .3, size=12, color=GOLD, font=MONO)
    rule(s, .92, 1.2, 3.2, COPPER, .03)
    text(s, ["Steam 独立游戏的", "发售前定价与发行决策"], .92, 1.55, 11.6, 2.1,
         size=46, color=CREAM, font=SERIF, bold=True, line_spacing=1.05)
    text(s, "从 28,400 款商店快照到可解释的双任务模型与发行模拟系统",
         .96, 3.85, 11.4, .5, size=19, color=RGBColor(0xC9, 0xD6, 0xCF))
    rule(s, .96, 4.55, 11.5, RGBColor(0x2A, 0x55, 0x4A), .01)
    for i, (big, small) in enumerate([("28,400", "款研究样本"), ("2,788", "款破圈正例"),
                                       ("0.768", "Logit 保留集 ROC-AUC"), ("3.67×", "中文支持 OR")]):
        x = .96 + i * 2.92
        text(s, big, x, 4.85, 2.5, .65, size=30, color=CREAM if i % 2 == 0 else GOLD, font=NUM, bold=True)
        text(s, small, x, 5.55, 2.6, .3, size=10.5, color=RGBColor(0x9F, 0xB9, 0xB0), font=SANS)
    text(s, "成员 1  onnisama　·　成员 B  togetstar　·　成员 C  3984450675q-code",
         .96, 6.35, 11.0, .3, size=12, color=CREAM)
    text(s, "2026.12  ·  课程项目答辩　·　github.com/onnisama/steam-indie-stat-modeling",
         .96, 6.75, 11.0, .3, size=10.5, color=RGBColor(0x9F, 0xB9, 0xB0), font=MONO)
    notes(s, "开场：这是一项关于 Steam 付费独立游戏发售前定价与发行决策的统计建模项目。我们用 28,400 款商店快照，回答价格、语言、功能和题材与热度、破圈的关系，并把结果做成五页交互系统。")

    # 2 question ----------------------------------------------------------
    s = new_slide(prs)
    header(s, "01 / 问题", "发售前，团队到底在决定什么？", 2)
    text(s, ["价格、语言、功能、题材——", "每一个选择都在改变可见度与破圈机会。"],
         .78, 1.9, 11.2, 1.5, size=31, color=INK, font=SERIF, line_spacing=1.15)
    for i, (title_t, body) in enumerate([
        ("价格", "价格 +$1，典型评论量会变多少？"),
        ("本地化", "中文、多人、成就，和破圈胜算有什么关系？"),
        ("样本支持", "这个价格有足够的历史同类样本吗？"),
    ]):
        x = .78 + i * 4.0
        rect(s, x, 3.95, 3.75, 1.75, PAPER_BRIGHT, LINE, radius=True, line_width=.8)
        text(s, f"0{i+1}", x + .25, 4.12, .7, .45, size=18, color=COPPER, font=NUM, bold=True)
        text(s, title_t, x + .95, 4.12, 2.5, .45, size=17, color=INK, font=SERIF, bold=True)
        text(s, body, x + .25, 4.78, 3.25, .8, size=13, color=INK_SOFT, line_spacing=1.2)
    callout(s, "研究口径",
            "2018–2025 年发行 · 付费独立游戏 · 商店快照价 ≤ $60 · 累计评论 ≥ 10 条；结论是快照上的条件关联，不是因果效果。",
            .78, 6.12, 11.8, .72, title_size=10, body_size=12)
    page(s, 2)
    notes(s, "先用三个问题框定研究：价格边际、本地化与功能的关系、样本支持。强调我们的结论是条件关联，不是因果实验。")

    # 3 data --------------------------------------------------------------
    s = new_slide(prs)
    header(s, "02 / 数据", "从 154,221 条记录，留下 28,400 款样本", 3)
    text(s, [
        "• 原始 154,221 条 AppID，按 Indie、年份、付费、价格、评论逐层筛选",
        "• 最终 28,400 行 × 25 列，零缺失，3,405,090 字节",
        "• 评论中位数 43 条；破圈正例 2,788 款（9.82%）",
        "• SHA-256 与预处理摘要、切分标识、模型索引全部对齐",
    ], .78, 1.85, 6.1, 2.7, size=15, color=INK, line_spacing=1.35, space_after=9)
    pic(s, "funnel.png", 6.95, 1.72, width=5.55)
    callout(s, "快照边界",
            "价格、语言、功能与标签取自商店快照；只有 7.83% 的样本有 Initial price。"
            "Hades 的抢先体验公告价 $24.99 与快照价 $7.49 不同，提醒我们不能把它当作首发预测。",
            .78, 5.0, 6.1, 1.45, title_size=10, body_size=12)
    page(s, 3)
    notes(s, "介绍数据漏斗和最终样本。提醒听众，快照价格与首发价格不同，Hades 是最直观的例子。")

    # 4 quadrants ---------------------------------------------------------
    s = new_slide(prs)
    header(s, "03 / 发现", "一半的游戏「叫好不叫座」", 4)
    text(s, "50.05%", .78, 1.78, 4.2, 1.2, size=76, color=COPPER, font=NUM, bold=True)
    text(s, ["14,215 款游戏好评率 ≥ 80%，", "累计评论却不足 500 条。"], .82, 3.12, 4.6, .9,
         size=20, color=INK, font=SERIF, line_spacing=1.15)
    text(s, "另有 2,788 款（9.82%）同时达到两个门槛。\n四象限加总 28,400 款。",
         .82, 4.22, 4.5, .8, size=14, color=INK_SOFT, line_spacing=1.3)
    pic(s, "quadrants.png", 5.25, 1.68, width=7.4)
    text(s, "“叫座”仅指评论规模；样本已剔除评论不足 10 条的游戏。",
         .82, 5.55, 4.4, .6, size=12, color=MUTED, line_spacing=1.25)
    page(s, 4)
    notes(s, "四象限是答辩开场图：14,215 款，占 50.05%，好评但评论不足 500 条。强调叫座是评论规模代理，不是销量。")

    # 5 price and chinese ------------------------------------------------
    s = new_slide(prs)
    header(s, "04 / 发现", "价格与中文支持：相关，但不是因果", 5)
    pic(s, "price_heat.png", .68, 1.68, width=6.0)
    pic(s, "chinese.png", 6.82, 1.68, width=6.0)
    text(s, "Spearman ρ = 0.222；最高价组只有 26 款。", .78, 4.72, 5.9, .4,
         size=12.5, color=INK_SOFT)
    text(s, "中位数 97 vs 29 条；U 检验 p ≈ 8.98×10⁻⁶⁶⁶。", 6.95, 4.72, 5.9, .4,
         size=12.5, color=INK_SOFT)
    callout(s, "别急着下结论",
            "显著性不等于因果：开发预算、题材、发行年限、营销投入都在同时起作用。",
            .78, 5.55, 11.85, .8, title_size=10, body_size=13)
    page(s, 5)
    notes(s, "价格与热度正相关，但高价组样本很少；中文支持组中位数 97 对 29，检验显著，但同样是条件关联。")

    # 6 design ------------------------------------------------------------
    s = new_slide(prs)
    header(s, "05 / 建模", "一份切分，两个任务", 6)
    for i, (label, value, sub) in enumerate([
        ("全部样本", "28,400", "按 Is_Hit 分层"),
        ("训练集", "22,720", "80% · 拟合与调参"),
        ("保留集", "5,680", "20% · 最终评估"),
    ]):
        x = .78 + i * 4.0
        rect(s, x, 1.8, 3.72, 1.25, PAPER_BRIGHT if i < 2 else PAPER_DEEP, LINE, radius=True, line_width=.8)
        text(s, label, x + .22, 1.95, 1.5, .3, size=10, color=TEAL, font=MONO)
        text(s, value, x + .22, 2.25, 2.0, .6, size=31, color=INK, font=NUM, bold=True)
        text(s, sub, x + 1.95, 2.35, 1.65, .55, size=11, color=MUTED)
    text(s, ["回归  /  Log_Reviews", "OLS 基础 / 扩展 · Ridge · Lasso · 随机森林",
             "R² · RMSE · MAE · BP · HC3"],
         .85, 3.45, 5.6, 1.65, size=16, color=INK, line_spacing=1.35)
    text(s, ["分类  /  Is_Hit", "Logit · LDA · 决策树 · 随机森林",
             "AUC · AP · Brier · 0.5 vs Youden J"],
         6.85, 3.45, 5.6, 1.65, size=16, color=INK, line_spacing=1.35)
    callout(s, "一条规则",
            "预处理、调参和阈值都在训练侧完成；同一组 AppID 驱动两个任务，保留集只做最终评估。",
            .85, 5.55, 11.6, .8, title_size=10, body_size=13)
    page(s, 6)
    notes(s, "说明共用切分：训练 22,720，测试 5,680。回归和分类用同一组 AppID。所有调参和阈值都在训练侧完成。")

    # 7 regression results ------------------------------------------------
    s = new_slide(prs)
    header(s, "06 / 结果", "随机森林误差最低，扩展 OLS 更容易解释", 7)
    pic(s, "regression_models.png", .6, 1.72, width=7.2)
    for i, (big, small) in enumerate([("0.324", "随机森林测试 R²"), ("1.400", "随机森林测试 RMSE"),
                                       ("0.244", "扩展 OLS 测试 R²")]):
        y = 1.85 + i * 1.12
        text(s, big, 8.35, y, 1.8, .55, size=28, color=COPPER if i == 0 else TEAL, font=NUM, bold=True)
        text(s, small, 10.15, y + .08, 2.5, .45, size=11.5, color=INK_SOFT)
    text(s, "Breusch–Pagan p < .001 → 扩展 OLS 用 HC3 稳健标准误。",
         8.35, 5.22, 4.3, .65, size=12, color=INK_SOFT, line_spacing=1.25)
    text(s, "价格平方 −0.000877 [−0.001216, −0.000538]",
         8.35, 5.88, 4.3, .6, size=11.5, color=INK_SOFT)
    page(s, 7)
    notes(s, "随机森林的 RMSE 最低，但扩展 OLS 的 R² 0.244，仍然更适合解释。BP 检验显示异方差，因此我们用 HC3。")

    # 8 price effect ------------------------------------------------------
    s = new_slide(prs)
    header(s, "07 / 解读", "价格每加 $1，典型评论量高多少？", 8)
    pic(s, "price_curve.png", .6, 1.72, width=7.2)
    callout(s, "9.99 → 10.99",
            "无多人 +6.23%　[5.71, 6.76]\n有多人 +7.93%　[6.70, 9.18]",
            8.3, 1.85, 4.4, 1.45, title_size=12, body_size=14)
    callout(s, "转折点",
            "无多人 $44.95 / 有多人 $54.01\n但 95% 区间越过 $59.99 的训练上限。",
            8.3, 3.45, 4.4, 1.25, title_size=12, body_size=13)
    text(s, "这是条件关联，\n不是“最优价格”。", 8.3, 5.1, 4.2, 1.0,
         size=21, color=COPPER, font=SERIF, bold=True, line_spacing=1.15)
    page(s, 8)
    notes(s, "价格效应按加 1 美元的离散情景算：9.99 到 10.99，无多人 +6.23%，有多人 +7.93%。转折点区间越过支持上限，不能据此定最优价。")

    # 9 classification ----------------------------------------------------
    s = new_slide(prs)
    header(s, "08 / 结果", "Logit 给概率，随机森林给排序", 9)
    pic(s, "roc.png", .6, 1.72, width=6.55)
    rows = [
        ["模型", "AUC", "AP", "Brier"],
        ["Logit", "0.768", "0.285", "0.080"],
        ["随机森林", "0.798", "0.305", "0.078"],
        ["随机森林（加权）", "0.799", "0.310", "0.168"],
    ]
    add_table(s, rows, 7.35, 1.82, 5.25, [2.35, 1.0, 1.0, 1.0], font_size=11, row_height=.42)
    text(s, "阈值 0.5 → 召回 3.94% / 精确 57.89%\nYouden J 0.1004 → 召回 70.79% / 精确 20.59%",
         7.38, 3.95, 5.2, .9, size=12, color=INK_SOFT, line_spacing=1.3)
    text(s, "默认 Logit 未做后校准；\n加权模型输出不是概率。",
         7.38, 4.95, 5.1, .75, size=13, color=INK_SOFT, line_spacing=1.25)
    page(s, 9)
    notes(s, "Logit 的 AUC 0.768，随机森林 0.798，但加权模型 Brier 明显变差。阈值 0.5 时召回只有 3.94%，Youden J 阈值提高到 70.79%，精确率降到 20.59%。")

    # 10 odds -------------------------------------------------------------
    s = new_slide(prs)
    header(s, "09 / 解读", "列有中文，破圈优势 3.67 倍", 10)
    text(s, "3.67×", .8, 1.75, 4.6, 1.2, size=74, color=COPPER, font=NUM, bold=True)
    text(s, "OR 95% CI  3.30 – 4.09", .86, 2.98, 4.4, .45, size=15, color=INK_SOFT)
    text(s, "OR = p / (1 − p)\n若未列中文时 p = 10%，按 OR 换算为 28.97%。",
         .86, 3.65, 4.5, .95, size=14, color=INK, line_spacing=1.3)
    text(s, "控制其他变量后，列有中文与破圈胜算正相关；\n抢先体验的区间跨过 1。",
         .86, 4.9, 4.5, .8, size=13, color=INK_SOFT, line_spacing=1.25)
    pic(s, "odds_forest.png", 6.0, 1.68, width=6.7)
    page(s, 10)
    notes(s, "中文支持的 OR 3.67，区间 3.30 到 4.09。注意 OR 不是概率；10% 的起始概率按 OR 换算约为 28.97%。抢先体验的区间跨 1。")

    # 11 sensitivity ------------------------------------------------------
    s = new_slide(prs)
    header(s, "10 / 稳健性", "门槛降到 0 条评论，指标会怎么变？", 11)
    items = [("28,400 → 60,937", "总样本"), ("9.82% → 4.58%", "破圈率"),
             ("0.768 → 0.831", "ROC-AUC"), ("0.285 → 0.227", "AP"), ("0.080 → 0.039", "Brier")]
    for i, (a, b) in enumerate(items):
        y = 1.78 + i * .83
        text(s, a, .82, y, 4.3, .55, size=25 if i == 0 else 22, color=TEAL if i < 2 else COPPER,
             font=NUM, bold=True)
        text(s, b, 5.0, y + .12, 1.2, .4, size=11, color=MUTED)
    pic(s, "sensitivity.png", 6.25, 1.75, width=6.35)
    text(s, "样本变多不等于模型更好：\n基准率也变了。", 6.35, 5.05, 5.8, .8,
         size=19, color=INK, font=SERIF, bold=True, line_spacing=1.15)
    page(s, 11)
    notes(s, "加入 0–9 条评论后，样本变成 60,937，破圈率 4.58%，AUC 上升、AP 下降、Brier 下降。指标变化主要来自样本和基准率。")

    # 12 system overview --------------------------------------------------
    s = new_slide(prs)
    header(s, "11 / 系统", "五页原型：从数据到发行决策", 12)
    pages = [("01", "数据探索", "四象限 · 价格 · 中文 · 题材 · 相关"),
             ("02", "质量校验", "漏斗 · 表头 · 对数变换 · VIF"),
             ("03", "模型评估", "回归/分类 · Q-Q · ROC · 阈值"),
             ("04", "参数与定价效应", "OR 森林图 · OLS 效应 · 价格曲线"),
             ("05", "发行模拟器", "15 项输入 · 扫描 · 样本支持 · 对比")]
    for i, (num, name, desc) in enumerate(pages):
        y = 1.82 + i * .87
        text(s, num, .8, y, .55, .4, size=16, color=COPPER, font=NUM, bold=True)
        text(s, name, 1.4, y - .02, 2.5, .4, size=16, color=INK, font=SERIF, bold=True)
        text(s, desc, 1.4, y + .33, 4.4, .35, size=10.5, color=MUTED)
    pic(s, "01_explore.png", 6.2, 1.7, width=6.55)
    text(s, "统一主题 · 共享产物 · 23 项测试", 6.25, 6.3, 6.3, .4, size=12, color=TEAL, font=MONO)
    page(s, 12)
    notes(s, "五页原型：数据探索、质量校验、模型评估、参数解读和发行模拟器。统一主题、共享同一套产物。")

    # 13 simulator --------------------------------------------------------
    s = new_slide(prs)
    header(s, "12 / 应用", "输入一个方案，看到三种结果", 13)
    pic(s, "05_simulator.png", .6, 1.72, width=6.55)
    text(s, ["15 项基础输入 → 17 项扩展特征", "典型评论量 · 破圈概率 · 销量情景",
             "风险分档：10.04% 与 50%", "中文选项：仅简体 / 仅繁体 / 简繁都有 / 未列中文",
             "价格扫描：$1–50，每 $0.01 一档"],
         7.35, 1.85, 5.2, 2.7, size=15, color=INK, line_spacing=1.35, space_after=8)
    callout(s, "输出不是“预测销量”",
            "典型评论量来自扩展 OLS；破圈概率来自未加权 Logit；销量只是每条评论 20–55 份的情景换算。",
            7.35, 4.95, 5.2, 1.25, title_size=10, body_size=12)
    page(s, 13)
    notes(s, "模拟器把 15 项输入映射到 17 项扩展特征，输出评论量、破圈概率和销量情景。销量只是 Boxleiter 情景换算。")

    # 14 support ----------------------------------------------------------
    s = new_slide(prs)
    header(s, "13 / 应用", "候选价必须落在有样本支持的价格档", 14)
    pic(s, "support_bins.png", .6, 1.7, width=6.4)
    text(s, ["每 $5 一档（左开右闭），≥ 30 款才进入候选",
             "默认年龄 3 年：862 / 307 / 141 / 25 / 3",
             "默认情景候选价：$20.00（两个目标）",
             "9.99 vs 14.99：+43.7 条 / +4.44 个百分点"],
         7.25, 1.85, 5.3, 2.5, size=14, color=INK, line_spacing=1.3, space_after=8)
    text(s, "95% CI：$9.99 123.1–142.9 条；$14.99 161.6–192.2 条",
         7.25, 4.35, 5.3, .45, size=11.5, color=MUTED)
    text(s, "候选价是支持范围内的模型最大值，\n不含成本与利润。",
         7.25, 5.1, 5.2, .9, size=16, color=COPPER, font=SERIF, bold=True, line_spacing=1.15)
    page(s, 14)
    notes(s, "价格扫描按每 5 美元档统计样本支持，低于 30 款的档排除。默认两个目标的候选价都是 20 美元。9.99 和 14.99 的对比为 +43.7 条、+4.44 个百分点。")

    # 15 collaboration ----------------------------------------------------
    s = new_slide(prs)
    header(s, "14 / 协作", "三个人，五个 PR，一条可追溯的路径", 15)
    roles = [
        ["成员", "负责", "主要交付"],
        ["成员 1  onnisama", "数据 · EDA · 报告", "清洗脚本、数据底座、四象限、最终整合"],
        ["成员 B  togetstar", "建模 · 评估", "02–04 建模脚本、模型产物、敏感性"],
        ["成员 C  3984450675q-code", "原型 · 模拟器", "app / effects / simulator / price_support"],
    ]
    add_table(s, roles, .72, 1.8, 7.5, [2.05, 1.7, 3.75], font_size=9.5, row_height=.5)
    text(s, ["12-12  数据底座  ce85eda / 496ce20",
             "12-13  双任务建模  f24394c",
             "12-15  PR #12 合并  60e1992",
             "12-18  PR #13–#17 提交",
             "12-19  逐 PR 复核并合并  fa15f48"],
         8.55, 1.85, 4.2, 2.5, size=11.5, color=INK_SOFT, font=MONO, line_spacing=1.35)
    callout(s, "AI 使用",
            "成员 1 使用 Codex 协助数据脚本与文字；定稿用 DeepSeek Harness 完成复核、合并、界面重设计与材料生成。"
            "所有统计数字来自仓库产物。",
            .72, 5.35, 11.9, 1.0, title_size=10, body_size=12)
    page(s, 15)
    notes(s, "团队分工与过程：成员 1 负责数据与 EDA，成员 B 负责建模，成员 C 负责原型与模拟器。五个 PR 从 #13 到 #17 按顺序合并，提交记录都在 GitHub。")

    # 16 reflection -------------------------------------------------------
    s = new_slide(prs)
    header(s, "15 / 反思", "它能回答什么，不能回答什么", 16)
    rect(s, .78, 1.8, 5.7, 3.4, PAPER_BRIGHT, LINE, radius=True, line_width=.8)
    text(s, "可以", .98, 1.98, 1.0, .4, size=17, color=TEAL, font=SERIF, bold=True)
    text(s, ["• 比较发行方案的情景差异", "• 识别条件关联的方向与区间", "• 检查价格档的样本支持",
             "• 复现、回载、逐项验证"], 1.0, 2.45, 5.2, 2.3, size=14, color=INK_SOFT, line_spacing=1.35)
    rect(s, 6.78, 1.8, 5.8, 3.4, PAPER_BRIGHT, LINE, radius=True, line_width=.8)
    text(s, "不能", 6.98, 1.98, 1.0, .4, size=17, color=COPPER, font=SERIF, bold=True)
    text(s, ["• 证明提价 / 加中文的因果效果", "• 预测真实首发时点的表现", "• 估计利润或收入",
             "• 外推到研究样本之外"], 7.0, 2.45, 5.3, 2.3, size=14, color=INK_SOFT, line_spacing=1.35)
    text(s, "下一步：首发历史快照  /  因果设计  /  外部验证  /  成本–利润模型",
         .82, 5.55, 11.8, .6, size=16, color=INK, font=SERIF, bold=True)
    page(s, 16)
    notes(s, "反思：模型可以比较情景、识别条件关联、检查样本支持，但不能证明因果、不能预测真实首发、也不能估计利润。下一步需要历史首发数据和因果设计。")

    # 17 closing ----------------------------------------------------------
    s = new_slide(prs, dark=True)
    text(s, "16 / 结语", .92, .8, 5.0, .3, size=12, color=GOLD, font=MONO)
    rule(s, .92, 1.22, 3.0, COPPER, .03)
    text(s, ["把模型当作发行讨论的", "罗盘，不是预言机。"], .92, 1.85, 11.5, 2.0,
         size=44, color=CREAM, font=SERIF, bold=True, line_spacing=1.1)
    text(s, "Steam 独立游戏 · 发售前定价与发行决策", .96, 4.2, 11.0, .5,
         size=20, color=RGBColor(0xC9, 0xD6, 0xCF))
    rule(s, .96, 5.1, 11.4, RGBColor(0x2A, 0x55, 0x4A), .01)
    text(s, "github.com/onnisama/steam-indie-stat-modeling", .96, 5.4, 11.0, .4,
         size=15, color=GOLD, font=MONO)
    text(s, "谢谢 · Q&A", .96, 6.0, 6.0, .6, size=26, color=CREAM, font=SERIF, bold=True)
    notes(s, "结束：把模型当作发行讨论的罗盘，不是预言机。谢谢，欢迎提问。")

    out = OUT / "Steam独立游戏定价与发行决策_答辩.pptx"
    prs.save(out)
    print(out, out.stat().st_size)


if __name__ == "__main__":
    build()
