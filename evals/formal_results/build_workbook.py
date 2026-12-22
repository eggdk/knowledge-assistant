"""Build a formatted, charted workbook of the formal test and experiment results."""
from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DATA = json.loads((HERE / "measurements.json").read_text(encoding="utf-8"))
OUT = ROOT / "docs" / "正式测试与实验结果.xlsx"

NAVY = "10233F"
BLUE = "2F6BFF"
TEAL = "12A896"
AMBER = "E99A2D"
ROSE = "E15668"
PURPLE = "7C5CE5"
INK = "1B2B45"
MUTED = "62748C"
BORDER = "D7E2F0"
PALE = "F5F8FD"
PALE_BLUE = "EAF1FF"
PALE_TEAL = "E7F7F4"
PALE_AMBER = "FFF3E2"
WHITE = "FFFFFF"
FONT_CN = "Microsoft YaHei"
FONT_MONO = "Consolas"
thin = Side(style="thin", color=BORDER)
BORDER_ALL = Border(left=thin, right=thin, top=thin, bottom=thin)


def fill(hex_color):
    return PatternFill("solid", fgColor=hex_color)


def title(ws, text, end_col, subtitle=None):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=end_col)
    c = ws.cell(1, 1, text)
    c.font = Font(name=FONT_CN, size=19, bold=True, color=WHITE)
    c.fill = fill(NAVY)
    c.alignment = Alignment(vertical="center", horizontal="left", indent=1)
    ws.row_dimensions[1].height = 38
    if subtitle:
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=end_col)
        c = ws.cell(2, 1, subtitle)
        c.font = Font(name=FONT_CN, size=9.5, color=MUTED)
        c.alignment = Alignment(vertical="center", horizontal="left", indent=1)
        ws.row_dimensions[2].height = 22


def header_row(ws, row, values, fill_color=NAVY):
    for j, value in enumerate(values, 1):
        c = ws.cell(row, j, value)
        c.font = Font(name=FONT_CN, size=9.5, bold=True, color=WHITE)
        c.fill = fill(fill_color)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER_ALL
    ws.row_dimensions[row].height = 30


def data_cell(c, *, fill_color=None, bold=False, color=INK, size=9.5, h="left", wrap=True, mono=False):
    c.font = Font(name=FONT_MONO if mono else FONT_CN, size=size, bold=bold, color=color)
    c.alignment = Alignment(horizontal=h, vertical="center", wrap_text=wrap)
    c.border = BORDER_ALL
    if fill_color:
        c.fill = fill(fill_color)


def widths(ws, mapping):
    for col, value in mapping.items():
        ws.column_dimensions[col].width = value


def set_grid(ws, first_row, last_row, first_col, last_col, fills=None, heights=None):
    for r in range(first_row, last_row + 1):
        for cidx in range(first_col, last_col + 1):
            c = ws.cell(r, cidx)
            c.border = BORDER_ALL
            if c.font.name is None:
                c.font = Font(name=FONT_CN, size=9.5, color=INK)
            if fills and r in fills:
                c.fill = fill(fills[r])
            if heights and r in heights:
                ws.row_dimensions[r].height = heights[r]


wb = Workbook()
# =====================================================================
# 01 概览
# =====================================================================
ws = wb.active
ws.title = "01 概览"
ws.sheet_view.showGridLines = False
title(ws, "Knowledge Assistant｜正式测试与实验结果", 5,
      "被测版本 main@2182868  ·  2026-12-22  ·  开源社区实践课程任务三  ·  季鼎凯（A 岗） / 郑宇轩（B 岗）")
ws.freeze_panes = "A8"
widths(ws, {"A": 29, "B": 49, "C": 62, "D": 3, "E": 3})

