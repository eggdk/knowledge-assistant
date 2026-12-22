"""Rebuild the defense deck on the user-provided Blue/Pink Geometric template.

The template is the visual source of truth:
- keep its cover and closing slides, including their geometric artwork;
- keep its light phone-illustration slide as the problem page;
- rebuild the 12 interior pages with the template's exact navy / lavender / blue
  / coral palette, geometric vocabulary, and embedded Libre Franklin fonts.
The content stays the approved 15-slide, 11:40 story.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
FIG = DOCS / "report-assets" / "figures"
SHOT = DOCS / "report-assets" / "screenshots"
MANUAL = DOCS / "report-assets" / "manual"
TEMPLATE = Path(r"D:\PPT模板\Blue and Pink Geometric Technology Keynote Presentation.pptx")
OUT = DOCS / "答辩演示.pptx"

SW, SH = 20.0, 11.25
M = 1.12
TOTAL = 15

# exact palette sampled from the supplied template
NAVY = rgb_color = RGBColor.from_string("002364")
LIGHT = RGBColor.from_string("ECEDF8")
WHITE = RGBColor.from_string("FFFFFF")
BLUE = RGBColor.from_string("2165C6")
BLUE_BRIGHT = RGBColor.from_string("2D77E3")
BLUE_DEEP = RGBColor.from_string("164C9B")
SKY = RGBColor.from_string("8FBAFF")
CORAL = RGBColor.from_string("EB7E76")
CORAL_DEEP = RGBColor.from_string("D9606D")
MUTED_LIGHT = RGBColor.from_string("536197")
MUTED_DARK = RGBColor.from_string("A9BBDF")
DOT_DARK = RGBColor.from_string("FFFFFF")
DOT_LIGHT = RGBColor.from_string("002364")

CN_TITLE = "Microsoft YaHei Light"
CN_BODY = "Microsoft YaHei"
LATIN = "Libre Franklin Light"
LATIN_MED = "Libre Franklin Medium"


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


def style_run(run, size=24, color=LIGHT, bold=False, italic=False, font=CN_BODY,
              latin=LATIN, spacing=None):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    run.font.name = latin
    rpr = run._r.get_or_add_rPr()
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = parse_xml(f'<a:ea {nsdecls("a")} typeface="{font}"/>')
        rpr.append(ea)
    else:
        ea.set("typeface", font)
    cs = rpr.find(qn("a:cs"))
    if cs is None:
        cs = parse_xml(f'<a:cs {nsdecls("a")} typeface="{latin}"/>')
        rpr.append(cs)
    if spacing is not None:
        rpr.set("spc", str(int(spacing * 100)))


def add_text(slide, x, y, w, h, text, size=24, color=NAVY, bold=False, italic=False,
             font=CN_BODY, latin=LATIN, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
             line_spacing=1.1, space_after=0, margin=0.0, spacing=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(margin)
    tf.vertical_anchor = anchor
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_before = Pt(0)
        p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = line
        style_run(r, size=size, color=color, bold=bold, italic=italic, font=font,
                  latin=latin, spacing=spacing)
    return box


def set_paragraphs(tf, paragraphs, align=PP_ALIGN.LEFT, line_spacing=1.1,
                   space_after=0, anchor=None):
    """Replace a template text frame with styled paragraphs."""
    tf.clear()
    if anchor is not None:
        tf.vertical_anchor = anchor
    for i, spec in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = spec.get("align", align)
        p.line_spacing = spec.get("line_spacing", line_spacing)
        p.space_before = Pt(spec.get("space_before", 0))
        p.space_after = Pt(spec.get("space_after", space_after))
        for text, kw in spec["runs"]:
            r = p.add_run()
            r.text = text
            style_run(r, **kw)


def shape(slide, kind, x, y, w, h, fill, line=None, line_width=1.2, radius=None):
    s = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(line_width)
    if radius is not None and kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            s.adjustments[0] = radius
        except Exception:
            pass
    try:
        s.shadow.inherit = False
    except Exception:
        pass
    # python-pptx copies the theme shape style, whose effectRef adds a drop
    # shadow that LibreOffice renders even with an explicit empty effectLst.
    # Fill and line are already explicit, so drop the style reference entirely.
    style = s._element.find(qn("p:style"))
    if style is not None:
        s._element.remove(style)
    return s


def card(slide, x, y, w, h, fill=WHITE, line=BLUE_DEEP, radius=0.09, line_width=1.2):
    return shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, line, line_width, radius)


def line(slide, x1, y1, x2, y2, color, width=1.5):
    s = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    s.line.color.rgb = color
    s.line.width = Pt(width)
    style = s._element.find(qn("p:style"))
    if style is not None:
        s._element.remove(style)
    return s


def right_arrow(slide, x, y, w=0.5, h=0.34, color=BLUE):
    return shape(slide, MSO_SHAPE.RIGHT_ARROW, x, y, w, h, color)


def dot_grid(slide, x, y, cols=4, rows=4, gap=0.19, d=0.085, color=DOT_DARK):
    for i in range(cols):
        for j in range(rows):
            shape(slide, MSO_SHAPE.OVAL, x + i * gap - d / 2, y + j * gap - d / 2, d, d, color)


def image(slide, path: Path, x, y, w=None, h=None, border=True, border_color=LIGHT, radius=0.045, alt=""):
    with Image.open(path) as im:
        iw, ih = im.size
    if w is not None and h is None:
        h = w * ih / iw
    elif h is not None and w is None:
        w = h * iw / ih
    if border:
        card(slide, x - 0.06, y - 0.06, w + 0.12, h + 0.12, WHITE, border_color, radius, 1.4)
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if alt:
        pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def footer(slide, idx, dark=False, page_x=17.30, page_w=1.58,
           page_align=PP_ALIGN.RIGHT, page_color=None, left_w=10.2):
    muted = MUTED_DARK if dark else MUTED_LIGHT
    add_text(slide, M, 10.72, left_w, 0.22, "Knowledge Assistant  ·  开源社区实践课程任务三",
             10.2, muted, font=CN_BODY, latin=LATIN)
    add_text(slide, page_x, 10.72, page_w, 0.22, f"{idx:02d} / {TOTAL:02d}", 10.2,
             page_color or muted, font=CN_BODY, latin=LATIN, align=page_align)


def header(slide, section, title, idx, dark=False):
    fg = LIGHT if dark else NAVY
    accent = BLUE if dark else CORAL
    kicker_color = SKY if dark else BLUE
    # the same compact geometric corner on every page: coral square + dot grid
    shape(slide, MSO_SHAPE.RECTANGLE, 18.22, 0.78, 0.42, 0.42, CORAL)
    dot_grid(slide, 17.96, 1.36, 4, 4, gap=0.17, d=0.075, color=DOT_DARK if dark else DOT_LIGHT)
    # kicker + title
    shape(slide, MSO_SHAPE.RECTANGLE, M, 0.72, 0.2, 0.2, accent)
    add_text(slide, M + 0.38, 0.62, 11.6, 0.36, section, 15, kicker_color,
             font=CN_BODY, latin=LATIN, bold=False, spacing=0.9)
    add_text(slide, M, 1.04, 17.0, 0.86, title, 52, fg, font=CN_TITLE, latin=LATIN,
             line_spacing=1.0)
    footer(slide, idx, dark)


def clear_shapes(slide):
    for sh in list(slide.shapes):
        el = sh._element
        el.getparent().remove(el)


def iter_shapes(shapes):
    for sh in shapes:
        if sh.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from iter_shapes(sh.shapes)
        else:
            yield sh


def find_text_shape(slide, contains: str):
    for sh in iter_shapes(slide.shapes):
        if sh.has_text_frame and contains in sh.text:
            return sh
    raise KeyError(contains)


def set_background(slide, color):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = color


prs = Presentation(TEMPLATE)
assert len(prs.slides) == 15
slides = list(prs.slides)

# =====================================================================
# 01 · Cover — edit the template's own geometric cover
# =====================================================================
s = slides[0]
title_shape = find_text_shape(s, "The Future of Communication")
set_paragraphs(
    title_shape.text_frame,
    [
        {"runs": [("知而有据，", {"size": 80, "color": LIGHT, "font": CN_TITLE, "latin": LATIN_MED})]},
        {"runs": [("随知而新。", {"size": 80, "color": LIGHT, "font": CN_TITLE, "latin": LATIN_MED})]},
    ],
    align=PP_ALIGN.LEFT,
    line_spacing=1.06,
)
sub_shape = find_text_shape(s, "WHAT'S IN STORE FOR US?")
set_paragraphs(
    sub_shape.text_frame,
    [{"runs": [("面向 Agent Insight 的知识库问答插件", {"size": 24, "color": LIGHT,
                                                       "font": CN_TITLE, "latin": LATIN})]}],
    align=PP_ALIGN.LEFT,
)
add_text(s, 1.12, 2.73, 9.2, 0.4, "开源社区实践课程  ·  任务三", 20, SKY,
         font=CN_BODY, latin=LATIN, spacing=0.8)
add_text(s, 1.12, 9.52, 11.0, 0.36, "季鼎凯  ·  A 岗后端          郑宇轩  ·  B 岗前端", 18, LIGHT,
         font=CN_BODY, latin=LATIN)
add_text(s, 1.12, 10.06, 8.4, 0.28, "main@2182868   ·   2026.12.22", 14.5, MUTED_DARK,
         font=CN_BODY, latin=LATIN)

# =====================================================================
# 02 · Problem — keep the template's phone line-art composition
# =====================================================================
s = slides[1]
old_story = find_text_shape(s, "Communication\nis central")
set_paragraphs(
    old_story.text_frame,
    [
        {"runs": [("01   ", {"size": 24, "color": BLUE, "font": CN_BODY, "latin": LATIN}),
                   ("资料散，找得慢", {"size": 44, "color": NAVY, "font": CN_TITLE, "latin": LATIN})],
         "space_after": 12},
        {"runs": [("02   ", {"size": 24, "color": BLUE, "font": CN_BODY, "latin": LATIN}),
                   ("模型会说，却未必有据", {"size": 44, "color": NAVY, "font": CN_TITLE, "latin": LATIN})],
         "space_after": 12},
        {"runs": [("03   ", {"size": 24, "color": BLUE, "font": CN_BODY, "latin": LATIN}),
                   ("文档更新，旧答案不提醒", {"size": 44, "color": NAVY, "font": CN_TITLE, "latin": LATIN})]},
    ],
    align=PP_ALIGN.LEFT,
    line_spacing=1.13,
)
shape(s, MSO_SHAPE.RECTANGLE, M, 0.72, 0.2, 0.2, CORAL)
add_text(s, M + 0.38, 0.62, 11.6, 0.36, "01  /  问题", 15, BLUE, font=CN_BODY, latin=LATIN, spacing=0.9)
add_text(s, M, 1.04, 9.2, 0.88, "文档问答，难在可信", 52, NAVY, font=CN_TITLE, latin=LATIN, line_spacing=1.0)
# No extra page furniture on this preserved illustration page; the title block is the header.
# Add a small coral square at far left-bottom to echo the template geometry, outside the phone art.
shape(s, MSO_SHAPE.RECTANGLE, 1.12, 8.85, 0.38, 0.38, CORAL)
add_text(s, 1.62, 8.84, 7.2, 0.38, "可信回答  ·  持续维护", 20, NAVY, font=CN_TITLE, latin=LATIN)
# The original phone illustration fills the lower-right corner with coral, so
# keep the page number on the plain lavender footer area instead of on artwork.
footer(s, 2, dark=False, page_x=5.15, page_w=1.2, page_align=PP_ALIGN.LEFT, left_w=3.68)

# =====================================================================
# 03 · Product at a glance (dark)
# =====================================================================
s = slides[2]
clear_shapes(s)
set_background(s, NAVY)
header(s, "02  /  产品", "一套系统，覆盖问答全流程", 3, dark=True)
items = [("01", "资料：5 种格式，版本可追溯"), ("02", "回答：先检索，再给引用"), ("03", "更新：旧回答有风险会提醒")]
for i, (num, text) in enumerate(items):
    y = 3.12 + i * 1.18
    add_text(s, M, y + 0.05, 0.72, 0.36, num, 20, SKY, font=CN_BODY, latin=LATIN)
    add_text(s, M + 0.82, y - 0.035, 7.1, 0.6, text, 29, LIGHT, font=CN_TITLE, latin=LATIN, line_spacing=1.0)
add_text(s, M, 7.22, 7.7, 0.4, "本地运行  ·  可嵌网页  ·  已接入真实宿主", 20, MUTED_DARK, font=CN_BODY, latin=LATIN)
add_text(s, M, 8.35, 7.6, 0.5, "管得住资料，也回答得了问题。", 29, CORAL, font=CN_TITLE, latin=LATIN)
image(s, MANUAL / "01-files-home.png", 9.35, 2.05, 9.33, None, border=True, border_color=rgb("6A86BB"),
      alt="知识库管理页真实截图：文件、版本入口和检索状态")
add_text(s, 9.35, 8.69, 9.33, 0.3, "管理页实景：上传、版本、问答对、历史核验", 15.5, MUTED_DARK,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# =====================================================================
# 04 · Architecture (light, native diagram)
# =====================================================================
s = slides[3]
clear_shapes(s)
set_background(s, LIGHT)
header(s, "03  /  架构", "同一后端，三种入口", 4, dark=False)
# left entrances
for label, y in [("管理员 / CLI", 3.12), ("网页插件", 4.66), ("Agent Insight", 6.20)]:
    card(s, M, y, 3.15, 1.02, WHITE, rgb("BFC9E8"), 0.13, 1.2)
    add_text(s, M, y + 0.03, 3.15, 0.96, label, 22.5, NAVY, font=CN_BODY, latin=LATIN,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    right_arrow(s, 4.40, y + 0.35, 0.44, 0.32, rgb("8295C4"))
# central backend
card(s, 5.25, 2.10, 7.40, 6.24, rgb("F7F8FE"), rgb("C2CEEE"), 0.045, 1.5)
add_text(s, 5.65, 2.37, 6.4, 0.45, "FastAPI 后端", 27, NAVY, font=CN_TITLE, latin=LATIN)
mods = [("01", "文档与版本", 5.67), ("02", "检索与回答", 8.02), ("03", "质量核验", 10.37)]
for num, title, x in mods:
    card(s, x, 3.16, 2.10, 2.84, WHITE, rgb("CFD9F1"), 0.08, 1.1)
    add_text(s, x, 3.58, 2.10, 0.36, num, 18, BLUE, font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)
    add_text(s, x, 4.37, 2.10, 0.55, title, 23, NAVY, font=CN_BODY, latin=LATIN,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, 5.66, 6.55, 6.6, 0.4, "资料、引用、快照与审核都在本地。", 20, MUTED_LIGHT, font=CN_BODY, latin=LATIN)
# right-hand systems
card(s, 13.40, 2.30, 5.20, 1.56, rgb("F7F8FE"), rgb("C2CEEE"), 0.08, 1.3)
add_text(s, 13.40, 2.55, 5.2, 0.4, "千问 3.7-plus（可选）", 24, NAVY, font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)
add_text(s, 13.40, 3.10, 5.2, 0.32, "只在生成 / 重核验时调用", 17.5, MUTED_LIGHT, font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)
card(s, 13.40, 4.22, 5.20, 3.84, rgb("F7F8FE"), rgb("C2CEEE"), 0.07, 1.3)
add_text(s, 13.40, 4.52, 5.2, 0.42, "SQLite 本地存储", 24, NAVY, font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)
add_text(s, 13.70, 5.23, 4.6, 2.1, "原件 · 版本 · 文本块\n回答 · 快照\n核验 · 审核记录", 19.5, MUTED_LIGHT,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER, line_spacing=1.35)
right_arrow(s, 12.69, 2.86, 0.64, 0.32, BLUE)
right_arrow(s, 12.69, 5.83, 0.64, 0.32, BLUE)
add_text(s, M, 9.06, 17.76, 0.42, "模型可以替换；资料、引用和审核都留在本地。", 21.5, MUTED_LIGHT,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# =====================================================================
# 05 · Versioning (dark)
# =====================================================================
s = slides[4]
clear_shapes(s)
set_background(s, NAVY)
header(s, "04  /  知识入库", "文档更新，不是覆盖", 5, dark=True)
card(s, 1.30, 2.64, 6.06, 4.34, rgb("0C2E6F"), rgb("446DBD"), 0.06, 1.4)
add_text(s, 1.62, 2.94, 4.4, 0.36, "旧版 v1", 20, rgb("9BB7E7"), font=CN_BODY, latin=LATIN, spacing=0.6)
add_text(s, 1.55, 3.32, 4.5, 1.25, "20 条", 74, LIGHT, font=CN_TITLE, latin=LATIN_MED)
add_text(s, 1.62, 5.94, 4.8, 0.42, "旧原文仍可查阅", 22, rgb("B8C9E9"), font=CN_BODY, latin=LATIN)
add_text(s, 7.03, 3.96, 1.84, 0.34, "同名文件再上传", 15.5, rgb("B8CAEB"), font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)
right_arrow(s, 7.65, 4.58, 1.20, 0.60, CORAL)
card(s, 9.02, 2.64, 6.06, 4.34, BLUE_BRIGHT, None, 0.06, 1.2)
add_text(s, 9.34, 2.94, 4.4, 0.36, "当前 v2", 20, LIGHT, font=CN_BODY, latin=LATIN, spacing=0.6)
add_text(s, 9.27, 3.32, 4.5, 1.25, "50 条", 74, WHITE, font=CN_TITLE, latin=LATIN_MED)
add_text(s, 9.34, 5.94, 4.8, 0.42, "新引用指向新版", 22, LIGHT, font=CN_BODY, latin=LATIN)
for i, label in enumerate(["MD", "TXT", "DOCX", "XLSX", "PDF"]):
    x = 5.45 + i * 1.86
    card(s, x, 7.55, 1.62, 0.62, rgb("0C2E6F"), rgb("456DB8"), 0.5, 1.2)
    add_text(s, x, 7.57, 1.62, 0.58, label, 17.5, rgb("D4E1F9"), font=CN_BODY, latin=LATIN,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 8.61, 17.76, 0.42, "自动判重  ·  内容变化才升版本  ·  旧版本一直保留", 24, rgb("B8C9E9"),
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# =====================================================================
# 06 · Grounded answer (light)
# =====================================================================
s = slides[5]
clear_shapes(s)
set_background(s, LIGHT)
header(s, "05  /  可信回答", "先找证据，再回答", 6, dark=False)
# template-like large geometric circles on the right, kept clear of the screenshot
shape(s, MSO_SHAPE.OVAL, 15.85, 3.35, 4.15, 4.15, BLUE_BRIGHT)
shape(s, MSO_SHAPE.OVAL, 17.75, 5.50, 2.15, 2.15, CORAL)
dot_grid(s, 16.25, 8.55, 4, 3, gap=0.23, d=0.085, color=NAVY)
for i, (num, text) in enumerate([("01", "先找 Top-5 原文"), ("02", "千问只依据这些原文"), ("03", "引用必须来自本次检索")]):
    y = 3.00 + i * 1.18
    add_text(s, M, y + 0.04, 0.76, 0.38, num, 21, BLUE, font=CN_BODY, latin=LATIN)
    add_text(s, M + 0.85, y - 0.03, 7.3, 0.6, text, 36, NAVY, font=CN_TITLE, latin=LATIN, line_spacing=1.0)
    if i < 2:
        line(s, M, y + 0.80, 8.20, y + 0.80, rgb("C4CDE9"), 1.1)
card(s, M, 6.97, 7.08, 1.10, NAVY, None, 0.13, 1.0)
add_text(s, M + 0.18, 6.99, 6.72, 1.06, "没有依据，就回答「资料不足」", 27, LIGHT, font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
image(s, SHOT / "local-chat-feedback.jpg", 8.92, 2.09, 5.24, None, border=True, border_color=rgb("B9C4E2"),
      alt="问答界面实拍：资料不足提示、有用/无用评价与添加备注")
add_text(s, 8.92, 8.11, 5.24, 0.32, "实拍：资料不足与反馈入口", 16, MUTED_LIGHT, font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# =====================================================================
# 07 · Plugin + real Agent Insight host (dark)
# =====================================================================
s = slides[6]
clear_shapes(s)
set_background(s, NAVY)
header(s, "06  /  插件", "一行脚本，接入真实宿主", 7, dark=True)
plugin = [("01", "任意网页，一个悬浮入口"), ("02", "连续对话，记得最近 3 条提问"), ("03", "真实宿主，感知当前业务页面")]
for i, (num, text) in enumerate(plugin):
    y = 3.00 + i * 1.16
    add_text(s, M, y + 0.04, 0.68, 0.36, num, 20, SKY, font=CN_BODY, latin=LATIN)
    add_text(s, M + 0.79, y - 0.03, 8.35, 0.56, text, 32, LIGHT, font=CN_TITLE, latin=LATIN, line_spacing=1.0)
line(s, M, 6.63, 8.95, 6.63, rgb("31568F"), 1.2)
add_text(s, M, 6.86, 8.55, 0.4, "接入只需：embed.js  +  data-kb-id", 23, SKY, font=CN_BODY, latin=LATIN)
add_text(s, M, 7.55, 8.75, 0.36, "Shadow DOM 隔离  ·  重复加载只保留一个实例", 19.5, MUTED_DARK, font=CN_BODY, latin=LATIN)
image(s, SHOT / "agent-insight-host.jpg", 11.12, 2.09, 7.48, None, border=True, border_color=rgb("6B89BF"),
      alt="真实 Agent Insight 宿主中的知识助手：悬浮入口、回答与引用展开")
add_text(s, 11.12, 8.86, 7.48, 0.32, "真实宿主验收：Agent Insight bfdd201", 16, MUTED_DARK,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# =====================================================================
# 08 · Innovation workflow (light)
# =====================================================================
s = slides[7]
clear_shapes(s)
set_background(s, LIGHT)
header(s, "07  /  创新", "旧回答，也会过时", 8, dark=False)
labels = ["留快照", "查变化", "排风险", "重核验", "人审核"]
centers = [3.60, 6.80, 10.00, 13.20, 16.40]
for i, (cx, label) in enumerate(zip(centers, labels)):
    shape(s, MSO_SHAPE.OVAL, cx - 0.53, 2.98, 1.06, 1.06, CORAL if i == 4 else BLUE)
    add_text(s, cx - 0.53, 2.99, 1.06, 1.04, str(i + 1), 27, WHITE, font=CN_BODY, latin=LATIN,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(s, cx - 1.6, 4.28, 3.2, 0.54, label, 33, NAVY, font=CN_TITLE, latin=LATIN, align=PP_ALIGN.CENTER)
    if i < 4:
        right_arrow(s, cx + 0.78, 3.39, 0.72, 0.28, rgb("93A3CB"))
card(s, M, 6.03, 17.76, 2.48, NAVY, None, 0.045, 1.0)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 1.48, 6.43, 0.09, 1.68, CORAL, None, radius=0.5)
add_text(s, 1.78, 6.36, 16.4, 0.56, "贡献：把提问、引用证据、文档版本，连成可复核的闭环。", 27, LIGHT,
         font=CN_TITLE, latin=LATIN, line_spacing=1.0)
add_text(s, 1.78, 7.18, 16.35, 0.52, "本地检测不调用模型；点击「重新核验」后才生成；最后由人决定。", 22, rgb("C7D6EC"),
         font=CN_BODY, latin=LATIN, line_spacing=1.0)

# =====================================================================
# 09 · Verification UI GIF (dark)
# =====================================================================
s = slides[8]
clear_shapes(s)
set_background(s, NAVY)
header(s, "08  /  界面", "旧回答与当前证据，一屏对照", 9, dark=True)
image(s, MANUAL / "impact-walkthrough.gif", 3.60, 2.10, 12.80, None, border=True, border_color=rgb("7E9CCF"),
      alt="历史回答核验界面微动图：循环高亮原始回答、当前候选资料和重新核验按钮")
add_text(s, 3.60, 9.98, 12.80, 0.34, "循环动图：旧回答  →  当前证据  →  重新核验", 17.5, MUTED_DARK,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# =====================================================================
# 10 · Guardrails (light)
# =====================================================================
s = slides[9]
clear_shapes(s)
set_background(s, LIGHT)
header(s, "09  /  护栏", "三条护栏，不把模型当事实", 10, dark=False)
rules = ["版本一变，旧审核自动失效", "重复核验默认复用，不重复付费", "审核通过，不会自动写进知识库"]
for i, rule in enumerate(rules):
    y = 2.78 + i * 1.72
    add_text(s, M, y - 0.03, 1.15, 0.68, f"0{i + 1}", 39, BLUE, font=CN_BODY, latin=LATIN)
    add_text(s, M + 1.24, y - 0.035, 16.2, 0.64, rule, 35, NAVY, font=CN_TITLE, latin=LATIN, line_spacing=1.0)
    if i < 2:
        line(s, M, y + 0.97, 18.88, y + 0.97, rgb("C4CDE6"), 1.1)
card(s, M, 8.32, 17.76, 1.16, NAVY, None, 0.12, 1.0)
add_text(s, M, 8.34, 17.76, 1.12, "模型只给候选，最后一步由人确认。", 29, LIGHT, font=CN_BODY, latin=LATIN,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 11 · Offline experiment (light)
# =====================================================================
s = slides[10]
clear_shapes(s)
set_background(s, LIGHT)
header(s, "10  /  离线对照", "40 题：少复核，仍然不漏", 11, dark=False)
image(s, FIG / "offline-charts.png", 1.72, 2.13, 16.56, None, border=True, border_color=rgb("C4CDE6"),
      alt="40题离线对照图表：四种方法的查准率查全率、复核数与漏检数")

# =====================================================================
# 12 · Live-model validation (dark)
# =====================================================================
s = slides[11]
clear_shapes(s)
set_background(s, NAVY)
header(s, "11  /  真实验证", "8 题真实对照：高风险 4/4", 12, dark=True)
image(s, FIG / "live-tokens.png", 1.72, 2.12, 16.56, None, border=True, border_color=rgb("8AA7D8"),
      alt="8题真实模型对照图：16次调用、22,350 Token、33.72秒，高风险4/4，预计节省50.89%")
add_text(s, M, 9.64, 17.76, 0.32, "模拟变更  ·  单次运行  ·  50.89% 为按实测用量推算，不是本轮实际节省", 18,
         rgb("FFB5AE"), font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# =====================================================================
# 13 · Tests (light)
# =====================================================================
s = slides[12]
clear_shapes(s)
set_background(s, LIGHT)
header(s, "12  /  测试", "通过、跳过、边界，一起交代", 13, dark=False)
metrics = [("117", "后端测试通过", BLUE), ("1", "符号链接测试跳过", CORAL_DEEP), ("8 / 8", "课程功能通过（样本内）", BLUE)]
for i, (num, label, color) in enumerate(metrics):
    x = 1.12 + i * 6.20
    card(s, x, 2.46, 5.36, 4.66, WHITE, rgb("C6D0EB"), 0.05, 1.2)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.36, 2.86, 1.15, 0.08, color)
    add_text(s, x + 0.32, 3.12, 4.7, 1.24, num, 76, color, font=CN_TITLE, latin=LATIN_MED)
    add_text(s, x + 0.34, 4.74, 4.68, 0.45, label, 23, NAVY, font=CN_BODY, latin=LATIN)
card(s, M, 7.72, 17.76, 1.16, NAVY, None, 0.12, 1.0)
add_text(s, M, 7.74, 17.76, 1.12, "样本内 8/8 通过；类型检查、构建与 4 组前端脚本同样通过。", 25.5, LIGHT,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 14 · Limits and next steps (light)
# =====================================================================
s = slides[13]
clear_shapes(s)
set_background(s, LIGHT)
header(s, "13  /  边界与下一步", "边界清楚，下一步才有方向", 14, dark=False)
pairs = [("开发集规则", "独立重复评测"), ("8 题、单次运行", "更大样本与置信区间"), ("关键词检索", "混合检索 + 拒答校准")]
for i, (old, new) in enumerate(pairs):
    y = 2.76 + i * 1.43
    card(s, M, y, 6.22, 0.92, WHITE, rgb("C6D0EB"), 0.13, 1.2)
    add_text(s, M, y + 0.025, 6.22, 0.86, old, 27, MUTED_LIGHT, font=CN_BODY, latin=LATIN,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    right_arrow(s, 7.79, y + 0.29, 0.74, 0.36, BLUE)
    add_text(s, 9.22, y + 0.09, 9.4, 0.68, new, 35, NAVY, font=CN_TITLE, latin=LATIN, line_spacing=1.0)
card(s, M, 7.56, 17.76, 1.16, rgb("DCE5FA"), rgb("B1C2EA"), 0.12, 1.2)
add_text(s, M, 7.58, 17.76, 1.12, "不把开发集当泛化，不把推算当节省，不把样本内通过当保证。", 27, BLUE_DEEP,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# =====================================================================
# 15 · Closing — edit the template's own quote slide
# =====================================================================
s = slides[14]
closing_shape = find_text_shape(s, "Electric communication")
set_paragraphs(
    closing_shape.text_frame,
    [
        {"runs": [("让回答有据可依，", {"size": 58, "color": LIGHT, "font": CN_TITLE, "latin": LATIN})]},
        {"runs": [("让知识随知而新。", {"size": 58, "color": LIGHT, "font": CN_TITLE, "latin": LATIN})]},
    ],
    align=PP_ALIGN.CENTER,
    line_spacing=1.16,
)
add_text(s, 2.14, 7.75, 15.72, 0.6, "谢谢，欢迎提问", 29, CORAL, font=CN_TITLE, latin=LATIN, align=PP_ALIGN.CENTER)
add_text(s, 2.14, 9.90, 15.72, 0.28, "Knowledge Assistant  ·  开源社区实践课程任务三", 12.5, MUTED_DARK,
         font=CN_BODY, latin=LATIN, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------------
# Timed rehearsal notes from the single source of truth.
script = json.loads((Path(__file__).resolve().parent / "slides_notes.json").read_text(encoding="utf-8"))
cumulative = 0
for slide, item in zip(prs.slides, script["slides"]):
    cumulative += item["time_seconds"]
    slide.notes_slide.notes_text_frame.text = (
        f"目标用时 {item['time_seconds']} 秒（累计 {cumulative // 60}:{cumulative % 60:02d}）\n"
        + item["text"]
    )

prs.core_properties.title = "知而有据，随知而新 — 知识问答插件答辩（模板版）"
prs.core_properties.subject = "开源社区实践课程任务三课堂报告"
prs.core_properties.author = "季鼎凯（A 岗） · 郑宇轩（B 岗）"
prs.core_properties.last_modified_by = "季鼎凯"
prs.core_properties.keywords = "知识库问答, RAG, Agent Insight, 引用溯源, 历史回答核验"
prs.core_properties.comments = "依据所给 Blue and Pink Geometric Technology Keynote 模板重制；15 页；11:40 排练稿；备注只用于排练。"
prs.core_properties.created = datetime(2026, 12, 22, 19, 23)
prs.core_properties.modified = datetime(2026, 12, 22, 19, 30)
prs.core_properties.revision = 2
OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print("saved", OUT, "slides", len(prs.slides), "bytes", OUT.stat().st_size)
