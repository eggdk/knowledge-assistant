"""Generate defense media from REAL product screenshots (does not modify the PPT).

Outputs (docs/答辩素材/):
  * 项目封面_知识助手_完整版.png      1920x1080 standalone dark cover
  * 第一页图片位_知识助手_1677x1000.png  aspect-matched light cover-card for the old picture slot
  * 历史回答核验_长动图_1040x620.gif    ~22s annotated walk through the real UI
  * 历史回答核验_长动图_分镜.png        storyboard with time ranges/captions

No screenshot pixels are fabricated: the only animated overlays are rounded
highlight outlines and pointer cues drawn on top of existing UI captures.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "docs" / "report-assets" / "screenshots"
MANUAL = ROOT / "docs" / "report-assets" / "manual"
OUT = ROOT / "docs" / "答辩素材"
OUT.mkdir(parents=True, exist_ok=True)

NAVY = (11, 18, 32)
INK = (23, 32, 51)
MUTED = (102, 112, 133)
BLUE = (21, 94, 239)
TEAL = (15, 157, 138)
AMBER = (181, 71, 8)
WHITE = (255, 255, 255)
PALE = (246, 249, 255)

FONT_DIR = Path("C:/Windows/Fonts")


def font(size: int, weight: str = "regular") -> ImageFont.FreeTypeFont:
    names = {"regular": "msyh.ttc", "bold": "msyhbd.ttc", "light": "msyhl.ttc"}
    return ImageFont.truetype(str(FONT_DIR / names[weight]), size)


def gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    strip = Image.new("RGB", (1, h))
    px = strip.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = tuple(round(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
    return strip.resize((w, h), Image.Resampling.BICUBIC)


def add_glow(canvas: Image.Image, box: tuple[int, int, int, int], color: tuple[int, int, int, int], blur: int) -> Image.Image:
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse(box, fill=color)
    glow = glow.filter(ImageFilter.GaussianBlur(blur))
    return Image.alpha_composite(canvas.convert("RGBA"), glow)


def rounded_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w * 2, h * 2), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w * 2 - 1, h * 2 - 1), radius=radius * 2, fill=255)
    return mask.resize((w, h), Image.Resampling.LANCZOS)


def screenshot_card(canvas: Image.Image, im: Image.Image, x: int, y: int, w: int, *, radius: int,
                    shadow: tuple[int, int, int, int], blur: int, offset: tuple[int, int] = (0, 16),
                    rim: tuple[int, int, int, int] | None = None) -> tuple[Image.Image, int]:
    """Place a real screenshot in a rounded, shadowed window; returns canvas and height."""
    h = round(im.height * w / im.width)
    shot = im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS).convert("RGBA")
    shot.putalpha(rounded_mask(w, h, radius))
    shadow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow_layer)
    ox, oy = offset
    sd.rounded_rectangle((x + ox, y + oy, x + w + ox, y + h + oy), radius=radius, fill=shadow)
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(blur))
    canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow_layer)
    canvas.alpha_composite(shot, (x, y))
    if rim:
        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(overlay).rounded_rectangle((x, y, x + w - 1, y + h - 1), radius=radius, outline=rim, width=2)
        canvas = Image.alpha_composite(canvas, overlay)
    return canvas, h


def draw_tracked(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, fnt: ImageFont.FreeTypeFont,
                 fill: tuple[int, int, int], tracking: int = 0) -> None:
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + tracking


def centered_text(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str,
                  fnt: ImageFont.FreeTypeFont, fill: tuple[int, int, int]) -> None:
    x0, y0, x1, y1 = box
    bbox = draw.textbbox((0, 0), text, font=fnt)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((x0 + (x1 - x0 - tw) / 2 - bbox[0], y0 + (y1 - y0 - th) / 2 - bbox[1]), text, font=fnt, fill=fill)


def make_standalone_cover() -> Path:
    """Dark 16:9 cover: the same visual language as the current deck, real UI on the right."""
    W, H = 1920, 1080
    canvas = gradient((W, H), (7, 14, 27), (11, 25, 46)).convert("RGBA")
    canvas = add_glow(canvas, (1170, -280, 2060, 610), (32, 91, 255, 66), 115)
    canvas = add_glow(canvas, (-260, 860, 560, 1390), (15, 157, 138, 34), 125)
    # Fine top accent and editorial rules.
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle((96, 84, 105, 129), radius=4, fill=BLUE)
    d.text((128, 82), "开源社区实践课程  ·  任务三", font=font(29), fill=(155, 187, 233))
    draw_tracked(d, (99, 165), "KNOWLEDGE ASSISTANT", font(26, "bold"), (111, 170, 255), 3)
    # Headline with one accent word, same wording as the defense theme.
    d.text((96, 207), "知而有据，", font=font(108, "bold"), fill=WHITE)
    line2 = "随知而新。"
    x = 96
    for ch in line2:
        color = (120, 175, 255) if ch == "新" else WHITE
        d.text((x, 334), ch, font=font(108, "bold"), fill=color)
        x += d.textlength(ch, font=font(108, "bold"))
    d.text((100, 488), "面向 Agent Insight 的知识库问答插件", font=font(37), fill=(225, 234, 247))
    d.rounded_rectangle((100, 556, 219, 562), radius=3, fill=(45, 139, 255))
    d.text((100, 586), "引用可追溯   ·   版本可回看   ·   旧回答可复核", font=font(30, "bold"), fill=(121, 223, 207))
    d.text((100, 650), "从资料入库、可信回答，到文档更新后的影响核验。", font=font(27), fill=(148, 169, 197))
    d.text((100, 957), "季鼎凯 · A 岗后端      郑宇轩 · B 岗前端", font=font(27), fill=(185, 201, 224))
    d.text((100, 1001), "Knowledge Assistant   ·   2026.12", font=font(22), fill=(101, 124, 157))

    # Layer two REAL product windows: Agent Insight host (back), impact review (front).
    host = Image.open(SHOTS / "agent-insight-host.jpg").convert("RGB")
    detail = Image.open(SHOTS / "impact-detail-crop.png").convert("RGB")
    canvas, _ = screenshot_card(canvas, host, 1070, 176, 760, radius=27,
                                shadow=(0, 0, 0, 150), blur=38, offset=(0, 24), rim=(177, 207, 255, 70))
    canvas, _ = screenshot_card(canvas, detail, 862, 548, 790, radius=24,
                                shadow=(0, 0, 0, 165), blur=32, offset=(0, 20), rim=(213, 229, 255, 105))
    out = OUT / "项目封面_知识助手_完整版.png"
    canvas.convert("RGB").save(out, optimize=True)
    return out


def pill(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, fnt: ImageFont.FreeTypeFont,
         fill: tuple[int, int, int], fg: tuple[int, int, int], pad_x: int = 17, pad_y: int = 9) -> int:
    bbox = draw.textbbox((0, 0), text, font=fnt)
    w = bbox[2] - bbox[0] + pad_x * 2
    h = bbox[3] - bbox[1] + pad_y * 2
    draw.rounded_rectangle((x, y, x + w, y + h), radius=h // 2, fill=fill)
    draw.text((x + pad_x - bbox[0], y + pad_y - bbox[1]), text, font=fnt, fill=fg)
    return x + w


def make_slot_cover() -> Path:
    """Light cover card, 1677x1000 = the old first-slide picture slot ratio (1040x620)."""
    W, H = 1677, 1000
    canvas = gradient((W, H), (250, 252, 255), (234, 243, 255)).convert("RGBA")
    canvas = add_glow(canvas, (820, -200, 1760, 600), (165, 200, 255, 90), 110)
    canvas = add_glow(canvas, (-290, 650, 520, 1290), (187, 234, 229, 58), 120)
    d = ImageDraw.Draw(canvas)
    # Brand lockup (the same '知' tile language as the real app screenshots).
    d.rounded_rectangle((70, 55, 130, 115), radius=17, fill=BLUE)
    centered_text(d, (70, 55, 130, 115), "知", font(37, "bold"), WHITE)
    d.text((148, 51), "知识助手", font=font(38, "bold"), fill=INK)
    draw_tracked(d, (150, 100), "KNOWLEDGE ASSISTANT", font(16, "bold"), BLUE, 2)
    course = "开源社区实践课程  ·  任务三"
    cw = d.textlength(course, font=font(23))
    d.text((W - 68 - cw, 72), course, font=font(23), fill=MUTED)

    # Short headline. (If this card goes beside the existing big cover title, the
    # small wordmark remains a product label, not a second slogan.)
    d.text((70, 189), "让旧回答", font=font(82, "bold"), fill=INK)
    x = 70
    for ch in "跟上新知识。":
        d.text((x, 300), ch, font=font(82, "bold"), fill=BLUE if ch == "新" else INK)
        x += d.textlength(ch, font=font(82, "bold"))
    d.rounded_rectangle((72, 420, 178, 426), radius=3, fill=(45, 139, 255))
    d.text((72, 450), "面向 Agent Insight 的知识库问答插件", font=font(29), fill=(58, 82, 112))
    # Three very short capability labels, not paragraphs.
    y = 552
    for num, title, sub, color, tint in [
        ("01", "回答有引用", "原文、版本、行号都能展开", BLUE, (225, 237, 255)),
        ("02", "更新有核验", "旧引用变了，先标出风险", TEAL, (222, 246, 240)),
        ("03", "人工有决定", "模型只给候选，不自动覆盖", AMBER, (255, 241, 222)),
    ]:
        d.rounded_rectangle((72, y, 638, y + 88), radius=20, fill=(255, 255, 255, 225), outline=(220, 231, 246), width=2)
        d.rounded_rectangle((92, y + 18, 143, y + 69), radius=13, fill=tint)
        centered_text(d, (92, y + 18, 143, y + 69), num, font(22, "bold"), color)
        d.text((163, y + 12), title, font=font(27, "bold"), fill=INK)
        d.text((163, y + 49), sub, font=font(21), fill=MUTED)
        y += 101
    d.text((72, 932), "Knowledge Assistant   ·   2026.12", font=font(21), fill=(100, 120, 148))

    # REAL UI: host screenshot on top, current evidence/review detail in front.
    host = Image.open(SHOTS / "agent-insight-host.jpg").convert("RGB")
    detail = Image.open(SHOTS / "impact-detail-crop.png").convert("RGB")
    canvas, _ = screenshot_card(canvas, host, 957, 130, 625, radius=24,
                                shadow=(39, 87, 167, 54), blur=30, offset=(0, 18), rim=(176, 199, 235, 220))
    canvas, _ = screenshot_card(canvas, detail, 816, 500, 778, radius=22,
                                shadow=(38, 78, 142, 72), blur=26, offset=(0, 15), rim=(203, 220, 248, 235))
    out = OUT / "第一页图片位_知识助手_1677x1000.png"
    canvas.convert("RGB").save(out, optimize=True)
    return out


# ------------------------------- long GIF -------------------------------

TIMELINE = [
    ("全库扫描", "先看总览：6 条历史回答，5 条高优先级，1 条证据未变化；本地规则先排风险，不调用模型。", 2600),
    ("风险与原因", "每条风险都带等级和原因：原引用变化、检索结果变化；不是只给一个模糊的“可能有问题”。", 2800),
    ("为何被标记", "打开问题“超时了就是失败吗？”：高优先级、原引用变化、检索结果变化，依据就在标题下方。", 2200),
    ("旧回答与旧引用", "左边是旧回答和当时的引用。旧引用保留路径、版本 v1、行号和原文，不会被覆盖。", 2600),
    ("旧引用已变", "同一个旧引用，现在被标成“引用变化，当前 v2”——旧依据变了，这张旧回答就该被复核。", 2800),
    ("当前候选 v2", "右边是当前检索到的 v2 片段。旧回答与当前证据同屏，管理员不必自己猜哪一条变了。", 2800),
    ("重新核验", "点击「重新核验」才会调用模型生成候选；按钮旁明确提示可能产生费用，本地扫描本身不花钱。", 2400),
    ("最后由人决定", "审核通过只保存决定和备注，不自动写入知识库；旧回答、旧审核历史仍可回看。", 2400),
]


def _ring_layer(size: tuple[int, int], boxes: Iterable[tuple[int, int, int, int]], color: tuple[int, int, int],
                width: int = 5, radius: int = 15) -> Image.Image:
    """Draw several rounded outlines with a soft outer glow; uses 2x supersampling."""
    W, H = size
    layer2 = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer2)
    for b in boxes:
        x0, y0, x1, y1 = (int(v * 2) for v in b)
        # wide faint halo
        d.rounded_rectangle((x0 - 10, y0 - 10, x1 + 10, y1 + 10), radius=(radius + 5) * 2,
                            outline=color + (26,), width=8)
        d.rounded_rectangle((x0, y0, x1, y1), radius=radius * 2, outline=color + (245,), width=width * 2)
    return layer2.resize((W, H), Image.Resampling.LANCZOS)


def highlighted(base: Image.Image, boxes: Iterable[tuple[int, int, int, int]], color: tuple[int, int, int],
                width: int = 5, radius: int = 16) -> Image.Image:
    frame = base.convert("RGBA")
    # A faint tint helps the eye lock to the active region without hiding UI text.
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for b in boxes:
        d.rounded_rectangle(b, radius=radius, fill=color + (14,))
    frame = Image.alpha_composite(frame, layer)
    frame = Image.alpha_composite(frame, _ring_layer(frame.size, boxes, color, width, radius))
    return frame.convert("RGB")


def draw_pointer(frame: Image.Image, tip: tuple[int, int]) -> Image.Image:
    """Small crisp pointer drawn only as an attention cue (no click/result is implied)."""
    W, H = frame.size
    layer = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = tip[0] * 2, tip[1] * 2
    # classic arrow cursor silhouette with white rim
    pts = [(x, y), (x, y + 42), (x + 11, y + 31), (x + 21, y + 51), (x + 31, y + 46), (x + 21, y + 27), (x + 37, y + 27)]
    d.polygon(pts, fill=(15, 23, 42, 240), outline=(255, 255, 255, 255))
    d.line(pts + [pts[0]], fill=(255, 255, 255, 255), width=4)
    layer = layer.resize((W, H), Image.Resampling.LANCZOS)
    return Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")


def list_base() -> Image.Image:
    raw = Image.open(SHOTS / "impact-page.png").convert("RGB")
    # Drop the global site bar; keep the workspace title, KPI cards, table header and rows.
    return raw.crop((0, 78, 1440, 944)).resize((1040, 620), Image.Resampling.LANCZOS)


FADE_MS = 70
FADE_STEPS = 3


def make_gif() -> tuple[Path, list[tuple[str, str, int, Image.Image]]]:
    detail = Image.open(SHOTS / "impact-detail-crop.png").convert("RGB")
    listing = list_base()
    # Coordinates verified against the actual 1440x1000 capture, scaled into the 1040x620 base.
    sx, sy, oy = 1040 / 1440, 620 / 866, 78

    def L(x0, y0, x1, y1):
        return (round(x0 * sx), round((y0 - oy) * sy), round(x1 * sx), round((y1 - oy) * sy))

    # 1-2: real impact list. 3-8: real detail crop.
    boxes = [
        [L(82, 386, 1354, 470)],
        [L(514, 682, 778, 768), L(1224, 684, 1322, 741)],
        [(24, 94, 296, 123), (20, 128, 222, 161)],
        [(20, 232, 512, 518)],
        [(32, 422, 503, 512)],
        [(523, 232, 1034, 518)],
        [(748, 178, 1018, 222)],
        [(10, 510, 1030, 592)],
    ]
    colors = [BLUE, AMBER, AMBER, BLUE, (109, 64, 199), TEAL, AMBER, TEAL]
    frames: list[tuple[str, str, int, Image.Image]] = []
    for i, ((label, caption, ms), bx, color) in enumerate(zip(TIMELINE, boxes, colors), 1):
        base = listing if i <= 2 else detail
        f = highlighted(base, bx, color, width=5, radius=16)
        if i == 7:
            # pointer rest near the action button (no click animation and no fake after-state).
            f = draw_pointer(f, (994, 232))
        frames.append((label, caption, ms, f))
    all_frames: list[Image.Image] = []
    durations: list[int] = []
    for i, (_, _, ms, f) in enumerate(frames):
        all_frames.append(f); durations.append(ms)
        if i + 1 < len(frames):
            # short burn-cut between UI contexts / emphases, 3 gentle blend frames
            nxt = frames[i + 1][3]
            for k in range(1, FADE_STEPS + 1):
                all_frames.append(Image.blend(f, nxt, k / (FADE_STEPS + 1))); durations.append(FADE_MS)
    gif = OUT / "历史回答核验_长动图_1040x620.gif"
    palette = all_frames[0].quantize(colors=192, method=Image.Quantize.MEDIANCUT)
    quant = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in all_frames]
    quant[0].save(gif, save_all=True, append_images=quant[1:], duration=durations, loop=0,
                  optimize=True, disposal=2)
    return gif, frames


def wrap_lines(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        if cur and draw.textlength(cur + ch, font=fnt) > max_width:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def make_storyboard(frames: list[tuple[str, str, int, Image.Image]]) -> tuple[Path, int]:
    """A one-glance storyboard with full caption lines (for editing, not for slide use)."""
    W, H = 1600, 2160
    canvas = gradient((W, H), (250, 252, 255), (235, 243, 255)).convert("RGB")
    d = ImageDraw.Draw(canvas)
    d.text((56, 42), "历史回答核验 · 长动图分镜", font=font(38, "bold"), fill=INK)
    d.text((57, 101), "真实界面截图 + 高亮/指针标注 · 每个画面配一句可直接放进 PPT 的字幕", font=font(21), fill=MUTED)
    start = 0
    thumb_w = 620
    thumb_h = round(thumb_w * 620 / 1040)
    row_step = 486
    cap_font = font(19)
    extra = (FADE_STEPS * FADE_MS) if len(frames) > 1 else 0
    for i, (label, caption, ms, frame) in enumerate(frames):
        col, row = i % 2, i // 2
        x = 56 + col * 748
        y = 166 + row * row_step
        thumb = frame.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
        canvas.paste(thumb, (x, y + 38))
        d.text((x, y), f"{i + 1:02d}  {label}", font=font(23, "bold"), fill=BLUE if i < 2 else TEAL)
        t = f"{start/1000:.1f}–{(start+ms)/1000:.1f}s"
        d.text((x + thumb_w - d.textlength(t, font=font(18)), y + 4), t, font=font(18), fill=MUTED)
        for j, line in enumerate(wrap_lines(d, caption, cap_font, thumb_w)):
            d.text((x, y + 46 + thumb_h + j * 27), line, font=cap_font, fill=INK)
        start += ms + extra
    out = OUT / "历史回答核验_长动图_分镜.png"
    canvas.save(out, optimize=True)
    return out, start - extra


if __name__ == "__main__":
    a = make_standalone_cover()
    b = make_slot_cover()
    g, fs = make_gif()
    sb, total_ms = make_storyboard(fs)
    print("wrote", a, a.stat().st_size)
    print("wrote", b, b.stat().st_size)
    print("wrote", g, g.stat().st_size)
    print("wrote", sb, sb.stat().st_size, "scenes", len(fs), "gif_total_ms", total_ms)
