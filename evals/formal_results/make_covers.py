"""Create publication-style A4 covers for the report DOCX files."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "report-assets"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = "#10233F"
INK = "#1B2B45"
MUTED = "#62748C"
BLUE = "#2F6BFF"
TEAL = "#12A896"
AMBER = "#E99A2D"
ROSE = "#E15668"
WHITE = "#FFFFFF"
BG = "#F4F7FC"
BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
REG = r"C:\Windows\Fonts\msyh.ttc"

REPORTS = [
    ("course-report-cover.png", "知而有据，随知而新", "面向 Agent Insight 的知识库问答插件设计与实现", "课程报告", "COURSE REPORT"),
    ("formal-test-cover.png", "正式测试报告", "课程任务三功能与动态知识核验闭环验证", "测试报告", "FORMAL TEST REPORT"),
    ("experiment-report-cover.png", "实验结果与复现说明", "检索质量、历史回答影响检测与真实模型成本对照", "实验报告", "EVALUATION REPORT"),
]


def draw_cover(filename, title, subtitle, kind, english):
    W, H, S = 1600, 2300, 2
    img = Image.new("RGB", (W * S, H * S), BG)
    d = ImageDraw.Draw(img)

    def rr(box, r, fill, outline=None, width=1):
        d.rounded_rectangle(tuple(int(v * S) for v in box), radius=int(r * S), fill=fill,
                            outline=outline, width=max(1, int(width * S)))

    def txt(xy, text, size, fill=INK, bold=False, anchor="la", spacing=10):
        f = ImageFont.truetype(BOLD if bold else REG, int(size * S))
        d.text((xy[0] * S, xy[1] * S), text, font=f, fill=fill, anchor=anchor, spacing=int(spacing * S))

    # Brand band and geometry
    rr((0, 0, W, 42), 0, NAVY)
    rr((0, 42, 215, 60), 0, BLUE)
    rr((215, 42, 355, 60), 0, TEAL)
    rr((355, 42, 475, 60), 0, AMBER)
    rr((1180, 155, 1490, 465), 40, "#E9F1FF")
    rr((1300, 265, 1550, 515), 40, "#DDF3EF")
    rr((1080, 340, 1420, 680), 44, NAVY)
    # Simple citation / document motif
    rr((1135, 390, 1365, 625), 24, WHITE)
    for i, (w, c) in enumerate([(150, BLUE), (120, TEAL), (160, "#B4C5DD"), (100, "#B4C5DD"), (135, "#B4C5DD")]):
        rr((1165, 430 + i * 32, 1165 + w, 441 + i * 32), 6, c)
    rr((1390, 665, 1490, 765), 50, BLUE)
    rr((1437, 685, 1460, 745), 6, WHITE)
    rr((1418, 704, 1480, 727), 6, WHITE)

    txt((116, 148), "开源社区实践课程  /  任务三", 31, MUTED, True)
    rr((116, 208, 270, 215), 3, BLUE)
    txt((108, 335), "KNOWLEDGE ASSISTANT", 32, BLUE, True)
    txt((104, 415), title, 112 if len(title) <= 8 else 98, NAVY, True)
    txt((116, 590 if len(title) <= 8 else 550), subtitle, 43, INK, bold=False, spacing=12)
    # colored rule
    rr((116, 742, 720, 753), 5, BLUE)
    rr((720, 742, 850, 753), 5, TEAL)
    rr((850, 742, 915, 753), 5, AMBER)

    # Kind pill
    rr((116, 825, 442, 902), 38, NAVY)
    txt((279, 863), kind, 34, WHITE, True, "mm")

    # thesis statements
    txt((116, 1068), "可信回答", 66, NAVY, True)
    txt((116, 1158), "证据可核查 · 资料不足会拒答 · 答案有出处", 31, MUTED)
    txt((116, 1252), "持续维护", 66, NAVY, True)
    txt((116, 1342), "版本化知识 · 历史回答核验 · 人工审核闭环", 31, MUTED)

    # footer metadata
    rr((116, 1680, 1484, 1683), 1, "#D7E2F0")
    rows = [
        ("课程项目", "知识库问答插件（任务三）"),
        ("团队分工", "季鼎凯（A 岗：后端）  ·  hamile2（B 岗：前端）"),
        ("代码版本", "main@2182868"),
        ("报告日期", "2026 年 12 月 22 日"),
    ]
    y = 1740
    for key, value in rows:
        txt((116, y), key, 26, MUTED, True)
        txt((320, y), value, 29, INK)
        y += 66
    txt((116, 2110), "https://github.com/eggdk/knowledge-assistant", 26, BLUE, True)
    txt((1484, 2110), english, 23, MUTED, True, anchor="ra")
    # bottom color blocks
    rr((116, 2180, 580, 2201), 6, BLUE)
    rr((580, 2180, 820, 2201), 6, TEAL)
    rr((820, 2180, 940, 2201), 6, AMBER)
    rr((940, 2180, 1484, 2201), 6, "#DFE8F5")

    out = img.resize((W, H), Image.Resampling.LANCZOS)
    path = OUT / filename
    out.save(path, optimize=True)
    print("saved", path.name, out.size)


for args in REPORTS:
    draw_cover(*args)
