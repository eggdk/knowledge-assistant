"""Create a small, honest UI-highlight GIF from the real verification screenshot.

It does not fabricate product states: it simply cycles a highlight over the
existing screenshot's three parts (old answer, current evidence, revalidate).
PowerPoint plays animated GIFs in slideshow mode; the exported PDF shows frame 1.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs" / "report-assets" / "screenshots" / "impact-detail-crop.png"
OUT = ROOT / "docs" / "report-assets" / "manual" / "impact-walkthrough.gif"


def highlighted(base: Image.Image, box, color, width=6, radius=14, glow=16):
    frame = base.convert("RGBA")
    overlay = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # soft outer ring (alpha), then the crisp semantic outline
    for i in range(glow, 0, -2):
        draw.rounded_rectangle((box[0] - i, box[1] - i, box[2] + i, box[3] + i),
                               radius=radius + i, outline=color + (8 + int(6 * (glow - i) / glow),), width=2)
    draw.rounded_rectangle(box, radius=radius, outline=color + (255,), width=width)
    return Image.alpha_composite(frame, overlay).convert("RGB")


def main():
    base = Image.open(SRC).convert("RGB")
    frames = [
        base.copy(),
        highlighted(base, (19, 232, 512, 519), (21, 94, 239)),      # 原始回答 / 旧引用
        highlighted(base, (523, 232, 1034, 519), (21, 94, 239)),    # 当前候选资料
        highlighted(base, (906, 178, 1020, 222), (181, 71, 8)),     # 重新核验
    ]
    frames[0].save(OUT, save_all=True, append_images=frames[1:], duration=[1200, 1400, 1500, 1600],
                   loop=0, optimize=True)
    print("saved", OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
