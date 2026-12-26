"""X7 Screen Cast v2.0 - Universal Wireless Screen Sender & Receiver (Windows / Desktop).

Branded for: بوكمارة نورالدين
Languages: Arabic (ar), English (en), French (fr)
Protocol:
  - UDP port 5001: discovery query "X7DISCOVER" -> reply "X7RECEIVER|<device_name>"
  - TCP port 5000: length-prefixed JPEG frames ([4-byte big-endian uint32][JPEG bytes])
"""

import io
import json
import os
import socket
import struct
import sys
import threading
import time

STREAM_PORT = 5000
DISCOVERY_PORT = 5001
MAX_FRAME_BYTES = 20_000_000
CONFIG_PATH = os.path.expanduser("~/.x7_screencast.json")
OWNER_NAME = "بوكمارة نورالدين"

# Midnight-slate dark theme palette
COLORS = {
    "bg": "#0B1120",
    "card": "#151F32",
    "card_hover": "#1C2942",
    "card_border": "#23324E",
    "header": "#0F172A",
    "input_bg": "#0F172A",
    "accent": "#38BDF8",
    "accent_dark": "#0284C7",
    "accent_hover": "#0369A1",
    "emerald": "#10B981",
    "emerald_dark": "#059669",
    "danger": "#EF4444",
    "danger_dark": "#DC2626",
    "gold": "#FBBF24",
    "text": "#F8FAFC",
    "muted": "#94A3B8",
    "pill_bg": "#1E293B",
    "pill_active": "#38BDF8",
    "pill_active_fg": "#0B1120",
}

TRANSLATIONS = {
    "ar": {
        "app_title": "X7 Screen Cast",
        "app_subtitle": "البث اللاسلكي للشاشة — بوكمارة نورالدين",
        "brand_badge": "بوكمارة نورالدين",
        "home_menu": "← القائمة الرئيسية",
        "home_heading": "اختر وضع التشغيل",
        "home_subheading": "حوّل هذا الجهاز إلى مرسل أو مستقبل للشاشة لاسلكياً عبر الواي فاي",
        "sender_card_title": "إرسال الشاشة (مرسل)",
        "sender_card_desc": "ابث شاشة هذا الحاسوب إلى بروجكتور X7 أو هاتف أندرويد أو حاسوب آخر",
        "sender_card_btn": "فتح وضع الإرسال",
        "receiver_card_title": "استقبال الشاشة (مستقبل)",
        "receiver_card_desc": "اعرض شاشة البروجكتور أو الهاتف أو حاسوب آخر على هذه الشاشة",
        "receiver_card_btn": "فتح وضع الاستقبال",
        "device_name_label": "اسم الجهاز",
        "ip_label": "عنوان IP المحلي",
        "target_ip_label": "عنوان IP للجهاز المستقبل:",
        "discover_btn": "بحث تلقائي",
        "discovering": "جاري البحث عن الأجهزة على الشبكة...",
        "found_devices": "تم العثور على الأجهزة:",
        "no_devices": "لم يُعثر على جهاز مستقبل، يمكنك إدخال IP يدوياً",
        "monitor_label": "الشاشة المراد بثها:",
        "monitor_item": "الشاشة",
        "quality_label": "جودة الصورة (JPEG):",
        "scale_label": "نسبة الدقة:",
        "fps_label": "معدل الإطارات (FPS):",
        "start_stream": "ابدأ البث الآن",
        "stop_stream": "إيقاف البث",
        "status_ready": "جاهز للاتصال",
        "status_connecting": "جاري الاتصال بالمستقبل...",
        "status_streaming": "متصل — جاري البث المباشر",
        "status_stopped": "تم إيقاف البث",
        "status_error": "خطأ في الاتصال",
        "warn_missing_ip_title": "تنبيه",
        "warn_missing_ip_msg": "يرجى إدخال عنوان IP للجهاز المستقبل أو الضغط على بحث تلقائي.",
        "warn_deps_msg": "مكتبة التقاط الشاشة غير مثبتة (mss / Pillow).",
        "receiver_waiting_title": "في انتظار جهاز مرسل...",
        "receiver_waiting_hint": "افتح التطبيق على الحاسوب أو الأندرويد واختر «إرسال الشاشة» ثم اتصل بهذا العنوان:",
        "receiver_connected": "متصل بـ",
        "receiver_port_label": "المنفذ",
        "fullscreen_enter": "ملء الشاشة (F11)",
        "fullscreen_exit": "إنهاء ملء الشاشة (Esc)",
        "fullscreen_hint": "اضغط F11 أو Esc أو نقر مزدوج للتبديل",
        "stats_fps": "إطار/ث",
        "stats_kbps": "ك.ب/ث",
        "lang_ar": "العربية",
        "lang_en": "English",
        "lang_fr": "Français",
        "footer_tip": "تأكد أن الجهازين متصلان بنفس شبكة الواي فاي",
    },
    "en": {
        "app_title": "X7 Screen Cast",
        "app_subtitle": "Wireless Screen Casting — Boukmara Noureddine",
        "brand_badge": "بوكمارة نورالدين",
        "home_menu": "← Main Menu",
        "home_heading": "Choose Operating Mode",
        "home_subheading": "Use this computer as a wireless screen sender or receiver over Wi-Fi",
        "sender_card_title": "Send Screen (Sender)",
        "sender_card_desc": "Cast this PC screen to an X7 projector, Android device, or another PC",
        "sender_card_btn": "Open Sender Mode",
        "receiver_card_title": "Receive Screen (Receiver)",
        "receiver_card_desc": "Display a projector, Android phone, or another PC screen on this computer",
        "receiver_card_btn": "Open Receiver Mode",
        "device_name_label": "Device Name",
        "ip_label": "Local IP Address",
        "target_ip_label": "Receiver IP Address:",
        "discover_btn": "Auto-Discover",
        "discovering": "Searching for receivers on the network...",
        "found_devices": "Discovered devices:",
        "no_devices": "No receiver found. Enter the IP address manually.",
        "monitor_label": "Monitor to Share:",
        "monitor_item": "Monitor",
        "quality_label": "Image Quality (JPEG):",
        "scale_label": "Resolution Scale:",
        "fps_label": "Frame Rate (FPS):",
        "start_stream": "Start Streaming",
        "stop_stream": "Stop Streaming",
        "status_ready": "Ready to connect",
        "status_connecting": "Connecting to receiver...",
        "status_streaming": "Connected — Streaming live",
        "status_stopped": "Stream stopped",
        "status_error": "Connection error",
        "warn_missing_ip_title": "Missing IP",
        "warn_missing_ip_msg": "Please enter the receiver IP address or click Auto-Discover.",
        "warn_deps_msg": "Screen capture dependencies are missing (mss / Pillow).",
        "receiver_waiting_title": "Waiting for sender device...",
        "receiver_waiting_hint": "Open the app on your PC or Android device, choose Send Screen, and connect to:",
        "receiver_connected": "Connected to",
        "receiver_port_label": "Port",
        "fullscreen_enter": "Fullscreen (F11)",
        "fullscreen_exit": "Exit Fullscreen (Esc)",
        "fullscreen_hint": "Press F11, Esc, or double-click to toggle",
        "stats_fps": "FPS",
        "stats_kbps": "KB/s",
        "lang_ar": "العربية",
        "lang_en": "English",
        "lang_fr": "Français",
        "footer_tip": "Make sure both devices are connected to the same Wi-Fi network",
    },
    "fr": {
        "app_title": "X7 Screen Cast",
        "app_subtitle": "Partage d'écran sans fil — Boukmara Noureddine",
        "brand_badge": "بوكمارة نورالدين",
        "home_menu": "← Menu principal",
        "home_heading": "Choisissez le mode",
        "home_subheading": "Utilisez cet ordinateur comme émetteur ou récepteur d'écran via Wi-Fi",
        "sender_card_title": "Envoyer l'écran (Émetteur)",
        "sender_card_desc": "Diffusez cet écran PC vers un projecteur X7, Android ou un autre PC",
        "sender_card_btn": "Ouvrir l'émetteur",
        "receiver_card_title": "Recevoir l'écran (Récepteur)",
        "receiver_card_desc": "Affichez l'écran d'un projecteur, Android ou d'un autre PC ici",
        "receiver_card_btn": "Ouvrir le récepteur",
        "device_name_label": "Nom de l'appareil",
        "ip_label": "Adresse IP locale",
        "target_ip_label": "Adresse IP du récepteur :",
        "discover_btn": "Recherche auto",
        "discovering": "Recherche des récepteurs sur le réseau...",
        "found_devices": "Appareils trouvés :",
        "no_devices": "Aucun récepteur trouvé. Saisissez l'IP manuellement.",
        "monitor_label": "Écran à partager :",
        "monitor_item": "Écran",
        "quality_label": "Qualité d'image (JPEG) :",
        "scale_label": "Échelle de résolution :",
        "fps_label": "Images par seconde (FPS) :",
        "start_stream": "Démarrer la diffusion",
        "stop_stream": "Arrêter la diffusion",
        "status_ready": "Prêt à se connecter",
        "status_connecting": "Connexion au récepteur...",
        "status_streaming": "Connecté — Diffusion en direct",
        "status_stopped": "Diffusion arrêtée",
        "status_error": "Erreur de connexion",
        "warn_missing_ip_title": "IP manquante",
        "warn_missing_ip_msg": "Veuillez saisir l'adresse IP du récepteur ou cliquer sur Recherche auto.",
        "warn_deps_msg": "Dépendances de capture manquantes (mss / Pillow).",
        "receiver_waiting_title": "En attente d'un émetteur...",
        "receiver_waiting_hint": "Ouvrez l'application sur PC ou Android, choisissez Envoyer l'écran et connectez-vous à :",
        "receiver_connected": "Connecté à",
        "receiver_port_label": "Port",
        "fullscreen_enter": "Plein écran (F11)",
        "fullscreen_exit": "Quitter plein écran (Esc)",
        "fullscreen_hint": "Appuyez sur F11, Esc ou double-cliquez",
        "stats_fps": "FPS",
        "stats_kbps": "Ko/s",
        "lang_ar": "العربية",
        "lang_en": "English",
        "lang_fr": "Français",
        "footer_tip": "Assurez-vous que les deux appareils sont sur le même réseau Wi-Fi",
    },
}


