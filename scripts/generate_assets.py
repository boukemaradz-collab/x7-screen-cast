#!/usr/bin/env python3
"""Generate branded X7 Screen Cast icons and Android TV Leanback banner."""
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter, features

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT, "assets")
RES_DIR = os.path.join(ROOT, "receiver", "app", "src", "main", "res")


def find_font(patterns):
    """Find best matching TTF/OTF font file using fc-list."""
    try:
        out = subprocess.check_output(
            ["fc-list", "--format=%{file}\n"], text=True, stderr=subprocess.DEVNULL
        )
        files = [line.strip() for line in out.splitlines() if line.strip()]
    except Exception:
        files = []

    for pat in patterns:
        for f in files:
            low = f.lower()
            if pat in low and (low.endswith(".ttf") or low.endswith(".otf")):
                return f
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def make_vertical_gradient(size, colors):
    """Create RGBA image with smooth multi-stop vertical gradient."""
    w, h = size
    base = Image.new("RGBA", (w, h))
    px = base.load()
    stops = len(colors) - 1
    for y in range(h):
        pos = (y / max(1, h - 1)) * stops
        idx = min(int(pos), stops - 1)
        t = pos - idx
        c0, c1 = colors[idx], colors[idx + 1]
        r = int(c0[0] + (c1[0] - c0[0]) * t)
        g = int(c0[1] + (c1[1] - c0[1]) * t)
        b = int(c0[2] + (c1[2] - c0[2]) * t)
        for x in range(w):
            px[x, y] = (r, g, b, 255)
    return base


