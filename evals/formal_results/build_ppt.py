"""Build the 16:9 defense deck with editable shapes, charts and speaker notes."""
from __future__ import annotations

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
OUT = DOCS / "答辩演示.pptx"

SW, SH = 13.333, 7.5
M = 0.7
CN = "Microsoft YaHei"
LAT = "Segoe UI"
MONO = "Consolas"
SYM = "Segoe UI Symbol"


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


NAVY = rgb("10233F")
DEEP = rgb("0C1B30")
INK = rgb("1B2B45")
MUTED = rgb("62748C")
BLUE = rgb("2F6BFF")
BLUE_D = rgb("1E4ED8")
TEAL = rgb("12A896")
TEAL_D = rgb("0B7C70")
AMBER = rgb("E99A2D")
AMBER_D = rgb("9A5D0F")
ROSE = rgb("E15668")
ROSE_D = rgb("A62E40")
PURPLE = rgb("7C5CE5")
WHITE = rgb("FFFFFF")
PALE = rgb("F5F8FD")
BORDER = rgb("DCE6F3")
PALE_BLUE = rgb("EAF1FF")
PALE_TEAL = rgb("E7F7F4")
PALE_AMBER = rgb("FFF3E2")
PALE_ROSE = rgb("FDECEF")
PALE_PURPLE = rgb("F0ECFF")
DARK_CARD = rgb("142C4A")
DARK_BORDER = rgb("2B4B6D")


prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)
BLANK = prs.slide_layouts[6]
TOTAL_MAIN = 15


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


