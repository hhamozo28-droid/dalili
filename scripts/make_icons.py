#!/usr/bin/env python3
"""
توليد أيقونات التطبيق (PWA + سطح المكتب) بدون أي ملفات خارجية.

الاستعمال:
    python scripts/make_icons.py

يُنشئ في app/static/icons/:
    icon-192.png  icon-512.png  maskable-512.png  apple-touch-icon.png
وفي app/static/:
    favicon-32.png  favicon.ico
"""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(ROOT, "app", "static")
ICONS = os.path.join(STATIC, "icons")

TOP = (30, 64, 175)      # #1e40af
BOTTOM = (59, 130, 246)  # #3b82f6
AMBER = (245, 158, 11)   # #f59e0b
WHITE = (255, 255, 255)


def _gradient(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size), TOP)
    px = img.load()
    for y in range(size):
        t = y / max(1, size - 1)
        # تدرّج مع إضاءة خفيفة في الوسط
        r = int(TOP[0] + (BOTTOM[0] - TOP[0]) * t)
        g = int(TOP[1] + (BOTTOM[1] - TOP[1]) * t)
        b = int(TOP[2] + (BOTTOM[2] - TOP[2]) * t)
        for x in range(size):
            px[x, y] = (r, g, b)
    return img


def _draw_cap(draw: ImageDraw.ImageDraw, size: int, scale: float = 1.0) -> None:
    """قبعة تخرّج بيضاء مع زرّ وشرّابة برتقالية — مركز الرسم في منتصف الصورة"""
    cx, cy = size / 2, size / 2
    s = size * 0.30 * scale  # نصف قطر القبعة

    # اللوحة العلوية (معيّن)
    top = [(cx, cy - s * 0.95), (cx + s * 1.35, cy - s * 0.25), (cx, cy + s * 0.42), (cx - s * 1.35, cy - s * 0.25)]
    draw.polygon(top, fill=WHITE)

    # جسم القبعة أسفل المعيّن (بحواف مستديرة)
    body = [
        cx - s * 0.72, cy + s * 0.12,
        cx + s * 0.72, cy + s * 0.80,
    ]
    draw.rounded_rectangle(body, radius=s * 0.22, fill=WHITE)
    # فتحة القبعة (لون الخلفية) لإبراز الشكل
    draw.ellipse(
        [cx - s * 0.46, cy + s * 0.30, cx + s * 0.46, cy + s * 0.64],
        fill=(37, 99, 235),
    )

    # الشرّابة
    line_w = max(2, int(size * 0.032 * scale))
    draw.line(
        [(cx + s * 1.12, cy - s * 0.18), (cx + s * 1.12, cy + s * 0.38)],
        fill=AMBER,
        width=line_w,
    )
    r = size * 0.050 * scale
    draw.ellipse([cx + s * 1.12 - r, cy + s * 0.38, cx + s * 1.12 + r, cy + s * 0.38 + r * 2], fill=AMBER)


def make_icon(size: int, rounded: bool, path: str, draw_cap: bool = True) -> None:
    img = _gradient(size).convert("RGBA")
    if rounded:
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=int(size * 0.22), fill=255)
        img.putalpha(mask)
    if draw_cap:
        draw = ImageDraw.Draw(img)
        # maskable: نُصغّر الرسم قليلاً ليبقى داخل المنطقة الآمنة (80%)
        _draw_cap(draw, size, scale=0.78 if not rounded else 1.0)
    img.save(path, "PNG")


def main() -> None:
    os.makedirs(ICONS, exist_ok=True)
    make_icon(192, True, os.path.join(ICONS, "icon-192.png"))
    make_icon(512, True, os.path.join(ICONS, "icon-512.png"))
    make_icon(512, False, os.path.join(ICONS, "maskable-512.png"))
    make_icon(180, False, os.path.join(ICONS, "apple-touch-icon.png"))
    make_icon(32, False, os.path.join(STATIC, "favicon-32.png"))

    ico = Image.open(os.path.join(ICONS, "icon-512.png"))
    ico.save(os.path.join(STATIC, "favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
    print("✅ generated icons in", ICONS)


if __name__ == "__main__":
    main()
