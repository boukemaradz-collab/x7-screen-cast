#!/usr/bin/env python3
"""Generate Noursoftdz Scr Cast assets: app icon (from assets/src/icon_source.png),
Android launcher icons, TV banner and flat UI icons used by the Windows and Android apps."""
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
UI_DIR = os.path.join(ASSETS, "ui")
RES = os.path.join(ROOT, "receiver", "app", "src", "main", "res")
RES_UI = os.path.join(RES, "drawable-nodpi")

APP_NAME = "Noursoftdz Scr Cast"
EMAIL = "noursoftdz@gmail.com"

BLUE = (59, 130, 246, 255)
BLUE_L = (147, 197, 253, 255)
TEAL = (45, 212, 191, 255)
GRAY = (203, 213, 225, 255)
RED = (248, 113, 113, 255)
GOLD = (251, 191, 36, 255)
WHITE = (241, 245, 249, 255)


# ---------------------------------------------------------------- app icon
def make_app_icon():
    rgba = Image.open(os.path.join(ROOT, "design", "NourIcon.png")).convert("RGBA")
    box = rgba.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    rgba = rgba.crop(box)
    side = max(rgba.size)
    out = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    out.paste(rgba, ((side - rgba.width) // 2, (side - rgba.height) // 2))
    return out.resize((512, 512), Image.LANCZOS)


def make_about_photo():
    im = Image.open(os.path.join(ROOT, "design", "noursoft.jpg")).convert("RGB")
    w, h = im.size
    side = w
    im = im.crop((0, 12, side, 12 + side)).resize((256, 256), Image.LANCZOS)
    m = Image.new("L", (1024, 1024), 0)
    ImageDraw.Draw(m).ellipse([0, 0, 1023, 1023], fill=255)
    m = m.resize((256, 256), Image.LANCZOS)
    im = im.convert("RGBA")
    im.putalpha(m)
    ring = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([6, 6, 1017, 1017], outline=(56, 189, 248, 255), width=12)
    ring = ring.resize((256, 256), Image.LANCZOS)
    im.alpha_composite(ring)
    return im


def icon_info(color, size):
    img, d, k = canvas(size)
    d.ellipse([18 * k, 18 * k, 82 * k, 82 * k], outline=color, width=int(6.5 * k))
    d.rounded_rectangle([46 * k, 44 * k, 54 * k, 70 * k], radius=3 * k, fill=color)
    d.ellipse([45 * k, 29 * k, 55 * k, 39 * k], fill=color)
    return fin(img, size)


# ---------------------------------------------------------------- ui icons
def canvas(size, ss=4):
    n = size * ss
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img), n / 100.0


def fin(img, size):
    return img.resize((size, size), Image.LANCZOS)


def arcs(d, k, cx, cy, radii, a0, a1, color, w):
    for r in radii:
        d.arc([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], a0, a1, fill=color, width=max(1, int(w * k)))


def dot(d, k, cx, cy, r, color):
    d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=color)


def icon_cast(color, size):
    img, d, k = canvas(size)
    d.rounded_rectangle([10 * k, 18 * k, 92 * k, 82 * k], radius=16 * k, outline=color, width=int(7 * k))
    d.rectangle([0, 50 * k, 46 * k, 100 * k], fill=(0, 0, 0, 0))
    dot(d, k, 18, 80, 5.5, color)
    arcs(d, k, 18, 80, [19, 33], -90, 0, color, 6.5)
    return fin(img, size)


def icon_send_group(size):
    img, d, k = canvas(size)
    # monitor
    d.rounded_rectangle([4 * k, 28 * k, 50 * k, 62 * k], radius=5 * k, fill=BLUE)
    d.rounded_rectangle([8 * k, 32 * k, 46 * k, 58 * k], radius=3 * k, fill=BLUE_L)
    d.rectangle([24 * k, 62 * k, 30 * k, 72 * k], fill=BLUE)
    d.rounded_rectangle([14 * k, 71 * k, 40 * k, 76 * k], radius=2 * k, fill=BLUE)
    # waves
    arcs(d, k, 52, 48, [8, 15], -55, 55, BLUE, 4)
    # phone
    d.rounded_rectangle([66 * k, 6 * k, 82 * k, 38 * k], radius=4 * k, outline=BLUE, width=int(4.5 * k))
    dot(d, k, 74, 33, 1.6, BLUE)
    # projector
    d.rounded_rectangle([60 * k, 58 * k, 98 * k, 82 * k], radius=6 * k, outline=BLUE, width=int(4.5 * k))
    dot(d, k, 82, 70, 7, BLUE)
    dot(d, k, 82, 70, 3, BLUE_L)
    d.line([(66 * k, 65 * k), (72 * k, 65 * k)], fill=BLUE, width=int(3 * k))
    return fin(img, size)


