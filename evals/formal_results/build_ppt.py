"""Build the tightened 12-minute defense deck (19 slides, minimal visual system).

Design constraints from the course rubric:
- consistent, uncluttered slides; screenshots and diagrams carry the visual weight;
- no slide is a wall of bullet points (at most a handful of short lines);
- target 11:30–12:00 delivery, prepared in the rehearsal notes;
- no use of speaker notes or paper as on-stage prompts (notes are for rehearsal only).
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
FIG = DOCS / "report-assets" / "figures"
SHOT = DOCS / "report-assets" / "screenshots"
MANUAL = DOCS / "report-assets" / "manual"
OUT = DOCS / "答辩演示.pptx"

SW, SH = 13.333, 7.5
M = 0.76
TOTAL = 19

CN = "Microsoft YaHei"
LAT = CN  # one family for Chinese, Latin and numerals across the whole deck
MONO = "Consolas"
SYM = "Segoe UI Symbol"


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


# restrained palette: ink, one blue, one teal support, warm gray
BG = rgb("FCFDFE")
NAVY = rgb("0B1220")
INK = rgb("172033")
MUTED = rgb("667085")
FAINT = rgb("98A2B3")
LINE = rgb("E4E7EC")
BLUE = rgb("155EEF")
BLUE_D = rgb("1245B5")
BLUE_SOFT = rgb("EFF4FF")
BLUE_BORDER = rgb("C7D7FE")
TEAL = rgb("0F9D8A")
TEAL_SOFT = rgb("E7F8F5")
AMBER = rgb("B54708")
AMBER_SOFT = rgb("FFF5E8")
WHITE = rgb("FFFFFF")
DARK_BLUE = rgb("162D52")
PURPLE = rgb("6941C6")
PURPLE_SOFT = rgb("F0ECFF")

prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)
BLANK = prs.slide_layouts[6]


def style_run(run, size=14, color=INK, bold=False, italic=False, font=CN, latin=LAT, spacing=None):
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


def add_text(slide, x, y, w, h, text, size=16, color=INK, bold=False, italic=False,
             font=CN, latin=LAT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
             line_spacing=1.1, space_after=0, margin=0.0, spacing=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = anchor
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_before = Pt(0)
        p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = line
        style_run(r, size=size, color=color, bold=bold, italic=italic, font=font, latin=latin, spacing=spacing)
    return box


def add_rich(slide, x, y, w, h, runs, size=25, color=INK, bold=True, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, line_spacing=1.08):
    """One line made from differently coloured runs."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    for text, kw in runs:
        r = p.add_run()
        r.text = text
        style_run(r, **{"size": size, "color": color, "bold": bold, **kw})
    return box


def shape(slide, kind, x, y, w, h, fill, line=None, line_width=1.0, radius=None):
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
    # Remove the theme style reference so PowerPoint/LibreOffice do not add
    # inherited drop shadows: this deck is flat and grid-aligned by design.
    style = s._element.find(qn("p:style"))
    if style is not None:
        s._element.remove(style)
    return s


def card(slide, x, y, w, h, fill=WHITE, line=LINE, radius=0.08, line_width=0.8):
    return shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, line, line_width, radius)


def line(slide, x1, y1, x2, y2, color=LINE, width=1.0):
    s = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    s.line.color.rgb = color
    s.line.width = Pt(width)
    style = s._element.find(qn("p:style"))
    if style is not None:
        s._element.remove(style)
    return s


def right_arrow(slide, x, y, w=0.34, h=0.27, color=FAINT):
    return shape(slide, MSO_SHAPE.RIGHT_ARROW, x, y, w, h, color)


def new_slide(bg=BG):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bg
    return s


def header(slide, kicker, title, idx):
    # small blue marker, kicker, title; one quiet rule
    shape(slide, MSO_SHAPE.RECTANGLE, M, 0.43, 0.065, 0.24, BLUE)
    add_text(slide, M + 0.15, 0.405, 10.8, 0.24, kicker, 10.5, BLUE, True, spacing=0.6)
    add_text(slide, M, 0.70, 11.9, 0.58, title, 29.5, INK, True, line_spacing=1.0)
    line(slide, M, 1.245, SW - M, 1.245, LINE, 0.7)
    # quiet footer
    line(slide, M, 7.10, SW - M, 7.10, LINE, 0.7)
    add_text(slide, M, 7.17, 8.6, 0.18, "Knowledge Assistant  ·  开源社区实践课程任务三", 8.2, FAINT)
    add_text(slide, SW - 1.78, 7.17, 1.03, 0.18, f"{idx:02d} / {TOTAL:02d}", 8.2, FAINT, align=PP_ALIGN.RIGHT)


def image(slide, path: Path, x, y, w=None, h=None, border=True, border_color=LINE, radius=0.035, alt=""):
    with Image.open(path) as im:
        iw, ih = im.size
    if w is not None and h is None:
        h = w * ih / iw
    elif h is not None and w is None:
        w = h * iw / ih
    if border:
        card(slide, x - 0.035, y - 0.035, w + 0.07, h + 0.07, WHITE, border_color, radius, 0.8)
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(w), Inches(h))
    if alt:
        pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


# =====================================================================
# 01 · Cover
# =====================================================================
s = new_slide(NAVY)
# two restrained geometric accents, no clutter
shape(s, MSO_SHAPE.OVAL, 11.25, -1.55, 3.65, 3.65, rgb("12213A"))
shape(s, MSO_SHAPE.RECTANGLE, 0, 0, 2.35, 0.055, BLUE)

shape(s, MSO_SHAPE.RECTANGLE, 0.82, 0.67, 0.06, 0.52, BLUE)
add_text(s, 0.98, 0.69, 6.2, 0.25, "开源社区实践课程  ·  任务三", 11.5, rgb("8FB0E8"), True, spacing=0.8)
add_text(s, 0.98, 1.77, 6.9, 0.86, "知而有据，", 50, WHITE, True, line_spacing=1.0)
add_rich(s, 0.98, 2.69, 6.9, 0.86,
         [("随知而", {"color": WHITE, "size": 50, "bold": True}),
          ("新", {"color": rgb("8FB4FF"), "size": 50, "bold": True}),
          ("。", {"color": WHITE, "size": 50, "bold": True})], line_spacing=1.0)