meta_rows = [
    (4, "课程", "开源社区实践课程 · 任务三 问答小助手（知识库问答插件）"),
    (5, "验收版本", "本地 main@2182868，较 origin/main 领先 2 个提交"),
    (6, "环境", "Windows 11 · Python 3.12.16 · Node 24.22.3 · FastAPI 0.156.8 · SQLite · qwen3.7-plus"),
    (7, "口径", "开发集指标、真实模型小样本、实际节省与推算节省严格区分；完整解释见「07 来源与口径」"),
]
for r, k, v in meta_rows:
    ws.cell(r, 1, k).font = Font(name=FONT_CN, size=10, bold=True, color=MUTED)
    ws.cell(r, 1).alignment = Alignment(vertical="center")
    ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3)
    ws.cell(r, 2, v).font = Font(name=FONT_CN, size=10, color=INK)
    ws.cell(r, 2).alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[r].height = 21

ws.merge_cells("A9:C9")
c = ws["A9"]
c.value = "关键结果速览"
c.font = Font(name=FONT_CN, size=13, bold=True, color=WHITE)
c.fill = fill(BLUE)
c.alignment = Alignment(vertical="center", indent=1)
ws.row_dimensions[9].height = 25

live_agg = DATA["live_impact"]["aggregate"]
results = [
    ("课程功能验收", "8 / 8", "在已覆盖场景与验收样本范围内通过", TEAL),
    ("后端 pytest", "119 通过 · 1 跳过 · 0 失败", "约 9.91 秒；跳过项：Windows 账户不支持符号链接，未计为通过", BLUE),
    ("前端检查", "类型检查 + 构建 + 4 组脚本 全通过", "Vite 对独立 embed.js 的提示为预期加载方式", TEAL),
    ("检索 Top-5（固定开发集 18 道有答案题）", "17 / 18 = 94.4%", "独立验收集 5/5；无答案题均非零候选，需模型拒答", BLUE),
    ("40 题离线：引用+检索快照保守清单", "Recall 100% · Precision 75.76%", "选中 33、命中 25、误报 8、漏检 0；预计少调用 7 次", TEAL),
    ("40 题离线：仅高优先级", "Recall 100% · Precision 100%", "开发集内结果，规则看过该数据，需独立验证；预计少调用 15 次（37.5%）", AMBER),
    ("150 组真实模型对照", f'零漏检 {live_agg["high_true_positive"]}/31 · 高优先级查准率 {live_agg["high_precision"] * 100:.1f}%', f'50 题 × 3 场景；200 次有效调用；仅高风险新版预计省 {live_agg["estimated_new_token_reduction_if_only_high"] * 100:.2f}%，实际全量生成', AMBER),
]
for i, (label, value, note, accent) in enumerate(results, start=10):
    data_cell(ws.cell(i, 1, label), fill_color=PALE, bold=True, color=NAVY, size=10)
    data_cell(ws.cell(i, 2, value), fill_color=WHITE, bold=True, color=accent, size=10.2)
    data_cell(ws.cell(i, 3, note), fill_color=WHITE, color=MUTED, size=9.5)
    ws.cell(i, 1).border = Border(left=Side(style="thick", color=accent), right=thin, top=thin, bottom=thin)
    ws.row_dimensions[i].height = 35

ws.merge_cells("A19:C19")
c = ws["A19"]
c.value = "工作簿导航"
c.font = Font(name=FONT_CN, size=12.5, bold=True, color=NAVY)
c.fill = fill(PALE_BLUE)
c.alignment = Alignment(vertical="center", indent=1)
ws.row_dimensions[19].height = 25
nav = [
    ("02 自动化测试", "119/1/0 后端结果、前端六项与未覆盖边界"),
    ("03 功能验收", "课程八项功能的验收结论与关键依据"),
    ("04 检索评测", "四组固定题的 Top-1、Top-5 与负例候选情况"),
    ("05 离线影响实验", "四方法对照、八场景误差来源与开发集说明"),
    ("06 真实模型实验", "L01–L08 新旧答案、Token、耗时与汇总"),
    ("07 来源与口径", "可复现文件路径、公式定义、不可外推的边界"),
]
for i, (name, desc) in enumerate(nav, start=20):
    ws.cell(i, 1, name).font = Font(name=FONT_CN, size=9.8, bold=True, color=BLUE if i % 2 == 0 else TEAL)
    ws.cell(i, 1).alignment = Alignment(vertical="center")
    ws.merge_cells(start_row=i, start_column=2, end_row=i, end_column=3)
    ws.cell(i, 2, desc).font = Font(name=FONT_CN, size=9.6, color=INK)
    ws.cell(i, 2).alignment = Alignment(vertical="center")
    ws.row_dimensions[i].height = 21

