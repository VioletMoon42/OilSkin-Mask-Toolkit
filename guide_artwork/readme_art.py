"""Draw the README banner and the three-step workflow strips.

    python -B guide_artwork/readme_art.py

Writes Docs/readme/banner.png and Docs/readme/workflow_<LANG>.png from the
captures in guide_artwork/captures33. Windows fonts (Segoe UI, Malgun Gothic,
Microsoft YaHei) are read from C:/Windows/Fonts.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CAPS = HERE / "captures33"
OUT = ROOT / "Docs" / "readme"
FONTDIR = Path("C:/Windows/Fonts")

GREEN = (23, 59, 52)
DEEP = (14, 38, 33)
MINT = (203, 233, 220)
ACCENT = (31, 107, 82)
PAPER = (246, 246, 241)
INK = (28, 36, 33)

FONTS = {"KO": ("malgun.ttf", "malgunbd.ttf"), "ZH-CN": ("msyh.ttc", "msyhbd.ttc"),
         "EN": ("segoeui.ttf", "segoeuib.ttf")}


def font(lang, size, bold=False):
    return ImageFont.truetype(str(FONTDIR / FONTS[lang][bold]), size)


def shadowed(canvas, shot, xy, radius=18, offset=(0, 10), alpha=110):
    """Paste shot at xy with a soft drop shadow and rounded corners."""
    w, h = shot.size
    pad = radius * 3
    shadow = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((pad, pad, pad + w, pad + h), 12, fill=(0, 0, 0, alpha))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius))
    canvas.alpha_composite(shadow, (xy[0] - pad + offset[0], xy[1] - pad + offset[1]))
    mask = Image.new("L", shot.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), 10, fill=255)
    canvas.paste(shot.convert("RGBA"), xy, mask)


def fit(img, width):
    return img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)


def banner():
    W, H = 1280, 440
    c = Image.new("RGBA", (W, H), GREEN)
    d = ImageDraw.Draw(c)
    # diagonal sheen across the background
    sheen = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sheen).polygon([(560, 0), (820, 0), (560, H), (300, H)], fill=26)
    c.paste(Image.new("RGBA", (W, H), (255, 255, 255, 255)), (0, 0), sheen.filter(ImageFilter.GaussianBlur(40)))
    d.rectangle((0, H - 6, W, H), fill=ACCENT)

    d.text((64, 78), "OilSkin", font=font("EN", 84, True), fill=MINT)
    d.text((68, 178), "Mask Toolkit", font=font("EN", 46, True), fill=(255, 255, 255))
    d.text((68, 250), "Gloss masks for ZZZ (ZZMI) character mods", font=font("EN", 24), fill=(214, 228, 222))
    d.text((68, 286), "흑백 마스크 한 장으로 피부 광택을 캐릭터 INI에 연결", font=font("KO", 22), fill=(176, 204, 193))

    x = 68
    for label in ("Python 3.12+", "Windows", "KO · EN · 中文", "MIT"):
        f = font("EN", 18, True) if label != "KO · EN · 中文" else font("ZH-CN", 17, True)
        tw = d.textlength(label, font=f)
        d.rounded_rectangle((x, 344, x + tw + 28, 378), 17, outline=MINT, width=2)
        d.text((x + 14, 361), label, font=f, fill=MINT, anchor="lm")
        x += tw + 42

    editor = Image.open(CAPS / "EN" / "multi_editor.png").convert("RGB")
    editor = fit(editor.crop((0, 0, 1120, 720)), 560)
    shadowed(c, editor, (668, 40))
    review = Image.open(CAPS / "EN" / "multi_review.png").convert("RGB").crop((28, 152, 244, 270))
    review = fit(review, 236)
    frame = Image.new("RGB", (review.width + 12, review.height + 12), (255, 255, 255))
    frame.paste(review, (6, 6))
    shadowed(c, frame, (990, 262), radius=14, alpha=140)
    d.text((990 + frame.width // 2, 262 + frame.height + 20), "white = shine", font=font("EN", 17, True),
           fill=MINT, anchor="mm")
    OUT.mkdir(parents=True, exist_ok=True)
    c.convert("RGB").save(OUT / "banner.png", optimize=True)


STEPS = {
    "EN": ("Pick the skin textures", "Paint or auto-suggest the mask", "Review the INI diff and apply"),
    "KO": ("피부 텍스처 고르기", "마스크 칠하기 · 피부 후보 제안", "INI 변경 확인 후 적용"),
    "ZH-CN": ("选择皮肤贴图", "绘制遮罩 · 自动建议皮肤", "检查 INI 改动后应用"),
}


def workflow(lang):
    shots = [CAPS / lang / "multi_start.png", CAPS / lang / "multi_editor.png", CAPS / lang / "multi_review.png"]
    col, gap, top = 400, 28, 92
    W = col * 3 + gap * 4
    imgs = [fit(Image.open(p).convert("RGB"), col) for p in shots]
    H = top + max(i.height for i in imgs) + 40
    c = Image.new("RGBA", (W, H), PAPER)
    d = ImageDraw.Draw(c)
    for n, (img, text) in enumerate(zip(imgs, STEPS[lang])):
        x = gap + n * (col + gap)
        d.ellipse((x, 26, x + 44, 70), fill=ACCENT)
        d.text((x + 22, 48), str(n + 1), font=font("EN", 24, True), fill=(255, 255, 255), anchor="mm")
        d.text((x + 58, 48), text, font=font(lang, 22, True), fill=INK, anchor="lm")
        shadowed(c, img, (x, top), radius=10, offset=(0, 6), alpha=60)
        if n < 2:
            ax = x + col + gap // 2
            d.polygon([(ax - 7, 40), (ax + 7, 48), (ax - 7, 56)], fill=ACCENT)
    c.convert("RGB").save(OUT / f"workflow_{lang}.png", optimize=True)


def social():
    """GitHub social preview, 1280x640 (upload in Settings > Social preview)."""
    W, H = 1280, 640
    c = Image.new("RGBA", (W, H), GREEN)
    d = ImageDraw.Draw(c)
    sheen = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sheen).polygon([(520, 0), (820, 0), (520, H), (220, H)], fill=26)
    c.paste(Image.new("RGBA", (W, H), (255, 255, 255, 255)), (0, 0), sheen.filter(ImageFilter.GaussianBlur(50)))
    d.rectangle((0, H - 8, W, H), fill=ACCENT)

    d.text((72, 120), "OilSkin", font=font("EN", 104, True), fill=MINT)
    d.text((78, 248), "Mask Toolkit", font=font("EN", 56, True), fill=(255, 255, 255))
    d.text((80, 338), "Gloss masks for ZZZ (ZZMI)", font=font("EN", 28), fill=(214, 228, 222))
    d.text((80, 376), "character mods", font=font("EN", 28), fill=(214, 228, 222))
    d.text((80, 426), "흑백 마스크로 피부 광택을 INI에 연결", font=font("KO", 24), fill=(176, 204, 193))
    x = 80
    for label in ("Python 3.12+", "Windows", "KO · EN · 中文", "MIT"):
        f = font("EN", 19, True) if label != "KO · EN · 中文" else font("ZH-CN", 18, True)
        tw = d.textlength(label, font=f)
        d.rounded_rectangle((x, 500, x + tw + 28, 536), 18, outline=MINT, width=2)
        d.text((x + 14, 518), label, font=f, fill=MINT, anchor="lm")
        x += tw + 40

    editor = Image.open(CAPS / "EN" / "multi_editor.png").convert("RGB")
    editor = fit(editor.crop((0, 0, 1120, 720)), 580)
    shadowed(c, editor, (650, 110))
    review = Image.open(CAPS / "EN" / "multi_review.png").convert("RGB").crop((28, 152, 244, 270))
    review = fit(review, 250)
    frame = Image.new("RGB", (review.width + 12, review.height + 12), (255, 255, 255))
    frame.paste(review, (6, 6))
    shadowed(c, frame, (960, 380), radius=14, alpha=140)
    d.text((960 + frame.width // 2, 380 + frame.height + 24), "white = shine", font=font("EN", 19, True),
           fill=MINT, anchor="mm")
    c.convert("RGB").save(OUT / "social_preview.png", optimize=True)


if __name__ == "__main__":
    banner()
    social()
    for lang in STEPS:
        workflow(lang)
    print("wrote", *sorted(p.name for p in OUT.glob("*.png")))
