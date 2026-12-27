"""Noursoftdz Scr Cast v3.5 - Desktop Sender & Receiver (Windows / Linux).

Contact: noursoftdz@gmail.com
Protocol:
  - UDP port 5001: discovery  "X7DISCOVER" -> "X7RECEIVER|<device_name>"
  - TCP port 5000: frames     [4-byte big-endian uint32 len][JPEG bytes]
"""

import io
import os
import socket
import sys
import threading
import time

# Ensure sibling modules (x7core, x7i18n) are importable when invoked from any cwd
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

from x7core import (  # noqa: E402,F401
    APP_EMAIL,
    APP_NAME,
    APP_VERSION,
    CONFIG_PATH,
    DISCOVERY_PORT,
    HOTSPOT_PREFIXES,
    MAX_FRAME_BYTES,
    STREAM_PORT,
    ReceiverServer,
    SenderStreamer,
    discover_devices,
    get_arp_neighbors,
    get_hotspot_clients_arp,
    get_local_ipv4s,
    load_config,
    recv_exact,
    resource_path,
    same_subnet_any,
    save_config,
)
from x7i18n import TRANSLATIONS  # noqa: E402
from x7hotspot import (  # noqa: E402,F401
    DirectHotspotManager,
    has_pywinrt,
    make_wifi_qr_image,
    open_system_hotspot_settings,
    wifi_qr_payload,
)

# Palette matching mockup (ui_reference.jpeg)
C = {
    "bg": "#0D1526",
    "surface": "#121C30",
    "border_line": "#1F2D45",
    "card": "#142034",
    "input": "#19273D",
    "card_border": "#23324E",
    "nav_active": "#243249",
    "blue": "#2563EB",
    "blue_hover": "#1D4ED8",
    "blue_border": "#3B82F6",
    "teal": "#0F9D8A",
    "teal_hover": "#0D9488",
    "teal_border": "#14B8A6",
    "stop_bg": "#3A1F2B",
    "stop_hover": "#4C2536",
    "stop_active": "#DC2626",
    "stop_active_hover": "#B91C1C",
    "stop_border": "#DC2626",
    "stop_fg": "#F87171",
    "net_bg": "#113130",
    "net_border": "#10B981",
    "net_fg": "#D1FAE5",
    "gold": "#FBBF24",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
    "btn_dark": "#1E293B",
    "btn_dark_hover": "#2A3A52",
}

FONT_FAMILY = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"
MONO_FAMILY = "Consolas" if sys.platform.startswith("win") else "DejaVu Sans Mono"

_RR_CACHE = {}