# =====================================================================
# 02 自动化测试
# =====================================================================
ws = wb.create_sheet("02 自动化测试")
ws.sheet_view.showGridLines = False
ws.freeze_panes = "A5"
title(ws, "自动化回归与前端检查", 5, "重跑日期 2026-12-22；后端与前端均在本地原始环境中执行")
header_row(ws, 4, ["类别", "检查项", "命令 / 范围", "结果", "备注"])
rows = [
    ("后端", "pytest 完整回归", "python -X utf8 -m pytest -q -rs -p no:cacheprovider", "119 passed, 1 skipped, 0 failed (9.91s)",
     "跳过：test_directory_scan.py:33，Windows 账户不支持符号链接；Starlette/httpx 弃用警告不影响结果"),
    ("前端", "TypeScript 类型检查", "pnpm typecheck  (tsc --noEmit)", "通过，退出码 0", "无类型错误"),
    ("前端", "Vite 生产构建", "pnpm build", "通过，42 个模块，约 517ms", "独立 embed.js 非 module 提示符合预期；dist 含管理/演示/插件页"),
    ("前端", "回答反馈检查", "node scripts/check-answer-feedback.mjs", "通过", "请求编码、直接评价、备注、204 空响应、错误与断网"),
    ("前端", "嵌入边界检查", "node scripts/check-embed.mjs", "通过", "重复加载、子路径、消息过滤、卸载与重挂载"),
    ("前端", "文件管理回归", "node scripts/check-file-management.mjs", "通过", "格式/路径/大小/目录、删除、版本详情与问答对"),
    ("前端", "历史核验回归", "node scripts/check-answer-impact.mjs", "通过", "六接口、筛选排序、审核条件、批量边界、错误提示"),
]
for ri, row in enumerate(rows, start=5):
    for ci, val in enumerate(row, start=1):
        data_cell(ws.cell(ri, ci, val), fill_color=WHITE if ri % 2 else PALE, bold=(ci in (1, 4)), color=(TEAL if ci == 4 and val.startswith(("通过", "119")) else INK))
    ws.row_dimensions[ri].height = 35 if ri in (5, 9, 10) else 29
widths(ws, {"A": 11, "B": 21, "C": 52, "D": 28, "E": 68})
ws.cell(14, 1, "未计为通过").font = Font(name=FONT_CN, size=10, bold=True, color=ROSE)
ws.merge_cells("A14:E14")
ws.cell(14, 1, "未计为通过：symlink 测试因环境能力跳过，不能当通过；跨平台 CI 与另一台电脑复现待补。").font = Font(name=FONT_CN, size=10, color="A62E40")
ws.cell(14, 1).fill = fill("FDECEF")
ws.cell(14, 1).alignment = Alignment(vertical="center", indent=1)
ws.row_dimensions[14].height = 25