def add_text(slide, x, y, w, h, text, size=14, color=INK, bold=False, italic=False,
             font=CN, latin=LAT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
             line_spacing=1.12, space_after=0, margin=0.0, spacing=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = anchor
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_before = Pt(0)
        p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = line
        style_run(r, size=size, color=color, bold=bold, italic=italic, font=font, latin=latin, spacing=spacing)
    return box


def add_rich(slide, x, y, w, h, paragraphs, anchor=MSO_ANCHOR.TOP, margin=0.0):
    """paragraphs: list of {runs:[(text, kwargs)], align, line_spacing, space_before, space_after}."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0)
    tf.vertical_anchor = anchor
    for i, spec in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = spec.get("align", PP_ALIGN.LEFT)
        p.line_spacing = spec.get("line_spacing", 1.12)
        p.space_before = Pt(spec.get("space_before", 0))
        p.space_after = Pt(spec.get("space_after", 0))
        for text, kw in spec["runs"]:
            r = p.add_run()
            r.text = text
            style_run(r, **kw)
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
    return s


def card(slide, x, y, w, h, fill=WHITE, line=BORDER, radius=0.06, line_width=1.0):
    return shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, line, line_width, radius)


def pill(slide, x, y, w, h, text, fill, color, size=10, bold=True, line=None):
    shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill, line, 1.0, 0.5)
    add_text(slide, x, y + 0.005, w, h, text, size, color, bold, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def circle(slide, x, y, d, fill, text=None, color=WHITE, size=14, bold=True, line=None):
    shape(slide, MSO_SHAPE.OVAL, x, y, d, d, fill, line, 1.2)
    if text is not None:
        add_text(slide, x, y, d, d, text, size, color, bold, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def header(slide, kicker, title, accent=BLUE, idx=None, backup=False, total=TOTAL_MAIN):
    if idx is not None:
        # subtle background ornament
        shape(slide, MSO_SHAPE.OVAL, 11.9, -1.55, 3.0, 3.0, rgb("EEF3FB"))
        shape(slide, MSO_SHAPE.OVAL, 11.35, 0.18, 0.16, 0.16, accent)
    add_text(slide, M, 0.36, 10.5, 0.28, kicker, 10, accent, True, spacing=1.0)
    add_text(slide, M, 0.67, 11.95, 0.56, title, 25.5, NAVY, True, line_spacing=1.0)
    shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, M, 1.28, 0.92, 0.052, accent, radius=0.5)
    if idx is not None:
        footer(slide, idx, backup, total)


def footer(slide, idx, backup=False, total=TOTAL_MAIN):
    shape(slide, MSO_SHAPE.RECTANGLE, M, 7.13, 11.93, 0.012, rgb("D4E0EF"))
    add_text(slide, M, 7.18, 9.0, 0.2,
             "Knowledge Assistant  ·  开源社区实践课程任务三" + ("  ·  备份材料" if backup else ""),
             8.2, MUTED)
    add_text(slide, 11.25, 7.18, 1.38, 0.2, f"{idx:02d} / {total:02d}", 8.2, MUTED, align=PP_ALIGN.RIGHT)


def add_bullets(slide, x, y, w, h, items, size=12.5, color=INK, bullet_color=BLUE, line_spacing=1.25,
                space_after=7, head_color=None, bullet="•"):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = line_spacing
        p.space_before = Pt(0)
        p.space_after = Pt(space_after)
        p.alignment = PP_ALIGN.LEFT
        if isinstance(item, tuple):
            head, body = item
            r = p.add_run(); r.text = bullet + "  "; style_run(r, size=size, color=bullet_color, bold=True)
            if head:
                r = p.add_run(); r.text = head
                style_run(r, size=size, color=head_color or color, bold=True)
            r = p.add_run(); r.text = body
            style_run(r, size=size, color=color, bold=False)
        else:
            r = p.add_run(); r.text = bullet + "  "; style_run(r, size=size, color=bullet_color, bold=True)
            r = p.add_run(); r.text = item; style_run(r, size=size, color=color)
    return box


def image(slide, relative_path: Path, x, y, w=None, h=None, border=True, alt=""):
    with Image.open(relative_path) as im:
        iw, ih = im.size
    if w is not None and h is None:
        h = w * ih / iw
    elif h is not None and w is None:
        w = h * iw / ih
    if border:
        card(slide, x - 0.055, y - 0.055, w + 0.11, h + 0.11, WHITE, rgb("D1DDEC"), 0.045, 1.0)
    pic = slide.shapes.add_picture(str(relative_path), Inches(x), Inches(y), Inches(w), Inches(h))
    if alt:
        pic._element.nvPicPr.cNvPr.set("descr", alt)
    return pic


def set_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


def new_slide(bg=PALE):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bg
    return s


def callout(slide, x, y, w, h, text, fill=PALE_AMBER, color=AMBER_D, size=10.5, bold=False, line=None):
    card(slide, x, y, w, h, fill, line or fill, 0.12, 1.0)
    add_text(slide, x + 0.18, y + 0.02, w - 0.36, h, text, size, color, bold,
             anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.12)


# =====================================================================
# 01 · Cover
# =====================================================================
s = new_slide(NAVY)
shape(s, MSO_SHAPE.OVAL, 10.25, -1.75, 5.5, 5.5, rgb("163457"))
shape(s, MSO_SHAPE.OVAL, -1.15, 5.55, 3.5, 3.5, rgb("102B48"))
shape(s, MSO_SHAPE.RECTANGLE, 0, 0, SW, 0.075, BLUE)
shape(s, MSO_SHAPE.RECTANGLE, 5.3, 0, 2.25, 0.075, TEAL)
shape(s, MSO_SHAPE.RECTANGLE, 7.55, 0, 1.25, 0.075, AMBER)
add_text(s, 0.82, 0.53, 8.0, 0.28, "BUAA  ·  开源社区实践课程  ·  任务三", 11, rgb("62D7CB"), True)
add_text(s, 0.82, 1.06, 7.0, 0.26, "KNOWLEDGE ASSISTANT  /  COURSE DEFENSE", 9.5, rgb("86A9EA"), True, spacing=1.4)
add_text(s, 0.78, 1.46, 8.0, 0.92, "知而有据，", 45, WHITE, True, line_spacing=1.0)
add_text(s, 0.78, 2.37, 8.0, 0.92, "随知而新", 45, WHITE, True, line_spacing=1.0)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.82, 3.55, 1.42, 0.065, TEAL, radius=0.5)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 2.24, 3.55, 0.36, 0.065, AMBER, radius=0.5)
add_text(s, 0.82, 3.8, 7.2, 0.62, "面向 Agent Insight 的知识库问答插件设计与实现", 19.5, rgb("C7D7EF"))
for i, (label, color, bg) in enumerate([
    ("可信回答", rgb("8CB5FF"), rgb("17365B")),
    ("持续维护", rgb("6DDBD0"), rgb("143B4C")),
    ("真实集成", rgb("FFD18A"), rgb("44362B")),
]):
    x = 0.82 + i * 1.8
    pill(s, x, 4.72, 1.62, 0.46, label, bg, color, 11, True, rgb("2A4A6D"))
add_text(s, 0.82, 5.68, 7.4, 0.32, "季鼎凯（A 岗 · 后端）  ·  hamile2（B 岗 · 前端）", 12.5, rgb("CDD9EA"))
add_text(s, 0.82, 6.12, 7.5, 0.28, "代码版本  main@2182868     ·     2026.12.22", 10.8, rgb("8EA7C5"))
add_text(s, 0.82, 6.5, 7.8, 0.28, "github.com/eggdk/knowledge-assistant", 10.5, rgb("6BA7FF"), True, latin=LAT)

# right evidence card
card(s, 7.92, 1.24, 4.78, 5.25, rgb("0F2743"), rgb("2B4A6B"), 0.055, 1.2)
add_text(s, 8.12, 1.43, 4.3, 0.26, "历史回答核验  ·  实景", 9.5, rgb("65D8CE"), True, spacing=1.1)
add_text(s, 10.22, 1.43, 2.24, 0.24, "隔离副本", 9, rgb("89A5C4"), align=PP_ALIGN.RIGHT)
image(s, SHOT / "impact-detail-crop.png", 8.1, 1.8, 4.42, None, border=False,
      alt="历史回答核验详情：旧回答对比当前候选资料")
for i, (num, label, color) in enumerate([("06", "历史回答", rgb("94B9FF")), ("05", "高优先级", rgb("FFD18A")), ("00", "检测阶段模型调用", rgb("7DE3D7"))]):
    x = 8.1 + i * 1.5
    card(s, x, 4.8, 1.39, 0.94, rgb("173452"), rgb("2A4A6A"), 0.1, 1.0)
    add_text(s, x + 0.12, 4.86, 1.15, 0.42, num, 23, color, True, latin=LAT)
    add_text(s, x + 0.12, 5.31, 1.18, 0.30, label, 8.7, rgb("AFC3DA"))
add_text(s, 8.12, 5.97, 4.3, 0.28, "导入 change 后：旧引用变化，旧答案仍保留。", 9.6, rgb("A9BDD6"))
set_notes(s, "各位老师、同学好。我们的项目是任务三的知识库问答插件。主线是让回答有据可依，另一个重点创新是：文档更新以后，如何发现可能需要重查的历史回答。右边是核验界面的真实截图，后面会展开。")

# =====================================================================
# 02 · Why
# =====================================================================
s = new_slide()
header(s, "01  /  问题与目标", "把文档变成可信、可维护的答案", BLUE)
pains = [
    ("1", "资料散、入口多、查得慢", "常见文档格式各异、知识持续更新，人工翻阅难以复用。", BLUE, PALE_BLUE),
    ("2", "模型会回答，但未必有据", "流畅的生成可能缺乏原文支持；没有覆盖的问题不能靠猜测。", AMBER, PALE_AMBER),
    ("3", "文档更新了，旧答案不会提醒", "重新导入只更新知识库，不等于知道哪些历史回答应该复核。", ROSE, PALE_ROSE),
]
for i, (num, title, body, accent, bg) in enumerate(pains):
    y = 1.55 + i * 1.42
    card(s, 0.7, y, 6.05, 1.23, WHITE, BORDER, 0.08, 1.0)
    circle(s, 0.93, y + 0.31, 0.61, bg, num, accent, 16, True)
    add_text(s, 1.73, y + 0.17, 4.8, 0.32, title, 16.5, NAVY, True)
    add_text(s, 1.73, y + 0.59, 4.8, 0.48, body, 11.3, MUTED, line_spacing=1.17)
# dark solution panel
card(s, 7.04, 1.55, 5.6, 5.26, NAVY, NAVY, 0.06, 1.0)
shape(s, MSO_SHAPE.OVAL, 10.7, 4.5, 2.9, 2.9, rgb("153354"))
add_text(s, 7.36, 1.82, 4.7, 0.25, "项目目标  /  WHAT GOOD LOOKS LIKE", 9.8, rgb("6BDCD1"), True, spacing=1.0)
add_text(s, 7.35, 2.2, 4.8, 0.53, "可信回答", 29, WHITE, True)
add_text(s, 7.36, 2.81, 4.8, 0.46, "引用可追溯  ·  资料不足如实拒答  ·  流式交互", 12.8, rgb("C6D6EA"))
shape(s, MSO_SHAPE.RECTANGLE, 7.36, 3.48, 4.9, 0.014, rgb("35536F"))
add_text(s, 7.35, 3.75, 4.8, 0.53, "持续维护", 29, rgb("6CE1D5"), True)
add_text(s, 7.36, 4.36, 4.8, 0.46, "版本化知识  ·  历史回答核验  ·  人工复核闭环", 12.8, rgb("C6D6EA"))
for i, (label, color) in enumerate([("8 项课程功能", rgb("9FC0FF")), ("1 个创新闭环", rgb("72E0D5")), ("真实宿主集成", rgb("FFD28E"))]):
    pill(s, 7.36 + i * 1.66, 5.35, 1.52, 0.42, label, rgb("163658"), color, 9.2, True)
add_text(s, 7.36, 6.05, 4.72, 0.35, "从「能回答」到「能追责、能更新」", 11, rgb("829FBE"))
set_notes(s, "课程要求把文档变成知识库问答插件。我们面对的不只是‘能不能回答’，还有两个现实问题：回答有没有依据，以及文档改版以后旧回答还靠不靠得住。所以我们把目标定成可信回答和持续维护两条线。")

# =====================================================================
# 03 · At a glance
# =====================================================================
s = new_slide()
header(s, "02  /  成果速览", "一套已经跑通的完整交付", TEAL)
add_text(s, 9.35, 0.68, 3.28, 0.25, "被测版本 main@2182868  ·  2026-12-22", 8.8, MUTED, align=PP_ALIGN.RIGHT)
stats = [
    ("课程验收", "8 / 8", "八项功能通过（样本内）", BLUE_D, PALE_BLUE),
    ("后端回归", "117", "passed  ·  1 skipped", TEAL_D, PALE_TEAL),
    ("文档格式", "5", "MD / TXT / DOCX / XLSX / PDF", PURPLE, PALE_PURPLE),
    ("前端检查", "4 + 2", "4 组脚本 + 类型检查/构建", AMBER_D, PALE_AMBER),
]
for i, (label, big, sub, color, bg) in enumerate(stats):
    x = 0.7 + (i % 2) * 2.96
    y = 1.52 + (i // 2) * 1.52
    card(s, x, y, 2.78, 1.35, bg, bg, 0.08, 1.0)
    add_text(s, x + 0.18, y + 0.13, 2.4, 0.24, label, 9.6, MUTED, True)
    add_text(s, x + 0.18, y + 0.36, 2.4, 0.52, big, 29, color, True, latin=LAT)
    add_text(s, x + 0.18, y + 0.94, 2.44, 0.25, sub, 9.4, color)
# bottom left details
card(s, 0.7, 4.66, 5.74, 2.05, NAVY, NAVY, 0.055, 1.0)
add_text(s, 0.96, 4.86, 4.9, 0.25, "从资料到可用回答  /  ONE EVIDENCE PIPELINE", 9.2, rgb("74CBC4"), True, spacing=0.8)
add_text(s, 0.96, 5.21, 5.2, 0.32, "导入  →  版本化  →  检索  →  引用  →  反馈  →  核验", 14.2, WHITE, True)
add_text(s, 0.96, 5.73, 5.15, 0.68, "同一套后端驱动管理页、悬浮插件与真实 Agent Insight 宿主；核心路径有自动化回归，效果有可复现实验。", 10.6, rgb("BED1E6"), line_spacing=1.2)
# right actual screenshot
image(s, SHOT / "files-page.png", 6.75, 1.52, 5.88, None, border=True, alt="知识库管理页面：文件列表、检索状态与历史核验入口")
add_text(s, 6.75, 5.76, 5.88, 0.24, "真实管理端：知识库、文件、检索状态与核验入口在同一工作区", 9.0, MUTED, align=PP_ALIGN.CENTER)
callout(s, 6.75, 6.14, 5.88, 0.57, "口径：8/8 指八条课程验收在已覆盖场景内通过，不等于任何语料、任何问法都 100% 正确。", PALE_AMBER, AMBER_D, 9.7)
set_notes(s, "先给结论：课程八项功能在验收覆盖的场景和样本内通过；当前本地版本后端回归 117 项通过，1 项因 Windows 符号链接限制跳过；前端类型检查、构建和四组检查通过。这里也提前说明口径，不把样本内通过说成任何场景都正确。")

# =====================================================================
# 04 · Architecture
# =====================================================================
s = new_slide(rgb("F7F9FD"))
header(s, "03  /  系统设计", "同一后端，三种入口，一条证据链", BLUE)
add_text(s, 7.2, 0.72, 5.42, 0.25, "FastAPI  ·  SQLite  ·  双路关键词检索  ·  qwen3.7-plus", 9.2, MUTED, align=PP_ALIGN.RIGHT)
image(s, FIG / "architecture.png", 1.49, 1.37, 10.35, None, border=False, alt="系统架构：入口、FastAPI 服务、SQLite 与千问")
set_notes(s, "总体架构可以按三层看。入口是管理员和 CLI、任意网站的悬浮插件、以及真实 Agent Insight 宿主；中间是 FastAPI 的文档版本、检索回答、质量核验三块；底层是本地 SQLite，保存原件、版本、文本块、回答、快照和审核。模型只通过后端访问，密钥不进前端。")

# =====================================================================
# 05 · Ingestion
# =====================================================================
s = new_slide()
header(s, "04  /  知识入库", "每一次变化，都成为可追溯的新版本", BLUE)
steps = [
    ("01", "选择资料", "CLI 本地目录或网页上传\n支持目录选择与批量文件\n单批 ≤ 20 个 · 单文件 ≤ 5 MiB", BLUE, PALE_BLUE),
    ("02", "解析 + 指纹", "MD / TXT / DOCX / XLSX / PDF\nSHA-256 内容指纹\n坏文件隔离，不破坏旧版", BLUE, PALE_BLUE),
    ("03", "版本化保存", "相同 → unchanged 不变更\n新内容 → v2、v3 …\n删除隐藏，仍留原件与历史", TEAL, PALE_TEAL),
    ("04", "分块与索引", "mdtxt-v2：目标 600 字、重叠 80 字\n尽量沿标题/句子边界切分\n记录标题、版本、起止行", TEAL, PALE_TEAL),
]
for i, (num, title, body, accent, bg) in enumerate(steps):
    x = 0.7 + i * 3.045
    card(s, x, 1.53, 2.80, 1.78, bg, bg, 0.075, 1.0)
    add_text(s, x + 0.18, 1.67, 0.5, 0.23, num, 9.4, accent, True, latin=LAT)
    add_text(s, x + 0.65, 1.64, 1.95, 0.3, title, 15.0, NAVY, True)
    add_text(s, x + 0.18, 2.12, 2.45, 1.02, body, 10.2, INK, line_spacing=1.2)
    if i < 3:
        add_text(s, x + 2.80, 2.17, 0.24, 0.34, "›", 21, MUTED, True, align=PP_ALIGN.CENTER)
# lower left: version rules
card(s, 0.7, 3.6, 5.83, 2.57, WHITE, BORDER, 0.05, 1.0)
add_text(s, 0.95, 3.79, 5.1, 0.3, "增量规则：手动同步，不做目录监听", 15.5, NAVY, True)
add_bullets(s, 0.95, 4.25, 5.25, 1.72, [
    ("同路径同内容  ", "→  unchanged，不增加版本"),
    ("同路径新内容  ", "→  版本号 +1，旧版原件仍保留"),
    ("删除  ", "→  退出活动检索；重新上传可恢复"),
    ("问答对  ", "→  同一套版本、检索、引用流程"),
], size=11.3, color=INK, bullet_color=BLUE, line_spacing=1.17, space_after=5)
# lower right: retrieval
card(s, 6.79, 3.6, 5.84, 2.57, WHITE, BORDER, 0.05, 1.0)
add_text(s, 7.04, 3.79, 5.2, 0.3, "检索：本地双路关键词，Top-5 证据", 15.5, NAVY, True)
pill(s, 7.05, 4.28, 1.78, 0.56, "中文双字", PALE_BLUE, BLUE_D, 11.0, True)
pill(s, 9.22, 4.28, 1.78, 0.56, "jieba 分词", PALE_TEAL, TEAL_D, 11.0, True)
add_text(s, 8.84, 4.39, 0.38, 0.32, "+", 19, MUTED, True, align=PP_ALIGN.CENTER)
add_text(s, 9.08, 5.04, 2.7, 0.35, "两路打分  →  融合排序  →  Top-5", 11.1, NAVY, True)
add_text(s, 7.05, 5.58, 5.15, 0.37, "无需额外模型、可解释；当前没有向量语义通道。", 10.4, MUTED)
callout(s, 0.7, 6.38, 11.93, 0.48, "边界：单次导入只处理本次目录/上传范围；没有自动文件监控，也不把关键词匹配宣传为语义检索。", PALE_AMBER, AMBER_D, 10.3)
set_notes(s, "入库不是每次全量重来。同路径按 SHA-256 判断：没变就不动，变了才增加版本，旧原件和历史仍在。分块采用 mdtxt-v2，尽量保留句子和标题边界，并把版本和行号记下来。检索是中文双字和 jieba 两路关键词，本地、可解释、无需模型；它没有向量语义，这一点我们明确写在报告和页面里。")

# =====================================================================
# 06 · Grounded answering
# =====================================================================
s = new_slide()
header(s, "05  /  可信回答", "先有证据，再开口", TEAL)
stages = [
    ("01", "检索", "原问题 + 页面场景 + 最多 3 条历史用户问题  →  Top-5 候选片段", BLUE, PALE_BLUE),
    ("02", "生成", "qwen3.7-plus 只依据给定片段作答；没有配置密钥时回退展示原文", TEAL, PALE_TEAL),
    ("03", "校验与流式", "引用编号必须来自本次检索；SSE 逐段 delta，校验通过后 final", PURPLE, PALE_PURPLE),
]
for i, (num, title, body, accent, bg) in enumerate(stages):
    y = 1.53 + i * 1.51
    card(s, 0.7, y, 7.27, 1.30, bg, bg, 0.075, 1.0)
    circle(s, 0.94, y + 0.30, 0.62, accent, num, WHITE, 11.5, True)
    add_text(s, 1.78, y + 0.19, 5.9, 0.3, title, 16.5, NAVY, True)
    add_text(s, 1.78, y + 0.61, 5.9, 0.5, body, 11.1, INK, line_spacing=1.18)
callout(s, 0.7, 6.16, 7.27, 0.63, "资料不足 ≠ 检索没命中：模型也可以依据候选判断 insufficient_evidence，返回零引用。", PALE_AMBER, AMBER_D, 10.5)
# right: actual chat screenshot
image(s, SHOT / "local-chat-feedback.jpg", 8.44, 1.52, 3.95, None, border=True, alt="本地演示插件：资料不足的友好提示与有用/无用反馈")
add_text(s, 8.44, 6.12, 3.95, 0.52, "插件实景：资料不足提示、反馈按钮与引用展开入口", 9.1, MUTED, align=PP_ALIGN.CENTER)
set_notes(s, "回答链路先找证据，再让模型说话。用户问题会带页面场景和最多三条历史；候选片段交给 qwen3.7-plus。模型返回后，后端先验证引用编号确实来自本轮检索，再把流式文本发给前端；如果证据不足，则返回资料不足和零引用，而不是硬编一个答案。")

# =====================================================================
# 07 · Embedding + feedback
# =====================================================================
s = new_slide()
header(s, "06  /  插件与反馈", "一行脚本接入，闭环回到知识库", BLUE)
card(s, 0.7, 1.53, 5.88, 1.30, NAVY, NAVY, 0.06, 1.0)
add_text(s, 0.94, 1.68, 5.3, 0.22, "任意网站  ·  data-kb-id", 8.8, rgb("6EDED3"), True, spacing=0.8)
add_text(s, 0.94, 1.96, 5.3, 0.72,
         '<script src="https://…/embed.js"\n         data-kb-id="kb_…" defer></script>',
         11.1, rgb("E0EBF9"), font=MONO, latin=MONO, line_spacing=1.2)
# embed pipeline
labels = [("宿主页", rgb("E9EEF7"), INK), ("embed.js", PALE_BLUE, BLUE_D), ("iframe / widget", PALE_TEAL, TEAL_D), ("FastAPI /api", PALE_PURPLE, PURPLE)]
widths = [1.05, 1.27, 1.54, 1.24]
x = 0.7
for i, ((label, bg, color), w) in enumerate(zip(labels, widths)):
    pill(s, x, 3.05, w, 0.47, label, bg, color, 9.6, True)
    x += w
    if i < 3:
        add_text(s, x, 3.08, 0.22, 0.36, "›", 18, MUTED, True, align=PP_ALIGN.CENTER)
        x += 0.22
add_bullets(s, 0.7, 3.82, 5.88, 2.15, [
    ("隔离与恢复  ", "Shadow DOM + 单实例；会话按标签页 / 来源 / 知识库保存在 sessionStorage"),
    ("简单多轮  ", "最多携带最近 3 条历史 user 问题，结合页面场景消歧"),
    ("反馈闭环  ", "有用 / 无用 + 备注 → 待补充问题 → 带入问答对并补录"),
], size=11.1, color=INK, bullet_color=BLUE, line_spacing=1.24, space_after=10)
callout(s, 0.7, 6.17, 5.88, 0.56, "真正接入过：Agent Insight bfdd201；/trace 与 /experiments 保留对话并更新场景。", PALE_BLUE, BLUE_D, 9.8)
image(s, SHOT / "agent-insight-host.jpg", 6.98, 1.53, 5.52, None, border=True, alt="真实 Agent Insight 宿主中的悬浮知识助手与引用展开")
add_text(s, 6.98, 6.49, 5.52, 0.24, "真实宿主验收：悬浮入口、提问、引用与反馈", 9.1, MUTED, align=PP_ALIGN.CENTER)
set_notes(s, "嵌入只需要在宿主页面放一条脚本并指定一个知识库 ID。脚本用 iframe 和 Shadow DOM 隔离界面，支持多轮和会话恢复。用户反馈会进入待补充问题，管理员可以把它带入问答对表单补录。右边是实际 Agent Insight 接入后的截图，我们在真实宿主里验证过 trace 和 experiments 两个页面。")

# =====================================================================
# 08 · Innovation flow
# =====================================================================
s = new_slide()
header(s, "07  /  创新机制", "文档改版后，哪些旧回答需要重查？", AMBER)
image(s, FIG / "impact-flow.png", 0.66, 1.46, 11.99, None, border=True, alt="历史回答核验闭环：记录证据、发现变化、定位影响、按需核验、审核回流")
card(s, 0.7, 6.36, 11.93, 0.55, NAVY, NAVY, 0.12, 1.0)
add_text(s, 0.84, 6.37, 11.65, 0.52, "贡献：把「用户提问 — 引用证据 — 文档版本」连成可追踪、可复核、可复用的闭环", 13.1, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
set_notes(s, "创新解决的问题是：文档更新后，哪些旧回答值得重新看。每次回答保存问题、历史、页面场景、Top-5 候选、回答和引用快照。文档变化后，先用本地逻辑比较引用实际文字和章节，并用原问题重新检索，找出影响原因与风险；只有管理员选择之后才调用模型生成候选，最后由人审核、复用或补录。")

# =====================================================================
# 09 · UI loop
# =====================================================================
s = new_slide()
header(s, "08  /  交互闭环", "看见风险  →  对照证据  →  再决定", TEAL)
image(s, SHOT / "impact-page.png", 0.69, 1.5, 6.03, None, border=True, alt="历史回答核验列表截图：全库汇总显示 6 条历史回答、5 条高优先级、1 条证据未变化")
add_text(s, 0.7, 5.77, 6.0, 0.23, "历史核验列表：全库汇总、风险原因、审核状态与分页", 9.2, MUTED, align=PP_ALIGN.CENTER)
add_text(s, 0.7, 6.12, 6.0, 0.32, "隔离副本：6 条历史回答  ·  5 条高优先级  ·  1 条证据未变化", 10.7, NAVY, True)
image(s, SHOT / "impact-detail-crop.png", 6.92, 1.5, 5.72, None, border=True, alt="历史回答核验详情截图：左侧旧回答与引用，右侧当前版本候选片段")
add_text(s, 6.92, 4.98, 5.72, 0.23, "详情：旧回答 + 旧引用  vs  当前候选资料（版本v2、起止行）", 9.2, MUTED, align=PP_ALIGN.CENTER)
add_bullets(s, 6.94, 5.37, 5.68, 1.4, [
    ("先看证据  ", "旧引用变化、文件删除、候选改变或出现新证据分别给出原因"),
    ("按需生成  ", "“重新核验”是显式按钮；默认复用当前版本的待审/已通过结果"),
], size=10.9, color=INK, bullet_color=TEAL, line_spacing=1.2, space_after=7)
set_notes(s, "这是实际页面的两块内容。左边是整库列表：能看到需要复核的记录、原因和风险；右边是详情：旧回答和引用与当前版本的候选证据并排。注意系统不会偷偷调用模型，点击重新核验才会生成候选；已经存在的当前版本待审核或已通过结果，默认会直接复用。")

# =====================================================================
# 10 · Guardrails
# =====================================================================
s = new_slide()
header(s, "09  /  风险与审核", "把模型生成放在明确选择之后", AMBER)
# left state card
card(s, 0.7, 1.51, 6.02, 5.02, WHITE, BORDER, 0.055, 1.0)
add_text(s, 0.96, 1.73, 5.3, 0.3, "核验与审核状态  /  STATE MACHINE", 10.2, BLUE, True, spacing=0.8)
# state blocks
def state_box(x, y, w, label, sub, bg, accent):
    card(s, x, y, w, 0.68, bg, bg, 0.12, 1.0)
    add_text(s, x, y + 0.08, w, 0.26, label, 12.2, accent, True, align=PP_ALIGN.CENTER)
    add_text(s, x, y + 0.39, w, 0.2, sub, 8.4, MUTED, align=PP_ALIGN.CENTER)
state_box(0.98, 2.22, 1.38, "未核验", "not_reviewed", rgb("E9EEF7"), INK)
add_text(s, 2.4, 2.38, 0.35, 0.3, "→", 18, MUTED, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
state_box(2.78, 2.14, 1.62, "待审核", "pending", PALE_AMBER, AMBER_D)
add_text(s, 4.4, 1.92, 0.34, 0.3, "↗", 18, MUTED, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
add_text(s, 4.4, 2.72, 0.34, 0.3, "↘", 18, MUTED, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
state_box(4.75, 1.76, 1.52, "已通过", "approved", PALE_TEAL, TEAL_D)
state_box(4.75, 2.70, 1.52, "已驳回", "rejected", PALE_ROSE, ROSE_D)
# expired branch
add_text(s, 0.98, 3.59, 4.6, 0.31, "知识库 revision 发生变化", 10.2, MUTED, True)
add_text(s, 4.42, 3.53, 0.34, 0.3, "→", 18, MUTED, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
state_box(4.75, 3.43, 1.52, "已过期", "stale · 只读", rgb("E9EEF7"), MUTED)
shape(s, MSO_SHAPE.RECTANGLE, 0.98, 4.32, 5.45, 0.014, BORDER)
add_bullets(s, 0.98, 4.48, 5.42, 1.82, [
    ("可审核  ", "仅 pending 且 is_current=true；通过、驳回后不可改写"),
    ("可重试  ", "相同决定和备注幂等；不同决定或已过期返回 409"),
    ("可追溯  ", "旧答案、候选、备注、时间与审核结果都保留"),
], size=10.8, color=INK, bullet_color=BLUE, line_spacing=1.2, space_after=8)
# right guardrails
guards = [
    ("01", "版本一致", "审核绑定知识库 revision；文档新增、更新或删除都可能让旧核验过期。", BLUE_D, PALE_BLUE),
    ("02", "重复安全", "相同决定幂等；已完成不可改写；并发或不同决定冲突返回 409。", TEAL_D, PALE_TEAL),
    ("03", "不自动回写", "审核只保存证据与人工判断；是否补录问答对，仍由管理员确认。", AMBER_D, PALE_AMBER),
]
for i, (num, title, body, accent, bg) in enumerate(guards):
    y = 1.51 + i * 1.48
    card(s, 6.96, y, 5.67, 1.34, bg, bg, 0.08, 1.0)
    add_text(s, 7.17, y + 0.16, 0.46, 0.25, num, 10, accent, True, latin=LAT)
    add_text(s, 7.69, y + 0.14, 4.6, 0.3, title, 16.0, NAVY, True)
    add_text(s, 7.69, y + 0.56, 4.62, 0.55, body, 10.8, INK, line_spacing=1.18)
card(s, 6.96, 6.0, 5.67, 0.53, NAVY, NAVY, 0.12, 1.0)
add_text(s, 7.08, 6.01, 5.42, 0.5, "默认复用 pending / approved：重试不重复付费", 10.8, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
set_notes(s, "这一页是闭环能安全运行的关键规则。核验记录有 pending、approved、rejected 和 stale 等状态；只有当前知识库版本的待审核记录可以处理。相同审核重试是幂等的，冲突返回 409。知识库任何更新都可能让旧审核过期。还有一条重要边界：审核通过只是保存人工判断，不会自动写进知识库，补录仍要走问答对表单。")

# =====================================================================
# 11 · Offline experiment
# =====================================================================
s = new_slide()
header(s, "10  /  离线对照实验", "40 题开发集：保守清单零漏检，高优先级全命中", AMBER)
image(s, FIG / "offline-charts.png", 1.33, 1.47, 10.67, None, border=True, alt="40 题离线影响实验：全量、文件版本、引用与检索快照、仅高优先级四种方法的查准率、查全率、复核数与漏检")
add_text(s, 0.72, 6.69, 11.9, 0.25,
         "读法：按文件版本会漏 10 题；引用+检索快照零漏检但常规误报 8 题；高风险只选 25 题，预计少 15 次生成。",
         10.4, NAVY, True, align=PP_ALIGN.CENTER)
set_notes(s, "四十题离线题由八类变更各五题组成，实际需要复核的 25 题。只按文件版本变化会漏掉新增证据和冲突共 10 题；我们的保守清单 33 题，全部命中，查准 75.76%，代价是 8 个常规误报；只按高优先级是 25 题，开发集查准查全都是 100%。这个双百是开发集内结果，规则看过这批题，不能当泛化结论。")

# =====================================================================
# 12 · Live model result
# =====================================================================
s = new_slide()
header(s, "11  /  真实模型验证", "8 题真实对照：高风险命中 4/4，预计少用 50.89% Token", TEAL)
image(s, FIG / "live-tokens.png", 0.65, 1.43, 8.02, None, border=True, alt="真实模型 8 题新旧版本对照：16 次调用、22,350 Token、33.72 秒；预计仅高优先级可省 50.89% Token")
card(s, 8.96, 1.48, 3.67, 3.56, NAVY, NAVY, 0.06, 1.0)
add_text(s, 9.2, 1.7, 3.1, 0.25, "真正受影响题识别", 10, rgb("85DAD1"), True)
add_text(s, 9.18, 2.03, 3.1, 0.83, "4 / 4", 46, WHITE, True, latin=LAT)
add_text(s, 9.2, 2.91, 3.1, 0.55, "全部列为高优先级\n未受影响题未进入高风险", 11.0, rgb("C8D8EA"), line_spacing=1.2)
shape(s, MSO_SHAPE.RECTANGLE, 9.2, 3.58, 3.1, 0.012, rgb("365473"))
add_text(s, 9.2, 3.76, 3.15, 0.92, "16 次模型调用\n22,350 Token  ·  33.72 秒", 11.0, rgb("E6EEF8"), line_spacing=1.25)
# four concrete changes
changes = [
    ("L01 分页", "20 条  →  50 条", BLUE_D, PALE_BLUE),
    ("L02 执行上限", "10 分钟  →  15 分钟", TEAL_D, PALE_TEAL),
    ("L03 删档", "有答案  →  资料不足", AMBER_D, PALE_AMBER),
    ("L04 新证据", "资料不足  →  可回答", ROSE_D, PALE_ROSE),
]
for i, (head, body, accent, bg) in enumerate(changes):
    x = 0.7 + i * 3.02
    card(s, x, 5.18, 2.82, 0.98, bg, bg, 0.09, 1.0)
    add_text(s, x + 0.16, 5.26, 2.5, 0.23, head, 9.4, accent, True)
    add_text(s, x + 0.16, 5.52, 2.54, 0.38, body, 13.2, NAVY, True)
callout(s, 0.7, 6.35, 11.93, 0.64,
        "边界：公开文档 + 模拟变更，8 题只运行一次；50.89% 是按实测单题用量推算的潜在节省，不是本轮实际少花。",
        PALE_AMBER, AMBER_D, 10.9, True)
set_notes(s, "为了不只停在自己构造的离线题上，我们在公开文档上模拟改了两处事实、删了一篇文档、加了一篇短信通知资料，再用 qwen3.7-plus 做旧版和新版的 16 次真实调用。4 道真正受影响的题全部进入高优先级，4 道未受影响题没有进入高优先级。若只生成高风险 4 题，按实测单题用量推算能省 50.89% 的 Token；但为了建立参考，本轮实际仍生成全部 8 题，所以这是潜在节省而不是已省。")

# =====================================================================
# 13 · Tests
# =====================================================================
s = new_slide()
header(s, "12  /  正式测试", "测试结果、跳过项与验收边界，一起交付", BLUE)
# KPI stats
card(s, 0.7, 1.54, 2.7, 1.72, NAVY, NAVY, 0.06, 1.0)
add_text(s, 0.92, 1.68, 2.25, 0.22, "后端 pytest", 9.5, rgb("8FAED3"), True)
add_text(s, 0.92, 1.93, 2.15, 0.63, "117", 37, WHITE, True, latin=LAT)
add_text(s, 1.88, 2.11, 1.25, 0.32, "通过 · 0 失败", 10, rgb("C9D8E9"))
add_text(s, 0.92, 2.64, 2.2, 0.35, "约 10.05 秒 · 独立测试库", 9.0, rgb("91A9C5"))
card(s, 3.62, 1.54, 2.7, 1.72, PALE_TEAL, PALE_TEAL, 0.06, 1.0)
add_text(s, 3.84, 1.68, 2.25, 0.22, "唯一跳过项", 9.5, TEAL_D, True)
add_text(s, 3.84, 1.93, 2.15, 0.63, "1", 37, TEAL_D, True, latin=LAT)
add_text(s, 4.34, 2.14, 1.8, 0.32, "symlink 测试", 11, NAVY, True)
add_text(s, 3.84, 2.64, 2.42, 0.45, "原因：Windows 账户不支持符号链接", 9.0, MUTED, line_spacing=1.12)
# frontend rows
rows = [
    ("TypeScript 类型检查", "通过  ·  tsc --noEmit", TEAL_D),
    ("Vite 生产构建", "通过  ·  42 个模块", TEAL_D),
    ("前端回归四组", "反馈 / 嵌入 / 文件 / 核验  全通过", TEAL_D),
    ("功能验收", "8 / 8 在覆盖场景内通过", BLUE_D),
]
for i, (label, value, color) in enumerate(rows):
    y = 3.52 + i * 0.69
    card(s, 0.7, y, 5.62, 0.58, WHITE, BORDER, 0.1, 1.0)
    circle(s, 0.86, y + 0.17, 0.15, color)
    add_text(s, 1.16, y + 0.13, 2.15, 0.29, label, 10.8, NAVY, True)
    add_text(s, 3.1, y + 0.13, 3.05, 0.29, value, 10.1, color, True, align=PP_ALIGN.RIGHT)
# right acceptance grid
add_text(s, 6.65, 1.48, 5.9, 0.28, "八项课程功能  /  ACCEPTANCE CHECKLIST", 9.9, BLUE, True, spacing=0.8)
items = ["知识库创建", "知识库管理", "增量同步与问答对", "插件与多轮问答", "回答准确性与引用", "检索质量与流式", "反馈与持续优化", "Agent Insight 集成"]
for i, label in enumerate(items):
    x = 6.65 + (i % 2) * 3.02
    y = 1.83 + (i // 2) * 0.86
    card(s, x, y, 2.84, 0.7, WHITE, BORDER, 0.1, 1.0)
    circle(s, x + 0.16, y + 0.19, 0.31, PALE_TEAL, "✓", TEAL_D, 13, True, line=PALE_TEAL)
    add_text(s, x + 0.57, y + 0.06, 2.16, 0.57, label, 11.3, NAVY, True, anchor=MSO_ANCHOR.MIDDLE)
callout(s, 0.7, 6.19, 11.93, 0.69,
        "边界：不把通过写成无限制保证 — 无答案题仍可能有候选，由模型判断资料不足；没有向量语义检索；符号链接覆盖待补。",
        PALE_AMBER, AMBER_D, 10.6, True)
set_notes(s, "测试报告保留了所有关键口径。后端 117 项通过，1 项因为当前 Windows 账户不支持符号链接而跳过，我们不把它算作通过；类型检查、构建和四组前端回归全通过。八项课程功能在验收场景内通过，但无答案候选、无向量语义和另一台机器复现等待完成项都明确保留。")

# =====================================================================
# 14 · Limits & roadmap
# =====================================================================
s = new_slide()
header(s, "13  /  边界与路线", "不夸大结果，才知道下一步往哪走", ROSE)
cols = [
    ("证据边界", "WHERE THE EVIDENCE STOPS", ROSE_D, PALE_ROSE, [
        "高风险规则在开发集上设计：双百指标还需独立验证",
        "真实模型仅 8 题、单次运行：没有置信区间与失败率",
        "无答案问题仍有召回候选，拒答依赖模型证据判断",
    ]),
    ("工程边界", "WHAT THIS BUILD DOES NOT CLAIM", AMBER_D, PALE_AMBER, [
        "PDF 仅支持可提取文本，扫描件 OCR 未实现",
        "同步需手动触发，没有目录自动监听",
        "本地单机交付，没有多租户鉴权与生产部署",
    ]),
    ("下一步", "WHAT WE WOULD DO NEXT", TEAL_D, PALE_TEAL, [
        "扩大独立标注，重复运行并报告区间和失败率",
        "引入带对照评估的混合检索与拒答校准",
        "细化审核依赖版本，补 CI / E2E / 双机复现",
    ]),
]
for i, (title, sub, accent, bg, body) in enumerate(cols):
    x = 0.7 + i * 4.02
    card(s, x, 1.53, 3.87, 4.68, bg, bg, 0.055, 1.0)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x + 0.27, 1.84, 0.54, 0.055, accent, radius=0.5)
    add_text(s, x + 0.27, 2.04, 3.3, 0.28, sub, 8.4, accent, True, spacing=0.8)
    add_text(s, x + 0.27, 2.38, 3.25, 0.44, title, 22, NAVY, True)
    yy = 3.18
    for j, line in enumerate(body):
        circle(s, x + 0.29, yy + 0.095, 0.12, accent)
        add_text(s, x + 0.55, yy, 3.05, 0.79, line, 11.6, INK, line_spacing=1.28)
        yy += 0.93
card(s, 0.7, 6.43, 11.93, 0.45, NAVY, NAVY, 0.12, 1.0)
add_text(s, 0.88, 6.43, 11.6, 0.44, "已明确区分：实测值  /  推算值  /  开发集指标  /  样本内验收", 11.8, WHITE, True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
set_notes(s, "这个项目最有价值的不是把某个数字讲得很高，而是我们清楚数字的边界：高风险规则看了开发集，真实模型只有 8 道题，关键词检索没有语义通道，PDF 也不支持扫描件。这些限制已经写进报告和界面说明。后续最优先的是扩大独立评测、做重复运行，再用结果决定是否引入混合检索。")

# =====================================================================
# 15 · Closing
# =====================================================================
s = new_slide(NAVY)
shape(s, MSO_SHAPE.OVAL, 10.6, -1.7, 5.2, 5.2, rgb("163457"))
shape(s, MSO_SHAPE.OVAL, -1.0, 5.8, 3.3, 3.3, rgb("102B48"))
shape(s, MSO_SHAPE.RECTANGLE, 0.82, 0.55, 0.05, 0.66, TEAL)
add_text(s, 1.03, 0.55, 6.8, 0.27, "14  /  总结  ·  TAKEAWAYS", 10.4, rgb("6CDDD1"), True)
add_text(s, 0.82, 1.36, 6.4, 1.8, "让回答有据可依，\n让知识随知而新。", 35.5, WHITE, True, line_spacing=1.24)
add_text(s, 0.87, 3.45, 6.0, 0.36, "Knowledge Assistant  ·  任务三知识库问答插件", 13, rgb("A9C0DF"))
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 0.87, 4.16, 1.25, 0.055, BLUE, radius=0.5)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 2.12, 4.16, 0.46, 0.055, TEAL, radius=0.5)
shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, 2.58, 4.16, 0.3, 0.055, AMBER, radius=0.5)
add_text(s, 0.87, 5.05, 5.6, 0.5, "谢谢  ·  欢迎提问", 24, rgb("73E0D5"), True)
add_text(s, 0.87, 6.25, 6.1, 0.3, "报告、实验数据与复现脚本已在仓库 docs/ 与 evals/formal_results/", 9.8, rgb("8FA9C8"))
closing = [
    ("01", "能用", "8 项课程功能在验收样本内通过；117 项后端回归通过。", BLUE_D, rgb("9FC2FF")),
    ("02", "有新意", "本地筛选 → 按需生成 → 人工审核 → 复用；让旧回答可核验。", TEAL_D, rgb("6FE0D4")),
    ("03", "有边界", "实测、推算、开发集指标分开标注；材料与数据可复现。", AMBER_D, rgb("FFD28E")),
]
for i, (num, head, body, accent, light) in enumerate(closing):
    y = 1.38 + i * 1.62
    card(s, 7.22, y, 5.38, 1.4, DARK_CARD, DARK_BORDER, 0.08, 1.1)
    circle(s, 7.45, y + 0.35, 0.64, accent, num, WHITE, 12, True)
    add_text(s, 8.3, y + 0.18, 2.7, 0.36, head, 18.5, WHITE, True)
    add_text(s, 8.3, y + 0.64, 4.0, 0.55, body, 10.8, rgb("C4D4E8"), line_spacing=1.2)
add_text(s, 0.87, 6.83, 6.0, 0.28, "github.com/eggdk/knowledge-assistant    ·    main@2182868", 9.8, rgb("6EA7F3"), True)
set_notes(s, "最后用三句话收束：第一，它已经是一个在验收样本内跑通的课程交付；第二，创新点是把历史回答变成带证据快照、可检测、可审核、可复用的对象；第三，我们对边界保持诚实，不拿开发集双百、小样本结果和推算节省去替代泛化证据。谢谢大家，欢迎提问。")

# =====================================================================
# 16 · Backup: API map
# =====================================================================
s = new_slide()
header(s, "备份 A  /  接口地图", "核心接口按用途分四组", BLUE, idx=16, backup=True, total=17)
cols_api = [
    ("资料与版本", BLUE, PALE_BLUE, [
        "POST  /api/knowledge-bases",
        "GET   /api/knowledge-bases",
        "POST  …/{kb_id}/documents/import",
        "GET   …/{kb_id}/documents",
        "GET   …/documents/{id}",
        "GET   …/documents/{id}/download",
        "DELETE …/documents/{id}",
    ]),
    ("问答与问答对", TEAL, PALE_TEAL, [
        "POST  …/{kb_id}/questions",
        "POST  …/{kb_id}/answers",
        "POST  …/{kb_id}/answers/stream",
        "POST  …/{kb_id}/qa-pairs",
        "PUT   …/qa-pairs/{document_id}",
        "GET   …/qa-pairs/{document_id}",
    ]),
    ("反馈与记录", AMBER, PALE_AMBER, [
        "PUT   …/answers/{answer_id}/feedback",
        "GET   …/{kb_id}/answer-records",
        "GET   …/{kb_id}/answer-impact",
        "GET   …/answer-impact/summary",
    ]),
    ("历史核验与审核", PURPLE, PALE_PURPLE, [
        "POST  …/answers/{id}/revalidate",
        "POST  …/answer-revalidations/batch",
        "GET   …/answers/{id}/revalidations",
        "PUT   …/revalidations/{rid}/review",
    ]),
]
for i, (title, accent, bg, apis) in enumerate(cols_api):
    x = 0.7 + i * 3.04
    card(s, x, 1.55, 2.82, 4.95, WHITE, BORDER, 0.055, 1.0)
    shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x + 0.19, 1.78, 0.46, 0.06, accent, radius=0.5)
    add_text(s, x + 0.19, 1.94, 2.48, 0.32, title, 14.2, NAVY, True)
    add_text(s, x + 0.19, 2.44, 2.48, 3.8, "\n".join(apis), 8.7, INK, font=MONO, latin=MONO, line_spacing=1.33)
callout(s, 0.7, 6.66, 11.93, 0.34, "共同前缀：/api/knowledge-bases；精确 schema 以运行后的 FastAPI /docs 为准。", PALE_BLUE, BLUE_D, 9.8)
set_notes(s, "备份接口地图。答辩时如果有人问接口范围，可以按四组说明：知识库与文档、问答与问答对、反馈与记录、历史核验与审核。")

# =====================================================================
# 17 · Backup: evidence + formulas
# =====================================================================
s = new_slide()
header(s, "备份 B  /  证据索引", "每个数字都能回到证据", TEAL, idx=17, backup=True, total=17)
card(s, 0.7, 1.52, 6.3, 4.98, WHITE, BORDER, 0.05, 1.0)
add_text(s, 0.96, 1.74, 5.7, 0.3, "原始证据与复现入口", 15.2, NAVY, True)
rows = [
    ("后端 117 pass / 1 skip", "evals/formal_results/evidence/pytest.txt"),
    ("前端 6 项检查", "evidence/frontend-*.txt、check-*.txt"),
    ("离线 40 题", "evidence/offline-impact-rerun.json"),
    ("检索评测", "evidence/retrieval-*.txt"),
    ("真实模型 8 题", "evals/agent_insight/live_impact_results.json"),
    ("结构化汇总", "evals/formal_results/measurements.json"),
    ("正式文档", "docs/课程报告.pdf、正式测试报告.pdf、实验结果与复现说明.pdf"),
]
for i, (label, path) in enumerate(rows):
    y = 2.2 + i * 0.57
    circle(s, 0.97, y + 0.1, 0.12, TEAL if i < 6 else BLUE)
    add_text(s, 1.22, y, 2.25, 0.34, label, 10.7, NAVY, True)
    add_text(s, 3.38, y, 3.4, 0.34, path, 8.8, MUTED, font=MONO, latin=MONO)
card(s, 7.25, 1.52, 5.38, 4.98, NAVY, NAVY, 0.05, 1.0)
add_text(s, 7.53, 1.74, 4.7, 0.3, "指标口径", 15.2, rgb("6BDCD1"), True)
formulas = [
    ("查准率", "Precision = TP / (TP + FP)"),
    ("查全率", "Recall = TP / (TP + FN)"),
    ("少调用推算", "1 − 选中复核题数 / 题目总数"),
    ("Token 节省推算", "1 − 高风险新版 Token / 全量新版 Token"),
]
for i, (name, formula) in enumerate(formulas):
    y = 2.27 + i * 0.73
    add_text(s, 7.53, y, 1.5, 0.28, name, 10.3, rgb("AFC6DF"), True)
    add_text(s, 7.53, y + 0.28, 4.65, 0.32, formula, 12.3, WHITE, bold=True, font=MONO, latin=MONO)
shape(s, MSO_SHAPE.RECTANGLE, 7.53, 5.34, 4.72, 0.014, rgb("35536F"))
add_text(s, 7.53, 5.56, 4.72, 0.7, "生成顺序：build_measurements.py → make_figures.py → build_docx.py / build_ppt.py", 9.4, rgb("B8CCE2"), line_spacing=1.25)
callout(s, 0.7, 6.67, 11.93, 0.32, "模型原始结果保留 source_revision=bfdd201…、model=qwen3.7-plus 与每次调用用量；重跑 --live 会产生费用。", PALE_AMBER, AMBER_D, 9.5)
set_notes(s, "备份证据索引。所有主要数字都能回到原始结果文件或结构化汇总；复现时先构建 measurements，再画图和生成文档。真实模型复跑要配置密钥且会产生最多 16 次调用，因此我们建议另存输出并保留当前引用版本。")

# ---------------------------------------------------------------------
OUT.parent.mkdir(parents=True, exist_ok=True)
prs.core_properties.title = "知而有据，随知而新 — 知识库问答插件答辩"
prs.core_properties.subject = "开源社区实践课程任务三"
prs.core_properties.author = "季鼎凯（A 岗） · hamile2（B 岗）"
prs.core_properties.keywords = "知识库问答, RAG, Agent Insight, 引用溯源, 历史回答核验"
prs.core_properties.comments = "Generated by evals/formal_results/build_ppt.py; data from measurements.json and archived acceptance evidence."
prs.save(OUT)
print("saved", OUT, "slides", len(prs.slides))
