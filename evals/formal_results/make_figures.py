"""Generate report/slide figures from measurements.json with Pillow."""
from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
DATA = json.loads((Path(__file__).resolve().parent / "measurements.json").read_text(encoding="utf-8"))
OUT = ROOT / "docs" / "report-assets" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = "#10233F"
INK = "#1B2B45"
MUTED = "#62748C"
BLUE = "#2F6BFF"
BLUE_DARK = "#1E4ED8"
TEAL = "#12A896"
AMBER = "#E99A2D"
ROSE = "#E15668"
PURPLE = "#7C5CE5"
BG = "#F7F9FD"
BORDER = "#DCE6F3"
PALE_BLUE = "#EAF1FF"
PALE_TEAL = "#E7F7F4"
PALE_AMBER = "#FFF3E2"
PALE_ROSE = "#FDECEF"
WHITE = "#FFFFFF"

FONT_REGULAR = r"C:\Windows\Fonts\msyh.ttc"
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_LATIN = r"C:\Windows\Fonts\segoeui.ttf"


class Canvas:
    def __init__(self, w: int, h: int, bg: str = BG, scale: int = 2):
        self.w, self.h, self.s = w, h, scale
        self.img = Image.new("RGB", (w * scale, h * scale), bg)
        self.d = ImageDraw.Draw(self.img)
        self._fonts: dict[tuple[int, bool, bool], ImageFont.FreeTypeFont] = {}

    def p(self, *values):
        return tuple(round(v * self.s) for v in values)

    def font(self, size: int, bold: bool = False, latin: bool = False):
        key = (size, bold, latin)
        if key not in self._fonts:
            path = FONT_LATIN if latin else (FONT_BOLD if bold else FONT_REGULAR)
            self._fonts[key] = ImageFont.truetype(path, round(size * self.s))
        return self._fonts[key]

    def rr(self, box, radius=16, fill=WHITE, outline=None, width=1):
        self.d.rounded_rectangle(self.p(*box), radius=round(radius * self.s), fill=fill,
                                 outline=outline, width=max(1, round(width * self.s)))

    def line(self, xy, fill=BORDER, width=2):
        self.d.line([self.p(*pt) for pt in xy], fill=fill, width=max(1, round(width * self.s)))

    def polygon(self, pts, fill):
        self.d.polygon([self.p(*pt) for pt in pts], fill=fill)

    def ellipse(self, box, fill, outline=None, width=1):
        self.d.ellipse(self.p(*box), fill=fill, outline=outline, width=max(1, round(width * self.s)))

    def text(self, xy, text, size=28, fill=INK, bold=False, anchor="la", max_width=None, spacing=6, latin=False):
        font = self.font(size, bold, latin)
        if max_width:
            text = self.wrap(text, font, max_width * self.s)
        self.d.multiline_text(self.p(*xy), text, fill=fill, font=font, anchor=anchor,
                              spacing=round(spacing * self.s), align="left")

    def wrap(self, text: str, font, max_width: int):
        lines = []
        for paragraph in text.split("\n"):
            line = ""
            for ch in paragraph:
                if font.getlength(line + ch) <= max_width or not line:
                    line += ch
                else:
                    lines.append(line)
                    line = ch
            lines.append(line)
        return "\n".join(lines)

    def arrow(self, x1, y, x2, color=MUTED, width=4, head=12):
        self.line([(x1, y), (x2 - head, y)], color, width)
        self.polygon([(x2, y), (x2 - head, y - head * 0.7), (x2 - head, y + head * 0.7)], color)

    def v_arrow(self, x, y1, y2, color=MUTED, width=4, head=12):
        self.line([(x, y1), (x, y2 - head)], color, width)
        self.polygon([(x, y2), (x - head * 0.7, y2 - head), (x + head * 0.7, y2 - head)], color)

    def save(self, name: str):
        out = self.img.resize((self.w, self.h), Image.Resampling.LANCZOS)
        p = OUT / name
        out.save(p, optimize=True)
        print("saved", p.name, out.size)


def chip(c: Canvas, x, y, text, color, fill, size=22):
    w = c.font(size, True).getlength(text) / c.s + 30
    c.rr((x, y, x + w, y + 42), 21, fill)
    c.text((x + w / 2, y + 20), text, size, color, True, "mm")
    return w