# =====================================================================
# 03 功能验收
# =====================================================================
ws = wb.create_sheet("03 功能验收")
ws.sheet_view.showGridLines = False
ws.freeze_panes = "A5"
title(ws, "课程八项功能验收", 4, "验收结论均为「已覆盖场景与样本范围内」；详细证据见 docs/最终功能验收记录.md 与正式测试报告")
header_row(ws, 4, ["编号", "功能", "结论", "已覆盖的关键依据"])
acc = [
    (1, "知识库创建", "通过", "CLI 与网页建库、目录/上传均可；MD/TXT/DOCX/XLSX/文本 PDF 解析检索；支持选择性导入、部分成功与失败隔离"),
    (2, "知识库管理", "通过", "新增、列表、详情、版本、下载、删除、重传恢复、问答对编辑与并发 409 通过回归和前端联调"),
    (3, "增量同步与问答对", "通过", "同内容不变，变化新增版本；删除隐藏并保留历史；问答对是版本化可检索文档；真实核验读取 v3 证据"),
    (4, "插件与多轮", "通过", "真实宿主悬浮化加载；流式问答正确；以最近历史追问“那它每页显示几条？”继承上下文"),
    (5, "回答准确性与引用", "通过（样本范围内）", "宿主最新回答带 2 条可展开引用；钉钉同步问题零引用并资料不足；18 题样本中 10 道有答案题核心正确、8 道无答案题拒答"),
    (6, "检索质量与流式", "通过（样本范围内）", "独立 8 题检索中 Top-1/Top-5 5/5；流式 delta 顺序和重试逻辑通过；无答案题仍可能产生候选，需模型判断"),
    (7, "反馈与持续优化", "通过", "有用/无用/备注保存；待补充筛选；带入问答对补录并重新可检索"),
    (8, "Agent Insight 集成", "通过", "在真实登录 /trace、/experiments 验证展示、流式、引用、反馈、切换路由保留会话并更新页面提示"),
]
for ri, (n, name, res, ev) in enumerate(acc, start=5):
    vals = [n, name, res, ev]
    for ci, val in enumerate(vals, start=1):
        data_cell(ws.cell(ri, ci, val), fill_color=WHITE if ri % 2 else PALE, bold=(ci == 2), color=(TEAL if ci == 3 else INK), h="center" if ci in (1, 3) else "left")
    ws.row_dimensions[ri].height = 42 if len(ev) > 36 else 34
widths(ws, {"A": 8, "B": 23, "C": 20, "D": 108})

# =====================================================================
# 04 检索评测
# =====================================================================
ws = wb.create_sheet("04 检索评测")
ws.sheet_view.showGridLines = False
title(ws, "检索评测：答案片段命中与负例候选", 10, "命中表示带标签答案文字出现在 Top-K 候选；无答案题的零命中越低，越说明不能只靠检索阈值拒答")
header_row(ws, 4, ["数据集", "有答案题", "Top-1 命中", "Top-1 率 %", "Top-5 命中", "Top-5 率 %", "无答案题", "零候选", "说明"])
ret = DATA["retrieval"]
labels = ["固定公开文档开发集", "最终验收独立集 A01–A08", "自建演示集", "宽泛问题诊断集"]
for ri, (r, label) in enumerate(zip(ret, labels), start=5):
    vals = [label, r["positive_total"], r["top1"], round(r["top1_rate"] * 100, 1), r["top5"], round(r["top5_rate"] * 100, 1), r["negative_total"], f'{r["negative_no_hit"]}/{r["negative_total"]}' if r["negative_total"] else "—", r["note"]]
    for ci, val in enumerate(vals, start=1):
        data_cell(ws.cell(ri, ci, val), fill_color=WHITE if ri % 2 else PALE, h="center" if ci not in (1, 9) else "left", bold=(ci == 1))
    ws.row_dimensions[ri].height = 30
ws["A10"] = "备注：诊断集无负例；其余三组的零候选均为 0。检索只负责候选，拒答由生成阶段判断。"
ws.merge_cells("A10:I10")
ws["A10"].font = Font(name=FONT_CN, size=9.5, color=MUTED)
ws["A10"].alignment = Alignment(wrap_text=True, vertical="center")
widths(ws, {"A": 26, "B": 11, "C": 12, "D": 11, "E": 12, "F": 11, "G": 11, "H": 10, "I": 48, "J": 3})
chart = BarChart()
chart.type = "col"
chart.grouping = "clustered"
chart.title = "Top-1 / Top-5 命中率（%）"
chart.y_axis.title = "命中率 (%)"
chart.x_axis.title = None
chart.height = 8.0
chart.width = 16
data = Reference(ws, min_col=4, max_col=4, min_row=4, max_row=8)
ws.cell(4, 12, "Top-1 率 %").font = Font(name=FONT_CN, size=9, color=WHITE)
ws.cell(4, 13, "Top-5 率 %").font = Font(name=FONT_CN, size=9, color=WHITE)
ws.cell(4, 12).fill = fill(NAVY); ws.cell(4, 13).fill = fill(NAVY)
for i in range(5, 9):
    ws.cell(i, 12, ws.cell(i, 4).value)
    ws.cell(i, 13, ws.cell(i, 6).value)