def resource_path(rel_path):
    """Resolve bundled resource path for both dev mode and PyInstaller --onefile."""
    candidates = []
    if hasattr(sys, "_MEIPASS"):
        candidates.append(os.path.join(sys._MEIPASS, rel_path))
    script_dir = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(os.path.dirname(script_dir), rel_path))
    candidates.append(os.path.join(script_dir, rel_path))
    candidates.append(os.path.join(os.getcwd(), rel_path))
    for path in candidates:
        if os.path.exists(path):
            return path
    return candidates[0]


def load_config():
    defaults = {"lang": "ar", "last_ip": "", "quality": 65, "scale": 75, "fps": 18}
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            for k, v in defaults.items():
                if k in data:
                    defaults[k] = data[k]
    except Exception:
        pass
    if defaults["lang"] not in TRANSLATIONS:
        defaults["lang"] = "ar"
    return defaults


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_local_ipv4s():
    """Return list of non-loopback IPv4 addresses on this machine."""
    ips = []
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        for info in infos:
            ip = info[4][0]
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    # UDP route probe ensures the primary LAN IP is found even on misconfigured hosts
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        if ip and not ip.startswith("127.") and ip not in ips:
            ips.insert(0, ip)
    except Exception:
        pass
    if not ips:
        ips.append("127.0.0.1")
    return ips


def _broadcast_targets():
    targets = ["255.255.255.255"]
    for ip in get_local_ipv4s():
        parts = ip.split(".")
        if len(parts) == 4 and not ip.startswith("127."):
            bcast = f"{parts[0]}.{parts[1]}.{parts[2]}.255"
            if bcast not in targets:
                targets.append(bcast)
    return targets


