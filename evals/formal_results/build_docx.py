"""Render the report Markdown sources into styled DOCX deliverables.

Designed for the small Markdown subset used by docs/*.md: front matter, H1-H3,
paragraphs, bullet/numbered lists, pipe tables, images, captions and fenced code.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

NAVY = "10233F"
INK = "1B2B45"
MUTED = "62748C"
BLUE = "2F6BFF"
TEAL = "12A896"
BORDER = "D7E2F0"
PALE = "F4F7FC"
WHITE = "FFFFFF"
BODY_FONT_CN = "宋体"
HEAD_FONT_CN = "微软雅黑"
LATIN = "Times New Roman"
HEAD_LATIN = "Segoe UI"
CONTENT_WIDTH_CM = 16.1


def rgb(value: str) -> RGBColor:
    return RGBColor.from_string(value)


def set_run_font(run, name_cn: str = BODY_FONT_CN, name_latin: str = LATIN, size: float = 10.5,
                 bold: bool | None = None, color: str | None = None, italic: bool | None = None):
    run.font.name = name_latin
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color:
        run.font.color.rgb = rgb(color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), name_latin)
    rfonts.set(qn("w:hAnsi"), name_latin)
    rfonts.set(qn("w:eastAsia"), name_cn)


def shade(el_pr, fill: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tag = el_pr.tag
    if tag == qn("w:pPr"):
        successors = ["w:tabs", "w:suppressAutoHyphens", "w:spacing", "w:ind", "w:jc", "w:rPr", "w:sectPr"]
    elif tag == qn("w:tcPr"):
        successors = ["w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark"]
    else:
        successors = []
    for successor in successors:
        found = el_pr.find(qn(successor))
        if found is not None:
            found.addprevious(shd)
            return
    el_pr.append(shd)


def p_border(paragraph, edge: str = "bottom", color: str = BORDER, sz: int = 6, space: int = 2):
    ppr = paragraph._p.get_or_add_pPr()
    borders = ppr.find(qn("w:pBdr"))
    if borders is None:
        borders = OxmlElement("w:pBdr")
        inserted = False
        for successor in ("w:shd", "w:tabs", "w:suppressAutoHyphens", "w:spacing", "w:ind", "w:jc", "w:rPr", "w:sectPr"):
            found = ppr.find(qn(successor))
            if found is not None:
                found.addprevious(borders)
                inserted = True
                break
        if not inserted:
            ppr.append(borders)
    b = OxmlElement(f"w:{edge}")
    b.set(qn("w:val"), "single")
    b.set(qn("w:sz"), str(sz))
    b.set(qn("w:space"), str(space))
    b.set(qn("w:color"), color)
    borders.append(b)


def add_field(paragraph, instr: str, placeholder: str = "1"):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    run._r.append(begin)
    run2 = paragraph.add_run()
    instr_el = OxmlElement("w:instrText")
    instr_el.set(qn("xml:space"), "preserve")
    instr_el.text = f" {instr} "
    run2._r.append(instr_el)
    run3 = paragraph.add_run()
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    run3._r.append(sep)
    run4 = paragraph.add_run(placeholder)
    run5 = paragraph.add_run()
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run5._r.append(end)
    for r in (run4,):
        set_run_font(r, size=8.5, color=MUTED)


def set_cell_margins(cell, top=60, start=85, bottom=60, end=85):
    tc = cell._tc
    tcpr = tc.get_or_add_tcPr()
    tcmar = tcpr.first_child_found_in("w:tcMar")
    if tcmar is None:
        tcmar = OxmlElement("w:tcMar")
        inserted = False
        for successor in ("w:textDirection", "w:tcFitText", "w:vAlign", "w:hideMark"):
            found = tcpr.find(qn(successor))
            if found is not None:
                found.addprevious(tcmar)
                inserted = True
                break
        if not inserted:
            tcpr.append(tcmar)
    for m, v in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tcmar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tcmar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_table_borders(table, color=BORDER, size=4):
    tblpr = table._tbl.tblPr
    borders = tblpr.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tblpr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)


def set_fixed_table_layout(table):
    tblpr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblpr.append(layout)


def mark_header_row(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def no_split(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    trpr.append(el)


TOKEN_RE = re.compile(r"(\*\*.*?\*\*|`.*?`|\[[^\]]+\]\([^)]+\))")


def add_inline(paragraph, text: str, size: float = 10.5, color: str = INK, bold: bool = False):
    """Add text with basic **bold**, `code`, and [label](url) support."""
    for token in TOKEN_RE.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            set_run_font(run, size=size, color=color, bold=True)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            set_run_font(run, name_cn="等线", name_latin="Consolas", size=max(8.2, size - 1), color="174EA6")
        elif token.startswith("[") and "](" in token:
            label, url = token[1:-1].split("](", 1)
            run = paragraph.add_run(label)
            set_run_font(run, size=size, color=BLUE, bold=bold)
        else:
            run = paragraph.add_run(token)
            set_run_font(run, size=size, color=color, bold=bold)


def parse_front_matter(text: str):
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            meta = {}
            for line in parts[1].splitlines():
                if ":" in line:
                    key, value = line.split(":", 1)
                    meta[key.strip()] = value.strip()
            return meta, parts[2].lstrip("\n")
    return {}, text


def parse_blocks(body: str):
    lines = body.splitlines()
    blocks = []
    i = 0
    p = []
    def flush_p():
        nonlocal p
        if p:
            blocks.append(("p", " ".join(x.strip() for x in p)))
            p = []
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            flush_p()
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            blocks.append(("code", "\n".join(code)))
            i += 1
            continue
        if not line.strip():
            flush_p()
            i += 1
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", line)
        if m:
            flush_p()
            blocks.append(("h" + str(len(m.group(1))), m.group(2).strip()))
            i += 1
            continue
        m = re.match(r"^!\[(.*?)\]\((.*?)\)\s*$", line)
        if m:
            flush_p()
            blocks.append(("img", (m.group(1), m.group(2))))
            i += 1
            continue
        if line.startswith("|"):
            flush_p()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i].strip())
                i += 1
            blocks.append(("table", rows))
            continue
        if line.startswith(">"):
            flush_p()
            q = []
            while i < len(lines) and lines[i].startswith(">"):
                q.append(lines[i].lstrip(">").strip())
                i += 1
            blocks.append(("quote", " ".join(q)))
            continue
        if re.match(r"^[-*]\s+", line):
            flush_p()
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i]):
                items.append(re.sub(r"^[-*]\s+", "", lines[i]))
                i += 1
            blocks.append(("ul", items))
            continue
        if re.match(r"^\d+\.\s+", line):
            flush_p()
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i]):
                items.append(lines[i])
                i += 1
            blocks.append(("ol", items))
            continue
        p.append(line)
        i += 1
    flush_p()
    return blocks


def cell_text(text: str) -> str:
    return re.sub(r"`|\*\*", "", text).strip()


def add_table(doc, raw_rows):
    def cells(line):
        return [x.strip() for x in line.strip().strip("|").split("|")]
    rows = [cells(x) for x in raw_rows]
    # Drop the Markdown separator row.
    rows = [r for r in rows if not all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in r)]
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    for r in rows:
        r.extend([""] * (ncols - len(r)))
    # A few wide, human-designed tables need explicit widths: average character
    # length would starve short labels such as "通过（样本范围内）".
    header_key = tuple(cell_text(c) for c in rows[0])
    width_overrides = {
        ("编号", "功能", "结果", "已验证的关键事实"): [1.0, 2.4, 2.0, 10.7],
        ("功能", "验收结论", "代表性依据"): [2.6, 2.0, 11.5],
        ("题目", "实际变化", "风险等级", "旧版要点", "新版要点", "新版 Token"): [3.0, 2.7, 1.9, 2.9, 3.1, 2.5],
        ("场景", "变更性质", "题数", "预期需复核", "常规清单选中", "高优先级选中"): [3.3, 3.3, 1.2, 2.2, 2.9, 3.2],
        ("方法", "选中复核", "命中 TP", "误报 FP", "漏检 FN", "查准率", "查全率", "预计少调用"): [4.4, 1.5, 1.5, 1.5, 1.5, 1.6, 1.6, 2.5],
    }
    # Relative widths from average plain-text length with sensible bounds.
    weights = []
    for j in range(ncols):
        lens = [len(cell_text(r[j])) for r in rows[1:]] or [8]
        avg = sum(lens) / len(lens)
        weights.append(max(4.0, min(34.0, avg)))
    # Respect short ID / serial columns.
    min_cms = 1.25 if ncols >= 5 else 1.6
    widths = [max(min_cms, CONTENT_WIDTH_CM * w / sum(weights)) for w in weights]
    if header_key in width_overrides and len(width_overrides[header_key]) == ncols:
        widths = width_overrides[header_key]
    else:
        scale = CONTENT_WIDTH_CM / sum(widths)
        widths = [w * scale for w in widths]
    font_size = 8.4 if ncols >= 6 else (8.8 if ncols == 5 else 9.0)
    table = doc.add_table(rows=len(rows), cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_fixed_table_layout(table)
    set_table_borders(table)
    mark_header_row(table.rows[0])
    for j, w in enumerate(widths):
        table.columns[j].width = Cm(w)
    for ri, row in enumerate(rows):
        tr = table.rows[ri]
        if ri > 0:
            no_split(tr)
        for ci, value in enumerate(row):
            cell = tr.cells[ci]
            cell.width = Cm(widths[ci])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            tcpr = cell._tc.get_or_add_tcPr()
            if ri == 0:
                shade(tcpr, NAVY)
            elif ri % 2 == 0:
                shade(tcpr, "F3F7FC")
            para = cell.paragraphs[0]
            para.paragraph_format.space_before = Pt(0)
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = 1.12
            if ri == 0:
                para.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_inline(para, value, size=font_size, color=WHITE if ri == 0 else INK, bold=(ri == 0))
    spacer(doc, 4)


def spacer(doc, points=4, keep_next=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = Pt(points)
    p.paragraph_format.keep_with_next = keep_next
    return p


def add_page_number(doc, meta: dict):
    section = doc.sections[0]
    section.different_first_page_header_footer = True
    header = section.header
    hp = header.paragraphs[0]
    hp.paragraph_format.space_after = Pt(0)
    r = hp.add_run("Knowledge Assistant  ·  " + meta.get("kind", "项目文档") +
                   "  |  " + meta.get("version", "") + "  |  " + meta.get("date", ""))
    set_run_font(r, size=8, color=MUTED)
    p_border(hp, "bottom", BORDER, 4, 3)
    footer = section.footer
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.space_before = Pt(0)
    r = fp.add_run(meta.get("title", ""))
    set_run_font(r, size=8, color=MUTED)
    r = fp.add_run("  ·  ")
    set_run_font(r, size=8, color=MUTED)
    r = fp.add_run("第 ")
    set_run_font(r, size=8.5, color=MUTED)
    add_field(fp, "PAGE", "2")
    r = fp.add_run(" 页")
    set_run_font(r, size=8.5, color=MUTED)
    p_border(fp, "top", BORDER, 4, 4)


def style_headings(doc):
    specs = {
        "Heading 1": (19, NAVY, True, 0, 11, HEAD_LATIN),
        "Heading 2": (14, NAVY, True, 14, 5, HEAD_LATIN),
        "Heading 3": (11.5, "1E4ED8", True, 9, 4, HEAD_LATIN),
    }
    for name, (size, color, bold, before, after, latin) in specs.items():
        st = doc.styles[name]
        st.font.name = latin
        st.font.size = Pt(size)
        st.font.bold = bold
        st.font.color.rgb = rgb(color)
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.08
        rpr = st.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.insert(0, rf)
        rf.set(qn("w:ascii"), latin)
        rf.set(qn("w:hAnsi"), latin)
        rf.set(qn("w:eastAsia"), HEAD_FONT_CN)


def build(md_path: Path, docx_path: Path, cover_path: Path, toc_pages: dict[str, str] | None,
          continuous: bool = False):
    raw = md_path.read_text(encoding="utf-8")
    meta, body = parse_front_matter(raw)
    toc_pages = toc_pages or {}
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin, sec.bottom_margin = Cm(2.15), Cm(1.95)
    sec.left_margin = sec.right_margin = Cm(2.45)
    sec.header_distance, sec.footer_distance = Cm(0.9), Cm(0.85)
    sec.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = LATIN
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = rgb(INK)
    normal.paragraph_format.line_spacing = 1.55
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    rf = normal.element.get_or_add_rPr().find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        normal.element.get_or_add_rPr().insert(0, rf)
    rf.set(qn("w:ascii"), LATIN)
    rf.set(qn("w:hAnsi"), LATIN)
    rf.set(qn("w:eastAsia"), BODY_FONT_CN)
    style_headings(doc)
    add_page_number(doc, meta)

    # ---------------- cover ----------------
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_before = Pt(0)
    cp.paragraph_format.space_after = Pt(0)
    cp.paragraph_format.line_spacing = 1
    cp.add_run().add_picture(str(cover_path), width=Cm(16.18))
    doc.add_page_break()

    # ---------------- contents ----------------
    blocks = parse_blocks(body)
    headings = [(kind, text) for kind, text in blocks if kind in ("h1", "h2")]
    tp = doc.add_paragraph()
    tp.paragraph_format.space_before = Pt(10)
    tp.paragraph_format.space_after = Pt(2)
    r = tp.add_run("目  录")
    set_run_font(r, name_cn=HEAD_FONT_CN, name_latin=HEAD_LATIN, size=24, bold=True, color=NAVY)
    ep = doc.add_paragraph()
    ep.paragraph_format.space_after = Pt(10)
    r = ep.add_run("CONTENTS")
    set_run_font(r, name_cn=HEAD_FONT_CN, name_latin=HEAD_LATIN, size=8.5, bold=True, color=BLUE)
    p_border(ep, "bottom", BLUE, 10, 5)
    for idx, (kind, title) in enumerate(headings):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.03
        pf.space_before = Pt(2.5 if kind == "h1" else 0)
        pf.space_after = Pt(0)
        pf.left_indent = Cm(0 if kind == "h1" else 0.76)
        pf.first_line_indent = Cm(0)
        pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.tab_stops.add_tab_stop(Cm(CONTENT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        clean = re.sub(r"`|\*\*", "", title)
        r = p.add_run(clean)
        set_run_font(r, name_cn=HEAD_FONT_CN if kind == "h1" else BODY_FONT_CN,
                     name_latin=HEAD_LATIN if kind == "h1" else LATIN,
                     size=10.4 if kind == "h1" else 8.8, bold=(kind == "h1"),
                     color=NAVY if kind == "h1" else INK)
        page = str(toc_pages.get(clean, "00"))
        r = p.add_run("\t" + page)
        set_run_font(r, name_cn=BODY_FONT_CN, size=8.8 if kind == "h2" else 9.6, color=MUTED)
    doc.add_page_break()

    # ---------------- body ----------------
    first_h1 = True
    for kind, value in blocks:
        if kind in ("h1", "h2", "h3"):
            value = re.sub(r"`|\*\*", "", value)
        if kind == "h1":
            p = doc.add_paragraph(style="Heading 1")
            if not first_h1 and not continuous:
                p.paragraph_format.page_break_before = True
            if not first_h1 and continuous:
                p.paragraph_format.space_before = Pt(18)
            first_h1 = False
            # page_break_before plus spacing can leave the visual top gap; keep it small
            if not continuous:
                p.paragraph_format.space_before = Pt(0)
            run = p.add_run(value)
            set_run_font(run, name_cn=HEAD_FONT_CN, name_latin=HEAD_LATIN, size=19, bold=True, color=NAVY)
            p_border(p, "bottom", BLUE, 12, 6)
        elif kind == "h2":
            p = doc.add_paragraph(style="Heading 2")
            run = p.add_run(value)
            set_run_font(run, name_cn=HEAD_FONT_CN, name_latin=HEAD_LATIN, size=14, bold=True, color=NAVY)
        elif kind == "h3":
            p = doc.add_paragraph(style="Heading 3")
            run = p.add_run(value)
            set_run_font(run, name_cn=HEAD_FONT_CN, name_latin=HEAD_LATIN, size=11.5, bold=True, color="1E4ED8")
        elif kind == "p":
            p = doc.add_paragraph()
            add_inline(p, value)
        elif kind in ("ul", "ol"):
            for idx, item in enumerate(value, 1):
                p = doc.add_paragraph()
                pf = p.paragraph_format
                pf.left_indent = Cm(0.72)
                pf.first_line_indent = Cm(-0.42)
                pf.space_after = Pt(3)
                pf.line_spacing = 1.45
                pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                if kind == "ul":
                    marker = "•  "
                    content = item
                else:
                    m = re.match(r"^(\d+)\.\s+(.*)$", item)
                    marker = (m.group(1) if m else str(idx)) + ".  "
                    content = m.group(2) if m else item
                run = p.add_run(marker)
                set_run_font(run, size=10.5, color=BLUE, bold=True)
                add_inline(p, content)
        elif kind == "quote":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(9)
            p.paragraph_format.line_spacing = 1.3
            r = p.add_run(value)
            set_run_font(r, size=8.8, color=MUTED, italic=False)
        elif kind == "img":
            alt, rel = value
            img_path = (md_path.parent / rel).resolve()
            with Image.open(img_path) as im:
                iw, ih = im.size
            width_cm = 15.8
            if "agent-insight-host" in rel:
                width_cm = 13.2
            elif "local-chat-feedback" in rel:
                width_cm = 12.2
            elif "impact-detail-crop" in rel:
                width_cm = 15.1
            # Keep very tall images inside a page's usable height.
            max_h_cm = 19.2
            if width_cm * ih / iw > max_h_cm:
                width_cm = max_h_cm * iw / ih
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.line_spacing = 1
            p.add_run().add_picture(str(img_path), width=Cm(width_cm))
        elif kind == "table":
            add_table(doc, value)
        elif kind == "code":
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(0.25)
            pf.right_indent = Cm(0.15)
            pf.space_before = Pt(3)
            pf.space_after = Pt(9)
            pf.line_spacing = 1.14
            pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.keep_together = True
            ppr = p._p.get_or_add_pPr()
            shade(ppr, "F1F5FB")
            p_border(p, "left", BLUE, 16, 8)
            for i, line in enumerate(value.splitlines()):
                if i:
                    p.add_run().add_break()
                r = p.add_run(line if line else " ")
                set_run_font(r, name_cn="等线", name_latin="Consolas", size=8.1, color="1D3557")

    doc.core_properties.title = meta.get("title", md_path.stem)
    doc.core_properties.subject = meta.get("subtitle", "")
    doc.core_properties.author = meta.get("team", "Knowledge Assistant Team")
    doc.core_properties.keywords = "知识库问答, RAG, Agent Insight, 引用溯源, 动态知识核验"
    doc.core_properties.comments = "Generated from the repository's Markdown source with python-docx."
    docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(docx_path)
    print(f"saved {docx_path.name}: {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--md", type=Path, required=True)
    parser.add_argument("--docx", type=Path, required=True)
    parser.add_argument("--cover", type=Path, required=True)
    parser.add_argument("--toc-pages", type=Path)
    parser.add_argument("--continuous", action="store_true", help="Do not force each H1 onto a new page")
    args = parser.parse_args()
    toc = json.loads(args.toc_pages.read_text(encoding="utf-8")) if args.toc_pages and args.toc_pages.exists() else {}
    build(args.md.resolve(), args.docx.resolve(), args.cover.resolve(), toc, args.continuous)


if __name__ == "__main__":
    main()