def architecture():
    c = Canvas(1800, 1000)
    # lane labels
    c.rr((28, 28, 1772, 265), 24, WHITE, BORDER)
    c.rr((28, 292, 1772, 752), 24, WHITE, BORDER)
    c.rr((28, 778, 1772, 970), 24, WHITE, BORDER)
    for label, color, fill, y in [
        ("入口", BLUE, PALE_BLUE, 66), ("服务", TEAL, PALE_TEAL, 332), ("数据", PURPLE, "#F0ECFF", 812)
    ]:
        c.rr((52, y, 118, y + 42), 12, fill)
        c.text((85, y + 20), label, 23, color, True, "mm")

    # Entrances
    entrances = [
        (150, 58, 510, "管理员 / CLI", "建库 · 上传 · 问答对 · 核验 · 审核", PALE_BLUE, BLUE),
        (670, 58, 510, "任意网站访客", "embed.js → iframe → 悬浮问答窗口", PALE_BLUE, BLUE),
        (1190, 58, 520, "Agent Insight 宿主", "主布局挂载 · 保留对话 · 页面场景感知", PALE_TEAL, TEAL),
    ]
    for x, y, w, title, sub, fill, accent in entrances:
        c.rr((x, y, x + w, y + 150), 18, fill)
        c.rr((x, y, x + 9, y + 150), 4, accent)
        c.text((x + 28, y + 20), title, 30, NAVY, True)
        c.text((x + 28, y + 72), sub, 22, MUTED, max_width=w - 55)
    # downward connectors
    for x in (405, 925, 1450):
        c.v_arrow(x, 220, 300, "#AFC0D8", 4, 11)

    # Service cards
    services = [
        (150, 318, 470, "文档与版本", "解析 5 种格式\nSHA-256 增量识别\n原件 / 版本 / mdtxt-v2 分块", BLUE, PALE_BLUE),
        (680, 318, 500, "检索与回答", "中文双字 + jieba 双路\n页面场景 · Top-5\n千问生成 · 引用校验 · SSE", TEAL, PALE_TEAL),
        (1240, 318, 470, "质量核验", "检索快照 · 证据比对\n风险分级 · 批量重核\n人工审核 · 过期保护", AMBER, PALE_AMBER),
    ]
    for x, y, w, title, body, accent, fill in services:
        c.rr((x, y, x + w, y + 290), 22, fill)
        c.ellipse((x + 26, y + 28, x + 60, y + 62), accent)
        c.text((x + 43, y + 44), title[0], 18, WHITE, True, "mm")
        c.text((x + 76, y + 27), title, 31, NAVY, True)
        c.text((x + 28, y + 105), body, 24, INK, spacing=13)
    c.arrow(635, 463, 665, "#9CB4D4", 4, 12)
    c.arrow(1197, 463, 1227, "#9CB4D4", 4, 12)

    # external model and optional labels
    c.rr((305, 650, 575, 720), 16, WHITE, "#B8D8D3", 2)
    c.text((440, 685), "百炼 API · qwen3.7-plus", 22, TEAL, True, "mm")
    c.arrow(605, 685, 716, "#9CB4D4", 3, 10)
    c.line([(595, 620), (595, 685), (575, 685)], "#9CB4D4", 3)
    c.rr((735, 650, 1095, 720), 16, WHITE, BORDER, 2)
    c.text((915, 685), "流式 delta → final → answer_id", 22, INK, True, "mm")
    c.rr((1290, 650, 1645, 720), 16, WHITE, BORDER, 2)
    c.text((1467, 685), "审核通过 ≠ 自动写入知识库", 22, AMBER, True, "mm")

    # down connectors
    for x in (390, 905, 1455):
        c.v_arrow(x, 724, 786, "#AFC0D8", 4, 11)

    # storage row
    c.text((150, 800), "SQLite · 本地优先", 28, NAVY, True)
    items = ["原件", "文档版本", "文本块", "回答与反馈", "检索快照", "核验 / 审核"]
    cols = [BLUE, BLUE, TEAL, TEAL, PURPLE, AMBER]
    x = 150
    for label, color in zip(items, cols):
        w = c.font(23).getlength(label) / c.s + 42
        c.rr((x, 858, x + w, 922), 16, "#F5F8FD", BORDER)
        c.ellipse((x + 16, 880, x + 32, 896), color)
        c.text((x + 42, 889), label, 23, INK, False, "lm")
        x += w + 18
    c.text((1510, 902), "单机闭环 · 密钥不出后端", 21, MUTED, False, "rm")
    c.save("architecture.png")