chart_data = Reference(ws, min_col=12, max_col=13, min_row=4, max_row=8)
cats = Reference(ws, min_col=1, min_row=5, max_row=8)
chart.add_data(chart_data, titles_from_data=True)
chart.set_categories(cats)
chart.y_axis.scaling.min = 0
chart.y_axis.scaling.max = 100
chart.legend.position = "b"
ws.add_chart(chart, "K4")
widths(ws, {"L": 13, "M": 13})

# =====================================================================
# 05 离线影响实验
# =====================================================================
ws = wb.create_sheet("05 离线影响实验")
ws.sheet_view.showGridLines = False
ws.freeze_panes = "A5"
title(ws, "40 题离线影响检测对照（不调用模型）", 9,
      "8 类模拟场景 × 5 题 = 40 题；预期需复核 25 题；标签与旧回答为人工构造，引用来自实际旧版检索")
header_row(ws, 4, ["方法", "选中复核", "TP", "FP", "FN", "Precision %", "Recall %", "相对全量少调用 %", "预计少调用次数"])
m = DATA["offline_impact"]["methods"]
method_rows = [
    ("full_review", "全量复核（基础方案）"),
    ("file_version", "仅按文件版本变化"),
    ("evidence_check", "引用与检索快照（保守清单）"),
    ("high_priority_only", "仅高优先级子集"),
]
for ri, (key, label) in enumerate(method_rows, start=5):
    v = m[key]
    vals = [label, v["review_count"], v["true_positive"], v["false_positive"], v["false_negative"], round(v["precision"] * 100, 2), round(v["recall"] * 100, 2), round(v["potential_generation_reduction"] * 100, 2), round(v["potential_generation_reduction"] * 40, 1)]
    for ci, val in enumerate(vals, start=1):
        data_cell(ws.cell(ri, ci, val), fill_color=WHITE if ri % 2 else PALE, h="left" if ci == 1 else "center", bold=(ci == 1))
    ws.row_dimensions[ri].height = 26
ws.merge_cells("A10:I10")
ws["A10"] = "注：全量复核查准率 62.5% 等于基础受影响比例 25/40；高优先级 100%/100% 是开发集内结果，规则与阈值看过该数据，不能当作独立泛化。预计少调用按每题命中一次生成折算。"
ws["A10"].font = Font(name=FONT_CN, size=9.5, color="9A5D0F")
ws["A10"].fill = fill(PALE_AMBER)
ws["A10"].alignment = Alignment(wrap_text=True, vertical="center", horizontal="left", indent=1)
ws.row_dimensions[10].height = 37
header_row(ws, 12, ["场景 ID", "变更性质", "题数", "预期需复核", "保守清单选中", "高优先级选中", "常规误报来源", "漏检", "说明"])
for ri, sc in enumerate(DATA["offline_impact"]["scenarios"], start=13):
    expected = sc["expected_impact"]
    flagged = sc["flagged_by_evidence_check"]
    fp = max(0, flagged - expected)
    fn = max(0, expected - flagged)
    note = "原文内容/删档变化" if expected else ("候选/语料变化导致常规复核" if flagged else "当前比较未变化")
    vals = [sc["scenario"], sc["change"], sc["questions"], expected, flagged, sc["high_priority"], fp, fn, note]
    for ci, val in enumerate(vals, start=1):
        data_cell(ws.cell(ri, ci, val), fill_color=WHITE if ri % 2 else PALE, h="left" if ci in (1, 2, 9) else "center", bold=(ci == 1))
    ws.row_dimensions[ri].height = 25