def discover_devices(timeout=2.2, include_loopback=False):
    """Broadcast UDP discovery and return deduplicated [(ip, name), ...]."""
    found = {}
    targets = _broadcast_targets()
    if include_loopback:
        targets.append("127.0.0.1")

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(0.35)
        end = time.time() + timeout
        next_send = 0.0
        while time.time() < end:
            now = time.time()
            if now >= next_send:
                for tgt in targets:
                    try:
                        sock.sendto(b"X7DISCOVER", (tgt, DISCOVERY_PORT))
                    except Exception:
                        pass
                next_send = now + 0.6
            try:
                data, addr = sock.recvfrom(256)
                text = data.decode("utf-8", errors="ignore").strip()
                if text.startswith("X7RECEIVER"):
                    parts = text.split("|", 1)
                    name = parts[1].strip() if len(parts) > 1 and parts[1].strip() else "X7 Receiver"
                    ip = addr[0]
                    if ip not in found:
                        found[ip] = name
            except socket.timeout:
                pass
            except Exception:
                break
    finally:
        try:
            sock.close()
        except Exception:
            pass
    return list(found.items())


def recv_exact(sock, n):
    """Read exactly n bytes from a TCP socket or return None on EOF."""
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


class ReceiverServer:
    """TCP frame receiver (port 5000) + UDP discovery responder (port 5001)."""

    def __init__(self, stream_port=STREAM_PORT, discovery_port=DISCOVERY_PORT, device_name=None):
        self.stream_port = stream_port
        self.discovery_port = discovery_port
        self.device_name = device_name or socket.gethostname() or "PC"
        self.running = False
        self._lock = threading.Lock()
        self._frame_id = 0
        self.latest_frame = None  # (frame_id, jpeg_bytes, peer_ip)
        self.peer_ip = None
        self.fps = 0.0
        self.kbps = 0.0
        self._server_sock = None
        self._client_sock = None
        self._udp_sock = None
        self._threads = []

    def start(self):
        if self.running:
            return
        self.running = True
        self.peer_ip = None
        t_tcp = threading.Thread(target=self._serve_tcp, daemon=True)
        t_udp = threading.Thread(target=self._serve_udp, daemon=True)
        self._threads = [t_tcp, t_udp]
        t_tcp.start()
        t_udp.start()

    def stop(self):
        self.running = False
        for sock in (self._client_sock, self._server_sock, self._udp_sock):
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
        self._client_sock = None
        self._server_sock = None
        self._udp_sock = None
        for t in self._threads:
            try:
                t.join(timeout=1.5)
            except Exception:
                pass
        self._threads = []
        self.peer_ip = None
        self.fps = 0.0
        self.kbps = 0.0

    def _serve_tcp(self):
        try:
            ss = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            ss.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            ss.bind(("0.0.0.0", self.stream_port))
            ss.listen(2)
            self._server_sock = ss
        except Exception:
            self.running = False
            return

        while self.running:
            try:
                conn, addr = ss.accept()
            except Exception:
                break
            self._client_sock = conn
            self.peer_ip = addr[0]
            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                conn.settimeout(10.0)
                win_start = time.time()
                win_frames = 0
                win_bytes = 0
                while self.running:
                    hdr = recv_exact(conn, 4)
                    if not hdr:
                        break
                    (length,) = struct.unpack(">I", hdr)
                    if length <= 0 or length > MAX_FRAME_BYTES:
                        break
                    payload = recv_exact(conn, length)
                    if not payload:
                        break
                    with self._lock:
                        self._frame_id += 1
                        self.latest_frame = (self._frame_id, payload, addr[0])
                    win_frames += 1
                    win_bytes += length
                    elapsed = time.time() - win_start
                    if elapsed >= 0.8:
                        self.fps = win_frames / elapsed
                        self.kbps = (win_bytes / 1024.0) / elapsed
                        win_start = time.time()
                        win_frames = 0
                        win_bytes = 0
            except Exception:
                pass
            finally:
                try:
                    conn.close()
                except Exception:
                    pass
                if self._client_sock is conn:
                    self._client_sock = None
                self.peer_ip = None
                self.fps = 0.0
                self.kbps = 0.0

        try:
            ss.close()
        except Exception:
            pass
        if self._server_sock is ss:
            self._server_sock = None

    def _serve_udp(self):
        try:
            us = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            us.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            us.bind(("0.0.0.0", self.discovery_port))
            self._udp_sock = us
        except Exception:
            return

        reply = f"X7RECEIVER|{self.device_name}".encode("utf-8")
        while self.running:
            try:
                data, addr = us.recvfrom(128)
                if data == b"X7DISCOVER":
                    us.sendto(reply, addr)
            except Exception:
                if not self.running:
                    break
        try:
            us.close()
        except Exception:
            pass
        if self._udp_sock is us:
            self._udp_sock = None

    def get_latest_frame(self):
        with self._lock:
            return self.latest_frame


class SenderStreamer:
    """Captures selected monitor via mss, encodes JPEG, streams over TCP port 5000."""

    def __init__(self, target_ip, port=STREAM_PORT, monitor_index=1, params_fn=None, on_status=None):
        self.target_ip = target_ip
        self.port = port
        self.monitor_index = monitor_index
        self.params_fn = params_fn or (lambda: (65, 75, 18))
        self.on_status = on_status or (lambda state, detail="": None)
        self.running = False
        self._sock = None
        self._thread = None
        self.fps = 0.0
        self.kbps = 0.0

    def start(self):
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False
        if self._sock is not None:
            try:
                self._sock.close()
            except Exception:
                pass
            self._sock = None

    def _run(self):
        try:
            import mss
            from PIL import Image
        except ImportError as exc:
            self.running = False
            self.on_status("deps_missing", str(exc))
            return

        self.on_status("connecting", self.target_ip)
        try:
            sock = socket.create_connection((self.target_ip, self.port), timeout=5)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.settimeout(None)
            self._sock = sock
        except Exception as exc:
            self.running = False
            self.on_status("error", str(exc))
            return

        self.on_status("streaming", self.target_ip)
        win_start = time.time()
        win_frames = 0
        win_bytes = 0
        try:
            with mss.mss() as sct:
                idx = self.monitor_index
                if idx < 0 or idx >= len(sct.monitors):
                    idx = 1 if len(sct.monitors) > 1 else 0
                mon = sct.monitors[idx]
                while self.running:
                    t0 = time.time()
                    quality, scale_pct, target_fps = self.params_fn()
                    shot = sct.grab(mon)
                    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                    if scale_pct < 100:
                        scale = max(0.25, scale_pct / 100.0)
                        nw = max(160, int(img.width * scale))
                        nh = max(90, int(img.height * scale))
                        img = img.resize((nw, nh), Image.BILINEAR)
                    buf = io.BytesIO()
                    img.save(buf, "JPEG", quality=int(quality))
                    data = buf.getvalue()
                    sock.sendall(struct.pack(">I", len(data)) + data)

                    win_frames += 1
                    win_bytes += len(data)
                    elapsed = time.time() - win_start
                    if elapsed >= 0.8:
                        self.fps = win_frames / elapsed
                        self.kbps = (win_bytes / 1024.0) / elapsed
                        win_start = time.time()
                        win_frames = 0
                        win_bytes = 0

                    delay = max(0.0, (1.0 / max(1, target_fps)) - (time.time() - t0))
                    if delay > 0:
                        time.sleep(delay)
        except Exception as exc:
            if self.running:
                self.running = False
                self.fps = 0.0
                self.kbps = 0.0
                self.on_status("error", str(exc))
                try:
                    sock.close()
                except Exception:
                    pass
                self._sock = None
                return

        self.running = False
        self.fps = 0.0
        self.kbps = 0.0
        try:
            sock.close()
        except Exception:
            pass
        self._sock = None
        self.on_status("stopped", "")