def _hex_to_rgba(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def _rounded_rect_photo(Image, ImageDraw, ImageTk, w, h, fill, border, radius, border_w):
    """Render a crisp anti-aliased rounded rectangle as a PhotoImage (cached)."""
    w = max(8, int(w))
    h = max(8, int(h))
    key = (w, h, fill, border, int(radius), int(border_w))
    if key in _RR_CACHE:
        return _RR_CACHE[key]
    ss = 3
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pad = max(1, int(border_w * ss / 2))
    out_col = _hex_to_rgba(border) if border and border_w > 0 else None
    d.rounded_rectangle(
        [pad, pad, w * ss - pad - 1, h * ss - pad - 1],
        radius=min(radius * ss, min(w, h) * ss // 2),
        fill=_hex_to_rgba(fill),
        outline=out_col,
        width=max(1, int(border_w * ss)) if out_col else 0,
    )
    img = img.resize((w, h), Image.LANCZOS)
    photo = ImageTk.PhotoImage(img)
    if len(_RR_CACHE) > 256:
        _RR_CACHE.clear()
    _RR_CACHE[key] = photo
    return photo


class RoundedCard:
    """Canvas-backed rounded card with smooth anti-aliased border and inner Frame."""

    def __init__(self, tk, Image, ImageDraw, ImageTk, parent, bg_outer, fill, border, radius=16, border_w=2, pad=14):
        self.tk = tk
        self.Image = Image
        self.ImageDraw = ImageDraw
        self.ImageTk = ImageTk
        self.fill = fill
        self.border = border
        self.radius = radius
        self.border_w = border_w
        self.pad = pad
        self.canvas = tk.Canvas(parent, bg=bg_outer, highlightthickness=0, bd=0)
        self.inner = tk.Frame(self.canvas, bg=fill)
        self._win_id = self.canvas.create_window(pad, pad, anchor="nw", window=self.inner)
        self._bg_id = None
        self._photo = None
        self._last_size = (0, 0)
        self.canvas.bind("<Configure>", self._on_configure)

    def _on_configure(self, event):
        w, h = event.width, event.height
        if w < 12 or h < 12 or (w, h) == self._last_size:
            return
        self._last_size = (w, h)
        self._redraw(w, h)

    def _redraw(self, w, h):
        photo = _rounded_rect_photo(
            self.Image, self.ImageDraw, self.ImageTk,
            w, h, self.fill, self.border, self.radius, self.border_w,
        )
        self._photo = photo
        if self._bg_id is None:
            self._bg_id = self.canvas.create_image(0, 0, anchor="nw", image=photo)
            self.canvas.tag_lower(self._bg_id)
        else:
            self.canvas.itemconfigure(self._bg_id, image=photo)
        iw = max(1, w - 2 * self.pad)
        ih = max(1, h - 2 * self.pad)
        self.canvas.coords(self._win_id, self.pad, self.pad)
        self.canvas.itemconfigure(self._win_id, width=iw, height=ih)

    def set_colors(self, fill=None, border=None):
        if fill is not None:
            self.fill = fill
            self.inner.configure(bg=fill)
        if border is not None:
            self.border = border
        w, h = self._last_size
        if w >= 12 and h >= 12:
            self._redraw(w, h)

    def pack(self, **kw):
        self.canvas.pack(**kw)

    def grid(self, **kw):
        self.canvas.grid(**kw)


class RoundedButton:
    """Smooth rounded canvas button with optional icon and hover state."""

    def __init__(
        self, tk, Image, ImageDraw, ImageTk, parent,
        text="", command=None, bg_outer=C["card"],
        fill=C["blue"], hover_fill=C["blue_hover"],
        fg=C["text"], border=None, border_w=0,
        radius=10, width=140, height=40,
        font=(FONT_FAMILY, 11, "bold"), icon=None, icon_side="left", anchor="center",
        padx=14,
    ):
        self.tk = tk
        self.Image = Image
        self.ImageDraw = ImageDraw
        self.ImageTk = ImageTk
        self.text = text
        self.command = command
        self.fill = fill
        self.hover_fill = hover_fill
        self.fg = fg
        self.border = border
        self.border_w = border_w
        self.radius = radius
        self.font = font
        self.icon = icon
        self.icon_side = icon_side
        self.anchor = anchor
        self.padx = padx
        self._hovered = False
        self._photo = None
        self._cur_w = width
        self._cur_h = height

        self.canvas = tk.Canvas(
            parent, bg=bg_outer, width=width, height=height,
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<Enter>", lambda _e: self._set_hover(True))
        self.canvas.bind("<Leave>", lambda _e: self._set_hover(False))
        self.canvas.bind("<ButtonRelease-1>", self._on_click)
        self._redraw()

    def _on_configure(self, event):
        if event.width >= 12 and event.height >= 12:
            if (event.width, event.height) != (self._cur_w, self._cur_h):
                self._cur_w, self._cur_h = event.width, event.height
                self._redraw()

    def _set_hover(self, state):
        if self._hovered != state:
            self._hovered = state
            self._redraw()

    def _on_click(self, event):
        if 0 <= event.x <= self._cur_w and 0 <= event.y <= self._cur_h:
            if self.command:
                self.command()

    def _redraw(self):
        w, h = max(12, self._cur_w), max(12, self._cur_h)
        fill = self.hover_fill if self._hovered else self.fill
        self._photo = _rounded_rect_photo(
            self.Image, self.ImageDraw, self.ImageTk,
            w, h, fill, self.border, self.radius, self.border_w,
        )
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor="nw", image=self._photo)

        cy = h / 2
        if self.icon is not None:
            iw = self.icon.width()
            if self.anchor == "w":
                ix = self.padx + iw / 2
                tx = self.padx + iw + 10
                self.canvas.create_image(ix, cy, image=self.icon)
                self.canvas.create_text(tx, cy, text=self.text, fill=self.fg, font=self.font, anchor="w")
            elif self.anchor == "e":
                ix = w - self.padx - iw / 2
                tx = w - self.padx - iw - 10
                self.canvas.create_image(ix, cy, image=self.icon)
                self.canvas.create_text(tx, cy, text=self.text, fill=self.fg, font=self.font, anchor="e")
            else:
                # measure text approximately with a temp canvas item
                tid = self.canvas.create_text(0, -200, text=self.text, font=self.font, anchor="w")
                bb = self.canvas.bbox(tid)
                self.canvas.delete(tid)
                tw = (bb[2] - bb[0]) if bb else 0
                gap = 8
                total = iw + gap + tw
                sx = (w - total) / 2
                if self.icon_side == "right":
                    self.canvas.create_text(sx, cy, text=self.text, fill=self.fg, font=self.font, anchor="w")
                    self.canvas.create_image(sx + tw + gap + iw / 2, cy, image=self.icon)
                else:
                    self.canvas.create_image(sx + iw / 2, cy, image=self.icon)
                    self.canvas.create_text(sx + iw + gap, cy, text=self.text, fill=self.fg, font=self.font, anchor="w")
        else:
            if self.anchor == "w":
                self.canvas.create_text(self.padx, cy, text=self.text, fill=self.fg, font=self.font, anchor="w")
            elif self.anchor == "e":
                self.canvas.create_text(w - self.padx, cy, text=self.text, fill=self.fg, font=self.font, anchor="e")
            else:
                self.canvas.create_text(w / 2, cy, text=self.text, fill=self.fg, font=self.font, anchor="center")

    def configure_btn(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self._redraw()

    def set_width(self, w):
        self._cur_w = w
        self.canvas.configure(width=w)
        self._redraw()

    def pack(self, **kw):
        self.canvas.pack(**kw)

    def grid(self, **kw):
        self.canvas.grid(**kw)


def _classify_device(name):
    low = (name or "").lower()
    if any(k in low for k in ("x7", "proj", "beamer", "tv", "box", "data")):
        return "projector"
    return "phone"


class NoursoftApp:
    """Modern mockup-matched tri-lingual desktop app (Sender + Receiver)."""

    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk, messagebox
        from PIL import Image, ImageDraw, ImageTk

        self.tk = tk
        self.ttk = ttk
        self.messagebox = messagebox
        self.Image = Image
        self.ImageDraw = ImageDraw
        self.ImageTk = ImageTk
        self.root = root

        self.cfg = load_config()
        self.lang = self.cfg.get("lang", "ar")
        if self.lang not in TRANSLATIONS:
            self.lang = "ar"
        self.page = "home"
        self.fullscreen = False

        self.receiver = ReceiverServer()
        self.hotspot = DirectHotspotManager()
        self.streamer = None
        self.stream_state = "ready"
        self.stream_detail = ""
        self._last_frame_id = -1
        self._photo_ref = None
        self._qr_photo = None
        self._last_qr_key = None
        self._last_hotspot_ip_refresh = 0.0
        self._last_hotspot_client_ips = set()
        self._discovered = []  # [(ip, name), ...]
        self._monitors = self._detect_monitors()
        self._ui_pump_id = None
        self._icons = {}
        self._quick_connect_pending = False
        self._ip_user_chosen = False
        self._hotspot_was_active = False

        self._load_icons()
        self._setup_window()
        self._setup_styles()
        self._build_shell()
        self._build_home_page()
        self._build_send_page()
        self._build_recv_page()
        self._build_devices_page()
        self._build_hotspot_page()
        self._build_settings_page()

        self.apply_language()
        self.show_page("home")
        self._start_discovery(silent=True)
        self._schedule_pump()

        self.root.bind("<F11>", lambda _e: self._on_f11())
        self.root.bind("<Escape>", lambda _e: self._on_escape())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def t(self, key):
        return TRANSLATIONS.get(self.lang, TRANSLATIONS["ar"]).get(key, key)

    def _load_icons(self):
        # App icons
        ico_png = resource_path(os.path.join("assets", "icon_128.png"))
        if os.path.exists(ico_png):
            try:
                base = self.Image.open(ico_png).convert("RGBA")
                self._icons["app_win"] = self.ImageTk.PhotoImage(base.resize((64, 64), self.Image.LANCZOS))
                self._icons["app_hdr"] = self.ImageTk.PhotoImage(base.resize((44, 44), self.Image.LANCZOS))
                self._icons["app_about"] = self.ImageTk.PhotoImage(base.resize((56, 56), self.Image.LANCZOS))
            except Exception:
                pass
        ph_path = resource_path(os.path.join("assets", "ui", "about_photo.png"))
        if os.path.exists(ph_path):
            try:
                ph = self.Image.open(ph_path).convert("RGBA")
                self._icons["about_photo"] = self.ImageTk.PhotoImage(ph.resize((96, 96), self.Image.LANCZOS))
            except Exception:
                pass
        # Flat UI icons
        specs = {
            "ui_send_group": (108, 108),
            "ui_cast_recv": (100, 100),
            "nav_home": (20, 20), "nav_home_on": (20, 20),
            "nav_send": (20, 20), "nav_send_on": (20, 20),
            "nav_recv": (20, 20), "nav_recv_on": (20, 20),
            "nav_devices": (20, 20), "nav_devices_on": (20, 20),
            "nav_hotspot": (20, 20), "nav_hotspot_on": (20, 20),
            "nav_settings": (20, 20), "nav_settings_on": (20, 20),
            "ic_power": (18, 18),
            "ic_bolt": (16, 16),
            "ic_stop": (15, 15),
            "ic_signal": (18, 18),
            "ic_monitor": (30, 30),
            "ic_phone": (30, 30),
            "ic_projector": (30, 30),
        }
        for name, sz in specs.items():
            p = resource_path(os.path.join("assets", "ui", f"{name}.png"))
            if os.path.exists(p):
                try:
                    im = self.Image.open(p).convert("RGBA").resize(sz, self.Image.LANCZOS)
                    self._icons[name] = self.ImageTk.PhotoImage(im)
                except Exception:
                    pass

    def _detect_monitors(self):
        try:
            import mss
            with mss.mss() as sct:
                mons = [(i, sct.monitors[i]["width"], sct.monitors[i]["height"]) for i in range(1, len(sct.monitors))]
                if mons:
                    return mons
        except Exception:
            pass
        return [(1, 0, 0)]

    def _setup_window(self):
        self.root.title(f"{APP_NAME} V{APP_VERSION}")
        self.root.geometry("1220x720")
        self.root.minsize(1060, 660)
        self.root.configure(bg=C["bg"])
        ico = resource_path(os.path.join("assets", "icon.ico"))
        if os.path.exists(ico):
            try:
                self.root.iconbitmap(ico)
            except Exception:
                pass
        if "app_win" in self._icons:
            try:
                self.root.iconphoto(True, self._icons["app_win"])
            except Exception:
                pass

    def _setup_styles(self):
        style = self.ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Dark.TCombobox",
            fieldbackground=C["input"],
            background=C["input"],
            foreground=C["text"],
            arrowcolor=C["muted"],
            bordercolor=C["card_border"],
            lightcolor=C["card_border"],
            darkcolor=C["card_border"],
            padding=6,
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", C["input"])],
            foreground=[("readonly", C["text"])],
            selectbackground=[("readonly", C["blue"])],
            selectforeground=[("readonly", C["text"])],
        )
        self.root.option_add("*TCombobox*Listbox.background", C["input"])
        self.root.option_add("*TCombobox*Listbox.foreground", C["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", C["blue"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", C["text"])

    def _btn(self, parent, **kw):
        return RoundedButton(self.tk, self.Image, self.ImageDraw, self.ImageTk, parent, **kw)

    def _card(self, parent, bg_outer=C["bg"], fill=C["card"], border=C["card_border"], radius=16, border_w=2, pad=14):
        return RoundedCard(self.tk, self.Image, self.ImageDraw, self.ImageTk, parent, bg_outer, fill, border, radius, border_w, pad)

    # ------------------------------------------------------------ Shell
    def _build_shell(self):
        tk = self.tk
        # Header
        self.header = tk.Frame(self.root, bg=C["surface"], height=80)
        self.header.pack(fill="x", side="top")
        self.header.pack_propagate(False)
        self.header_line = tk.Frame(self.root, bg=C["border_line"], height=1)
        self.header_line.pack(fill="x", side="top")

        # Right side of header packed first so AR/EN/FR and network pill never clip
        h_right = tk.Frame(self.header, bg=C["surface"])
        h_right.pack(side="right", padx=10, pady=8)

        self.pill_net = self._card(
            h_right, bg_outer=C["surface"], fill=C["net_bg"],
            border=C["net_border"], radius=16, border_w=1, pad=4,
        )
        self.pill_net.canvas.configure(width=220, height=36)
        self.pill_net.pack(side="right", padx=(6, 0))
        self.lbl_net_dot = tk.Label(self.pill_net.inner, text="●", font=(FONT_FAMILY, 10), fg=C["net_border"], bg=C["net_bg"])
        self.lbl_net_dot.pack(side="left", padx=(6, 4))
        self.lbl_net_text = tk.Label(self.pill_net.inner, font=(FONT_FAMILY, 9, "bold"), fg=C["net_fg"], bg=C["net_bg"])
        self.lbl_net_text.pack(side="left", padx=(0, 6))

        self.btn_quick = self._btn(
            h_right, text="", command=self._quick_connect, bg_outer=C["surface"],
            fill=C["btn_dark"], hover_fill=C["btn_dark_hover"], fg=C["text"],
            border=C["card_border"], border_w=1, radius=10, width=134, height=36,
            font=(FONT_FAMILY, 9, "bold"), icon=self._icons.get("ic_bolt"),
        )
        self.btn_quick.pack(side="right", padx=(6, 0))

        lang_wrap = tk.Frame(h_right, bg=C["surface"])
        lang_wrap.pack(side="right", padx=(0, 4))
        self.lang_btns = {}
        for code, short in (("ar", "AR"), ("en", "EN"), ("fr", "FR")):
            b = self._btn(
                lang_wrap, text=short, command=lambda c=code: self.set_language(c),
                bg_outer=C["surface"], fill=C["btn_dark"], hover_fill=C["btn_dark_hover"],
                fg=C["text"], border=C["card_border"], border_w=1, radius=8,
                width=34, height=32, font=(FONT_FAMILY, 8, "bold"),
            )
            b.pack(side="left", padx=2)
            self.lang_btns[code] = b

        # Left side of header: icon + title + subtitle/email + exit button
        h_left = tk.Frame(self.header, bg=C["surface"])
        h_left.pack(side="left", padx=10, pady=8)

        if "app_hdr" in self._icons:
            tk.Label(h_left, image=self._icons["app_hdr"], bg=C["surface"]).pack(side="left", padx=(0, 8))

        title_col = tk.Frame(h_left, bg=C["surface"])
        title_col.pack(side="left")

        title_top = tk.Frame(title_col, bg=C["surface"])
        title_top.pack(anchor="w")
        tk.Label(
            title_top, text=APP_NAME, font=(FONT_FAMILY, 15, "bold"),
            fg=C["text"], bg=C["surface"],
        ).pack(side="left")

        self.lbl_subtitle = tk.Label(
            title_col, font=(FONT_FAMILY, 8), fg=C["muted"], bg=C["surface"], anchor="w",
        )
        self.lbl_subtitle.pack(anchor="w", pady=(1, 0))
        tk.Label(
            title_col, text=APP_EMAIL, font=(FONT_FAMILY, 8, "bold"),
            fg=C["gold"], bg=C["surface"], anchor="w",
        ).pack(anchor="w")

        self.btn_exit = self._btn(
            h_left, text="", command=self._on_close, bg_outer=C["surface"],
            fill=C["stop_bg"], hover_fill=C["stop_hover"], fg=C["stop_fg"],
            border=C["stop_border"], border_w=1, radius=10, width=82, height=34,
            font=(FONT_FAMILY, 9, "bold"), icon=self._icons.get("ic_power"),
        )
        self.btn_exit.pack(side="left", padx=(8, 0))

        # Footer
        self.footer_line = tk.Frame(self.root, bg=C["border_line"], height=1)
        self.footer_line.pack(fill="x", side="bottom")
        self.footer = tk.Frame(self.root, bg=C["surface"], height=34)
        self.footer.pack(fill="x", side="bottom")
        self.footer.pack_propagate(False)
        self.lbl_footer = tk.Label(self.footer, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["surface"])
        self.lbl_footer.pack(side="right", padx=18, pady=6)
        self.lbl_footer_left = tk.Label(self.footer, text=APP_EMAIL, font=(FONT_FAMILY, 9), fg=C["gold"], bg=C["surface"])
        self.lbl_footer_left.pack(side="left", padx=18, pady=6)

        # Body: sidebar + main content
        self.body = tk.Frame(self.root, bg=C["bg"])
        self.body.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(self.body, bg=C["surface"], width=248)
        self.sidebar.pack_propagate(False)
        self.sidebar_line = tk.Frame(self.body, bg=C["border_line"], width=1)

        self.nav_btns = {}
        self.nav_keys = [
            ("home", "nav_home"),
            ("send", "nav_send"),
            ("recv", "nav_recv"),
            ("devices", "nav_devices"),
            ("hotspot", "nav_hotspot"),
            ("settings", "nav_settings"),
        ]
        nav_inner = tk.Frame(self.sidebar, bg=C["surface"])
        nav_inner.pack(fill="x", padx=12, pady=20)
        for key, icon_name in self.nav_keys:
            b = self._btn(
                nav_inner, text="", command=lambda k=key: self.show_page(k),
                bg_outer=C["surface"], fill=C["surface"], hover_fill=C["nav_active"],
                fg=C["muted"], radius=10, width=224, height=44,
                font=(FONT_FAMILY, 10, "bold"), icon=self._icons.get(icon_name),
                anchor="e", padx=14,
            )
            b.pack(fill="x", pady=4)
            self.nav_btns[key] = (b, icon_name)

        self.content = tk.Frame(self.body, bg=C["bg"])
        self.pages = {}
        self._dock_sidebar()

    def _dock_sidebar(self):
        self.sidebar.pack_forget()
        self.sidebar_line.pack_forget()
        self.content.pack_forget()
        if self.lang == "ar":
            self.sidebar.pack(side="right", fill="y")
            self.sidebar_line.pack(side="right", fill="y")
            self.content.pack(side="left", fill="both", expand=True)
        else:
            self.sidebar.pack(side="left", fill="y")
            self.sidebar_line.pack(side="left", fill="y")
            self.content.pack(side="right", fill="both", expand=True)

    # ------------------------------------------------------------ Home Page (Mockup)
    def _build_home_page(self):
        tk = self.tk
        ttk = self.ttk
        page = tk.Frame(self.content, bg=C["bg"])
        self.pages["home"] = page

        wrap = tk.Frame(page, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=26, pady=20)

        # Top 2 equal cards
        top_row = tk.Frame(wrap, bg=C["bg"])
        top_row.pack(fill="both", expand=True)
        top_row.columnconfigure(0, weight=1, uniform="topc")
        top_row.columnconfigure(1, weight=1, uniform="topc")
        top_row.rowconfigure(0, weight=1)

        # --- Left Card: Send Screen (Blue) ---
        send_card = self._card(top_row, bg_outer=C["bg"], fill=C["card"], border=C["blue_border"], radius=16, border_w=2, pad=16)
        send_card.grid(row=0, column=0, padx=(0, 12), sticky="nsew")
        sc = send_card.inner

        if "ui_send_group" in self._icons:
            tk.Label(sc, image=self._icons["ui_send_group"], bg=C["card"]).pack(pady=(6, 6))
        self.lbl_home_send_title = tk.Label(sc, font=(FONT_FAMILY, 18, "bold"), fg=C["text"], bg=C["card"])
        self.lbl_home_send_title.pack(pady=(0, 14))

        btn_pair = tk.Frame(sc, bg=C["card"])
        btn_pair.pack(pady=(0, 12))
        self.btn_home_start = self._btn(
            btn_pair, text="", command=self._start_stream_from_ui,
            bg_outer=C["card"], fill=C["blue"], hover_fill=C["blue_hover"],
            fg="#FFFFFF", radius=10, width=182, height=44,
            font=(FONT_FAMILY, 10, "bold"), icon=self._icons.get("ic_signal"),
        )
        self.btn_home_start.pack(side="right", padx=(8, 0))
        self.btn_home_stop = self._btn(
            btn_pair, text="", command=self._stop_stream,
            bg_outer=C["card"], fill=C["stop_bg"], hover_fill=C["stop_hover"],
            fg=C["stop_fg"], border=C["stop_border"], border_w=1, radius=10, width=162, height=44,
            font=(FONT_FAMILY, 10, "bold"), icon=self._icons.get("ic_stop"),
        )
        self.btn_home_stop.pack(side="left", padx=(0, 8))

        # Destination selector pill
        dest_row = tk.Frame(sc, bg=C["card"])
        dest_row.pack(pady=(2, 4))
        self.lbl_dest_prefix = tk.Label(dest_row, font=(FONT_FAMILY, 9, "bold"), fg=C["muted"], bg=C["card"])
        self.lbl_dest_prefix.pack(side="left", padx=(0, 8))
        self.var_ip = tk.StringVar(value=self.cfg.get("last_ip", ""))
        self.cmb_home_dest = ttk.Combobox(dest_row, textvariable=self.var_ip, width=22, style="Dark.TCombobox", justify="center")
        self.cmb_home_dest.pack(side="left")
        self.cmb_home_dest.bind("<<ComboboxSelected>>", lambda _e: self._on_dest_combo_pick())

        self.lbl_home_send_meta = tk.Label(sc, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"])
        self.lbl_home_send_meta.pack(pady=(4, 4))

        # --- Right Card: Receive Screen (Teal) ---
        recv_card = self._card(top_row, bg_outer=C["bg"], fill=C["card"], border=C["teal_border"], radius=16, border_w=2, pad=16)
        recv_card.grid(row=0, column=1, padx=(12, 0), sticky="nsew")
        rc = recv_card.inner

        if "ui_cast_recv" in self._icons:
            tk.Label(rc, image=self._icons["ui_cast_recv"], bg=C["card"]).pack(pady=(10, 8))
        self.lbl_home_recv_title = tk.Label(rc, font=(FONT_FAMILY, 18, "bold"), fg=C["text"], bg=C["card"])
        self.lbl_home_recv_title.pack(pady=(0, 14))

        self.btn_home_recv = self._btn(
            rc, text="", command=lambda: self.show_page("recv"),
            bg_outer=C["card"], fill=C["teal"], hover_fill=C["teal_hover"],
            fg="#FFFFFF", radius=10, width=320, height=44,
            font=(FONT_FAMILY, 11, "bold"),
        )
        self.btn_home_recv.pack(pady=(0, 12))

        self.lbl_home_recv_meta = tk.Label(rc, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"])
        self.lbl_home_recv_meta.pack(pady=(4, 4))

        # --- Quick Stream Settings Bar ---
        qbar = self._card(wrap, bg_outer=C["bg"], fill=C["card"], border=C["card_border"], radius=12, border_w=1, pad=10)
        qbar.canvas.configure(height=58)
        qbar.pack(fill="x", pady=(18, 14))
        qb = qbar.inner

        self.lbl_qsettings = tk.Label(qb, font=(FONT_FAMILY, 10, "bold"), fg=C["text"], bg=C["card"])
        self.lbl_qsettings.pack(side="right", padx=(12, 8))

        self.var_fps_choice = tk.StringVar()
        self.cmb_quick_fps = ttk.Combobox(qb, textvariable=self.var_fps_choice, state="readonly", width=18, style="Dark.TCombobox")
        self.cmb_quick_fps.pack(side="right", padx=8)
        self.cmb_quick_fps.bind("<<ComboboxSelected>>", lambda _e: self._on_quick_fps_change())
        self.lbl_qfps = tk.Label(qb, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"])
        self.lbl_qfps.pack(side="right", padx=(10, 2))

        self.var_res_choice = tk.StringVar()
        self.cmb_quick_res = ttk.Combobox(qb, textvariable=self.var_res_choice, state="readonly", width=18, style="Dark.TCombobox")
        self.cmb_quick_res.pack(side="right", padx=8)
        self.cmb_quick_res.bind("<<ComboboxSelected>>", lambda _e: self._on_quick_res_change())
        self.lbl_qres = tk.Label(qb, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"])
        self.lbl_qres.pack(side="right", padx=(10, 2))

        # --- Connected Devices Strip ---
        self.lbl_conn_hdr = tk.Label(wrap, font=(FONT_FAMILY, 11, "bold"), fg=C["text"], bg=C["bg"], anchor="e")
        self.lbl_conn_hdr.pack(fill="x", pady=(0, 8))

        dev_row = tk.Frame(wrap, bg=C["bg"])
        dev_row.pack(fill="x")
        dev_row.columnconfigure(0, weight=1, uniform="dc")
        dev_row.columnconfigure(1, weight=1, uniform="dc")
        dev_row.columnconfigure(2, weight=1, uniform="dc")

        self.dev_cards = {}
        specs = [
            (0, "pc", "ic_monitor"),
            (1, "phone", "ic_phone"),
            (2, "projector", "ic_projector"),
        ]
        for col, kind, ic_name in specs:
            dc = self._card(dev_row, bg_outer=C["bg"], fill=C["card"], border=C["card_border"], radius=12, border_w=1, pad=12)
            dc.canvas.configure(height=78)
            dc.grid(row=0, column=col, padx=(0 if col == 0 else 8, 0 if col == 2 else 8), sticky="ew")
            di = dc.inner
            dot = tk.Label(di, text="●", font=(FONT_FAMILY, 10), fg=C["muted"], bg=C["card"])
            dot.pack(side="left", padx=(4, 6))
            txt_box = tk.Frame(di, bg=C["card"])
            txt_box.pack(side="right", padx=(0, 8))
            t_lbl = tk.Label(txt_box, font=(FONT_FAMILY, 10, "bold"), fg=C["text"], bg=C["card"], anchor="e")
            t_lbl.pack(anchor="e")
            s_lbl = tk.Label(txt_box, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"], anchor="e")
            s_lbl.pack(anchor="e")
            if ic_name in self._icons:
                tk.Label(di, image=self._icons[ic_name], bg=C["card"]).pack(side="right", padx=(4, 4))
            self.dev_cards[kind] = {"card": dc, "dot": dot, "title": t_lbl, "sub": s_lbl, "ip": None}
            if kind in ("phone", "projector"):
                for w in (dc.canvas, di, txt_box, t_lbl, s_lbl):
                    w.bind("<Button-1>", lambda _e, k=kind: self._pick_device_card(k))
                    w.configure(cursor="hand2")

    # ------------------------------------------------------------ Send Page
    def _build_send_page(self):
        tk = self.tk
        ttk = self.ttk
        page = tk.Frame(self.content, bg=C["bg"])
        self.pages["send"] = page

        card = self._card(page, bg_outer=C["bg"], fill=C["card"], border=C["blue_border"], radius=16, border_w=2, pad=26)
        card.pack(fill="both", expand=True, padx=32, pady=24)
        sc = card.inner

        self.lbl_send_page_title = tk.Label(sc, font=(FONT_FAMILY, 19, "bold"), fg=C["text"], bg=C["card"])
        self.lbl_send_page_title.pack(pady=(6, 14))

        row_ip = tk.Frame(sc, bg=C["card"])
        row_ip.pack(pady=6)
        self.lbl_send_dest = tk.Label(row_ip, font=(FONT_FAMILY, 10, "bold"), fg=C["text"], bg=C["card"])
        self.lbl_send_dest.pack(side="left", padx=(0, 10))
        self.entry_send_ip = tk.Entry(
            row_ip, textvariable=self.var_ip, width=20, justify="center",
            font=(MONO_FAMILY, 14, "bold"), fg=C["blue_border"], bg=C["input"],
            insertbackground=C["text"], relief="flat",
            highlightthickness=1, highlightbackground=C["card_border"], highlightcolor=C["blue_border"],
        )
        self.entry_send_ip.pack(side="left", ipady=5, padx=(0, 10))
        self.entry_send_ip.bind("<KeyRelease>", lambda _e: setattr(self, "_ip_user_chosen", bool(self._extract_ip(self.var_ip.get()))))
        self.btn_send_discover = self._btn(
            row_ip, text="", command=lambda: self._start_discovery(silent=False),
            bg_outer=C["card"], fill=C["btn_dark"], hover_fill=C["btn_dark_hover"],
            fg=C["text"], border=C["card_border"], border_w=1, radius=10, width=155, height=38,
            font=(FONT_FAMILY, 10, "bold"),
        )
        self.btn_send_discover.pack(side="left")

        self.lbl_send_disc = tk.Label(sc, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"])
        self.lbl_send_disc.pack(pady=(4, 4))
        self.send_chips = tk.Frame(sc, bg=C["card"])
        self.send_chips.pack(pady=(2, 10))

        # Monitor & resolution row
        opts = tk.Frame(sc, bg=C["card"])
        opts.pack(pady=6)
        self.lbl_send_mon = tk.Label(opts, font=(FONT_FAMILY, 10), fg=C["muted"], bg=C["card"])
        self.cmb_monitor = ttk.Combobox(opts, state="readonly", width=22, style="Dark.TCombobox")
        if len(self._monitors) > 1:
            self.lbl_send_mon.pack(side="left", padx=(0, 6))
            self.cmb_monitor.pack(side="left", padx=(0, 18))
        self.lbl_send_res = tk.Label(opts, font=(FONT_FAMILY, 10), fg=C["muted"], bg=C["card"])
        self.lbl_send_res.pack(side="left", padx=(0, 6))
        self.cmb_send_res = ttk.Combobox(opts, textvariable=self.var_res_choice, state="readonly", width=18, style="Dark.TCombobox")
        self.cmb_send_res.pack(side="left")
        self.cmb_send_res.bind("<<ComboboxSelected>>", lambda _e: self._on_quick_res_change())

        # Sliders: quality + fps
        self.var_quality = tk.IntVar(value=int(self.cfg.get("quality", 65)))
        self.var_fps = tk.IntVar(value=int(self.cfg.get("fps", 20)))

        sl_wrap = tk.Frame(sc, bg=C["card"])
        sl_wrap.pack(fill="x", padx=70, pady=10)
        self.lbl_send_q, self.lbl_send_q_val = self._make_slider(sl_wrap, self.var_quality, 30, 95, "%")
        self.lbl_send_fps, self.lbl_send_fps_val = self._make_slider(sl_wrap, self.var_fps, 5, 60, " FPS", on_extra=self._sync_fps_combo)

        btn_row = tk.Frame(sc, bg=C["card"])
        btn_row.pack(pady=(16, 10))
        self.btn_send_start = self._btn(
            btn_row, text="", command=self._start_stream_from_ui,
            bg_outer=C["card"], fill=C["blue"], hover_fill=C["blue_hover"],
            fg="#FFFFFF", radius=10, width=190, height=46,
            font=(FONT_FAMILY, 12, "bold"), icon=self._icons.get("ic_signal"),
        )
        self.btn_send_start.pack(side="right", padx=(8, 0))
        self.btn_send_stop = self._btn(
            btn_row, text="", command=self._stop_stream,
            bg_outer=C["card"], fill=C["stop_bg"], hover_fill=C["stop_hover"],
            fg=C["stop_fg"], border=C["stop_border"], border_w=1, radius=10, width=190, height=46,
            font=(FONT_FAMILY, 12, "bold"), icon=self._icons.get("ic_stop"),
        )
        self.btn_send_stop.pack(side="left", padx=(0, 8))

        self.lbl_send_status = tk.Label(sc, font=(FONT_FAMILY, 11, "bold"), fg=C["muted"], bg=C["card"])
        self.lbl_send_status.pack(pady=(4, 2))
        self.lbl_send_stats = tk.Label(sc, font=(MONO_FAMILY, 10), fg=C["gold"], bg=C["card"])
        self.lbl_send_stats.pack()

    def _make_slider(self, parent, var, frm, to, suffix, on_extra=None):
        tk = self.tk
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x", pady=6)
        top = tk.Frame(row, bg=C["card"])
        top.pack(fill="x")
        lbl = tk.Label(top, font=(FONT_FAMILY, 10, "bold"), fg=C["text"], bg=C["card"])
        lbl.pack(side="left")
        val = tk.Label(top, text=f"{var.get()}{suffix}", font=(MONO_FAMILY, 10, "bold"), fg=C["blue_border"], bg=C["card"])
        val.pack(side="right")

        def on_chg(v):
            val.config(text=f"{int(float(v))}{suffix}")
            if on_extra:
                on_extra()
            self._save_prefs()

        tk.Scale(
            row, from_=frm, to=to, orient="horizontal", variable=var, showvalue=False,
            bg=C["card"], fg=C["text"], troughcolor=C["input"], activebackground=C["blue"],
            highlightthickness=0, bd=0, sliderrelief="flat", command=on_chg,
        ).pack(fill="x")
        return lbl, val

    # ------------------------------------------------------------ Receive Page
    def _build_recv_page(self):
        tk = self.tk
        page = tk.Frame(self.content, bg="#000000")
        self.pages["recv"] = page

        self.canvas_recv = tk.Label(page, bg="#000000", bd=0)
        self.canvas_recv.pack(fill="both", expand=True)
        self.canvas_recv.bind("<Double-Button-1>", lambda _e: self._toggle_fullscreen())

        self.recv_wait_card = self._card(page, bg_outer="#000000", fill=C["card"], border=C["teal_border"], radius=18, border_w=2, pad=28)
        self.recv_wait_card.canvas.configure(width=560, height=270)
        rw = self.recv_wait_card.inner
        self.lbl_recv_wait_title = tk.Label(rw, font=(FONT_FAMILY, 19, "bold"), fg=C["teal_border"], bg=C["card"])
        self.lbl_recv_wait_title.pack(pady=(8, 8))
        self.lbl_recv_wait_hint = tk.Label(rw, font=(FONT_FAMILY, 10), fg=C["muted"], bg=C["card"], wraplength=480, justify="center")
        self.lbl_recv_wait_hint.pack(pady=(0, 14))
        self.lbl_recv_ip = tk.Label(rw, text="   |   ".join(get_local_ipv4s()), font=(MONO_FAMILY, 26, "bold"), fg=C["blue_border"], bg=C["card"])
        self.lbl_recv_ip.pack(pady=(0, 8))
        self.lbl_recv_meta = tk.Label(rw, font=(FONT_FAMILY, 10, "bold"), fg=C["gold"], bg=C["card"])
        self.lbl_recv_meta.pack(pady=(0, 4))

        self.recv_bar = tk.Frame(page, bg=C["surface"], height=48)
        self.recv_bar.pack(fill="x", side="bottom")
        self.recv_bar.pack_propagate(False)
        self.lbl_recv_status = tk.Label(self.recv_bar, font=(FONT_FAMILY, 10, "bold"), fg=C["teal_border"], bg=C["surface"])
        self.lbl_recv_status.pack(side="left", padx=14)
        self.btn_recv_stop = self._btn(
            self.recv_bar, text="", command=self._stop_recv_and_home,
            bg_outer=C["surface"], fill=C["stop_bg"], hover_fill=C["stop_hover"],
            fg=C["stop_fg"], border=C["stop_border"], border_w=1, radius=8, width=145, height=32,
            font=(FONT_FAMILY, 9, "bold"), icon=self._icons.get("ic_stop"),
        )
        self.btn_recv_stop.pack(side="right", padx=(6, 12), pady=8)
        self.btn_fs = self._btn(
            self.recv_bar, text="", command=self._toggle_fullscreen,
            bg_outer=C["surface"], fill=C["btn_dark"], hover_fill=C["btn_dark_hover"],
            fg=C["text"], border=C["card_border"], border_w=1, radius=8, width=155, height=32,
            font=(FONT_FAMILY, 9, "bold"),
        )
        self.btn_fs.pack(side="right", padx=6, pady=8)
        self.lbl_fs_hint = tk.Label(self.recv_bar, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["surface"])
        self.lbl_fs_hint.pack(side="right", padx=8)

    # ------------------------------------------------------------ Devices Page
    def _build_devices_page(self):
        tk = self.tk
        page = tk.Frame(self.content, bg=C["bg"])
        self.pages["devices"] = page

        wrap = tk.Frame(page, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=32, pady=24)

        hdr = tk.Frame(wrap, bg=C["bg"])
        hdr.pack(fill="x", pady=(0, 10))
        self.lbl_dev_title = tk.Label(hdr, font=(FONT_FAMILY, 18, "bold"), fg=C["text"], bg=C["bg"])
        self.lbl_dev_title.pack(side="right")
        self.btn_dev_refresh = self._btn(
            hdr, text="", command=lambda: self._start_discovery(silent=False),
            bg_outer=C["bg"], fill=C["blue"], hover_fill=C["blue_hover"],
            fg="#FFFFFF", radius=10, width=130, height=36, font=(FONT_FAMILY, 10, "bold"),
        )
        self.btn_dev_refresh.pack(side="left")

        self.lbl_dev_hint = tk.Label(wrap, font=(FONT_FAMILY, 10), fg=C["muted"], bg=C["bg"], anchor="e")
        self.lbl_dev_hint.pack(fill="x", pady=(0, 14))
        self.dev_list_frame = tk.Frame(wrap, bg=C["bg"])
        self.dev_list_frame.pack(fill="both", expand=True)

    # ------------------------------------------------------------ Hotspot Page
    def _build_hotspot_page(self):
        tk = self.tk
        page = tk.Frame(self.content, bg=C["bg"])
        self.pages["hotspot"] = page

        wrap = tk.Frame(page, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=26, pady=18)
        wrap.columnconfigure(0, weight=1, uniform="hs")
        wrap.columnconfigure(1, weight=1, uniform="hs")
        wrap.rowconfigure(0, weight=1)

        # Left Card: Controls
        ctrl = self._card(wrap, bg_outer=C["bg"], fill=C["card"], border=C["blue_border"], radius=16, border_w=2, pad=18)
        ctrl.grid(row=0, column=0, padx=(0, 12), sticky="nsew")
        self.hs_ctrl_card = ctrl
        ci = ctrl.inner

        hdr = tk.Frame(ci, bg=C["card"])
        hdr.pack(fill="x", pady=(2, 4))
        self.hs_title_icon = None
        if "nav_hotspot_on" in self._icons:
            self.hs_title_icon = tk.Label(hdr, image=self._icons["nav_hotspot_on"], bg=C["card"])
            self.hs_title_icon.pack(side="left", padx=(0, 8))
        self.lbl_hs_title = tk.Label(
            hdr, font=(FONT_FAMILY, 13, "bold"), fg=C["text"], bg=C["card"],
            anchor="w", justify="left", wraplength=280,
        )
        self.lbl_hs_title.pack(side="left", fill="x", expand=True)

        self.lbl_hs_sub = tk.Label(
            ci, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"],
            wraplength=310, justify="left", anchor="w",
        )
        self.lbl_hs_sub.pack(fill="x", pady=(0, 8))

        self.lbl_hs_host_note = tk.Label(
            ci, font=(FONT_FAMILY, 9, "bold"), fg=C["gold"], bg=C["input"],
            wraplength=290, justify="left", anchor="w", padx=10, pady=7,
            highlightthickness=1, highlightbackground=C["card_border"],
        )
        self.lbl_hs_host_note.pack(fill="x", pady=(0, 10))

        self.lbl_hs_ssid_lbl = tk.Label(ci, font=(FONT_FAMILY, 10, "bold"), fg=C["text"], bg=C["card"], anchor="w")
        self.lbl_hs_ssid_lbl.pack(fill="x", pady=(2, 3))
        self.var_hs_ssid = tk.StringVar(value=self.cfg.get("hotspot_ssid", "DIRECT-NS-ScrCast"))
        tk.Entry(
            ci, textvariable=self.var_hs_ssid, font=(MONO_FAMILY, 12, "bold"),
            fg=C["blue_border"], bg=C["input"], insertbackground=C["text"], relief="flat",
            highlightthickness=1, highlightbackground=C["card_border"], highlightcolor=C["blue_border"],
        ).pack(fill="x", ipady=5, pady=(0, 8))

        self.lbl_hs_pass_lbl = tk.Label(ci, font=(FONT_FAMILY, 10, "bold"), fg=C["text"], bg=C["card"], anchor="w")
        self.lbl_hs_pass_lbl.pack(fill="x", pady=(2, 3))
        self.var_hs_pass = tk.StringVar(value=self.cfg.get("hotspot_pass", "12345678"))
        tk.Entry(
            ci, textvariable=self.var_hs_pass, font=(MONO_FAMILY, 12, "bold"),
            fg=C["gold"], bg=C["input"], insertbackground=C["text"], relief="flat",
            highlightthickness=1, highlightbackground=C["card_border"], highlightcolor=C["teal_border"],
        ).pack(fill="x", ipady=5, pady=(0, 12))

        self.btn_hs_toggle = self._btn(
            ci, text="", command=self._toggle_hotspot,
            bg_outer=C["card"], fill=C["teal"], hover_fill=C["teal_hover"],
            fg="#FFFFFF", radius=10, width=320, height=42,
            font=(FONT_FAMILY, 11, "bold"), icon=self._icons.get("ic_signal"),
        )
        self.btn_hs_toggle.pack(fill="x", pady=(0, 8))

        self.btn_hs_sys = self._btn(
            ci, text="", command=self._open_sys_hotspot,
            bg_outer=C["card"], fill=C["btn_dark"], hover_fill=C["btn_dark_hover"],
            fg=C["text"], border=C["card_border"], border_w=1, radius=10, width=320, height=36,
            font=(FONT_FAMILY, 9, "bold"),
        )
        self.btn_hs_sys.pack(fill="x", pady=(0, 8))

        self.lbl_hs_status = tk.Label(
            ci, font=(FONT_FAMILY, 10, "bold"), fg=C["muted"], bg=C["card"],
            wraplength=310, justify="center",
        )
        self.lbl_hs_status.pack(fill="x", pady=(2, 2))

        def _sync_ci_wrap(event):
            w = max(220, event.width - 8)
            self.lbl_hs_title.config(wraplength=max(180, w - 34))
            self.lbl_hs_sub.config(wraplength=w)
            self.lbl_hs_host_note.config(wraplength=max(180, w - 26))
            self.lbl_hs_status.config(wraplength=w)

        ci.bind("<Configure>", _sync_ci_wrap)

        # Right Card: Live Credentials + Connected Clients + QR Code + Quick actions
        info = self._card(wrap, bg_outer=C["bg"], fill=C["card"], border=C["teal_border"], radius=16, border_w=2, pad=18)
        info.grid(row=0, column=1, padx=(12, 0), sticky="nsew")
        ii = info.inner

        self.lbl_hs_info_title = tk.Label(ii, font=(FONT_FAMILY, 14, "bold"), fg=C["teal_border"], bg=C["card"])
        self.lbl_hs_info_title.pack(pady=(2, 6))

        self.lbl_hs_creds = tk.Label(
            ii, font=(MONO_FAMILY, 11, "bold"), fg=C["text"], bg=C["input"],
            justify="center", padx=12, pady=7,
            highlightthickness=1, highlightbackground=C["card_border"],
        )
        self.lbl_hs_creds.pack(fill="x", pady=(0, 6))

        self.lbl_hs_clients = tk.Label(
            ii, font=(FONT_FAMILY, 9, "bold"), fg=C["muted"], bg=C["card"],
            wraplength=310, justify="center",
        )
        self.lbl_hs_clients.pack(fill="x", pady=(0, 6))

        self.lbl_hs_qr = tk.Label(ii, bg=C["card"])
        self.lbl_hs_qr.pack(pady=(2, 3))
        self.lbl_hs_qr_hint = tk.Label(ii, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"])
        self.lbl_hs_qr_hint.pack(pady=(0, 6))

        self.lbl_hs_steps = tk.Label(
            ii, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"],
            justify="center", wraplength=310,
        )
        self.lbl_hs_steps.pack(pady=(2, 8))

        def _sync_ii_wrap(event):
            w = max(220, event.width - 8)
            self.lbl_hs_clients.config(wraplength=w)
            self.lbl_hs_steps.config(wraplength=w)

        ii.bind("<Configure>", _sync_ii_wrap)

        act_row = tk.Frame(ii, bg=C["card"])
        act_row.pack(pady=(2, 0))
        self.btn_hs_go_send = self._btn(
            act_row, text="", command=lambda: self.show_page("send"),
            bg_outer=C["card"], fill=C["blue"], hover_fill=C["blue_hover"],
            fg="#FFFFFF", radius=9, width=155, height=36, font=(FONT_FAMILY, 10, "bold"),
        )
        self.btn_hs_go_send.pack(side="left", padx=(0, 6))
        self.btn_hs_go_recv = self._btn(
            act_row, text="", command=lambda: self.show_page("recv"),
            bg_outer=C["card"], fill=C["teal"], hover_fill=C["teal_hover"],
            fg="#FFFFFF", radius=9, width=155, height=36, font=(FONT_FAMILY, 10, "bold"),
        )
        self.btn_hs_go_recv.pack(side="left", padx=(6, 0))

    def _hotspot_display_ip(self, ips=None):
        """Return (display_ip, waiting_for_adapter_bool) favoring the hotspot interface."""
        all_ips = ips if ips is not None else get_local_ipv4s()
        if self.hotspot.local_ip:
            return self.hotspot.local_ip, False
        for ip in all_ips:
            if ip.startswith(HOTSPOT_PREFIXES):
                return ip, False
        if self.hotspot.active and (not all_ips or all_ips[0] == "127.0.0.1"):
            return "192.168.137.1", True
        return (all_ips[0] if all_ips else "127.0.0.1"), False

    def _collect_hotspot_clients(self, active, local_ips=None):
        """Merge WinRT client records with hotspot ARP neighbors."""
        if not active:
            return [], set()
        merged = []
        seen_ips = set()
        for c in list(self.hotspot.clients):
            name = (c.get("name") or "").strip()
            ip = (c.get("ip") or "").strip()
            if ip:
                if ip not in seen_ips:
                    seen_ips.add(ip)
                    merged.append((name, ip))
            elif name:
                merged.append((name, ""))
        try:
            for aip in get_hotspot_clients_arp(local_ips=local_ips):
                if aip not in seen_ips:
                    seen_ips.add(aip)
                    merged.append(("", aip))
        except Exception:
            pass
        return merged, seen_ips

    def _toggle_hotspot(self):
        if self.hotspot.active or self.hotspot.status == "starting":
            self.hotspot.stop()
            return
        ssid = self.var_hs_ssid.get().strip()
        pw = self.var_hs_pass.get().strip()
        self._save_prefs()
        self.hotspot.start(ssid, pw, on_update=lambda *args: self.root.after(0, lambda: self._on_hotspot_update(*args)))

    def _open_sys_hotspot(self):
        ok, msg = open_system_hotspot_settings()
        if not ok:
            self.lbl_hs_status.config(
                text=self.t("hotspot_err_os") if msg == "windows_only" else f"{self.t('hotspot_status_error')} {msg}",
                fg=C["stop_fg"],
            )

    def _on_hotspot_update(self, _status, _ssid, _pw, _err_key, _err_detail):
        if self.hotspot.active != self._hotspot_was_active:
            self._hotspot_was_active = self.hotspot.active
            self._ip_user_chosen = False
            self.root.after(800, lambda: self._start_discovery(silent=True))
        self._refresh_hotspot_ui()
        self._refresh_header_net_pill()

    def _refresh_hotspot_ui(self):
        if not hasattr(self, "lbl_hs_status"):
            return
        st = self.hotspot.status
        active = self.hotspot.active
        ips = get_local_ipv4s()
        disp_ip, waiting_ip = self._hotspot_display_ip(ips)
        ssid_show = self.hotspot.ssid if active else (self.var_hs_ssid.get().strip() or "DIRECT-NS-ScrCast")
        pass_show = self.hotspot.password if active else (self.var_hs_pass.get().strip() or "12345678")

        if active or st == "starting":
            self.btn_hs_toggle.configure_btn(
                text=self.t("hotspot_stop"),
                fill=C["stop_active"],
                hover_fill=C["stop_active_hover"],
                icon=self._icons.get("ic_stop"),
            )
            self.hs_ctrl_card.set_colors(border=C["teal_border"])
        else:
            self.btn_hs_toggle.configure_btn(
                text=self.t("hotspot_start"),
                fill=C["teal"],
                hover_fill=C["teal_hover"],
                icon=self._icons.get("ic_signal"),
            )
            self.hs_ctrl_card.set_colors(border=C["blue_border"])

        if st == "active":
            self.lbl_hs_status.config(text=f"● {self.t('hotspot_status_active')}", fg=C["net_border"])
        elif st == "starting":
            self.lbl_hs_status.config(text=self.t("hotspot_status_starting"), fg=C["gold"])
        elif st == "error":
            base_msg = self.t(self.hotspot.error_key or "hotspot_status_error")
            detail = f" {self.hotspot.error_detail}" if self.hotspot.error_detail else ""
            self.lbl_hs_status.config(text=(base_msg + detail).strip(), fg=C["stop_fg"])
        else:
            self.lbl_hs_status.config(text=self.t("hotspot_status_idle"), fg=C["muted"])

        ip_line = f"IP: {disp_ip}  •  Port: {STREAM_PORT}"
        if waiting_ip:
            ip_line += f"\n{self.t('hotspot_waiting_ip')}"
        self.lbl_hs_creds.config(
            text=f"SSID: {ssid_show}\nPASS: {pass_show}\n{ip_line}"
        )

        # Connected clients status & auto-discovery when a new client joins
        clients, client_ips = self._collect_hotspot_clients(active, local_ips=ips)
        if active:
            if clients:
                parts = []
                for name, cip in clients:
                    if name and cip:
                        parts.append(f"{name} ({cip})")
                    elif cip:
                        parts.append(cip)
                    elif name:
                        parts.append(name)
                txt = f"● {self.t('hotspot_clients_some')}: {len(clients)} — {', '.join(parts)}"
                self.lbl_hs_clients.config(text=txt, fg=C["net_border"])
            else:
                self.lbl_hs_clients.config(text=self.t("hotspot_clients_none"), fg=C["muted"])
            new_ips = client_ips - self._last_hotspot_client_ips
            self._last_hotspot_client_ips = client_ips
            if new_ips:
                self.root.after(1500, lambda: self._start_discovery(silent=True))
        else:
            self._last_hotspot_client_ips.clear()
            self.lbl_hs_clients.config(text="", fg=C["muted"])

        # Render Wi-Fi QR Code (always show preview for configured/active credentials)
        qr_key = (ssid_show, pass_show)
        if qr_key != self._last_qr_key:
            self._last_qr_key = qr_key
            qr_img = make_wifi_qr_image(ssid_show, pass_show, size=140)
            if qr_img is not None:
                self._qr_photo = self.ImageTk.PhotoImage(qr_img)
                self.lbl_hs_qr.config(image=self._qr_photo, bg="#FFFFFF", padx=5, pady=5)
                self.lbl_hs_qr_hint.pack(pady=(0, 6))
            else:
                self._qr_photo = None
                self.lbl_hs_qr.config(image="", bg=C["card"], padx=0, pady=0)

    # ------------------------------------------------------------ Settings Page
    def _build_settings_page(self):
        tk = self.tk
        ttk = self.ttk
        page = tk.Frame(self.content, bg=C["bg"])
        self.pages["settings"] = page

        wrap = tk.Frame(page, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=32, pady=24)
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1, uniform="st")
        wrap.columnconfigure(1, weight=1, uniform="st")

        # Settings Card
        st_card = self._card(wrap, bg_outer=C["bg"], fill=C["card"], border=C["card_border"], radius=16, border_w=1, pad=22)
        st_card.grid(row=0, column=0, padx=(0, 12), sticky="nsew")
        si = st_card.inner

        self.lbl_set_title = tk.Label(si, font=(FONT_FAMILY, 17, "bold"), fg=C["text"], bg=C["card"])
        self.lbl_set_title.pack(anchor="w", pady=(0, 14))

        self.lbl_set_lang = tk.Label(si, font=(FONT_FAMILY, 10, "bold"), fg=C["muted"], bg=C["card"])
        self.lbl_set_lang.pack(anchor="w", pady=(4, 6))
        lang_row = tk.Frame(si, bg=C["card"])
        lang_row.pack(anchor="w", pady=(0, 16))
        self.set_lang_btns = {}
        for code in ("ar", "en", "fr"):
            b = self._btn(
                lang_row, text=TRANSLATIONS[code][f"lang_{code}"],
                command=lambda c=code: self.set_language(c),
                bg_outer=C["card"], fill=C["input"], hover_fill=C["nav_active"],
                fg=C["text"], border=C["card_border"], border_w=1, radius=9, width=105, height=38,
                font=(FONT_FAMILY, 10, "bold"),
            )
            b.pack(side="left", padx=(0, 8))
            self.set_lang_btns[code] = b

        self.lbl_set_res = tk.Label(si, font=(FONT_FAMILY, 10, "bold"), fg=C["muted"], bg=C["card"])
        self.lbl_set_res.pack(anchor="w", pady=(6, 4))
        self.cmb_set_res = ttk.Combobox(si, textvariable=self.var_res_choice, state="readonly", width=24, style="Dark.TCombobox")
        self.cmb_set_res.pack(anchor="w", pady=(0, 12))
        self.cmb_set_res.bind("<<ComboboxSelected>>", lambda _e: self._on_quick_res_change())

        self.lbl_set_fps = tk.Label(si, font=(FONT_FAMILY, 10, "bold"), fg=C["muted"], bg=C["card"])
        self.lbl_set_fps.pack(anchor="w", pady=(6, 4))
        self.cmb_set_fps = ttk.Combobox(si, textvariable=self.var_fps_choice, state="readonly", width=24, style="Dark.TCombobox")
        self.cmb_set_fps.pack(anchor="w", pady=(0, 12))
        self.cmb_set_fps.bind("<<ComboboxSelected>>", lambda _e: self._on_quick_fps_change())

        # About Card
        wrap.columnconfigure(0, weight=1, uniform="")
        wrap.columnconfigure(1, weight=2, uniform="")
        ab_card = self._card(wrap, bg_outer=C["bg"], fill=C["card"], border=C["blue_border"], radius=16, border_w=1, pad=16)
        ab_card.grid(row=0, column=1, padx=(12, 0), sticky="nsew")
        ai = ab_card.inner

        self.lbl_about_title = tk.Label(ai, font=(FONT_FAMILY, 15, "bold"), fg=C["text"], bg=C["card"])
        self.lbl_about_title.pack(pady=(0, 6))
        if "about_photo" in self._icons:
            tk.Label(ai, image=self._icons["about_photo"], bg=C["card"]).pack(pady=(0, 6))
        self.lbl_about_text = tk.Label(ai, font=(FONT_FAMILY, 10), fg=C["text"], bg=C["card"],
                                       justify="center", wraplength=470)
        self.lbl_about_text.pack(pady=(0, 8), fill="x")
        ai.bind("<Configure>", lambda e: self.lbl_about_text.config(wraplength=max(220, e.width - 30)))
        if "app_about" in self._icons:
            tk.Label(ai, image=self._icons["app_about"], bg=C["card"]).pack(pady=(0, 4))
        tk.Label(ai, text=APP_EMAIL, font=(FONT_FAMILY, 11, "bold"), fg=C["gold"], bg=C["card"]).pack()
        self.lbl_about_fb = tk.Label(ai, font=(FONT_FAMILY, 10, "bold"), fg="#60A5FA", bg=C["card"])
        self.lbl_about_fb.pack(pady=(2, 4))
        self.lbl_about_meta = tk.Label(ai, font=(FONT_FAMILY, 9), fg=C["muted"], bg=C["card"], justify="center")
        self.lbl_about_meta.pack(pady=(0, 2))

    # ------------------------------------------------------------ Language & State
    def _res_options(self):
        return [(720, "720p HD"), (1080, "1080p Full HD"), (0, self.t("res_original"))]

    def _fps_options(self):
        return [15, 20, 30, 60]

    def _sync_res_combo(self):
        opts = self._res_options()
        labels = [lbl for _, lbl in opts]
        cur = int(self.cfg.get("res", 1080))
        sel = next((lbl for v, lbl in opts if v == cur), labels[1])
        for cmb in (self.cmb_quick_res, self.cmb_send_res, self.cmb_set_res):
            cmb["values"] = labels
        self.var_res_choice.set(sel)

    def _sync_fps_combo(self):
        fps_vals = self._fps_options()
        labels = [f"{v} FPS" for v in fps_vals]
        cur = int(self.var_fps.get())
        nearest = min(fps_vals, key=lambda x: abs(x - cur))
        for cmb in (self.cmb_quick_fps, self.cmb_set_fps):
            cmb["values"] = labels
        self.var_fps_choice.set(f"{nearest} FPS")

    def _on_quick_res_change(self):
        chosen = self.var_res_choice.get()
        for val, lbl in self._res_options():
            if lbl == chosen:
                self.cfg["res"] = val
                save_config(self.cfg)
                break
        self._refresh_stream_ui()

    def _on_quick_fps_change(self):
        txt = self.var_fps_choice.get().split()[0]
        try:
            fps = int(txt)
            self.var_fps.set(fps)
            self.lbl_send_fps_val.config(text=f"{fps} FPS")
            self._save_prefs()
        except Exception:
            pass

    def _save_prefs(self):
        self.cfg["lang"] = self.lang
        self.cfg["last_ip"] = self._extract_ip(self.var_ip.get())
        self.cfg["quality"] = int(self.var_quality.get())
        self.cfg["fps"] = int(self.var_fps.get())
        if hasattr(self, "var_hs_ssid"):
            self.cfg["hotspot_ssid"] = self.var_hs_ssid.get().strip() or "DIRECT-NS-ScrCast"
            self.cfg["hotspot_pass"] = self.var_hs_pass.get().strip() or "12345678"
        save_config(self.cfg)

    def _extract_ip(self, raw):
        s = (raw or "").strip()
        if "(" in s and ")" in s:
            inner = s[s.rfind("(") + 1 : s.rfind(")")].strip()
            if inner:
                return inner
        return s

    def _on_dest_combo_pick(self):
        ip = self._extract_ip(self.var_ip.get())
        if ip:
            self._ip_user_chosen = True
            self.var_ip.set(ip)
            self._save_prefs()
            self._render_send_chips()

    def set_language(self, code):
        if code not in TRANSLATIONS:
            return
        self.lang = code
        self._save_prefs()
        self._dock_sidebar()
        self.apply_language()

    def _refresh_header_net_pill(self):
        ips = get_local_ipv4s()
        has_lan = any(ip != "127.0.0.1" for ip in ips)
        if self.hotspot.active:
            disp_ip, _waiting = self._hotspot_display_ip(ips)
            txt = f"{self.t('hotspot_badge_active')} • {disp_ip}"
        else:
            txt = f"{self.t('net_ok') if has_lan else self.t('net_none')} • {ips[0]}"
        self.lbl_net_text.config(text=txt)
        self.lbl_net_text.update_idletasks()
        pill_w = max(195, self.lbl_net_text.winfo_reqwidth() + 34)
        self.pill_net.canvas.configure(width=pill_w)

    def apply_language(self):
        self.root.title(f"{APP_NAME} V{APP_VERSION}")
        self.lbl_subtitle.config(text=self.t("subtitle"))
        self.btn_exit.configure_btn(text=self.t("exit"))
        self.btn_quick.configure_btn(text=self.t("quick_connect"))

        ips = get_local_ipv4s()
        self._refresh_header_net_pill()

        for code, b in self.lang_btns.items():
            active = code == self.lang
            b.configure_btn(
                fill=C["blue"] if active else C["btn_dark"],
                hover_fill=C["blue_hover"] if active else C["btn_dark_hover"],
                fg="#FFFFFF" if active else C["muted"],
                border=C["blue_border"] if active else C["card_border"],
            )
        for code, b in self.set_lang_btns.items():
            active = code == self.lang
            b.configure_btn(
                fill=C["blue"] if active else C["input"],
                hover_fill=C["blue_hover"] if active else C["nav_active"],
                fg="#FFFFFF" if active else C["text"],
                border=C["blue_border"] if active else C["card_border"],
            )

        # Sidebar nav
        nav_anchor = "e" if self.lang == "ar" else "w"
        for key, icon_name in self.nav_keys:
            b, _ = self.nav_btns[key]
            active = key == self.page
            ic = self._icons.get(icon_name + "_on" if active else icon_name)
            b.configure_btn(
                text=self.t(icon_name),
                fill=C["nav_active"] if active else C["surface"],
                hover_fill=C["nav_active"],
                fg=C["text"] if active else C["muted"],
                icon=ic,
                anchor=nav_anchor,
            )

        # Home page
        self.lbl_home_send_title.config(text=self.t("send_title"))
        self.lbl_dest_prefix.config(text=f"{self.t('destination')}:")
        self.lbl_home_recv_title.config(text=self.t("recv_title"))
        self.btn_home_recv.configure_btn(text=self.t("start_recv"))
        self.lbl_qsettings.config(text=f"{self.t('quick_settings')}:")
        self.lbl_qres.config(text=f"{self.t('resolution')}:")
        self.lbl_qfps.config(text=f"{self.t('stream_speed')}:")
        self.lbl_conn_hdr.config(text=self.t("connected_devices"), anchor="e" if self.lang == "ar" else "w")

        # Send page
        self.lbl_send_page_title.config(text=self.t("send_title"))
        self.lbl_send_dest.config(text=f"{self.t('destination')}:")
        self.btn_send_discover.configure_btn(text=self.t("discover_btn"))
        self.lbl_send_mon.config(text=f"{self.t('monitor')}:")
        mon_labels = [
            f"{self.t('monitor_item')} {i}" + (f" ({w}x{h})" if w and h else "")
            for i, w, h in self._monitors
        ]
        cur_m = self.cmb_monitor.current()
        self.cmb_monitor["values"] = mon_labels
        self.cmb_monitor.current(cur_m if 0 <= cur_m < len(mon_labels) else 0)
        self.lbl_send_res.config(text=f"{self.t('resolution')}:")
        self.lbl_send_q.config(text=f"{self.t('quality')}:")
        self.lbl_send_fps.config(text=f"{self.t('stream_speed')}:")

        # Recv page
        host = socket.gethostname()
        self.lbl_recv_wait_title.config(text=self.t("recv_waiting_title"))
        self.lbl_recv_wait_hint.config(text=self.t("recv_waiting_hint"))
        self.lbl_recv_meta.config(text=f"{self.t('device_name')}: {host}   •   {self.t('port')}: {STREAM_PORT}")
        self.lbl_fs_hint.config(text=self.t("fs_hint"))
        self.btn_recv_stop.configure_btn(text=self.t("stop_recv"))
        self.btn_fs.configure_btn(text=self.t("fs_exit") if self.fullscreen else self.t("fs_enter"))

        # Devices page
        self.lbl_dev_title.config(text=self.t("devices_title"))
        self.lbl_dev_hint.config(text=self.t("devices_hint"))
        self.btn_dev_refresh.configure_btn(text=self.t("refresh"))
        self._render_devices_list()

        # Hotspot page
        hs_anchor = "e" if self.lang == "ar" else "w"
        hs_just = "right" if self.lang == "ar" else "left"
        if self.hs_title_icon is not None:
            self.hs_title_icon.pack_forget()
        self.lbl_hs_title.pack_forget()
        if self.lang == "ar":
            if self.hs_title_icon is not None:
                self.hs_title_icon.pack(side="right", padx=(8, 0))
            self.lbl_hs_title.pack(side="right", fill="x", expand=True)
        else:
            if self.hs_title_icon is not None:
                self.hs_title_icon.pack(side="left", padx=(0, 8))
            self.lbl_hs_title.pack(side="left", fill="x", expand=True)
        self.lbl_hs_title.config(text=self.t("hotspot_title"), anchor=hs_anchor, justify=hs_just)
        self.lbl_hs_sub.config(text=self.t("hotspot_subtitle"), anchor=hs_anchor, justify=hs_just)
        self.lbl_hs_host_note.config(text=self.t("hotspot_host_note"), anchor=hs_anchor, justify=hs_just)
        self.lbl_hs_ssid_lbl.config(text=self.t("hotspot_ssid"), anchor=hs_anchor)
        self.lbl_hs_pass_lbl.config(text=self.t("hotspot_pass"), anchor=hs_anchor)
        self.btn_hs_sys.configure_btn(text=self.t("hotspot_sys_btn"))
        self.lbl_hs_info_title.config(text=self.t("hotspot_badge_active"))
        self.lbl_hs_qr_hint.config(text=self.t("hotspot_qr_hint"))
        self.lbl_hs_steps.config(text=self.t("hotspot_steps"))
        self.btn_hs_go_send.configure_btn(text=self.t("hotspot_go_send"))
        self.btn_hs_go_recv.configure_btn(text=self.t("hotspot_go_recv"))
        self._refresh_hotspot_ui()

        # Settings page
        self.lbl_set_title.config(text=self.t("settings_title"))
        self.lbl_set_lang.config(text=self.t("language"))
        self.lbl_set_res.config(text=self.t("resolution"))
        self.lbl_set_fps.config(text=self.t("stream_speed"))
        self.lbl_about_title.config(text=self.t("about"))
        self.lbl_about_text.config(text=self.t("about_text"))
        self.lbl_about_fb.config(text=self.t("about_fb"))
        self.lbl_about_meta.config(
            text=f"{self.t('version')}: {APP_VERSION}   •   {self.t('device_name')}: {host}"
        )

        # Footer
        self.lbl_footer.config(text=f"{self.t('version')} {APP_VERSION}   •   {APP_NAME}   •   {self.t('footer_ready')}")

        self._sync_res_combo()
        self._sync_fps_combo()
        self._refresh_stream_ui()
        self._refresh_device_cards()

    # ------------------------------------------------------------ Navigation
    def show_page(self, page_key):
        if self.page == "recv" and page_key != "recv":
            self._set_fullscreen(False)
            self.receiver.stop()
            self._last_frame_id = -1
            self.canvas_recv.config(image="")
            self._photo_ref = None

        for p in self.pages.values():
            p.pack_forget()
        self.page = page_key
        self.pages[page_key].pack(fill="both", expand=True)

        # Update sidebar highlight
        nav_anchor = "e" if self.lang == "ar" else "w"
        for key, icon_name in self.nav_keys:
            b, _ = self.nav_btns[key]
            active = key == page_key
            b.configure_btn(
                fill=C["nav_active"] if active else C["surface"],
                fg=C["text"] if active else C["muted"],
                icon=self._icons.get(icon_name + "_on" if active else icon_name),
                anchor=nav_anchor,
            )

        if page_key == "recv":
            self.lbl_recv_ip.config(text="   |   ".join(get_local_ipv4s()))
            self.recv_wait_card.canvas.place(relx=0.5, rely=0.46, anchor="center")
            self.receiver.start()
        elif page_key == "devices":
            self._start_discovery(silent=False)
        elif page_key == "send":
            self._render_send_chips()
            if not (self.streamer and self.streamer.running):
                self._start_discovery(silent=True)
        self._refresh_device_cards()
        self._refresh_stream_ui()

    def _stop_recv_and_home(self):
        self.show_page("home")

    # ------------------------------------------------------------ Discovery & Devices
    def _start_discovery(self, silent=False):
        if not silent:
            self.lbl_send_disc.config(text=self.t("discovering"), fg=C["blue_border"])
            self.lbl_dev_hint.config(text=self.t("discovering"), fg=C["blue_border"])

        def worker():
            extra = self.hotspot.get_client_ips()
            devs = discover_devices(timeout=2.0, extra_hosts=extra)
            self.root.after(0, lambda: self._on_discovery_done(devs))

        threading.Thread(target=worker, daemon=True).start()

    def _on_discovery_done(self, devices):
        if self.hotspot.active:
            devices = sorted(devices, key=lambda d: (0 if d[0].startswith(HOTSPOT_PREFIXES) else 1))
        self._discovered = devices
        combo_vals = [f"{name} ({ip})" for ip, name in devices]
        self.cmb_home_dest["values"] = combo_vals

        streaming = self.streamer is not None and self.streamer.running
        if devices and not streaming:
            cur = self._extract_ip(self.var_ip.get())
            found_ips = [ip for ip, _ in devices]
            local_ips = get_local_ipv4s()
            should_replace = (
                (not cur)
                or (cur not in found_ips and (not self._ip_user_chosen or not same_subnet_any(cur, local_ips)))
                or (self.hotspot.active and not cur.startswith(HOTSPOT_PREFIXES) and devices[0][0].startswith(HOTSPOT_PREFIXES))
            )
            if should_replace:
                self.var_ip.set(devices[0][0])
                self._ip_user_chosen = False
                self._save_prefs()

        if devices:
            self.lbl_send_disc.config(text=f"{self.t('found_devices')}: {len(devices)}", fg=C["net_border"])
            self.lbl_dev_hint.config(text=f"{self.t('found_devices')}: {len(devices)}", fg=C["net_border"])
        else:
            self.lbl_send_disc.config(text=self.t("no_devices"), fg=C["muted"])
            self.lbl_dev_hint.config(text=self.t("no_devices"), fg=C["muted"])

        self._render_send_chips()
        self._render_devices_list()
        self._refresh_device_cards()

        if self._quick_connect_pending:
            self._quick_connect_pending = False
            if devices:
                self.var_ip.set(devices[0][0])
                self._ip_user_chosen = False
                self._save_prefs()
                self._start_stream_from_ui()
            else:
                self.show_page("send")

    def _quick_connect(self):
        cur = self._extract_ip(self.var_ip.get())
        found_ips = [ip for ip, _ in self._discovered]
        local_ips = get_local_ipv4s()
        if cur and (cur in found_ips or same_subnet_any(cur, local_ips)):
            self._start_stream_from_ui()
        elif self._discovered:
            self.var_ip.set(self._discovered[0][0])
            self._ip_user_chosen = False
            self._save_prefs()
            self._start_stream_from_ui()
        else:
            self._quick_connect_pending = True
            self._start_discovery(silent=False)

    def _render_send_chips(self):
        for ch in self.send_chips.winfo_children():
            ch.destroy()
        cur = self._extract_ip(self.var_ip.get())
        for ip, name in self._discovered:
            selected = bool(cur and ip == cur)
            chip_txt = f"✓ {name}  ({ip})" if selected else f"{name}  ({ip})"
            chip_w = max(245, min(460, len(chip_txt) * 9 + 30))
            b = self._btn(
                self.send_chips,
                text=chip_txt,
                command=lambda a=ip: self._select_dest(a),
                bg_outer=C["card"],
                fill=C["blue"] if selected else C["input"],
                hover_fill=C["blue_hover"] if selected else C["blue"],
                fg=C["text"],
                border=C["blue_border"] if selected else C["card_border"],
                border_w=1, radius=9,
                width=chip_w, height=32, font=(FONT_FAMILY, 9, "bold"),
            )
            b.pack(side="left", padx=4, pady=2)

    def _render_devices_list(self):
        for ch in self.dev_list_frame.winfo_children():
            ch.destroy()
        if not self._discovered:
            self.tk.Label(
                self.dev_list_frame, text=self.t("no_devices"),
                font=(FONT_FAMILY, 11), fg=C["muted"], bg=C["bg"],
            ).pack(pady=30)
            return
        for ip, name in self._discovered:
            row = self._card(self.dev_list_frame, bg_outer=C["bg"], fill=C["card"], border=C["card_border"], radius=12, border_w=1, pad=12)
            row.canvas.configure(height=72)
            row.pack(fill="x", pady=6)
            ri = row.inner
            ic_name = "ic_projector" if _classify_device(name) == "projector" else "ic_phone"
            if ic_name in self._icons:
                self.tk.Label(ri, image=self._icons[ic_name], bg=C["card"]).pack(side="right", padx=(10, 4))
            info = self.tk.Frame(ri, bg=C["card"])
            info.pack(side="right", padx=8)
            self.tk.Label(info, text=name, font=(FONT_FAMILY, 11, "bold"), fg=C["text"], bg=C["card"]).pack(anchor="e")
            self.tk.Label(info, text=ip, font=(MONO_FAMILY, 10), fg=C["blue_border"], bg=C["card"]).pack(anchor="e")
            self._btn(
                ri, text=self.t("select_device"),
                command=lambda a=ip: (self._select_dest(a), self.show_page("home")),
                bg_outer=C["card"], fill=C["blue"], hover_fill=C["blue_hover"],
                fg="#FFFFFF", radius=9, width=180, height=34, font=(FONT_FAMILY, 9, "bold"),
            ).pack(side="left", padx=6)

    def _select_dest(self, ip):
        self._ip_user_chosen = True
        self.var_ip.set(ip)
        self._save_prefs()
        self._render_send_chips()
        self._refresh_device_cards()

    def _pick_device_card(self, kind):
        ip = self.dev_cards[kind].get("ip")
        if ip:
            self._select_dest(ip)

    def _refresh_device_cards(self):
        ips = get_local_ipv4s()
        streaming = self.streamer is not None and self.streamer.running
        receiving = self.receiver.running and self.receiver.peer_ip is not None

        # PC card
        pc = self.dev_cards["pc"]
        role = self.t("pc_role_sender") if streaming else (self.t("pc_role_receiver") if receiving else self.t("pc_role_idle"))
        pc["title"].config(text=self.t("this_pc"))
        pc["sub"].config(text=f"{role} • {ips[0]}")
        pc["dot"].config(fg=C["net_border"])

        proj_dev = next(((ip, n) for ip, n in self._discovered if _classify_device(n) == "projector"), None)
        phone_dev = next(((ip, n) for ip, n in self._discovered if _classify_device(n) == "phone"), None)

        for kind, label_key, dev in (("projector", "projector", proj_dev), ("phone", "smartphone", phone_dev)):
            card = self.dev_cards[kind]
            card["title"].config(text=self.t(label_key))
            if dev:
                ip, name = dev
                card["ip"] = ip
                is_active = streaming and self._extract_ip(self.var_ip.get()) == ip
                card["sub"].config(text=f"{self.t('state_connected') if is_active else self.t('state_ready')} • {ip}")
                card["dot"].config(fg=C["net_border"] if is_active else C["blue_border"])
            else:
                card["ip"] = None
                card["sub"].config(text=self.t("state_ready"))
                card["dot"].config(fg=C["muted"])

    # ------------------------------------------------------------ Streaming
    def _start_stream_from_ui(self):
        if self.streamer and self.streamer.running:
            return
        ip = self._extract_ip(self.var_ip.get())
        if not ip:
            self.messagebox.showwarning(self.t("warn_ip_title"), self.t("warn_ip_msg"))
            return
        if self._discovered and ip not in [d[0] for d in self._discovered] and not same_subnet_any(ip, get_local_ipv4s()):
            ip = self._discovered[0][0]
            self._ip_user_chosen = False
            self.var_ip.set(ip)
            self._render_send_chips()
        self.var_ip.set(ip)
        self._save_prefs()
        sel = self.cmb_monitor.current()
        mon_idx = self._monitors[sel][0] if 0 <= sel < len(self._monitors) else 1

        def params_fn():
            return (int(self.var_quality.get()), int(self.cfg.get("res", 1080)), int(self.var_fps.get()))

        def on_status(state, detail):
            self.root.after(0, lambda: self._on_stream_status(state, detail))

        self.streamer = SenderStreamer(ip, STREAM_PORT, mon_idx, params_fn=params_fn, on_status=on_status)
        self.streamer.start()
        self._refresh_stream_ui()

    def _stop_stream(self):
        if self.streamer:
            self.streamer.stop()
            self.streamer = None
        self.stream_state = "stopped"
        self.stream_detail = ""
        self._refresh_stream_ui()

    def _on_stream_status(self, state, detail):
        self.stream_state = state
        self.stream_detail = detail
        self._refresh_stream_ui()
        self._refresh_device_cards()

    def _refresh_stream_ui(self):
        streaming = self.streamer is not None and self.streamer.running
        res = int(self.cfg.get("res", 1080))
        res_txt = f"{res}p" if res else self.t("res_original")

        # Start / Stop button visual states
        for btn_s in (self.btn_home_start, self.btn_send_start):
            btn_s.configure_btn(
                text=self.t("state_sending") if streaming else self.t("start_stream"),
                fill=C["net_border"] if streaming else C["blue"],
                hover_fill=C["teal_hover"] if streaming else C["blue_hover"],
            )
        for btn_t in (self.btn_home_stop, self.btn_send_stop):
            btn_t.configure_btn(
                text=self.t("stop_stream"),
                fill=C["stop_active"] if streaming else C["stop_bg"],
                hover_fill=C["stop_active_hover"] if streaming else C["stop_hover"],
                fg="#FFFFFF" if streaming else C["stop_fg"],
            )

        if streaming:
            stats = f"{self.streamer.fps:.1f} {self.t('stats_fps')} • {self.streamer.kbps:.0f} {self.t('stats_kbps')}"
            self.lbl_home_send_meta.config(text=f"{self.t('resolution')}: {res_txt}  •  {stats}", fg=C["net_border"])
            self.lbl_send_status.config(text=f"{self.t('status_streaming')} ({self.stream_detail})", fg=C["net_border"])
            self.lbl_send_stats.config(text=stats)
        elif self.stream_state == "connecting":
            self.lbl_home_send_meta.config(text=self.t("status_connecting"), fg=C["gold"])
            self.lbl_send_status.config(text=self.t("status_connecting"), fg=C["gold"])
            self.lbl_send_stats.config(text="")
        elif self.stream_state == "deps_missing":
            self.lbl_home_send_meta.config(text=self.t("warn_deps"), fg=C["stop_fg"])
            self.lbl_send_status.config(text=self.t("warn_deps"), fg=C["stop_fg"])
            self.lbl_send_stats.config(text="")
        elif self.stream_state == "error":
            msg = f"{self.t('status_error')}: {self.stream_detail}"
            self.lbl_home_send_meta.config(text=msg, fg=C["stop_fg"])
            self.lbl_send_status.config(text=msg, fg=C["stop_fg"])
            self.lbl_send_stats.config(text="")
        else:
            self.lbl_home_send_meta.config(text=f"{self.t('resolution')}: {res_txt}", fg=C["muted"])
            st_key = "status_stopped" if self.stream_state == "stopped" else "status_ready"
            self.lbl_send_status.config(text=self.t(st_key), fg=C["muted"])
            self.lbl_send_stats.config(text="")

        # Receiver subtitle on home card
        if self.receiver.running and self.receiver.peer_ip:
            self.lbl_home_recv_meta.config(
                text=f"{self.t('port')}: {STREAM_PORT}  •  {self.t('receiving_from')} {self.receiver.peer_ip}",
                fg=C["teal_border"],
            )
        else:
            self.lbl_home_recv_meta.config(
                text=f"{self.t('port')}: {STREAM_PORT}  •  {self.t('waiting_conn')}",
                fg=C["muted"],
            )

    # ------------------------------------------------------------ UI Pump & Fullscreen
    def _schedule_pump(self):
        self._ui_pump()

    def _ui_pump(self):
        if self.page == "recv":
            peer = self.receiver.peer_ip
            if peer:
                self.lbl_recv_status.config(
                    text=f"{self.t('receiving_from')} {peer}  •  {self.receiver.fps:.1f} {self.t('stats_fps')}  •  {self.receiver.kbps:.0f} {self.t('stats_kbps')}",
                    fg=C["teal_border"],
                )
            else:
                self.lbl_recv_status.config(
                    text=f"{self.t('port')}: {STREAM_PORT}  •  {self.t('waiting_conn')}",
                    fg=C["gold"],
                )

            frame = self.receiver.get_latest_frame()
            if peer and frame is not None:
                fid, jpeg_bytes, _p = frame
                if fid != self._last_frame_id:
                    self._last_frame_id = fid
                    self._render_frame(jpeg_bytes)
                if self.recv_wait_card.canvas.winfo_ismapped():
                    self.recv_wait_card.canvas.place_forget()
            else:
                if not self.recv_wait_card.canvas.winfo_ismapped():
                    self.canvas_recv.config(image="")
                    self._photo_ref = None
                    self._last_frame_id = -1
                    self.recv_wait_card.canvas.place(relx=0.5, rely=0.46, anchor="center")
            self._ui_pump_id = self.root.after(16, self._ui_pump)
            return

        if self.streamer and self.streamer.running:
            self._refresh_stream_ui()
        if self.page == "hotspot":
            now = time.time()
            if now - self._last_hotspot_ip_refresh >= 2.0:
                self._last_hotspot_ip_refresh = now
                self._refresh_hotspot_ui()
                self._refresh_header_net_pill()
        self._ui_pump_id = self.root.after(250, self._ui_pump)

    def _render_frame(self, jpeg_bytes):
        try:
            img = self.Image.open(io.BytesIO(jpeg_bytes))
            cw = max(1, self.canvas_recv.winfo_width())
            ch = max(1, self.canvas_recv.winfo_height())
            iw, ih = img.size
            if cw > 10 and ch > 10 and iw > 0 and ih > 0:
                ratio = min(cw / iw, ch / ih)
                nw, nh = max(1, int(iw * ratio)), max(1, int(ih * ratio))
                if nw != iw or nh != ih:
                    img = img.resize((nw, nh), self.Image.BILINEAR)
            photo = self.ImageTk.PhotoImage(img)
            self.canvas_recv.config(image=photo)
            self._photo_ref = photo
        except Exception:
            pass

    def _on_f11(self):
        if self.page == "recv":
            self._toggle_fullscreen()

    def _on_escape(self):
        if self.fullscreen:
            self._set_fullscreen(False)

    def _toggle_fullscreen(self):
        self._set_fullscreen(not self.fullscreen)

    def _set_fullscreen(self, enabled):
        self.fullscreen = enabled
        try:
            self.root.attributes("-fullscreen", enabled)
        except Exception:
            pass
        if enabled:
            self.header.pack_forget()
            self.header_line.pack_forget()
            self.footer.pack_forget()
            self.footer_line.pack_forget()
            self.sidebar.pack_forget()
            self.sidebar_line.pack_forget()
            self.recv_bar.pack_forget()
        else:
            self.body.pack_forget()
            self.header.pack(fill="x", side="top")
            self.header_line.pack(fill="x", side="top")
            self.footer_line.pack(fill="x", side="bottom")
            self.footer.pack(fill="x", side="bottom")
            self.body.pack(fill="both", expand=True)
            self._dock_sidebar()
            if self.page == "recv":
                self.recv_bar.pack(fill="x", side="bottom")
        self.btn_fs.configure_btn(text=self.t("fs_exit") if enabled else self.t("fs_enter"))

    def _on_close(self):
        self._save_prefs()
        if self._ui_pump_id is not None:
            try:
                self.root.after_cancel(self._ui_pump_id)
            except Exception:
                pass
        if self.streamer:
            self.streamer.stop()
        self.receiver.stop()
        self.hotspot.stop(silent=True)
        _RR_CACHE.clear()
        self.root.destroy()


def run_selftest(out_path):
    """Run headless diagnostics for version, networking, QR, and Windows PyWinRT bindings."""
    import json
    import traceback

    report = {
        "platform": sys.platform,
        "app_version": APP_VERSION,
        "local_ipv4s": [],
        "arp_neighbors": [],
        "qr_ok": False,
        "qr_size": None,
        "pywinrt_available": False,
        "winrt_checks": {},
        "errors": [],
    }
    try:
        import re

        if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", APP_VERSION):
            report["errors"].append(f"Invalid APP_VERSION format: {APP_VERSION}")
        if APP_VERSION != "3.5":
            report["errors"].append(f"Unexpected APP_VERSION: {APP_VERSION}")

        if not same_subnet_any("192.168.137.94", ["192.168.137.1"]):
            report["errors"].append("same_subnet_any failed positive hotspot check")
        if same_subnet_any("192.168.100.122", ["192.168.137.1"]):
            report["errors"].append("same_subnet_any failed negative cross-subnet check")

        report["local_ipv4s"] = get_local_ipv4s()
        report["arp_neighbors"] = get_arp_neighbors()

        qr_img = make_wifi_qr_image("DIRECT-NS-ScrCast", "12345678", size=140)
        if qr_img is not None:
            report["qr_size"] = list(qr_img.size)
            report["qr_ok"] = qr_img.size == (140, 140)
        if not report["qr_ok"]:
            report["errors"].append("QR image generation failed or wrong size")

        winrt_ok = has_pywinrt()
        report["pywinrt_available"] = winrt_ok

        if sys.platform.startswith("win"):
            if not winrt_ok:
                report["errors"].append("PyWinRT modules unavailable on Windows")
            else:
                from winrt.windows.devices.wifidirect import (
                    WiFiDirectAdvertisementListenStateDiscoverability,
                    WiFiDirectAdvertisementPublisher,
                    WiFiDirectConnectionListener,
                    WiFiDirectConnectionStatus,
                    WiFiDirectDevice,
                )

                pub = WiFiDirectAdvertisementPublisher()
                adv = pub.advertisement
                adv.is_autonomous_group_owner_enabled = True
                adv.listen_state_discoverability = WiFiDirectAdvertisementListenStateDiscoverability.NORMAL
                adv.legacy_settings.is_enabled = True
                adv.legacy_settings.ssid = "DIRECT-NS-Test"
                adv.legacy_settings.passphrase.password = "12345678"
                read_ssid = adv.legacy_settings.ssid
                read_pass = adv.legacy_settings.passphrase.password
                report["winrt_checks"]["publisher_status"] = str(pub.status)
                report["winrt_checks"]["ssid_roundtrip"] = read_ssid
                report["winrt_checks"]["pass_len"] = len(read_pass)

                listener = WiFiDirectConnectionListener()
                tok = listener.add_connection_requested(lambda _s, _a: None)
                listener.remove_connection_requested(tok)
                report["winrt_checks"]["listener_event_ok"] = True

                from_id_ok = callable(WiFiDirectDevice.from_id_async)
                disc_val = str(WiFiDirectConnectionStatus.DISCONNECTED)
                report["winrt_checks"]["from_id_async_callable"] = from_id_ok
                report["winrt_checks"]["disconnected_enum"] = disc_val
                if not from_id_ok:
                    report["errors"].append("WiFiDirectDevice.from_id_async is not callable")
    except Exception:
        report["errors"].append(traceback.format_exc())

    try:
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass
    return 0 if not report["errors"] else 1


def main():
    if "--selftest" in sys.argv:
        idx = sys.argv.index("--selftest")
        out_path = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "selftest.txt"
        sys.exit(run_selftest(out_path))
    import tkinter as tk
    root = tk.Tk()
    NoursoftApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