def impact_flow():
    c = Canvas(1800, 710)
    steps = [
        ("01", "记录证据", "保存问题、历史、页面\n场景、Top-5 候选、回答\n及引用快照。", BLUE, PALE_BLUE),
        ("02", "发现变化", "新文件按 SHA-256 识别\n版本；原问题重新检索\n当前有效文档。", BLUE, PALE_BLUE),
        ("03", "定位影响", "比较引用实际文字与\n章节，忽略纯行号变化；\n输出状态、原因、风险。", TEAL, PALE_TEAL),
        ("04", "按需核验", "对选中记录调用模型；\n默认复用当前版本待审\n/ 已通过结果。", AMBER, PALE_AMBER),
        ("05", "审核与回流", "通过 / 驳回 + 备注；\n审核绑定库版本；管理员\n确认后补录问答对。", ROSE, PALE_ROSE),
    ]
    x0, gap, w, y, h = 48, 26, 322, 48, 390
    for i, (num, title, body, accent, fill) in enumerate(steps):
        x = x0 + i * (w + gap)
        c.rr((x, y, x + w, y + h), 22, fill)
        c.rr((x + 22, y + 24, x + 86, y + 88), 20, accent)
        c.text((x + 54, y + 55), num, 25, WHITE, True, "mm", latin=True)
        c.text((x + 24, y + 118), title, 32, NAVY, True)
        c.text((x + 24, y + 190), body, 23, INK, spacing=16)
        if i < len(steps) - 1:
            c.arrow(x + w + 3, y + h / 2, x + w + gap - 3, "#8FA8C8", 4, 9)
    c.rr((48, 490, 580, 562), 18, PALE_TEAL)
    c.text((314, 526), "本地检测 · 不调用模型", 27, TEAL, True, "mm")
    c.line([(66, 482), (1080, 482)], TEAL, 4)
    c.rr((1122, 490, 1752, 562), 18, PALE_AMBER)
    c.text((1437, 526), "生成仅发生于明确选择之后 · 可能产生费用", 26, "#A96813", True, "mm")
    c.text((48, 610), "边界：检测提示“证据需要复核”，并不等同于“旧答案错误”；最终处理仍由管理员确认。", 22, MUTED)
    c.save("impact-flow.png")


def rounded_bar(c: Canvas, x, y, w, h, color, radius=7):
    c.rr((x, y, x + w, y + h), radius, color)