ws.merge_cells("A22:I22")
ws["A22"] = "误差分析：文件版本规则漏掉 new_evidence / new_conflict 共 10 题；保守清单 8 个误报全部在常规等级（moved 5、unrelated_edit 2、untouched 1），高风险不受影响。"
ws["A22"].font = Font(name=FONT_CN, size=9.3, color=MUTED)
ws["A22"].alignment = Alignment(wrap_text=True, vertical="center")
ws.row_dimensions[22].height = 30
widths(ws, {"A": 19, "B": 22, "C": 8, "D": 12, "E": 13, "F": 13, "G": 14, "H": 8, "I": 33, "J": 3})
chart = BarChart()
chart.type = "col"
chart.title = "各方法 Precision / Recall（%）"
chart.y_axis.title = "百分比 (%)"
chart.y_axis.scaling.min = 0
chart.y_axis.scaling.max = 100
chart.height = 8.6
chart.width = 18.5
# Helper numeric series in L/M, used only for chart source.
ws.cell(4, 12, "Precision %").fill = fill(NAVY); ws.cell(4, 13, "Recall %").fill = fill(NAVY)
for i in range(5, 9):
    ws.cell(i, 12, ws.cell(i, 6).value)
    ws.cell(i, 13, ws.cell(i, 7).value)
chart.add_data(Reference(ws, min_col=12, max_col=13, min_row=4, max_row=8), titles_from_data=True)
chart.set_categories(Reference(ws, min_col=1, min_row=5, max_row=8))
chart.legend.position = "b"
ws.add_chart(chart, "K4")
widths(ws, {"L": 13, "M": 13})

# =====================================================================
# 06 真实模型实验
# =====================================================================
ws = wb.create_sheet("06 真实模型实验")
ws.sheet_view.showGridLines = False
ws.freeze_panes = "C5"
title(ws, "真实模型扩展验证：50 题 × 3 个修订场景（agentplan/deepseek-v4-flash）", 16,
      "固定公开文档 + 3 个独立修订场景；50 道基线（50 次）+ 150 组新版（150 次）= 200 次有效调用；42 道有答案 + 8 道无答案")
headers = ["ID（题@场景）", "问题", "页面", "预期受影响", "风险分级", "影响原因", "旧版回答", "新版回答", "旧状态", "新状态", "旧 Token", "新 Token", "旧秒", "新秒", "旧版引用", "新版引用"]
header_row(ws, 4, headers)
live = DATA["live_impact"]
for ri, r in enumerate(live["records"], start=5):
    reasons = ", ".join(r["reasons"]) if r["reasons"] else "—"
    def cites(arr):
        return "；".join(f'{c["path"]} v{c["version"]} L{c["start_line"]}-{c["end_line"]}' for c in arr) or "—"
    vals = [r["id"], r["question"], r["page"], "是" if r["expected_impact"] else "否", r["priority"], reasons, r["old_answer"], r["new_answer"], r["old_answer_status"], r["new_answer_status"], r["old_tokens"], r["new_tokens"], r["old_seconds"], r["new_seconds"], cites(r["old_citations"]), cites(r["new_citations"])]
    for ci, val in enumerate(vals, start=1):
        data_cell(ws.cell(ri, ci, val), fill_color=WHITE if ri % 2 else PALE, bold=(ci == 1), h="left" if ci in (2, 6, 7, 8, 15, 16) else "center", size=8.4 if ci not in (2, 6, 7, 8, 15, 16) else 8.0)
    ws.row_dimensions[ri].height = 27
    c = ws.cell(ri, 5)
    c.font = Font(name=FONT_CN, size=9.0, bold=True, color=WHITE)
    c.fill = fill({"high": "B4530A", "medium": "8A690B", "none": "55758A"}.get(c.value, INK))