def icon_home(color, size):
    img, d, k = canvas(size)
    w = int(7 * k)
    d.line([(14 * k, 50 * k), (50 * k, 18 * k), (86 * k, 50 * k)], fill=color, width=w, joint="curve")
    d.rounded_rectangle([24 * k, 46 * k, 76 * k, 84 * k], radius=6 * k, outline=color, width=w)
    d.rectangle([42 * k, 62 * k, 58 * k, 84 * k], outline=color, width=int(6 * k))
    return fin(img, size)


def icon_devices(color, size):
    img, d, k = canvas(size)
    w = int(6.5 * k)
    d.rounded_rectangle([6 * k, 22 * k, 64 * k, 66 * k], radius=6 * k, outline=color, width=w)
    d.line([(20 * k, 80 * k), (50 * k, 80 * k)], fill=color, width=w)
    d.line([(35 * k, 66 * k), (35 * k, 80 * k)], fill=color, width=w)
    d.rounded_rectangle([68 * k, 38 * k, 94 * k, 82 * k], radius=6 * k, outline=color, width=w)
    return fin(img, size)


def icon_settings(color, size):
    img, d, k = canvas(size)
    import math
    w = int(6.5 * k)
    cx = cy = 50
    d.rounded_rectangle([24 * k, 24 * k, 76 * k, 76 * k], radius=10 * k, outline=color, width=w)
    d.rectangle([38 * k, 38 * k, 62 * k, 62 * k], outline=color, width=int(5 * k))
    for a in range(0, 360, 45):
        r0, r1 = 33, 44
        x0, y0 = cx + r0 * math.cos(math.radians(a)), cy + r0 * math.sin(math.radians(a))
        x1, y1 = cx + r1 * math.cos(math.radians(a)), cy + r1 * math.sin(math.radians(a))
        d.line([(x0 * k, y0 * k), (x1 * k, y1 * k)], fill=color, width=int(5 * k))
    return fin(img, size)


def icon_power(color, size):
    img, d, k = canvas(size)
    d.arc([18 * k, 20 * k, 82 * k, 84 * k], -55, 235, fill=color, width=int(8 * k))
    d.line([(50 * k, 10 * k), (50 * k, 48 * k)], fill=color, width=int(8 * k))
    return fin(img, size)


def icon_bolt(color, size):
    img, d, k = canvas(size)
    w = int(6 * k)
    pts = [(56, 8), (24, 54), (46, 54), (40, 92), (76, 42), (54, 42), (56, 8)]
    d.line([(x * k, y * k) for x, y in pts], fill=color, width=w, joint="curve")
    return fin(img, size)


def icon_stop(color, size):
    img, d, k = canvas(size)
    d.rounded_rectangle([18 * k, 18 * k, 82 * k, 82 * k], radius=14 * k, fill=color)
    return fin(img, size)


def icon_signal(color, size):
    img, d, k = canvas(size)
    dot(d, k, 50, 50, 8, color)
    arcs(d, k, 50, 50, [20, 33], -50, 50, color, 6)
    arcs(d, k, 50, 50, [20, 33], 130, 230, color, 6)
    return fin(img, size)


def icon_monitor(color, size):
    img, d, k = canvas(size)
    w = int(7 * k)
    d.rounded_rectangle([8 * k, 14 * k, 92 * k, 66 * k], radius=8 * k, outline=color, width=w)
    d.line([(50 * k, 66 * k), (50 * k, 82 * k)], fill=color, width=w)
    d.line([(28 * k, 84 * k), (72 * k, 84 * k)], fill=color, width=w)
    return fin(img, size)


def icon_phone(color, size):
    img, d, k = canvas(size)
    d.rounded_rectangle([26 * k, 6 * k, 74 * k, 94 * k], radius=10 * k, outline=color, width=int(7 * k))
    d.line([(42 * k, 82 * k), (58 * k, 82 * k)], fill=color, width=int(5 * k))
    return fin(img, size)


def icon_projector(color, size):
    img, d, k = canvas(size)
    d.rounded_rectangle([6 * k, 28 * k, 94 * k, 76 * k], radius=12 * k, outline=color, width=int(7 * k))
    dot(d, k, 60, 52, 15, color)
    dot(d, k, 60, 52, 7, (11, 17, 32, 255))
    d.line([(18 * k, 44 * k), (34 * k, 44 * k)], fill=color, width=int(5 * k))
    d.line([(18 * k, 58 * k), (34 * k, 58 * k)], fill=color, width=int(5 * k))
    return fin(img, size)