def offline_charts():
    c = Canvas(1800, 860, WHITE)
    # Left chart
    c.text((70, 40), "离线对照：查准率与查全率", 33, NAVY, True)
    c.text((70, 90), "40 道固定题 · 25 道实际受影响 · 不调用模型", 21, MUTED)
    c.rr((620, 91, 650, 106), 3, "#64748B")
    c.text((660, 99), "深色 = 查准率", 18, MUTED, anchor="lm")
    c.rr((810, 91, 840, 106), 3, "#9DB9E8")
    c.text((850, 99), "浅色 = 查全率", 18, MUTED, anchor="lm")
    left, top, width, row_h = 310, 155, 620, 112
    # grid
    for pct in (0, 25, 50, 75, 100):
        gx = left + width * pct / 100
        c.line([(gx, top - 10), (gx, top + row_h * 4 - 20)], "#E9EEF6", 2)
        c.text((gx, top - 28), f"{pct}%", 18, MUTED, anchor="ma", latin=True)
    methods = [
        ("full_review", "全量复核", "#64748B"),
        ("file_version", "按文件版本", BLUE),
        ("evidence_check", "引用 + 检索快照", TEAL),
        ("high_priority_only", "仅高优先级", AMBER),
    ]
    for i, (key, label, color) in enumerate(methods):
        m = DATA["offline_impact"]["methods"][key]
        y = top + i * row_h + 8
        c.text((left - 18, y + 18), label, 23, NAVY, True, anchor="ra")
        for j, (metric, mcolor, name) in enumerate([("precision", color, "查准"), ("recall", "#9DB9E8" if key == "full_review" else "#86D5CA", "查全")]):
            value = m[metric] * 100
            bw = width * value / 100
            rounded_bar(c, left, y + j * 34, max(2, bw), 24, mcolor, 7)
            c.text((left + bw + 10, y + j * 34 + 11), f"{value:.1f}%", 19, INK, True, "lm", latin=True)

    # right: review workload
    rx = 1120
    c.text((rx, 40), "复核工作量与漏检", 33, NAVY, True)
    c.text((rx, 90), "相对全量 40 题，预计少生成的题数", 21, MUTED)
    maxbar = 380
    rows = [
        ("全量复核", 40, 0, "#64748B"),
        ("按文件版本", 25, 10, BLUE),
        ("引用 + 检索快照", 33, 0, TEAL),
        ("仅高优先级", 25, 0, AMBER),
    ]
    for i, (label, count, missed, color) in enumerate(rows):
        y = 155 + i * 112
        c.text((rx, y), label, 23, NAVY, True)
        bw = maxbar * count / 40
        rounded_bar(c, rx + 220, y - 1, bw, 34, color, 10)
        c.text((rx + 220 + bw + 12, y + 15), f"选 {count}", 21, INK, True, "lm")
        c.text((rx + 220, y + 54), f"漏检 {missed} 题", 20, ROSE if missed else TEAL, True)
    # saving pills
    c.rr((rx, 624, rx + 620, 768), 20, PALE_BLUE)
    c.text((rx + 26, 646), "预计减少模型调用", 22, BLUE_DARK, True)
    c.text((rx + 26, 689), "15 次", 46, BLUE_DARK, True)
    c.text((rx + 248, 705), "vs 全量 40 次 → 37.5%", 23, INK)
    c.text((rx + 26, 742), "仅高优先级也选中 25 题；规则在开发集上设计，需独立验证。", 18, MUTED, max_width=570)
    c.text((70, 802), "注：无影响题被选中记为误报；查准率 = 命中 / 选中，查全率 = 命中 / 25。", 19, MUTED)
    c.save("offline-charts.png")


def live_tokens():
    live = DATA["live_impact"]
    o = live["overall"]
    t = live["token_usage"]
    precision_pct = o["precision"] * 100
    saving_pct = t["potential_new_token_saving_pct"]
    c = Canvas(1800, 800, WHITE)
    c.text((70, 34), "真实模型扩展验证：降噪后的 150 组对照", 34, NAVY, True)
    c.text((70, 86), f'模型 {live["model"]} · 200 次有效调用 · 150 组新旧配对 · 42 道有答案 + 8 道无答案', 21, MUTED)
    tiles = [
        ("31 / 31", "受影响题全部列为高风险", BLUE, PALE_BLUE),
        (f"{precision_pct:.1f}%", f'高优先级查准率（{o["true_positive"]} / {o["high_flagged"]}）', TEAL, PALE_TEAL),
        (f"{saving_pct:.1f}%", "预计新版 Token 节省（推算）", PURPLE, "#F0ECFF"),
        ("200", "有效模型调用（50 基线 + 150 新版）", AMBER, PALE_AMBER),
    ]
    for i, (big, small, color, fill) in enumerate(tiles):
        x = 70 + i * 422
        c.rr((x, 140, x + 388, 252), 20, fill)
        c.text((x + 24, 157), big, 44, color, True, latin=True)
        c.text((x + 26, 216), small, 20, MUTED)
    # Three independent revision scenarios: stacked horizontal bars.
    c.text((70, 297), "三个修订场景：命中（蓝）与高优先级误报（橙）", 26, NAVY, True)
    short_names = {"R1": "默认值 / 统计 / 导出", "R2": "权限 / 字段 / 版本分析", "R3": "删除注册文档 + 新增证据"}
    rows = [(s["id"], short_names[s["id"]], s["true_positive"], s["false_positive"], s["high_flagged"],
             f'{s["precision"] * 100:.1f}%') for s in live["scenarios"]]
    unit = 29
    left = 505
    for i, (sid, name, tp, fp, flagged, precision) in enumerate(rows):
        y = 355 + i * 73
        c.text((70, y + 8), sid, 25, BLUE_DARK, True, latin=True)
        c.text((132, y + 9), name, 23, NAVY, True)
        c.rr((left, y, left + tp * unit - 3, y + 43), 10, BLUE_DARK)
        c.text((left + 14, y + 21), f"命中 {tp}", 21, WHITE, True, "lm")
        if fp:
            c.rr((left + tp * unit + 3, y, left + flagged * unit, y + 43), 10, AMBER)
        fp_note = f"误报 {fp} · " if fp else ""
        c.text((left + flagged * unit + 18, y + 21), f"{fp_note}{flagged} 个高风险 · 查准率 {precision}", 21, INK, True, "lm")
    # Token economy box (estimate, not actual saving).
    c.rr((70, 582, 1730, 704), 18, PALE_AMBER)
    c.text((96, 601), f'若仅生成 {o["high_flagged"]} 个高优先级候选', 23, "#9A5D0F", True)
    c.text((96, 638), f'新版全量实耗 {t["all_150_new_answers"]:,} Token　→　仅高风险 {t["all_150_high_priority_new_answers"]:,} Token，预计少 {t["all_150_new_answers"] - t["all_150_high_priority_new_answers"]:,}（{t["potential_new_token_saving_pct"]:.2f}%）', 24, NAVY, True, max_width=1590)
    c.text((70, 724), "口径：200 次为保留结果的有效调用（另有 150 次修订重跑被弃用）；节省为按实测量推算，不是实际账单下降。", 17, MUTED, max_width=1650)
    c.text((70, 756), "边界：31 道受影响题无一漏检；仅余 2 个误报（引用段落被修订但旧答案仍对）。同集错误分析后改规则，非独立留出验证；单模型、单轮。", 17, ROSE, max_width=1650)
    c.save("live-tokens.png")