# summary after the 150 detail rows
summary_start = 5 + len(live["records"]) + 2
ws.cell(summary_start, 1, "汇总指标（150 组新旧对照；200 次保留结果的有效调用）").font = Font(name=FONT_CN, size=12.5, bold=True, color=WHITE)
ws.merge_cells(start_row=summary_start, start_column=1, end_row=summary_start, end_column=8)
ws.cell(summary_start, 1).fill = fill(TEAL)
ws.cell(summary_start, 1).alignment = Alignment(vertical="center", indent=1)
ws.row_dimensions[summary_start].height = 25
agg = live["aggregate"]
o = live["overall"]
summary = [
    ("有效模型调用（保留结果）", f'200 次（50 次基线 + 150 次新版）'),
    ("基线答题质量（人工核对）", "42/42 道有答案题正确；8/8 道无答案题拒答"),
    ("实际受影响题 / 高优先级候选", f'{agg["expected_affected"]}  /  {agg["high_priority"]}'),
    ("高优先级 TP / FP / FN", f'{agg["high_true_positive"]}  /  {agg["high_false_positive"]}  /  {agg["high_false_negative"]}'),
    ("高优先级 Precision / Recall", f'{agg["high_precision"] * 100:.1f}%  /  {agg["high_recall"] * 100:.1f}%'),
    ("新版全量 Token（150 题）/ 仅高风险 Token（33 题）", f'{agg["new_tokens_total"]}  /  {agg["high_new_tokens_total"]}'),
    ("预计少用 Token（占比）", f'{agg["estimated_new_token_saving"]}（{agg["estimated_new_token_reduction_if_only_high"] * 100:.2f}%）'),
    ("新版逐次耗时合计", f'{agg["new_seconds_sum"]:.2f} 秒'),
    ("新版回答质量（31 道受影响题）", "30/31 正确；R3 的 X17 在删除模型注册文档后错误拼入无关超时内容"),
]
for i, (label, value) in enumerate(summary, start=summary_start + 1):
    for col in range(1, 4):
        data_cell(ws.cell(i, col, label if col == 1 else None), fill_color=PALE, bold=True, color=NAVY)
    ws.merge_cells(start_row=i, start_column=1, end_row=i, end_column=3)
    for col in range(4, 10):
        data_cell(ws.cell(i, col, value if col == 4 else None), fill_color=WHITE, bold=True,
                  color=TEAL if i >= summary_start + 5 else INK)
    ws.merge_cells(start_row=i, start_column=4, end_row=i, end_column=9)
    ws.row_dimensions[i].height = 25
note_row = summary_start + len(summary) + 2
ws.cell(note_row, 1, "口径：200 次为保留结果的有效调用，另有 150 次因修订测试脚本/场景文字而弃用的成功调用，不计入任何指标。75.92% 是按实测量推算的潜在节省，不是本轮实际账单下降；实验实际仍生成全部 150 次新版。模型为 agentplan/deepseek-v4-flash（用户提供网关）。31/31 召回是样本内结果；仅余 2 个高优先级误报（引用段落被修订但旧答案仍对）。改进规则是看到本轮错误后在同一数据上重分类，不是独立留出验证；原 72.09% 结果保存在提交 f5fdf99。")
ws.merge_cells(start_row=note_row, start_column=1, end_row=note_row, end_column=16)
c = ws.cell(note_row, 1)
c.fill = fill(PALE_AMBER); c.font = Font(name=FONT_CN, size=10, bold=True, color="9A5D0F")
c.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
ws.row_dimensions[note_row].height = 50
widths(ws, {"A": 12, "B": 38, "C": 11, "D": 10, "E": 11, "F": 30, "G": 44, "H": 44, "I": 17, "J": 17, "K": 10, "L": 10, "M": 8.5, "N": 8.5, "O": 34, "P": 34})
# set tab colors
for sh, col in [("01 概览", NAVY), ("02 自动化测试", BLUE), ("03 功能验收", TEAL), ("04 检索评测", BLUE), ("05 离线影响实验", AMBER), ("06 真实模型实验", PURPLE)]:
    wb[sh].sheet_properties.tabColor = col