add_text(s, 0.98, 3.79, 6.55, 0.42, "面向 Agent Insight 的知识库问答插件", 19.5, rgb("C5D1E3"))
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.98, 4.44, 1.18, 0.055, BLUE, radius=0.5)
add_text(s, 0.98, 5.67, 6.8, 0.28, "季鼎凯 · A 岗后端       郑宇轩 · B 岗前端", 11.8, rgb("B8C6DA"))
add_text(s, 0.98, 6.09, 6.8, 0.24, "main@2182868   ·   2026.12.22", 9.8, rgb("6D84A2"))
# cover evidence screenshot
image(s, SHOT / "impact-detail-crop.png", 7.16, 1.50, 5.43, None, border=True,
      border_color=rgb("273957"), alt="历史回答核验详情：原始回答与当前候选资料并排")
add_text(s, 7.18, 4.99, 5.42, 0.28, "旧回答  ·  旧引用  ·  当前证据  ·  人工决定", 10.2, rgb("9BB0CD"), align=PP_ALIGN.CENTER)
notes(s, "开场：老师同学好。我们的课题是知识库问答插件。今天不只演示‘能回答’，更想讲清三个问题：它解决什么痛点，做了什么，以及我们怎样证明它有效。右边是历史回答核验的实景截图。")
# =====================================================================
# 02 · Problem
# =====================================================================
s = new_slide()
header(s, "01  /  问题", "文档问答，难在可信", 2)
problems = [
    ("01", "资料散，找得慢"),
    ("02", "模型会说，但未必有据"),
    ("03", "文档更新，旧答案不提醒"),
]
for i, (num, text) in enumerate(problems):
    y = 1.69 + i * 1.35
    add_text(s, M, y + 0.04, 0.55, 0.3, num, 13, BLUE, True, latin=LAT)
    add_text(s, M + 0.7, y - 0.02, 5.85, 0.5, text, 22.5, INK, True, line_spacing=1.0)
    if i < 2:
        line(s, M, y + 0.97, 6.55, y + 0.97, LINE, 0.8)
card(s, 7.03, 1.56, 5.54, 5.26, NAVY, NAVY, 0.055, 0.8)
add_text(s, 7.36, 2.20, 4.8, 0.66, "可信回答", 34, WHITE, True, line_spacing=1.0)
add_text(s, 7.36, 3.17, 4.8, 0.66, "持续维护", 34, rgb("78DDD1"), True, line_spacing=1.0)
shape(s, MSO_SHAPE.RECTANGLE, 7.39, 4.35, 4.62, 0.015, rgb("334760"))
add_text(s, 7.39, 4.68, 4.7, 0.34, "有据可依  ·  随知而新", 14.5, rgb("C7D3E5"))
notes(s, "为什么不是接一个通用大模型就结束？第一，资料散，找起来慢。第二，模型会流畅作答，但不一定有依据。第三，也是我们额外关注的一点：文档更新以后，旧回答不会自动提醒你。所以我们的产品目标只有两个词：可信回答、持续维护。")
# =====================================================================
# 03 · Product at a glance
# =====================================================================
s = new_slide()
header(s, "02  /  功能", "我们做了什么：四类能力，一条链路", 3)
three = [
    ("01", "资料：5 种格式，版本可追溯"),
    ("02", "回答：先检索，再给引用"),
    ("03", "更新：旧回答有风险会提醒"),
]
for i, (num, text) in enumerate(three):
    y = 1.78 + i * 0.88
    add_text(s, M, y + 0.04, 0.45, 0.3, num, 12, BLUE, True, latin=LAT)
    add_text(s, M + 0.55, y - 0.01, 4.95, 0.45, text, 18.2, INK, True, line_spacing=1.0)
add_text(s, M, 4.69, 4.86, 0.55, "本地运行  ·  可嵌网页  ·  已接入真实宿主", 11.8, MUTED)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, M, 5.29, 1.2, 0.055, BLUE, radius=0.5)
add_text(s, M, 5.63, 4.78, 0.34, "管得住资料，也回答得了问题。", 13.2, BLUE_D, True)
image(s, MANUAL / "01-files-home.png", 5.84, 1.44, 6.74, None, alt="知识库管理页真实截图：文件、版本入口和检索状态")
add_text(s, 5.85, 6.24, 6.72, 0.24, "管理页实景：上传、版本、问答对、历史核验", 9.8, MUTED, align=PP_ALIGN.CENTER)
notes(s, "从产品全貌看，它覆盖三个动作：资料进来后有版本；访客提问时先检索再给引用；文档更新后能提醒哪些旧回答有风险。右边是真实管理页。我们希望它既有工程实用性，也能让普通用户轻松上手。")
# =====================================================================
# 07 · Embedded plugin + real host
# =====================================================================
s = new_slide()
header(s, "03  /  现场演示", "在 Agent Insight 里，直接问插件", 4)
plugin_lines = [
    ("01", "任意网页，一个悬浮入口"),
    ("02", "连续对话，记得最近 3 条提问"),
    ("03", "真实宿主，感知当前业务页面"),
]
for i, (num, text) in enumerate(plugin_lines):
    y = 1.82 + i * 0.99
    add_text(s, M, y + 0.02, 0.5, 0.28, num, 12, BLUE, True, latin=LAT)
    add_text(s, M + 0.58, y - 0.03, 5.8, 0.43, text, 18.0, INK, True, line_spacing=1.0)
add_text(s, M, 4.89, 5.9, 0.29, "接入只需：embed.js  +  data-kb-id", 12.8, BLUE_D, True)
add_text(s, M, 5.38, 5.95, 0.55, "Shadow DOM 隔离  ·  重复加载只保留一个实例", 11.7, MUTED)
link_box = add_text(s, M, 5.96, 5.95, 0.30,
                    "▶ 现场打开 Agent Insight：http://127.0.0.1:3000/trace", 12.0, BLUE_D, True)
for paragraph in link_box.text_frame.paragraphs:
    for run in paragraph.runs:
        run.hyperlink.address = "http://127.0.0.1:3000/trace"
        run.font.underline = True
image(s, SHOT / "agent-insight-host.jpg", 7.02, 1.46, 5.55, None,
      alt="真实 Agent Insight 宿主中的知识助手：悬浮入口、回答与引用展开")