def retrieval_chart():
    c = Canvas(1800, 800, WHITE)
    c.text((70, 36), "本地检索评测：答案片段命中率", 33, NAVY, True)
    c.text((70, 86), "固定问题 + 独立验收集 · 关键词双路检索 · 这不是最终答案正确率", 21, MUTED)
    labels = ["固定开发集\n18 个有答案问题", "独立验收集\n5 个有答案问题", "演示集\n12 个有答案问题", "宽泛诊断集\n3 个有答案问题"]
    vals = [(DATA["retrieval"][0]["top1_rate"] * 100, DATA["retrieval"][0]["top5_rate"] * 100),
            (DATA["retrieval"][1]["top1_rate"] * 100, DATA["retrieval"][1]["top5_rate"] * 100),
            (DATA["retrieval"][2]["top1_rate"] * 100, DATA["retrieval"][2]["top5_rate"] * 100),
            (DATA["retrieval"][3]["top1_rate"] * 100, DATA["retrieval"][3]["top5_rate"] * 100)]
    left, bottom, plot_h = 125, 620, 410
    width = 1620
    for pct in (0, 25, 50, 75, 100):
        gy = bottom - plot_h * pct / 100
        c.line([(left, gy), (left + width, gy)], "#E6EDF7", 2)
        c.text((left - 15, gy), f"{pct}%", 18, MUTED, anchor="rm", latin=True)
    group_w = width / 4
    for i, (lab, (top1, top5)) in enumerate(zip(labels, vals)):
        gx = left + i * group_w
        bw = 96
        for j, (value, color, name) in enumerate([(top1, BLUE, "Top-1"), (top5, TEAL, "Top-5")]):
            x = gx + group_w / 2 - bw - 8 + j * (bw + 16)
            bh = plot_h * value / 100
            c.rr((x, bottom - bh, x + bw, bottom), 13, color)
            c.text((x + bw / 2, bottom - bh - 14), f"{value:.1f}%", 22, INK, True, "md", latin=True)
        c.text((gx + group_w / 2, bottom + 26), lab, 23, NAVY, True, "ma", spacing=4)
    c.rr((1320, 38, 1730, 78), 18, PALE_BLUE)
    c.text((1525, 58), "蓝色 Top-1   ·   青色 Top-5", 21, NAVY, True, "mm")
    c.rr((70, 706, 1730, 775), 18, PALE_AMBER)
    c.text((95, 722), "边界：无答案问题的检索零命中率均为 0（固定集 0/5、验收 0/3、演示 0/4）；候选仍需生成模型判断资料不足并拒答。", 20, "#9A5D0F", max_width=1600)
    c.save("retrieval-chart.png")


if __name__ == "__main__":
    architecture()
    impact_flow()
    offline_charts()
    live_tokens()
    retrieval_chart()