def draw_dual_arrows(draw, cx, cy, half_w, arrow_h, stroke, color_top, color_bot):
    """Draw crisp bidirectional arrows (⇄) using pure geometry."""
    # Top arrow pointing right
    y1 = cy - arrow_h
    draw.line([(cx - half_w, y1), (cx + half_w - stroke, y1)], fill=color_top, width=stroke)
    head = int(stroke * 1.9)
    draw.polygon(
        [
            (cx + half_w + stroke // 2, y1),
            (cx + half_w - head, y1 - head),
            (cx + half_w - head, y1 + head),
        ],
        fill=color_top,
    )
    # Bottom arrow pointing left
    y2 = cy + arrow_h
    draw.line([(cx + half_w, y2), (cx - half_w + stroke, y2)], fill=color_bot, width=stroke)
    draw.polygon(
        [
            (cx - half_w - stroke // 2, y2),
            (cx - half_w + head, y2 - head),
            (cx - half_w + head, y2 + head),
        ],
        fill=color_bot,
    )


def fit_arabic_font(font_path, texts, max_width, start_size=110, min_size=40):
    """Return largest font size where all texts fit within max_width."""
    dummy = Image.new("RGBA", (10, 10))
    draw = ImageDraw.Draw(dummy)
    for size in range(start_size, min_size - 1, -2):
        font = ImageFont.truetype(font_path, size)
        fits = True
        for txt in texts:
            bbox = draw.textbbox((0, 0), txt, font=font, direction="rtl", language="ar")
            if (bbox[2] - bbox[0]) > max_width:
                fits = False
                break
        if fits:
            return font
    return ImageFont.truetype(font_path, min_size)


def draw_centered_text(draw, cx, cy, text, font, fill, shadow_color=None, shadow_off=(0, 5), rtl=False):
    kwargs = {"font": font}
    if rtl:
        kwargs["direction"] = "rtl"
        kwargs["language"] = "ar"
    bbox = draw.textbbox((0, 0), text, **kwargs)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = cx - tw / 2 - bbox[0]
    y = cy - th / 2 - bbox[1]
    if shadow_color:
        draw.text((x + shadow_off[0], y + shadow_off[1]), text, fill=shadow_color, **kwargs)
    draw.text((x, y), text, fill=fill, **kwargs)


def generate_icon(ar_font_path, en_font_path):
    """Create 512x512 master branded icon."""
    size = 512
    # Background gradient inside rounded squircle
    grad = make_vertical_gradient(
        (size, size),
        [
            (11, 19, 43),   # #0B132B
            (23, 37, 84),   # #172554
            (30, 58, 138),  # #1E3A8A
        ],
    )

    # Subtle radial cyan glow at upper center
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([86, -40, 426, 280], fill=(56, 189, 248, 65))
    gd.ellipse([106, 240, 406, 520], fill=(251, 191, 36, 30))
    glow = glow.filter(ImageFilter.GaussianBlur(42))
    grad = Image.alpha_composite(grad, glow)

    # Squircle mask
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([8, 8, size - 8, size - 8], radius=108, fill=255)

    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(grad, (0, 0), mask)

    draw = ImageDraw.Draw(img)

    # Outer cyan border and inner subtle gold highlight
    draw.rounded_rectangle([10, 10, size - 10, size - 10], radius=106, outline=(56, 189, 248, 255), width=11)
    draw.rounded_rectangle([24, 24, size - 24, size - 24], radius=92, outline=(251, 191, 36, 130), width=3)

    # Top emblem area (wireless projector screen + X7 + ⇄)
    # Wireless signal arcs above screen badge (kept cleanly below outer border)
    arc_cx, arc_cy = 256, 86
    for rad, alpha, width in [(22, 230, 5), (37, 180, 5), (52, 125, 4)]:
        draw.arc(
            [arc_cx - rad, arc_cy - rad, arc_cx + rad, arc_cy + rad],
            start=215,
            end=325,
            fill=(56, 189, 248, alpha),
            width=width,
        )

    # Alpha-composited dark glass panels so semi-transparency blends into the navy gradient
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Rounded pill badge containing X7 and dual arrows
    od.rounded_rectangle([90, 82, 422, 178], radius=30, fill=(7, 13, 28, 225), outline=(56, 189, 248, 245), width=5)
    # Main focal name panel for extra contrast at small launcher sizes
    od.rounded_rectangle([36, 212, size - 36, 472], radius=36, fill=(7, 13, 28, 175), outline=(251, 191, 36, 115), width=3)
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    # Mini screen frame icon on left
    draw.rounded_rectangle([118, 106, 180, 152], radius=7, outline=(16, 185, 129, 255), width=5)
    draw.line([(136, 160), (162, 160)], fill=(16, 185, 129, 255), width=5)
    draw.line([(149, 152), (149, 160)], fill=(16, 185, 129, 255), width=5)

    # X7 bold text centered
    en_font = ImageFont.truetype(en_font_path, 64)
    draw_centered_text(draw, 254, 130, "X7", en_font, (56, 189, 248, 255), shadow_color=(2, 6, 23, 255), shadow_off=(0, 3))

    # Bidirectional arrows on right
    draw_dual_arrows(draw, 358, 130, half_w=28, arrow_h=12, stroke=6, color_top=(251, 191, 36, 255), color_bot=(56, 189, 248, 255))

    # Crisp divider bar with gold center dot
    draw.line([(72, 196), (232, 196)], fill=(56, 189, 248, 165), width=4)
    draw.ellipse([248, 188, 264, 204], fill=(251, 191, 36, 255))
    draw.line([(280, 196), (440, 196)], fill=(56, 189, 248, 165), width=4)

    line1 = "بوكمارة"
    line2 = "نورالدين"
    ar_font = fit_arabic_font(ar_font_path, [line1, line2], max_width=392, start_size=98, min_size=50)
    print(f"Master icon Arabic font: {ar_font_path} size={ar_font.size}")

    # Line 1: White bold
    draw_centered_text(
        draw,
        256,
        286,
        line1,
        ar_font,
        fill=(255, 255, 255, 255),
        shadow_color=(2, 6, 23, 255),
        shadow_off=(0, 6),
        rtl=True,
    )
    # Line 2: Warm Gold bold
    draw_centered_text(
        draw,
        256,
        396,
        line2,
        ar_font,
        fill=(251, 191, 36, 255),
        shadow_color=(2, 6, 23, 255),
        shadow_off=(0, 6),
        rtl=True,
    )

    return img


def generate_banner(ar_font_path, en_font_path):
    """Create 640x360 master Android TV / Projector Leanback banner."""
    w, h = 640, 360
    grad = make_vertical_gradient(
        (w, h),
        [
            (11, 19, 43),   # #0B132B
            (20, 33, 74),   # #14214A
            (30, 58, 138),  # #1E3A8A
        ],
    )
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-20, 40, 290, 320], fill=(56, 189, 248, 70))
    gd.ellipse([320, 20, 640, 320], fill=(251, 191, 36, 38))
    glow = glow.filter(ImageFilter.GaussianBlur(48))
    img = Image.alpha_composite(grad, glow)

    # Alpha-composited glass panels
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rounded_rectangle([38, 60, 224, 300], radius=32, fill=(7, 13, 28, 220), outline=(56, 189, 248, 240), width=5)
    od.rounded_rectangle([274, 276, 574, 324], radius=16, fill=(7, 13, 28, 195), outline=(56, 189, 248, 175), width=2)
    img = Image.alpha_composite(img, overlay)

    draw = ImageDraw.Draw(img)

    # Outer accent border
    draw.rectangle([6, 6, w - 6, h - 6], outline=(56, 189, 248, 255), width=8)
    draw.rectangle([16, 16, w - 16, h - 16], outline=(251, 191, 36, 120), width=2)

    # Signal arcs inside left badge
    arc_cx, arc_cy = 131, 126
    for rad, alpha, width in [(22, 220, 5), (38, 170, 4), (54, 110, 4)]:
        draw.arc(
            [arc_cx - rad, arc_cy - rad, arc_cx + rad, arc_cy + rad],
            start=215,
            end=325,
            fill=(16, 185, 129, alpha),
            width=width,
        )

    en_big = ImageFont.truetype(en_font_path, 74)
    draw_centered_text(draw, 131, 178, "X7", en_big, (56, 189, 248, 255), shadow_color=(2, 6, 23, 255), shadow_off=(0, 4))
    draw_dual_arrows(draw, 131, 248, half_w=46, arrow_h=12, stroke=6, color_top=(251, 191, 36, 255), color_bot=(16, 185, 129, 255))

    # Right text panel
    line1 = "بوكمارة"
    line2 = "نورالدين"
    ar_font = fit_arabic_font(ar_font_path, [line1, line2], max_width=340, start_size=88, min_size=44)
    print(f"Banner Arabic font: {ar_font_path} size={ar_font.size}")

    draw_centered_text(draw, 424, 108, line1, ar_font, (255, 255, 255, 255), shadow_color=(2, 6, 23, 255), shadow_off=(0, 5), rtl=True)
    draw_centered_text(draw, 424, 210, line2, ar_font, (251, 191, 36, 255), shadow_color=(2, 6, 23, 255), shadow_off=(0, 5), rtl=True)

    sub_font = ImageFont.truetype(en_font_path, 25)
    draw_centered_text(draw, 424, 300, "X7 Screen Cast", sub_font, (226, 232, 240, 255))

    return img