class X7App:
    """Modern dark-theme tri-lingual Tkinter GUI supporting both Sender and Receiver modes."""

    def __init__(self, root):
        import tkinter as tk
        from tkinter import ttk, messagebox
        from PIL import Image, ImageTk

        self.tk = tk
        self.ttk = ttk
        self.messagebox = messagebox
        self.Image = Image
        self.ImageTk = ImageTk
        self.root = root

        self.cfg = load_config()
        self.lang = self.cfg["lang"]
        self.mode = "home"  # home | sender | receiver
        self.fullscreen = False

        self.receiver = ReceiverServer()
        self.streamer = None
        self.stream_state = "ready"
        self.stream_detail = ""
        self._last_frame_id = -1
        self._photo_ref = None
        self._icon_ref = None
        self._header_icon_ref = None
        self._discovered = []  # [(ip, name), ...]
        self._monitors = self._detect_monitors()
        self._ui_pump_id = None

        self._setup_window()
        self._setup_styles()
        self._build_header()
        self._build_container()
        self._build_home_view()
        self._build_sender_view()
        self._build_receiver_view()

        self.apply_language()
        self.show_mode("home")

        self.root.bind("<F11>", lambda _e: self._on_f11())
        self.root.bind("<Escape>", lambda _e: self._on_escape())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def t(self, key):
        return TRANSLATIONS.get(self.lang, TRANSLATIONS["ar"]).get(key, key)

    def _detect_monitors(self):
        try:
            import mss
            with mss.mss() as sct:
                mons = []
                for idx in range(1, len(sct.monitors)):
                    m = sct.monitors[idx]
                    mons.append((idx, m["width"], m["height"]))
                if mons:
                    return mons
        except Exception:
            pass
        return [(1, 0, 0)]

    def _setup_window(self):
        self.root.title(f"X7 Screen Cast — {OWNER_NAME}")
        self.root.geometry("920x640")
        self.root.minsize(780, 560)
        self.root.configure(bg=COLORS["bg"])

        ico_path = resource_path(os.path.join("assets", "icon.ico"))
        png_path = resource_path(os.path.join("assets", "icon_64.png"))
        if os.path.exists(ico_path):
            try:
                self.root.iconbitmap(ico_path)
            except Exception:
                pass
        if os.path.exists(png_path):
            try:
                pil_img = self.Image.open(png_path).convert("RGBA")
                self._icon_ref = self.ImageTk.PhotoImage(pil_img)
                self.root.iconphoto(True, self._icon_ref)
                self._header_icon_ref = self.ImageTk.PhotoImage(pil_img.resize((46, 46), self.Image.LANCZOS))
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
            fieldbackground=COLORS["input_bg"],
            background=COLORS["pill_bg"],
            foreground=COLORS["text"],
            arrowcolor=COLORS["accent"],
            bordercolor=COLORS["card_border"],
        )

    def _build_header(self):
        tk = self.tk
        self.header = tk.Frame(self.root, bg=COLORS["header"], height=72, highlightthickness=1, highlightbackground=COLORS["card_border"])
        self.header.pack(fill="x", side="top")
        self.header.pack_propagate(False)

        left = tk.Frame(self.header, bg=COLORS["header"])
        left.pack(side="left", padx=16, pady=8)

        if self._header_icon_ref is not None:
            tk.Label(left, image=self._header_icon_ref, bg=COLORS["header"]).pack(side="left", padx=(0, 12))

        title_col = tk.Frame(left, bg=COLORS["header"])
        title_col.pack(side="left")
        self.lbl_title = tk.Label(title_col, font=("Segoe UI", 15, "bold"), fg=COLORS["text"], bg=COLORS["header"], anchor="w")
        self.lbl_title.pack(anchor="w")
        self.lbl_brand = tk.Label(title_col, font=("Segoe UI", 11, "bold"), fg=COLORS["gold"], bg=COLORS["header"], anchor="w")
        self.lbl_brand.pack(anchor="w")

        right = tk.Frame(self.header, bg=COLORS["header"])
        right.pack(side="right", padx=16)

        self.btn_home = tk.Button(
            right,
            command=lambda: self.show_mode("home"),
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["pill_bg"],
            activebackground=COLORS["card_hover"],
            activeforeground=COLORS["text"],
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
            cursor="hand2",
        )

        self.lang_frame = tk.Frame(right, bg=COLORS["header"])
        self.lang_frame.pack(side="right")
        self.lang_buttons = {}
        for code in ("ar", "en", "fr"):
            btn = tk.Button(
                self.lang_frame,
                command=lambda c=code: self.set_language(c),
                font=("Segoe UI", 9, "bold"),
                relief="flat",
                bd=0,
                padx=10,
                pady=6,
                cursor="hand2",
            )
            btn.pack(side="left", padx=3)
            self.lang_buttons[code] = btn

    def _build_container(self):
        tk = self.tk
        self.container = tk.Frame(self.root, bg=COLORS["bg"])
        self.container.pack(fill="both", expand=True)

    def _make_card(self, parent, border_color=None):
        return self.tk.Frame(
            parent,
            bg=COLORS["card"],
            highlightthickness=2,
            highlightbackground=border_color or COLORS["card_border"],
            bd=0,
        )

    def _build_home_view(self):
        tk = self.tk
        self.view_home = tk.Frame(self.container, bg=COLORS["bg"])

        top_spacer = tk.Frame(self.view_home, bg=COLORS["bg"])
        top_spacer.pack(pady=(34, 6))

        self.lbl_home_heading = tk.Label(top_spacer, font=("Segoe UI", 24, "bold"), fg=COLORS["text"], bg=COLORS["bg"])
        self.lbl_home_heading.pack()
        self.lbl_home_sub = tk.Label(top_spacer, font=("Segoe UI", 12), fg=COLORS["muted"], bg=COLORS["bg"])
        self.lbl_home_sub.pack(pady=(6, 0))

        cards_row = tk.Frame(self.view_home, bg=COLORS["bg"])
        cards_row.pack(fill="both", expand=True, padx=44, pady=28)
        cards_row.columnconfigure(0, weight=1, uniform="cards")
        cards_row.columnconfigure(1, weight=1, uniform="cards")
        cards_row.rowconfigure(0, weight=1)

        # Sender Card
        c_send = self._make_card(cards_row, COLORS["accent"])
        c_send.grid(row=0, column=0, padx=14, pady=8, sticky="nsew")
        tk.Label(c_send, text="📤", font=("Segoe UI Emoji", 42), bg=COLORS["card"], fg=COLORS["accent"]).pack(pady=(34, 12))
        self.lbl_send_card_title = tk.Label(c_send, font=("Segoe UI", 17, "bold"), fg=COLORS["accent"], bg=COLORS["card"])
        self.lbl_send_card_title.pack(pady=(0, 10))
        self.lbl_send_card_desc = tk.Label(c_send, font=("Segoe UI", 11), fg=COLORS["muted"], bg=COLORS["card"], wraplength=300, justify="center")
        self.lbl_send_card_desc.pack(padx=20, pady=(0, 26))
        self.btn_open_sender = tk.Button(
            c_send,
            command=lambda: self.show_mode("sender"),
            font=("Segoe UI", 12, "bold"),
            fg="#FFFFFF",
            bg=COLORS["accent_dark"],
            activebackground=COLORS["accent_hover"],
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=24,
            pady=11,
            cursor="hand2",
        )
        self.btn_open_sender.pack(pady=(0, 32))

        # Receiver Card
        c_recv = self._make_card(cards_row, COLORS["emerald"])
        c_recv.grid(row=0, column=1, padx=14, pady=8, sticky="nsew")
        tk.Label(c_recv, text="📥", font=("Segoe UI Emoji", 42), bg=COLORS["card"], fg=COLORS["emerald"]).pack(pady=(34, 12))
        self.lbl_recv_card_title = tk.Label(c_recv, font=("Segoe UI", 17, "bold"), fg=COLORS["emerald"], bg=COLORS["card"])
        self.lbl_recv_card_title.pack(pady=(0, 10))
        self.lbl_recv_card_desc = tk.Label(c_recv, font=("Segoe UI", 11), fg=COLORS["muted"], bg=COLORS["card"], wraplength=300, justify="center")
        self.lbl_recv_card_desc.pack(padx=20, pady=(0, 26))
        self.btn_open_receiver = tk.Button(
            c_recv,
            command=lambda: self.show_mode("receiver"),
            font=("Segoe UI", 12, "bold"),
            fg="#FFFFFF",
            bg=COLORS["emerald_dark"],
            activebackground="#047857",
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=24,
            pady=11,
            cursor="hand2",
        )
        self.btn_open_receiver.pack(pady=(0, 32))

        # Footer info bar
        footer = tk.Frame(self.view_home, bg=COLORS["header"], highlightthickness=1, highlightbackground=COLORS["card_border"])
        footer.pack(fill="x", side="bottom")
        self.lbl_footer_info = tk.Label(footer, font=("Segoe UI", 10), fg=COLORS["muted"], bg=COLORS["header"], pady=10)
        self.lbl_footer_info.pack()

    def _build_sender_view(self):
        tk = self.tk
        ttk = self.ttk
        self.view_sender = tk.Frame(self.container, bg=COLORS["bg"])

        card = self._make_card(self.view_sender, COLORS["card_border"])
        card.pack(fill="both", expand=True, padx=36, pady=24)

        self.lbl_sender_heading = tk.Label(card, font=("Segoe UI", 18, "bold"), fg=COLORS["accent"], bg=COLORS["card"])
        self.lbl_sender_heading.pack(pady=(20, 12))

        # Target IP row
        ip_wrap = tk.Frame(card, bg=COLORS["card"])
        ip_wrap.pack(fill="x", padx=32, pady=(4, 6))
        self.lbl_target_ip = tk.Label(ip_wrap, font=("Segoe UI", 11, "bold"), fg=COLORS["text"], bg=COLORS["card"])
        self.lbl_target_ip.pack(anchor="center", pady=(0, 6))

        entry_row = tk.Frame(ip_wrap, bg=COLORS["card"])
        entry_row.pack()
        self.var_ip = tk.StringVar(value=self.cfg.get("last_ip", ""))
        self.entry_ip = tk.Entry(
            entry_row,
            textvariable=self.var_ip,
            justify="center",
            font=("Consolas", 15, "bold"),
            fg=COLORS["accent"],
            bg=COLORS["input_bg"],
            insertbackground=COLORS["accent"],
            relief="flat",
            highlightthickness=2,
            highlightbackground=COLORS["card_border"],
            highlightcolor=COLORS["accent"],
            width=20,
        )
        self.entry_ip.pack(side="left", ipady=6, padx=(0, 10))

        self.btn_discover = tk.Button(
            entry_row,
            command=self._start_discovery,
            font=("Segoe UI", 11, "bold"),
            fg=COLORS["pill_active_fg"],
            bg=COLORS["accent"],
            activebackground=COLORS["accent_dark"],
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=16,
            pady=8,
            cursor="hand2",
        )
        self.btn_discover.pack(side="left")

        # Discovered chips area
        self.lbl_found_hint = tk.Label(card, font=("Segoe UI", 9), fg=COLORS["muted"], bg=COLORS["card"])
        self.lbl_found_hint.pack(pady=(6, 2))
        self.chips_frame = tk.Frame(card, bg=COLORS["card"])
        self.chips_frame.pack(pady=(2, 10))

        # Monitor selector (shown if >1 monitor)
        self.mon_frame = tk.Frame(card, bg=COLORS["card"])
        self.lbl_monitor = tk.Label(self.mon_frame, font=("Segoe UI", 10, "bold"), fg=COLORS["text"], bg=COLORS["card"])
        self.lbl_monitor.pack(side="left", padx=(0, 10))
        self.cmb_monitor = ttk.Combobox(self.mon_frame, state="readonly", width=26, style="Dark.TCombobox")
        self.cmb_monitor.pack(side="left")
        if len(self._monitors) > 1:
            self.mon_frame.pack(pady=(0, 10))

        # Sliders grid
        sliders = tk.Frame(card, bg=COLORS["card"])
        sliders.pack(fill="x", padx=56, pady=6)

        self.var_quality = tk.IntVar(value=int(self.cfg.get("quality", 65)))
        self.var_scale = tk.IntVar(value=int(self.cfg.get("scale", 75)))
        self.var_fps = tk.IntVar(value=int(self.cfg.get("fps", 18)))

        self.lbl_quality, self.lbl_quality_val = self._make_slider(sliders, self.var_quality, 30, 95, "%")
        self.lbl_scale, self.lbl_scale_val = self._make_slider(sliders, self.var_scale, 30, 100, "%")
        self.lbl_fps, self.lbl_fps_val = self._make_slider(sliders, self.var_fps, 5, 30, "")

        # Action button
        self.btn_stream = tk.Button(
            card,
            command=self._toggle_stream,
            font=("Segoe UI", 14, "bold"),
            fg="#FFFFFF",
            bg=COLORS["accent_dark"],
            activebackground=COLORS["accent_hover"],
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=36,
            pady=12,
            cursor="hand2",
        )
        self.btn_stream.pack(pady=(18, 10))

        # Status & stats
        self.lbl_stream_status = tk.Label(card, font=("Segoe UI", 11, "bold"), fg=COLORS["muted"], bg=COLORS["card"])
        self.lbl_stream_status.pack(pady=(2, 2))
        self.lbl_stream_stats = tk.Label(card, font=("Consolas", 10), fg=COLORS["gold"], bg=COLORS["card"])
        self.lbl_stream_stats.pack(pady=(0, 12))

    def _make_slider(self, parent, var, frm, to, suffix):
        tk = self.tk
        row = tk.Frame(parent, bg=COLORS["card"])
        row.pack(fill="x", pady=5)
        top = tk.Frame(row, bg=COLORS["card"])
        top.pack(fill="x")
        lbl = tk.Label(top, font=("Segoe UI", 10, "bold"), fg=COLORS["text"], bg=COLORS["card"])
        lbl.pack(side="left")
        val_lbl = tk.Label(top, text=f"{var.get()}{suffix}", font=("Consolas", 10, "bold"), fg=COLORS["accent"], bg=COLORS["card"])
        val_lbl.pack(side="right")

        def on_change(v):
            val_lbl.config(text=f"{int(float(v))}{suffix}")
            self._save_prefs()

        scale = tk.Scale(
            row,
            from_=frm,
            to=to,
            orient="horizontal",
            variable=var,
            showvalue=False,
            bg=COLORS["card"],
            fg=COLORS["text"],
            troughcolor=COLORS["input_bg"],
            activebackground=COLORS["accent"],
            highlightthickness=0,
            bd=0,
            sliderrelief="flat",
            command=on_change,
        )
        scale.pack(fill="x")
        return lbl, val_lbl

    def _build_receiver_view(self):
        tk = self.tk
        self.view_receiver = tk.Frame(self.container, bg="#000000")

        # Receiver canvas for incoming frames
        self.canvas_recv = tk.Label(self.view_receiver, bg="#000000", bd=0)
        self.canvas_recv.pack(fill="both", expand=True)
        self.canvas_recv.bind("<Double-Button-1>", lambda _e: self._toggle_fullscreen())

        # Waiting overlay card
        self.recv_wait_card = self._make_card(self.view_receiver, COLORS["emerald"])
        self.lbl_recv_wait_title = tk.Label(self.recv_wait_card, font=("Segoe UI", 20, "bold"), fg=COLORS["emerald"], bg=COLORS["card"])
        self.lbl_recv_wait_title.pack(pady=(28, 10), padx=32)
        self.lbl_recv_wait_hint = tk.Label(self.recv_wait_card, font=("Segoe UI", 11), fg=COLORS["muted"], bg=COLORS["card"], wraplength=480, justify="center")
        self.lbl_recv_wait_hint.pack(padx=32, pady=(0, 18))

        ips_text = "   |   ".join(get_local_ipv4s())
        self.lbl_recv_ip_big = tk.Label(self.recv_wait_card, text=ips_text, font=("Consolas", 26, "bold"), fg=COLORS["accent"], bg=COLORS["card"])
        self.lbl_recv_ip_big.pack(pady=(0, 8), padx=32)
        self.lbl_recv_meta = tk.Label(self.recv_wait_card, font=("Segoe UI", 11, "bold"), fg=COLORS["gold"], bg=COLORS["card"])
        self.lbl_recv_meta.pack(pady=(0, 28), padx=32)

        # Receiver bottom toolbar (hidden in fullscreen)
        self.recv_bar = tk.Frame(self.view_receiver, bg=COLORS["header"], height=44, highlightthickness=1, highlightbackground=COLORS["card_border"])
        self.recv_bar.pack(fill="x", side="bottom")
        self.lbl_recv_status = tk.Label(self.recv_bar, font=("Segoe UI", 10, "bold"), fg=COLORS["emerald"], bg=COLORS["header"])
        self.lbl_recv_status.pack(side="left", padx=14, pady=8)
        self.btn_fullscreen = tk.Button(
            self.recv_bar,
            command=self._toggle_fullscreen,
            font=("Segoe UI", 10, "bold"),
            fg=COLORS["text"],
            bg=COLORS["pill_bg"],
            activebackground=COLORS["accent_dark"],
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=14,
            pady=5,
            cursor="hand2",
        )
        self.btn_fullscreen.pack(side="right", padx=14, pady=6)
        self.lbl_fs_hint = tk.Label(self.recv_bar, font=("Segoe UI", 9), fg=COLORS["muted"], bg=COLORS["header"])
        self.lbl_fs_hint.pack(side="right", padx=8)

    def _save_prefs(self):
        self.cfg["lang"] = self.lang
        self.cfg["last_ip"] = self.var_ip.get().strip()
        self.cfg["quality"] = int(self.var_quality.get())
        self.cfg["scale"] = int(self.var_scale.get())
        self.cfg["fps"] = int(self.var_fps.get())
        save_config(self.cfg)

    def set_language(self, lang_code):
        if lang_code not in TRANSLATIONS:
            return
        self.lang = lang_code
        self._save_prefs()
        self.apply_language()

    def apply_language(self):
        self.root.title(f"{self.t('app_title')} — {OWNER_NAME}")
        self.lbl_title.config(text=self.t("app_title"))
        self.lbl_brand.config(text=self.t("brand_badge"))
        self.btn_home.config(text=self.t("home_menu"))

        for code, btn in self.lang_buttons.items():
            active = code == self.lang
            btn.config(
                text=self.t(f"lang_{code}"),
                bg=COLORS["pill_active"] if active else COLORS["pill_bg"],
                fg=COLORS["pill_active_fg"] if active else COLORS["text"],
            )

        # Home view
        self.lbl_home_heading.config(text=self.t("home_heading"))
        self.lbl_home_sub.config(text=self.t("home_subheading"))
        self.lbl_send_card_title.config(text=self.t("sender_card_title"))
        self.lbl_send_card_desc.config(text=self.t("sender_card_desc"))
        self.btn_open_sender.config(text=self.t("sender_card_btn"))
        self.lbl_recv_card_title.config(text=self.t("receiver_card_title"))
        self.lbl_recv_card_desc.config(text=self.t("receiver_card_desc"))
        self.btn_open_receiver.config(text=self.t("receiver_card_btn"))
        ips = ", ".join(get_local_ipv4s())
        host = socket.gethostname()
        self.lbl_footer_info.config(
            text=f"{self.t('device_name_label')}: {host}   •   {self.t('ip_label')}: {ips}   •   {self.t('footer_tip')}"
        )

        # Sender view
        self.lbl_sender_heading.config(text=self.t("sender_card_title"))
        self.lbl_target_ip.config(text=self.t("target_ip_label"))
        self.btn_discover.config(text=self.t("discover_btn"))
        self.lbl_monitor.config(text=self.t("monitor_label"))
        mon_labels = [
            f"{self.t('monitor_item')} {idx}" + (f" ({w}x{h})" if w and h else "")
            for idx, w, h in self._monitors
        ]
        cur_idx = self.cmb_monitor.current()
        self.cmb_monitor["values"] = mon_labels
        self.cmb_monitor.current(cur_idx if 0 <= cur_idx < len(mon_labels) else 0)
        self.lbl_quality.config(text=self.t("quality_label"))
        self.lbl_scale.config(text=self.t("scale_label"))
        self.lbl_fps.config(text=self.t("fps_label"))
        self._refresh_sender_state_ui()

        # Receiver view
        self.lbl_recv_wait_title.config(text=self.t("receiver_waiting_title"))
        self.lbl_recv_wait_hint.config(text=self.t("receiver_waiting_hint"))
        self.lbl_recv_meta.config(text=f"{self.t('device_name_label')}: {host}   •   {self.t('receiver_port_label')}: {STREAM_PORT}")
        self.lbl_fs_hint.config(text=self.t("fullscreen_hint"))
        self.btn_fullscreen.config(text=self.t("fullscreen_exit") if self.fullscreen else self.t("fullscreen_enter"))
        self._refresh_receiver_status_ui()

    def show_mode(self, mode):
        if mode == self.mode and self.mode == "home" and self.view_home.winfo_ismapped():
            return

        # Leave current mode cleanly
        if self.mode == "receiver" and mode != "receiver":
            self._set_fullscreen(False)
            self.receiver.stop()
            self._last_frame_id = -1
            self.canvas_recv.config(image="")
            self._photo_ref = None
        if self.mode == "sender" and mode != "sender":
            self._stop_stream()

        if self._ui_pump_id is not None:
            try:
                self.root.after_cancel(self._ui_pump_id)
            except Exception:
                pass
            self._ui_pump_id = None

        for frame in (self.view_home, self.view_sender, self.view_receiver):
            frame.pack_forget()

        self.mode = mode
        if mode == "home":
            self.btn_home.pack_forget()
            self.view_home.pack(fill="both", expand=True)
        elif mode == "sender":
            self.btn_home.pack(side="left", padx=(0, 12))
            self.view_sender.pack(fill="both", expand=True)
            self._start_discovery()
            self._schedule_ui_pump()
        elif mode == "receiver":
            self.btn_home.pack(side="left", padx=(0, 12))
            self.view_receiver.pack(fill="both", expand=True)
            self.lbl_recv_ip_big.config(text="   |   ".join(get_local_ipv4s()))
            self.recv_wait_card.place(relx=0.5, rely=0.47, anchor="center")
            self.receiver.start()
            self._schedule_ui_pump()

    def _start_discovery(self):
        self.lbl_found_hint.config(text=self.t("discovering"), fg=COLORS["accent"])
        for child in self.chips_frame.winfo_children():
            child.destroy()

        def worker():
            devices = discover_devices(timeout=2.2)
            self.root.after(0, lambda: self._on_discovery_done(devices))

        threading.Thread(target=worker, daemon=True).start()

    def _on_discovery_done(self, devices):
        self._discovered = devices
        for child in self.chips_frame.winfo_children():
            child.destroy()
        if not devices:
            self.lbl_found_hint.config(text=self.t("no_devices"), fg=COLORS["muted"])
            return
        self.lbl_found_hint.config(text=self.t("found_devices"), fg=COLORS["emerald"])
        if not self.var_ip.get().strip():
            self.var_ip.set(devices[0][0])
            self._save_prefs()
        for ip, name in devices:
            btn = self.tk.Button(
                self.chips_frame,
                text=f"{name}  ({ip})",
                command=lambda addr=ip: self._select_device(addr),
                font=("Segoe UI", 9, "bold"),
                fg=COLORS["text"],
                bg=COLORS["pill_bg"],
                activebackground=COLORS["accent_dark"],
                activeforeground="#FFFFFF",
                relief="flat",
                bd=0,
                padx=12,
                pady=5,
                cursor="hand2",
            )
            btn.pack(side="left", padx=4, pady=2)

    def _select_device(self, ip):
        self.var_ip.set(ip)
        self._save_prefs()

    def _toggle_stream(self):
        if self.streamer and self.streamer.running:
            self._stop_stream()
            return
        ip = self.var_ip.get().strip()
        if not ip:
            self.messagebox.showwarning(self.t("warn_missing_ip_title"), self.t("warn_missing_ip_msg"))
            return
        self._save_prefs()
        sel = self.cmb_monitor.current()
        mon_idx = self._monitors[sel][0] if 0 <= sel < len(self._monitors) else 1

        def params_fn():
            return (int(self.var_quality.get()), int(self.var_scale.get()), int(self.var_fps.get()))

        def on_status(state, detail):
            self.root.after(0, lambda: self._set_stream_status(state, detail))

        self.streamer = SenderStreamer(ip, STREAM_PORT, mon_idx, params_fn=params_fn, on_status=on_status)
        self.streamer.start()
        self._refresh_sender_state_ui()

    def _stop_stream(self):
        if self.streamer:
            self.streamer.stop()
            self.streamer = None
        self.stream_state = "stopped"
        self.stream_detail = ""
        self._refresh_sender_state_ui()

    def _set_stream_status(self, state, detail):
        self.stream_state = state
        self.stream_detail = detail
        self._refresh_sender_state_ui()

    def _refresh_sender_state_ui(self):
        streaming = self.streamer is not None and self.streamer.running
        if streaming:
            self.btn_stream.config(
                text=self.t("stop_stream"),
                bg=COLORS["danger"],
                activebackground=COLORS["danger_dark"],
            )
        else:
            self.btn_stream.config(
                text=self.t("start_stream"),
                bg=COLORS["accent_dark"],
                activebackground=COLORS["accent_hover"],
            )

        if self.stream_state == "connecting":
            self.lbl_stream_status.config(text=self.t("status_connecting"), fg=COLORS["gold"])
        elif self.stream_state == "streaming":
            self.lbl_stream_status.config(text=f"{self.t('status_streaming')} ({self.stream_detail})", fg=COLORS["emerald"])
        elif self.stream_state == "stopped":
            self.lbl_stream_status.config(text=self.t("status_stopped"), fg=COLORS["muted"])
        elif self.stream_state == "deps_missing":
            self.lbl_stream_status.config(text=self.t("warn_deps_msg"), fg=COLORS["danger"])
        elif self.stream_state == "error":
            self.lbl_stream_status.config(text=f"{self.t('status_error')}: {self.stream_detail}", fg=COLORS["danger"])
        else:
            self.lbl_stream_status.config(text=self.t("status_ready"), fg=COLORS["muted"])

    def _refresh_receiver_status_ui(self):
        peer = self.receiver.peer_ip
        if peer:
            txt = f"{self.t('receiver_connected')} {peer}   •   {self.receiver.fps:.1f} {self.t('stats_fps')}   •   {self.receiver.kbps:.0f} {self.t('stats_kbps')}"
            self.lbl_recv_status.config(text=txt, fg=COLORS["emerald"])
        else:
            self.lbl_recv_status.config(
                text=f"{self.t('receiver_waiting_title')}  ({self.t('receiver_port_label')}: {STREAM_PORT})",
                fg=COLORS["gold"],
            )

    def _schedule_ui_pump(self):
        self._ui_pump()

    def _ui_pump(self):
        if self.mode == "sender":
            if self.streamer and self.streamer.running:
                self.lbl_stream_stats.config(
                    text=f"{self.streamer.fps:.1f} {self.t('stats_fps')}   •   {self.streamer.kbps:.0f} {self.t('stats_kbps')}"
                )
            else:
                self.lbl_stream_stats.config(text="")
            self._ui_pump_id = self.root.after(200, self._ui_pump)
            return

        if self.mode == "receiver":
            self._refresh_receiver_status_ui()
            frame = self.receiver.get_latest_frame()
            if self.receiver.peer_ip and frame is not None:
                fid, jpeg_bytes, _peer = frame
                if fid != self._last_frame_id:
                    self._last_frame_id = fid
                    self._render_receiver_frame(jpeg_bytes)
                if self.recv_wait_card.winfo_ismapped():
                    self.recv_wait_card.place_forget()
            else:
                if not self.recv_wait_card.winfo_ismapped():
                    self.canvas_recv.config(image="")
                    self._photo_ref = None
                    self._last_frame_id = -1
                    self.recv_wait_card.place(relx=0.5, rely=0.47, anchor="center")
            self._ui_pump_id = self.root.after(16, self._ui_pump)

    def _render_receiver_frame(self, jpeg_bytes):
        try:
            img = self.Image.open(io.BytesIO(jpeg_bytes))
            cw = max(1, self.canvas_recv.winfo_width())
            ch = max(1, self.canvas_recv.winfo_height())
            iw, ih = img.size
            if cw > 10 and ch > 10 and iw > 0 and ih > 0:
                ratio = min(cw / iw, ch / ih)
                nw = max(1, int(iw * ratio))
                nh = max(1, int(ih * ratio))
                if nw != iw or nh != ih:
                    img = img.resize((nw, nh), self.Image.BILINEAR)
            photo = self.ImageTk.PhotoImage(img)
            self.canvas_recv.config(image=photo)
            self._photo_ref = photo
        except Exception:
            pass

    def _on_f11(self):
        if self.mode == "receiver":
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
            self.recv_bar.pack_forget()
        else:
            self.header.pack_forget()
            self.container.pack_forget()
            self.header.pack(fill="x", side="top")
            self.container.pack(fill="both", expand=True)
            if self.mode == "receiver":
                self.recv_bar.pack(fill="x", side="bottom")
        self.btn_fullscreen.config(text=self.t("fullscreen_exit") if enabled else self.t("fullscreen_enter"))

    def _on_close(self):
        self._save_prefs()
        if self.streamer:
            self.streamer.stop()
        self.receiver.stop()
        self.root.destroy()


def main():
    import tkinter as tk
    root = tk.Tk()
    X7App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