add_text(s, 7.03, 6.41, 5.55, 0.25, "真实宿主验收：Agent Insight bfdd201", 9.5, MUTED, align=PP_ALIGN.CENTER)
notes(s, "嵌入普通网站，只需要放一段 embed.js，并指定知识库 ID。插件会在右下角出现一个悬浮入口；支持最近三条用户问题的简单多轮。右边是真正接入 Agent Insight 之后的界面。宿主还会告诉插件当前在 trace 还是 experiments 页面，所以像‘超时了就是失败吗’这种问题，在不同页面会引用不同原文。")
# =====================================================================
# 04 · Architecture (native, large labels)
# =====================================================================
s = new_slide()
header(s, "04  /  架构", "同一后端，三种入口", 5)
# entrance column
entries = [("管理员 / CLI", 1.79), ("网页插件", 2.88), ("Agent Insight", 3.97)]
for label, y in entries:
    card(s, M, y, 2.22, 0.7, WHITE, LINE, 0.12, 0.9)
    add_text(s, M, y + 0.015, 2.22, 0.67, label, 13.2, INK, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    right_arrow(s, 3.10, y + 0.22, 0.3, 0.26, rgb("AAB8CD"))
# central backend
card(s, 3.54, 1.56, 5.62, 4.24, rgb("F3F7FF"), BLUE_BORDER, 0.055, 1.0)
add_text(s, 3.82, 1.78, 4.9, 0.3, "FastAPI 后端", 16.5, BLUE_D, True)
mods = [("文档与版本", 4.025), ("检索与回答", 5.635), ("质量核验", 7.245)]
for title, x in mods:
    card(s, x, 2.27, 1.43, 2.23, WHITE, rgb("D7E3FA"), 0.1, 0.8)
    add_text(s, x + 0.02, 3.06, 1.39, 0.64, title, 15.0, INK, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, 3.83, 4.96, 4.9, 0.27, "FastAPI  ·  本地运行  ·  密钥只在后端", 11.6, BLUE_D)
# right-hand systems
card(s, 9.55, 1.78, 3.0, 0.98, rgb("F2FAFF"), rgb("B9D9F1"), 0.12, 0.9)
add_text(s, 9.55, 1.91, 3.0, 0.28, "千问 3.7-plus（可选）", 13.6, INK, True, align=PP_ALIGN.CENTER)
add_text(s, 9.55, 2.30, 3.0, 0.22, "只在生成 / 重核验时调用", 9.8, MUTED, align=PP_ALIGN.CENTER)
card(s, 9.55, 3.06, 3.0, 2.74, rgb("F3F7FF"), BLUE_BORDER, 0.08, 0.9)
add_text(s, 9.55, 3.30, 3.0, 0.3, "SQLite 本地存储", 14.0, INK, True, align=PP_ALIGN.CENTER)
add_text(s, 9.78, 3.92, 2.55, 1.48, "原件 · 版本 · 文本块\n回答 · 快照\n核验 · 审核记录", 12.0, MUTED, align=PP_ALIGN.CENTER, line_spacing=1.42)
right_arrow(s, 9.22, 2.145, 0.28, 0.25, rgb("AAB8CD"))
right_arrow(s, 9.22, 4.305, 0.28, 0.25, rgb("AAB8CD"))
add_text(s, M, 6.14, 11.8, 0.3, "模型可以替换；资料、引用和审核都留在本地。", 12.0, MUTED, align=PP_ALIGN.CENTER)
notes(s, "架构上，三种入口共用一套 FastAPI 后端：管理员和 CLI、网页插件、真实 Agent Insight 宿主。后端做三件事：文档与版本、检索与回答、质量核验。底层 SQLite 保存原件、版本、回答、快照和审核。千问只在生成和重核验时调用，密钥只在后端，所以没配模型时，管理、检索、历史检测仍然可用。")
# =====================================================================
# 05 · Versioning
# =====================================================================
s = new_slide()
header(s, "05  /  后端·入库", "文档更新，不是覆盖", 6)
# A symmetrical two-card composition spans the same content width as the title.
card(s, M, 1.60, 4.62, 3.46, rgb("F8FAFC"), rgb("E1E7F0"), 0.055, 0.9)
add_text(s, M + 0.32, 1.89, 3.7, 0.27, "旧版 v1", 11.5, MUTED, True, spacing=0.6)
add_text(s, M + 0.27, 2.42, 3.8, 0.97, "20 条", 50, INK, True, line_spacing=1.0)
add_text(s, M + 0.32, 4.30, 3.7, 0.28, "旧原文仍可查阅", 12.7, MUTED)
# arrow and caption: centred exactly in the gap between the cards
right_arrow(s, 6.2415, 3.05, 0.85, 0.45, BLUE)
add_text(s, 5.8365, 2.50, 1.66, 0.28, "同名文件再上传", 10.8, BLUE_D, True, align=PP_ALIGN.CENTER)
# new card
card(s, 7.953, 1.60, 4.62, 3.46, rgb("EEF4FF"), BLUE_BORDER, 0.055, 1.0)
add_text(s, 8.283, 1.89, 3.7, 0.27, "当前 v2", 11.5, BLUE_D, True, spacing=0.6)
add_text(s, 8.213, 2.42, 3.8, 0.97, "50 条", 50, BLUE_D, True, line_spacing=1.0)
add_text(s, 8.283, 4.30, 3.7, 0.28, "新引用指向新版", 12.7, BLUE_D)
# format pills and bottom rule
for i, label in enumerate(["MD", "TXT", "DOCX", "XLSX", "PDF"]):
    x = 3.251 + i * 1.42
    card(s, x, 5.57, 1.15, 0.46, WHITE, rgb("D7E0ED"), 0.5, 0.8)
    add_text(s, x, 5.575, 1.15, 0.44, label, 10.2, MUTED, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 6.34, 11.82, 0.3, "自动判重  ·  内容变化才升版本  ·  旧版本一直保留", 12.8, MUTED, align=PP_ALIGN.CENTER)
notes(s, "入库不是每次都重灌全库。看这张图：旧版写着 20 条，同名文件再上传，内容变了才会出现 v2，也就是 50 条；旧版本还留着。我们支持 MD、TXT、DOCX、XLSX 和文本型 PDF。每块文本还有版本和行号，所以之后每条引用都能回到原文。")
# =====================================================================
# 06 · Grounded answer
# =====================================================================
s = new_slide()
header(s, "06  /  后端·回答", "先找证据，再回答", 7)
steps = [
    ("01", "先找 Top-5 原文"),
    ("02", "千问只依据这些原文"),
    ("03", "引用必须来自本次检索"),
]
for i, (num, text) in enumerate(steps):
    y = 1.82 + i * 1.03
    add_text(s, M, y + 0.05, 0.48, 0.28, num, 12, BLUE, True, latin=LAT)
    add_text(s, M + 0.58, y - 0.02, 6.1, 0.47, text, 21.5, INK, True, line_spacing=1.0)
    if i < 2:
        line(s, M, y + 0.78, 7.38, y + 0.78, LINE, 0.8)
card(s, M, 5.15, 6.67, 0.83, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.15, 5.17, 6.37, 0.79, "没有依据，就回答「资料不足」", 17.4, WHITE, True,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
image(s, SHOT / "local-chat-feedback.jpg", 8.653, 1.46, 3.92, None,
      alt="问答界面实拍：资料不足提示、有用/无用评价与添加备注")
add_text(s, 8.653, 6.04, 3.92, 0.25, "实拍：资料不足与反馈入口", 9.5, MUTED, align=PP_ALIGN.CENTER)
notes(s, "回答是怎么来的？第一步，从知识库找最相关的 Top-5 原文。第二步，把这几段原文交给 qwen3.7-plus，要求只依据它们作答。第三步，回答里的引用编号必须来自这次检索，校验通过才流式返回。找不到依据或者资料不够，就明确回答资料不足，而不是编。")
# =====================================================================
# 07 · Retrieval scoring detail
# =====================================================================
s = new_slide()
header(s, "07  /  后端·检索", "先把证据找对：双路 BM25 + 场景消歧", 8)
card(s, M, 1.55, 7.05, 4.60, WHITE, LINE, 0.055, 0.9)
add_text(s, M + 0.28, 1.80, 6.4, 0.30, "两路独立打分，不调用向量模型", 16.8, BLUE_D, True)
routes = [
    ("01", "中文二元组通道", "相邻两字 + 英文词，捕捉精确术语和数字"),
    ("02", "jieba 搜索词通道", "搜索词 + 英文词，保留更完整的语义单位"),
]
for i, (num, name, desc) in enumerate(routes):
    y = 2.25 + i * 0.91
    card(s, M + 0.26, y, 6.52, 0.73, BLUE_SOFT if i == 0 else TEAL_SOFT,
         BLUE_BORDER if i == 0 else rgb("B7E8E0"), 0.12, 0.8)
    add_text(s, M + 0.48, y + 0.13, 0.48, 0.30, num, 13, BLUE_D if i == 0 else TEAL, True, latin=LAT)
    add_text(s, M + 1.04, y + 0.085, 5.45, 0.30, name, 14.6, INK, True)
    add_text(s, M + 1.04, y + 0.39, 5.45, 0.24, desc, 10.9, MUTED)
card(s, M + 0.26, 4.18, 6.52, 1.10, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.48, 4.30, 6.05, 0.32, "score = BM25(二元组) + BM25(jieba)", 16.0, WHITE, True)
add_text(s, M + 0.48, 4.77, 6.05, 0.28, "k1 = 1.2  ·  b = 0.75  ·  文档主标题命中 ×2.0", 11.4, rgb("A9C6FF"), True)
add_text(s, M + 0.06, 5.70, 6.86, 0.28, "Top-5 截断，按分数 / 路径 / 块号稳定排序；原文与行号原样保留", 10.3, MUTED)

RX = 8.05
card(s, RX, 1.55, 4.54, 4.60, BLUE_SOFT, BLUE_BORDER, 0.055, 0.9)
add_text(s, RX + 0.28, 1.80, 4.0, 0.30, "页面上下文，先判“超时”指什么", 15.8, BLUE_D, True)
topic_rows = [
    ("Trace 页", "优先 view-traces.md", WHITE),
    ("实验页", "优先 experiments.md", WHITE),
    ("短问句未说明场景", "先澄清：Trace 还是实验？", AMBER_SOFT),
]
for i, (label, desc, fill) in enumerate(topic_rows):
    y = 2.30 + i * 0.73
    card(s, RX + 0.24, y, 4.05, 0.58, fill, rgb("D7E3FA") if i < 2 else rgb("F0D9BD"), 0.12, 0.8)
    add_text(s, RX + 0.42, y + 0.065, 1.74, 0.24, label, 11.8, INK, True)
    add_text(s, RX + 0.42, y + 0.30, 3.66, 0.21, desc, 10.0, MUTED)
add_text(s, RX + 0.28, 4.92, 4.02, 0.86,
         "超时可能是 Trace 状态，也可能是实验执行上限；先定场景，其他文档仍保留为回退。",
         11.3, MUTED, line_spacing=1.25)
add_text(s, M, 6.31, 11.83, 0.30,
         "检索分只用于排序，不是答案置信度；生成之后还要过引用校验。",
         11.8, MUTED, align=PP_ALIGN.CENTER)
# =====================================================================
# 13 · Consistency, concurrency and reuse
# =====================================================================
s = new_slide()
header(s, "08  /  后端·一致性", "版本一变，怎么避免拿旧结论放行？", 9)
mech_cols = [
    (M, "01  版本指纹", BLUE, [
        "revision = SHA-256（分块策略版本 + 每篇 active 文档的 id / path / version / sha256）",
        "任一文档更新 → revision 改变",
        "旧审核 is_current=false → 自动标 stale，必须重新核验",
    ]),
    (4.72, "02  并发与幂等", BLUE_D, [
        "答案/审核写库：BEGIN IMMEDIATE 事务",
        "写前再校验 revision；期间被改 → 409，要求重试",
        "同一 review 重复相同决定 → 返回原结果；改决定 → 冲突",
    ]),
    (8.68, "03  缓存与复用", TEAL, [
        "影响汇总缓存键：revision + answer_count + scan_version",
        "批量核验 reuse_current=true，按请求串行处理 1–20 条",
        "当前 pending / approved → reused；rejected → 才重新生成",
    ]),
]
for x, head, accent, bullets in mech_cols:
    card(s, x, 1.55, 3.82, 4.05, WHITE, LINE, 0.055, 0.9)
    add_text(s, x + 0.25, 1.79, 3.28, 0.36, head, 16.6, accent, True)
    line(s, x + 0.25, 2.26, x + 3.55, 2.26, LINE, 0.7)
    add_text(s, x + 0.25, 2.48, 3.30, 2.92, "\n\n".join("•  " + item for item in bullets),
             12.4, INK, line_spacing=1.28, space_after=3)
card(s, M, 5.83, 11.83, 0.62, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.18, 5.84, 11.47, 0.60,
         "同一 revision 下，重复请求不再调用模型；版本一变，旧审核自动失效。",
         15.4, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 6.60, 11.83, 0.25,
         "宁可返回 409 让调用方重试，也不让过期结论被当成当前答案。",
         10.6, MUTED, align=PP_ALIGN.CENTER)
# =====================================================================
# frontend
# =====================================================================
s = new_slide()
header(s, "09  /  前端·实现", "前端不是壳：把风险清单变成可审核动作", 10)
add_text(s, M, 1.30, 11.83, 0.22, "要解决的问题：后端只给状态与数据，管理员怎样看清证据、知道何时能点、失败后怎么恢复？", 10.4, BLUE_D, True)
fe_cols = [
    (M, "01  证据对照", BLUE, BLUE_SOFT, ["旧回答 / 当前候选资料并排；核验后切换为新旧双栏", "每条引用带 path · version · line；变更行就地标出", "旧回答、旧引用和审核历史只读保留，不被覆盖"]),
    (4.73, "02  状态驱动按钮", TEAL, TEAL_SOFT, ["not_reviewed → pending → approved / rejected", "is_current=false → stale：只读，必须重新核验", "busy 锁防重复提交；只有 pending 出现通过 / 驳回"]),
    (8.70, "03  并发与恢复", AMBER, AMBER_SOFT, ["AbortController 取消旧请求，过期响应不写状态", "409 / 404 重读历史并刷新；丢失响应也先对账", "批量逐项返回 generated / reused / failed，只重试失败项"]),
]
for x, head, accent, tint, bullets in fe_cols:
    card(s, x, 1.62, 3.80, 3.78, WHITE, LINE, 0.055, 0.9)
    add_text(s, x + 0.24, 1.84, 3.34, 0.34, head, 15.8, accent, True)
    line(s, x + 0.24, 2.27, x + 3.56, 2.27, LINE, 0.7)
    add_text(s, x + 0.24, 2.47, 3.34, 2.72, "\n\n".join("•  " + item for item in bullets), 12.1, INK, line_spacing=1.27, space_after=3)
card(s, M, 5.61, 11.83, 0.61, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.16, 5.62, 11.51, 0.59, "审核通过只保存人的决定与备注，不自动写入知识库；要补录问答对，仍需管理员确认。", 14.5, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 6.45, 11.83, 0.24, "对应实现：impact-panel.tsx · impact-detail.tsx · impact-batch.tsx · impact-api.ts", 9.4, MUTED, align=PP_ALIGN.CENTER)
# =====================================================================
# dataset
# =====================================================================
s = new_slide()
header(s, "10  /  实验设计", "实验数据怎么构造：H1 开发 → H2 冻结留出", 11)
add_text(s, M, 1.31, 11.83, 0.22, "要解决的问题：风险筛选是不是只在自己的开发题上有效？数据、标签、判分必须能复核。", 10.5, BLUE_D, True)
card(s, M, 1.62, 5.77, 3.80, BLUE_SOFT, BLUE_BORDER, 0.055, 0.9)
add_text(s, M + 0.28, 1.82, 5.2, 0.30, "H1 · 开发集：允许发现错误、迭代规则", 15.4, BLUE_D, True)
add_text(s, M + 0.28, 2.29, 5.2, 0.45, "50 题 × 3 场景 = 150 对", 23.5, BLUE_D, True)
add_text(s, M + 0.28, 2.86, 5.25, 2.2, "•  42 有答案 / 8 无答案；四篇公开文档\n•  R1 数值规则；R2 权限语义；R3 删档 + 新增证据\n•  先跑出 12 个误报，再改规则：93.94% 是\n    同集回测，只能用于错误分析", 11.8, INK, line_spacing=1.28, space_after=2)
RX = 6.84
card(s, RX, 1.62, 5.75, 3.80, TEAL_SOFT, rgb("B7E8E0"), 0.055, 0.95)
add_text(s, RX + 0.28, 1.82, 5.2, 0.30, "H2 · 独立留出：先冻结，再跑一次", 15.4, TEAL, True)
add_text(s, RX + 0.28, 2.29, 5.2, 0.45, "100 新题 × 4 新场景 = 400 对", 22.0, TEAL, True)
add_text(s, RX + 0.28, 2.88, 5.18, 2.2, "•  80 有答案 / 20 无答案；每篇 25 题：\n    4 簇 × 5 题 + 5 道无答案\n•  R4–R7 各 20 个真阳性；数据先提交哈希\n•  冻结规则后才开跑：Precision 98.77%，Recall 100%", 11.8, INK, line_spacing=1.28, space_after=2)
card(s, M, 5.63, 11.83, 0.61, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.16, 5.64, 11.51, 0.59, "标注口径：受影响 = 修订后正确回答必须改变，不是检索分变了。计分：高风险 TP / FP / FN + Wilson + 题簇 bootstrap。", 12.2, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 6.44, 11.83, 0.24, "四篇文档：view-traces.md · experiments.md · datasets.md · model-registry.md；所有答案以原文为金标准。", 9.5, MUTED, align=PP_ALIGN.CENTER)
# =====================================================================
# 12 · H1 development result (native editable shapes)
# =====================================================================
s = new_slide()
header(s, "11  /  实验·H1 开发集", "H1：150 组先暴露误报，再同集降噪", 12)
add_text(s, M, 1.30, 11.83, 0.22,
         "H1 开发集：50 题 × 3 个修订 = 150 对 · 200 次有效调用（50 基线 + 150 新版）· 规则在看完同批误报后迭代",
         10.4, BLUE_D, True)
card(s, M, 1.66, 5.35, 2.56, AMBER_SOFT, rgb("F0D4B7"), 0.055, 0.9)
add_text(s, M + 0.26, 1.84, 4.8, 0.28, "v1 初版：宁可多报", 14.2, AMBER, True)
add_text(s, M + 0.26, 2.19, 4.9, 0.55, "43 个高风险", 30.0, AMBER, True)
add_text(s, M + 0.27, 2.80, 4.9, 0.25, "TP 31  ·  FP 12  ·  FN 0", 12.8, INK, True)
add_text(s, M + 0.27, 3.19, 4.9, 0.27, "Precision 72.09%   ·   F1 83.78%", 15.7, AMBER, True)
add_text(s, M + 0.27, 3.72, 4.9, 0.23, "召回 31/31 = 100%", 11.0, MUTED)
RX = 7.24
card(s, RX, 1.66, 5.35, 2.56, TEAL_SOFT, rgb("B7E8E0"), 0.055, 0.95)
add_text(s, RX + 0.26, 1.84, 4.8, 0.28, "v2 降噪后：同集重分类", 14.2, TEAL, True)
add_text(s, RX + 0.26, 2.19, 4.9, 0.55, "33 个高风险", 30.0, TEAL, True)
add_text(s, RX + 0.27, 2.80, 4.9, 0.25, "TP 31  ·  FP 2  ·  FN 0", 12.8, INK, True)
add_text(s, RX + 0.27, 3.19, 4.9, 0.27, "Precision 93.94%   ·   F1 96.88%", 15.7, TEAL, True)
add_text(s, RX + 0.27, 3.72, 4.9, 0.23, "召回 31/31 = 100%", 11.0, MUTED)
right_arrow(s, 6.37, 2.77, 0.62, 0.34, rgb("AAB8CD"))
card(s, M, 4.40, 11.83, 0.80, WHITE, LINE, 0.055, 0.9)
add_text(s, M + 0.24, 4.51, 1.85, 0.28, "v2 改了什么", 13.5, BLUE_D, True)
add_text(s, M + 2.22, 4.50, 9.28, 0.55,
         "new_evidence 只认“新文档”或“≥2 个旧快照没有的问句实词”；纯排序漂移降 medium；citation_changed / document_removed 仍 high。",
         11.8, INK, anchor=MSO_ANCHOR.MIDDLE)
card(s, M, 5.39, 11.83, 0.61, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.16, 5.40, 11.51, 0.59,
         "新版全量 235,978 Token；高风险新版 73,128→56,814，预计省 75.92%（实际仍全量生成，是推算）。",
         13.4, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 6.24, 11.83, 0.26,
         "注意：H1 是看过同批 12 个误报后改规则、再在同一批数据上重分类；它只说明错误分析有效，不是独立留出验证。",
         10.7, AMBER, align=PP_ALIGN.CENTER)
# =====================================================================
# 16 · H2 independent holdout result
# =====================================================================
s = new_slide()
header(s, "12  /  实验·H2 留出", "冻结规则后再跑：400 组，只错报 1 个", 13)
add_text(s, M, 1.52, 11.83, 0.26,
         "H2：100 道新题（80 有答案 / 20 无答案）× 4 个全新场景 R4–R7 = 400 对 · 规则冻结后才开跑",
         11.1, MUTED, align=PP_ALIGN.CENTER)
h2_tiles = [
    ("98.77%", "查准率（TP 80 / 高风险 81）", TEAL, TEAL_SOFT),
    ("100%", "召回（80 / 80）", BLUE, BLUE_SOFT),
    ("99.38%", "F1", PURPLE, PURPLE_SOFT),
    ("500", "有效调用（100 基线 + 400 新版）", AMBER, AMBER_SOFT),
]
for i, (big, small, color, fill) in enumerate(h2_tiles):
    x = M + i * 3.0
    card(s, x, 1.94, 2.84, 0.96, fill, WHITE, 0.12, 0.8)
    add_text(s, x + 0.20, 2.03, 2.50, 0.43, big, 25.5, color, True, latin=LAT)
    add_text(s, x + 0.21, 2.55, 2.51, 0.21, small, 8.9, MUTED)
card(s, M, 3.15, 6.35, 2.38, WHITE, LINE, 0.055, 0.9)
add_text(s, M + 0.25, 3.32, 5.8, 0.28, "逐场景：高风险 / TP / FP / 查准率", 13.8, BLUE_D, True)
h2_rows = [("R4", "20", "20", "0", "100%"), ("R5", "21", "20", "1", "95.24%"),
           ("R6", "20", "20", "0", "100%"), ("R7", "20", "20", "0", "100%"),
           ("合计", "81", "80", "1", "98.77%")]
for i, (sid, flagged, tp, fp, prec) in enumerate(h2_rows):
    y = 3.74 + i * 0.33
    strong = sid == "合计"
    color = BLUE_D if strong else INK
    if strong:
        line(s, M + 0.25, y - 0.035, M + 6.05, y - 0.035, LINE, 0.6)
    add_text(s, M + 0.28, y, 0.65, 0.25, sid, 10.1, color, strong)
    add_text(s, M + 1.05, y, 0.62, 0.25, flagged, 10.1, color, strong, latin=LAT)
    add_text(s, M + 1.95, y, 0.55, 0.25, tp, 10.1, color, strong, latin=LAT)
    add_text(s, M + 2.80, y, 0.55, 0.25, fp, 10.1, color, strong, latin=LAT)
    add_text(s, M + 3.62, y, 1.75, 0.25, prec, 10.1, color, strong, latin=LAT)
add_text(s, M + 0.28, 5.41, 5.9, 0.21, "列顺序：场景 · 高风险 · TP · FP · 查准率", 8.1, FAINT)
RX = 7.42
card(s, RX, 3.15, 5.17, 2.38, AMBER_SOFT, rgb("F2D6B5"), 0.055, 0.95)
add_text(s, RX + 0.24, 3.32, 4.7, 0.28, "独立，但仍有清晰边界", 13.8, AMBER, True)
h2_notes = [
    "规则冻结后才开跑：数据调用前提交，跑后未调阈值/删样本",
    "80 个真阳性全是 citation_changed；未测删档/新证据正例",
    "唯一 FP：旧新都拒答，“上下文窗口”新词触发 new_evidence",
    "质量：基线 80/80 答对；但 H2-D25 在 R5–R7 错答“可以订阅”",
]
for i, item in enumerate(h2_notes):
    add_text(s, RX + 0.24, 3.72 + i * 0.41, 4.72, 0.38, "•  " + item, 10.3, INK, line_spacing=1.02)
card(s, M, 5.72, 11.83, 0.61, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.16, 5.725, 11.51, 0.60,
         "配对 Wilson 95%：查准率 93.33–99.78% · 召回下界 95.42%｜题簇 bootstrap：查准率 96.05–100%",
         12.7, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 6.46, 11.83, 0.27,
         "同一模型单轮、作者标注；另有 5 次 HTTP 502 无效生成，重试后成功。H1 的 93.94% 仍只作同集错误分析。",
         9.4, MUTED, align=PP_ALIGN.CENTER)
notes(s, "placeholder H2 result slide notes are overridden by slides_notes.json")
# =====================================================================
# 13 · Tests
# =====================================================================
s = new_slide()
header(s, "13  /  工程验证", "能跑通，也要能复现：回归与边界", 14)
metrics = [
    ("119", "后端测试通过", BLUE),
    ("1", "符号链接测试跳过", MUTED),
    ("8 / 8", "课程功能通过（样本内）", BLUE),
]
for i, (num, label, color) in enumerate(metrics):
    x = 0.92 + i * 3.94
    shape(s, MSO_SHAPE.RECTANGLE, x, 1.74, 0.64, 0.06, color)
    add_text(s, x, 2.15, 3.38, 1.08, num, 58, color, True, line_spacing=1.0, latin=LAT)
    add_text(s, x, 3.33, 3.35, 0.31, label, 14.2, INK, True)
for x in (4.70, 8.64):
    line(s, x, 1.86, x, 3.69, LINE, 1.0)
card(s, M, 4.94, 11.83, 0.88, NAVY, NAVY, 0.12, 0.8)
add_text(s, M, 4.96, 11.83, 0.84, "样本内 8/8 通过；类型检查、构建与 4 组前端脚本同样通过。", 16.4, WHITE, True,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "正式测试里三个数字最值得说：后端 119 项通过、0 失败；有 1 项因为当前 Windows 账户不支持符号链接跳过，我们老实写出来，不算通过；八项课程功能在验收样本内通过。类型检查、生产构建和四组前端脚本同样通过。真实宿主、真实模型、人工审核，我们都有可追溯证据；也不把样本内通过说成对所有语料都保证。")
# =====================================================================
# 08 · Innovation workflow
# =====================================================================
s = new_slide()
header(s, "14  /  创新·是什么", "旧回答，也会过时", 15)
labels = ["留快照", "查变化", "排风险", "重核验", "人审核"]
centers = [1.92 + i * 2.36 for i in range(5)]
for i, (cx, label) in enumerate(zip(centers, labels)):
    circle = shape(s, MSO_SHAPE.OVAL, cx - 0.36, 2.40, 0.72, 0.72, NAVY if i == 4 else BLUE, None)
    add_text(s, cx - 0.36, 2.40, 0.72, 0.72, str(i + 1), 16, WHITE, True,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, latin=LAT)
    add_text(s, cx - 1.0, 3.33, 2.0, 0.4, label, 20.5, INK, True, align=PP_ALIGN.CENTER)
    if i < 4:
        right_arrow(s, cx + 0.99, 2.63, 0.38, 0.26, rgb("AAB8CD"))
card(s, M, 4.11, 11.83, 1.65, rgb("F5F8FE"), BLUE_BORDER, 0.055, 0.8)
add_text(s, M + 0.26, 4.37, 11.32, 0.34, "贡献：把提问、引用证据、文档版本，连成可复核的闭环。", 17.3, BLUE_D, True)
add_text(s, M + 0.26, 4.91, 11.32, 0.5,
         "本地检测不调用模型；点击「重新核验」后才生成，最后由人决定是否采纳。", 13.4, MUTED)
notes(s, "这是我们最有特色的创新：旧回答也会过时。每次回答留下问题和检索快照。文档更新后，先本地比较旧引用、当前正文和重新检索的候选，得到有原因、有风险等级的清单。这一步不调用模型。管理员选中后才点击重新核验，生成候选，再由人审核。我们把提问、证据、文档版本连成了一个可复核的闭环。")
# =====================================================================
# impact
# =====================================================================
s = new_slide()
header(s, "15  /  创新·v1 → v2", "v1 为什么噪？v2 把高风险收紧为实质新证据", 16)
card(s, M, 1.38, 11.83, 0.66, AMBER_SOFT, rgb("F0D4B7"), 0.12, 0.85)
add_text(s, M + 0.22, 1.39, 11.38, 0.64, "v1 的问题：H1 开发集召回 100%，却把 43 个候选标成高风险、其中 12 个误报，查准率只有 72.09%。", 14.0, AMBER, True, anchor=MSO_ANCHOR.MIDDLE)
algo_cols = [
    (M, "A  先查引用", BLUE, BLUE_SOFT, ["原文一致就跳过；找不到？同章节全文再查子串，允许分块边界漂移", "还找不到：citation_changed；文档消失：document_removed"]),
    (4.73, "B  再分新证据 / 重排", TEAL, TEAL_SOFT, ["新文档，或同一新候选命中 ≥2 个旧快照没有的问句实词 → new_evidence", "只是旧文本换了排名 → 仅 retrieval_changed，留在常规复核"]),
    (8.70, "C  最后定优先级", BLUE_D, BLUE_SOFT, ["high：citation_changed / document_removed / 实质 new_evidence / topic_changed", "medium：纯排序变动；none：无变化；unknown：旧快照缺失"]),
]
for x, head, accent, tint, bullets in algo_cols:
    card(s, x, 2.24, 3.80, 2.65, WHITE, LINE, 0.055, 0.9)
    shape(s, MSO_SHAPE.RECTANGLE, x + 0.24, 2.47, 0.075, 0.30, accent)
    add_text(s, x + 0.40, 2.42, 3.1, 0.34, head, 15.8, accent, True)
    add_text(s, x + 0.24, 2.96, 3.34, 1.80, "\n\n".join("•  " + item for item in bullets), 11.6, INK, line_spacing=1.23, space_after=2)
card(s, M, 5.08, 11.83, 0.63, NAVY, NAVY, 0.12, 0.8)
add_text(s, M + 0.16, 5.09, 11.51, 0.61, "v2 的结果：H1 同集回测 72.09%→93.94%（FP 12→2）；H2 冻结留出 80/80 命中、FP 1、Precision 98.77%。", 14.4, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, M, 5.93, 11.83, 0.26, "v2 = substantive-new-evidence-v2：规则在 H1 上迭代，冻结后才跑 H2；H2 未调参。突破是降噪且保召回，不是把 API 换强。", 11.0, MUTED, align=PP_ALIGN.CENTER)
add_text(s, M, 6.30, 11.83, 0.26, "80 个 H2 真阳性全部由 citation_changed 触发；新增证据/删档仍只是 H1 内的证据，未做外部复现。", 10.2, AMBER, align=PP_ALIGN.CENTER)
# =====================================================================
# 09 · Product evidence screenshot
# =====================================================================
s = new_slide()
header(s, "16  /  创新·落地", "v2 落到界面：旧回答与当前证据一屏对照", 17)
image(s, MANUAL / "impact-walkthrough.gif", 2.0665, 1.39, 9.20, None,
      alt="历史回答核验界面微动图：循环高亮原始回答、当前候选资料和重新核验按钮")
notes(s, "这是一个会循环高亮的界面动图，依次标出旧回答、当前候选资料和重新核验按钮。左边是原来的回答和引用，能看到引用的是 v1；右边是当前重新检索到的候选资料，来自 v2。中间明确提醒重新核验可能产生费用。看清楚证据后，管理员点重新核验，才会生成候选新回答；之前保留的旧回答不会被悄悄覆盖。")
# =====================================================================
# 14 · Boundary + next step
# =====================================================================
s = new_slide()
header(s, "17  /  边界与下一步", "边界清楚，下一步才有方向", 18)
pairs = [
    ("H2 只测直接引用", "补删档 / 新证据压力留出"),
    ("单人标注 · 单模型单轮", "双人盲标 + 第二模型 + 重复运行"),
    ("关键词检索 · 拒答短板", "混合检索 + 拒答校准"),
]
for i, (old, new) in enumerate(pairs):
    y = 1.72 + i * 0.91
    card(s, M, y, 4.10, 0.62, rgb("F3F5F8"), rgb("E4E8EF"), 0.14, 0.8)
    add_text(s, M, y + 0.015, 4.10, 0.58, old, 15.6, MUTED, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    right_arrow(s, 5.08, y + 0.2, 0.48, 0.24, BLUE)
    add_text(s, 5.78, y + 0.06, 6.8, 0.48, new, 22.3, INK, True, line_spacing=1.0)
    if i < 2:
        line(s, M, y + 0.80, SW - M, y + 0.80, LINE, 0.7)
card(s, M, 5.03, 11.83, 0.84, BLUE_SOFT, BLUE_BORDER, 0.12, 0.8)
add_text(s, M, 5.04, 11.83, 0.82, "H2 支持的是直接引用改写的泛化；不把 98.77% 写成万能保证。", 16.0, BLUE_D, True,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
notes(s, "我们也很清楚边界：规则仍在原四十题开发集上设计，扩展验证只有单模型、单轮；刚说的查准率提升，是同一一百五十组上做完错误分析后的重分类，还不是独立留出验证。下一步要做第二模型、重复运行和外部复核。还有一例删档后错误重答：提示词和引用格式校验已加严，但本轮未重新跑模型，不能记为已纠正。其他方向是混合检索、拒答校准和工程加固。")
# =====================================================================
# 15 · Closing
# =====================================================================
s = new_slide(NAVY)
shape(s, MSO_SHAPE.OVAL, 10.55, -1.80, 5.2, 5.2, rgb("12213A"))
shape(s, MSO_SHAPE.RECTANGLE, 0.84, 0.67, 0.06, 0.52, TEAL)
add_text(s, 1.04, 0.69, 6.2, 0.25, "19  /  结语", 10.5, rgb("7FE1D5"), True, spacing=0.8)
add_text(s, 0.84, 1.64, 11.4, 0.88, "让回答有据可依，", 38, WHITE, True, line_spacing=1.0)
add_rich(s, 0.84, 2.55, 11.4, 0.88,
         [("让知识随知而", {"color": WHITE, "size": 38, "bold": True}),
          ("新", {"color": rgb("86B3FF"), "size": 38, "bold": True}),
          ("。", {"color": WHITE, "size": 38, "bold": True})], line_spacing=1.0)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.88, 3.97, 1.16, 0.055, BLUE, radius=0.5)
add_text(s, 0.86, 4.57, 7.8, 0.52, "谢谢，欢迎提问", 24, rgb("78DDD1"), True)
add_text(s, 0.87, 6.74, 9.5, 0.25, "Knowledge Assistant  ·  开源社区实践课程任务三  ·  main@2182868", 9.0, rgb("6C84A3"))
notes(s, "最后收束成一句：让回答有据可依，让知识随知而新。我们做了一个在验收样本内跑通、能接入真实宿主的问答插件，也做了文档更新后的历史回答核验闭环。我们对结果和边界都如实交代。谢谢大家，欢迎提问。")
# ---------------------------------------------------------------------
# Replace the short in-code prompts with the rehearsed 11:40 script.
# Notes are for rehearsal only; the on-stage delivery should not open presenter view.
script = json.loads((Path(__file__).resolve().parent / "slides_notes.json").read_text(encoding="utf-8"))
cumulative = 0
for slide, item in zip(prs.slides, script["slides"]):
    cumulative += item["time_seconds"]
    notes(
        slide,
        f"目标用时 {item['time_seconds']} 秒（累计 {cumulative // 60}:{cumulative % 60:02d}）\n"
        + item["text"],
    )

prs.core_properties.title = "知而有据，随知而新 — 知识问答插件答辩（12 分钟简洁版）"
prs.core_properties.subject = "开源社区实践课程任务三课堂报告"
prs.core_properties.author = "季鼎凯（A 岗） · 郑宇轩（B 岗）"
prs.core_properties.keywords = "知识库问答, RAG, Agent Insight, 引用溯源, 历史回答核验"
prs.core_properties.comments = "Rebuilt to meet the course rubric: <=7 short lines per slide, large screenshots, 11:30-12:00 script, rehearsal notes only."

# One deliberate typographic scale for the whole deck. Earlier slides accumulated
# many near-duplicate sizes (67 values); snapping each run to the nearest role
# keeps titles/body/labels/footnotes visually consistent without changing layout.
def normalize_typography() -> None:
    for slide in prs.slides:
        for shape in slide.shapes:
            if not getattr(shape, "has_text_frame", False):
                continue
            for paragraph in shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    if run.font.size is None:
                        continue
                    size = run.font.size.pt
                    if size < 9.2:
                        target = 8.5
                    elif size < 10.6:
                        target = 10
                    elif size < 11.8:
                        target = 11
                    elif size < 13.2:
                        target = 12
                    elif size < 14.8:
                        target = 14
                    elif size < 17.0:
                        target = 16
                    elif size < 20.5:
                        target = 19
                    elif size < 26.0:
                        target = 22
                    elif size < 32.0:
                        target = 28
                    elif size < 44.0:
                        target = 36
                    elif size < 54.0:
                        target = 50
                    else:
                        target = 58
                    run.font.size = Pt(target)


normalize_typography()
OUT.parent.mkdir(parents=True, exist_ok=True)
prs.save(OUT)
print("saved", OUT, "slides", len(prs.slides))