# =====================================================================
# 07 来源与口径
# =====================================================================
ws = wb.create_sheet("07 来源与口径")
ws.sheet_view.showGridLines = False
ws.sheet_properties.tabColor = MUTED
title(ws, "来源、公式与不可外推的边界", 4, "所有数字都能回到原始文件；报告与 PPT 由同一份 measurements.json 生成，避免手抄误差")
header_row(ws, 4, ["主题", "内容", "来源 / 文件", "备注"])
sources = [
    ("版本与环境", "main@2182868；Windows 11；Python 3.12.16；Node 24.22.3；FastAPI 0.156.8；扩展验证 agentplan/deepseek-v4-flash；前期 pilot qwen3.7-plus", "docs/正式测试报告.md 第 3 节", "分析时本地 main 领先 origin/main 2 个提交"),
    ("后端测试", "119 passed, 1 skipped, 0 failed，约 9.91 秒", "evals/formal_results/evidence/pytest.txt", "跳过：symlink，Windows 账户限制；Starlette/httpx 弃用警告"),
    ("前端检查", "tsc --noEmit、Vite build、4 组脚本全部通过", "evals/formal_results/evidence/frontend-*.txt、check-*.txt", "embed.js 独立脚本提示为预期"),
    ("检索评测", "开发集 18 正 / 5 负：Top-1 13、Top-5 17；验收 5 正 / 3 负：Top-1/Top-5 5/5", "evals/formal_results/evidence/retrieval-*.txt", "无答案题零候选均为 0；需模型判断拒答"),
    ("40 题离线", "40 题，预期受影响 25；全量 40、文件版本 25、快照保守 33、高优先 25", "evals/formal_results/evidence/offline-impact-rerun.json", "规则看过开发集；高优先双百不代表泛化"),
    ("指标公式", "Precision = TP/(TP+FP)；Recall = TP/(TP+FN)；预计少调用 = 1 − 选中/40", "docs/课程报告.md 第 6.3 节", "TP 真阳、FP 误报、FN 漏检"),
    ("真实模型（扩展·规则改进后）", "50 题 × 3 个独立修订场景 = 150 组；200 次有效调用；31/31 受影响题列为高风险，33 个高风险候选、2 误报（查准率 93.9%）", "evals/agent_insight/live_impact_results.json", "同集错误分析后仅重跑本地检测，无新增模型调用；非独立留出验证"),
    ("真实模型（前期 pilot）", "8 题、16 次调用、22,350 Token、33.72 秒；4/4 高风险命中", "evals/agent_insight/live_impact_results_qwen_pilot.json", "qwen3.7-plus；已不作为扩展验证主结论"),
    ("Token 节省口径（扩展）", "仅高风险新版 56,814 / 全量新版 235,978 → 预计少 75.92%（179,164 Token）", "evals/formal_results/live_impact_large_summary.json", "实验实际生成全部 150 次新版；这是推算，不是实际节省"),
    ("证据审计流", "3 条历史记录（2 高 1 未变），批量生成 2 条，471 Token，审核通过 2 条，复用 2 条无新增调用", "docs/最终功能验收记录.md；storage/final-acceptance/live-reviewed.json", "真实前后端闭环；原始运行库在本机忽略目录"),
    ("已知边界", "无向量语义；扫描 PDF OCR、旧 DOC/XLS 未实现；手动同步；无多租户鉴权；另一台电脑完全复现待做", "docs/课程报告.md 第 8 节；docs/正式测试报告.md 第 8 节", "不能把样本内通过说成任意场景保证"),
    ("聚合与制图", "build_measurements.py → make_figures.py → build_docx.py / build_ppt.py / build_workbook.py", "evals/formal_results/", "仅在重新跑真实模型时会产生费用；建议写新输出文件"),
]
for ri, row in enumerate(sources, start=5):
    for ci, val in enumerate(row, start=1):
        data_cell(ws.cell(ri, ci, val), fill_color=WHITE if ri % 2 else PALE, bold=(ci == 1), color=NAVY if ci == 1 else INK, size=9.3)
    ws.row_dimensions[ri].height = 42 if len(row[1]) > 42 else 34
widths(ws, {"A": 21, "B": 75, "C": 55, "D": 46})

OUT.parent.mkdir(parents=True, exist_ok=True)
wb.properties.title = "Knowledge Assistant｜正式测试与实验结果"
wb.properties.creator = "季鼎凯（A 岗） / 郑宇轩（B 岗）"
wb.save(OUT)
print("saved", OUT)