def icon_hotspot(color, size):
    img, d, k = canvas(size)
    dot(d, k, 50, 50, 8, color)
    arcs(d, k, 50, 50, [21, 35], -50, 50, color, 6.5)
    arcs(d, k, 50, 50, [21, 35], 130, 230, color, 6.5)
    d.line([(50 * k, 58 * k), (50 * k, 84 * k)], fill=color, width=int(6.5 * k))
    d.line([(36 * k, 84 * k), (64 * k, 84 * k)], fill=color, width=int(6.5 * k))
    return fin(img, size)


def build_ui_icons():
    os.makedirs(UI_DIR, exist_ok=True)
    os.makedirs(RES_UI, exist_ok=True)
    icons = {
        "ui_cast_recv": icon_cast(TEAL, 192),
        "ui_send_group": icon_send_group(192),
        "nav_home": icon_home(GRAY, 48),
        "nav_send": icon_cast(GRAY, 48),
        "nav_recv": icon_cast(GRAY, 48),
        "nav_devices": icon_devices(GRAY, 48),
        "nav_hotspot": icon_hotspot(GRAY, 48),
        "nav_settings": icon_info(GRAY, 48),
        "nav_home_on": icon_home(WHITE, 48),
        "nav_send_on": icon_cast(WHITE, 48),
        "nav_recv_on": icon_cast(WHITE, 48),
        "nav_devices_on": icon_devices(WHITE, 48),
        "nav_hotspot_on": icon_hotspot(WHITE, 48),
        "nav_settings_on": icon_info(WHITE, 48),
        "ic_power": icon_power(RED, 40),
        "ic_bolt": icon_bolt(GRAY, 40),
        "ic_stop": icon_stop(RED, 36),
        "ic_signal": icon_signal(WHITE, 36),
        "ic_monitor": icon_monitor(BLUE, 56),
        "ic_phone": icon_phone(BLUE, 56),
        "ic_projector": icon_projector(BLUE, 56),
    }
    for name, im in icons.items():
        im.save(os.path.join(UI_DIR, name + ".png"))
        im.save(os.path.join(RES_UI, name + ".png"))


# ---------------------------------------------------------------- banner
def find_font(name_part):
    try:
        out = subprocess.check_output(["fc-list", "--format=%{file}\n"], text=True)
        for f in out.splitlines():
            if name_part in f.lower():
                return f.strip()
    except Exception:
        pass
    return "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def make_banner(icon):
    w, h = 640, 360
    bg = Image.new("RGBA", (w, h), (11, 17, 32, 255))
    px = bg.load()
    for y in range(h):
        t = y / (h - 1)
        c = (int(11 + 8 * t), int(17 + 24 * t), int(32 + 50 * t))
        for x in range(w):
            px[x, y] = c + (255,)
    d = ImageDraw.Draw(bg)
    d.rectangle([6, 6, w - 7, h - 7], outline=(56, 189, 248, 255), width=5)
    ic = icon.resize((230, 230), Image.LANCZOS)
    bg.alpha_composite(ic, (40, 65))
    f1 = ImageFont.truetype(find_font("notosans-bold.ttf"), 54)
    f2 = ImageFont.truetype(find_font("notosans-bold.ttf"), 54)
    f3 = ImageFont.truetype(find_font("notosans-regular.ttf"), 27)
    d.text((292, 98), "Noursoftdz", font=f1, fill=(241, 245, 249, 255))
    d.text((292, 160), "Scr Cast", font=f2, fill=(56, 189, 248, 255))
    d.text((292, 238), EMAIL, font=f3, fill=GOLD)
    return bg


def main():
    os.makedirs(ASSETS, exist_ok=True)
    icon = make_app_icon()
    icon.save(os.path.join(ASSETS, "icon_512.png"))
    for sz in (128, 64):
        icon.resize((sz, sz), Image.LANCZOS).save(os.path.join(ASSETS, f"icon_{sz}.png"))
    icon.save(os.path.join(ASSETS, "icon.ico"), format="ICO",
              sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    for folder, sz in {"mipmap-mdpi": 48, "mipmap-hdpi": 72, "mipmap-xhdpi": 96,
                       "mipmap-xxhdpi": 144, "mipmap-xxxhdpi": 192}.items():
        os.makedirs(os.path.join(RES, folder), exist_ok=True)
        icon.resize((sz, sz), Image.LANCZOS).save(os.path.join(RES, folder, "ic_launcher.png"))
    ph = make_about_photo()
    ph.save(os.path.join(ASSETS, "ui", "about_photo.png"))
    ph.save(os.path.join(RES, "drawable-nodpi", "about_photo.png"))
    banner = make_banner(icon)
    banner.save(os.path.join(ASSETS, "banner_640x360.png"))
    os.makedirs(os.path.join(RES, "drawable-xhdpi"), exist_ok=True)
    banner.resize((320, 180), Image.LANCZOS).save(os.path.join(RES, "drawable-xhdpi", "ic_banner.png"))
    build_ui_icons()
    print("assets generated")


if __name__ == "__main__":
    main()