def main():
    if not features.check("raqm"):
        raise RuntimeError("Pillow Raqm support is required for Arabic shaping!")

    os.makedirs(ASSETS_DIR, exist_ok=True)
    ar_font_path = find_font([
        "notosansarabic-bold.ttf",
        "notonaskharabic-bold.ttf",
        "notoarabic-bold.ttf",
        "notosansarabic-semibold.ttf",
        "notosansarabic-regular.ttf",
        "dejavusans-bold.ttf",
    ])
    en_font_path = find_font([
        "notosans-bold.ttf",
        "dejavusans-bold.ttf",
        "freesansbold.ttf",
    ])
    print(f"Using AR font: {ar_font_path}")
    print(f"Using EN font: {en_font_path}")

    # 1. Master icon & exports
    icon = generate_icon(ar_font_path, en_font_path)
    icon.save(os.path.join(ASSETS_DIR, "icon_512.png"), "PNG")
    for sz in (128, 64):
        icon.resize((sz, sz), Image.LANCZOS).save(os.path.join(ASSETS_DIR, f"icon_{sz}.png"), "PNG")

    ico_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    icon.save(os.path.join(ASSETS_DIR, "icon.ico"), format="ICO", sizes=ico_sizes)

    # Android mipmap launcher icons
    mipmaps = {
        "mipmap-mdpi": 48,
        "mipmap-hdpi": 72,
        "mipmap-xhdpi": 96,
        "mipmap-xxhdpi": 144,
        "mipmap-xxxhdpi": 192,
    }
    for folder, sz in mipmaps.items():
        out_dir = os.path.join(RES_DIR, folder)
        os.makedirs(out_dir, exist_ok=True)
        icon.resize((sz, sz), Image.LANCZOS).save(os.path.join(out_dir, "ic_launcher.png"), "PNG")

    # 2. Android TV / Projector Leanback banner
    banner = generate_banner(ar_font_path, en_font_path)
    banner.save(os.path.join(ASSETS_DIR, "banner_640x360.png"), "PNG")
    banner_dir = os.path.join(RES_DIR, "drawable-xhdpi")
    os.makedirs(banner_dir, exist_ok=True)
    banner.resize((320, 180), Image.LANCZOS).save(os.path.join(banner_dir, "ic_banner.png"), "PNG")

    print("All assets generated successfully.")


if __name__ == "__main__":
    main()
