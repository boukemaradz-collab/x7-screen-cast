"""Noursoftdz Scr Cast - core: config, translations, network engine (no GUI).

Protocol:
  - UDP 5001: discovery  "X7DISCOVER" -> "X7RECEIVER|<device_name>"
  - TCP 5000: frames     [4-byte big-endian length][JPEG bytes]
"""
import io
import json
import os
import select
import socket
import struct
import sys
import threading
import time

APP_NAME = "Noursoftdz Scr Cast"
APP_EMAIL = "noursoftdz@gmail.com"
APP_VERSION = "3.3"
STREAM_PORT = 5000
DISCOVERY_PORT = 5001
MAX_FRAME_BYTES = 20_000_000
CONFIG_PATH = os.path.expanduser("~/.noursoftdz_scrcast.json")
HOTSPOT_PREFIXES = ("192.168.137.", "192.168.43.", "192.168.49.")

from x7i18n import TRANSLATIONS  # noqa: E402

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
    defaults = {
        "lang": "ar",
        "last_ip": "",
        "quality": 65,
        "res": 1080,
        "fps": 20,
        "hotspot_ssid": "DIRECT-NS-ScrCast",
        "hotspot_pass": "12345678",
    }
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


def _is_valid_ipv4(ip):
    """Return True if ip is a dotted-quad IPv4 string."""
    if not ip or not isinstance(ip, str):
        return False
    try:
        socket.inet_aton(ip)
    except OSError:
        return False
    return len(ip.split(".")) == 4


def _subnet_broadcast(ip, mask):
    """Compute dotted IPv4 broadcast address from IP and subnet mask."""
    try:
        ip_int = struct.unpack("!I", socket.inet_aton(ip))[0]
        mask_int = struct.unpack("!I", socket.inet_aton(mask))[0]
        if mask_int == 0 or mask_int == 0xFFFFFFFF:
            return None
        bcast_int = ip_int | (~mask_int & 0xFFFFFFFF)
        return socket.inet_ntoa(struct.pack("!I", bcast_int))
    except OSError:
        return None


def _windows_ip_addr_table():
    """Return [(ip, mask), ...] from Windows iphlpapi GetIpAddrTable (empty off Windows)."""
    if not sys.platform.startswith("win"):
        return []
    try:
        import ctypes

        class _MIB_IPADDRROW(ctypes.Structure):
            _fields_ = [
                ("dwAddr", ctypes.c_ubyte * 4),
                ("dwIndex", ctypes.c_uint32),
                ("dwMask", ctypes.c_ubyte * 4),
                ("dwBCastAddr", ctypes.c_uint32),
                ("dwReasmSize", ctypes.c_uint32),
                ("unused1", ctypes.c_uint16),
                ("wType", ctypes.c_uint16),
            ]

        iphlpapi = ctypes.windll.iphlpapi
        size = ctypes.c_uint32(0)
        rc = iphlpapi.GetIpAddrTable(None, ctypes.byref(size), False)
        if rc != 122 or size.value < 4:  # ERROR_INSUFFICIENT_BUFFER
            return []
        buf = ctypes.create_string_buffer(size.value)
        rc = iphlpapi.GetIpAddrTable(buf, ctypes.byref(size), False)
        if rc != 0:
            return []
        count = ctypes.c_uint32.from_buffer_copy(buf, 0).value
        row_size = ctypes.sizeof(_MIB_IPADDRROW)
        results = []
        for i in range(count):
            off = 4 + i * row_size
            if off + row_size > len(buf):
                break
            row = _MIB_IPADDRROW.from_buffer_copy(buf, off)
            if row.wType & 0x0048:  # MIB_IPADDR_DISCONNECTED | MIB_IPADDR_DELETED
                continue
            ip = ".".join(str(b) for b in row.dwAddr)
            mask = ".".join(str(b) for b in row.dwMask)
            if ip == "0.0.0.0" or ip.startswith("127."):
                continue
            results.append((ip, mask))
        return results
    except Exception:
        return []


def _ip_priority(ip):
    """Rank hotspot & private LAN IPv4 addresses ahead of link-local (169.254.*)."""
    if ip.startswith(HOTSPOT_PREFIXES):
        return 0
    if ip.startswith("192.168."):
        return 1
    if ip.startswith("10."):
        return 2
    parts = ip.split(".")
    if len(parts) == 4 and parts[0] == "172":
        try:
            second = int(parts[1])
            if 16 <= second <= 31:
                return 3
        except ValueError:
            pass
    if ip.startswith("169.254."):
        return 5
    return 4


def get_local_ipv4s():
    """Return list of non-loopback IPv4 addresses ordered with hotspot/LAN first."""
    ips = []
    if sys.platform.startswith("win"):
        for ip, _mask in _windows_ip_addr_table():
            if ip and not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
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
        return ["127.0.0.1"]
    # Preserve discovery order within each priority rank
    indexed = list(enumerate(ips))
    indexed.sort(key=lambda item: (_ip_priority(item[1]), item[0]))
    return [ip for _, ip in indexed]


def _is_unicast_lan_ip(ip):
    if not _is_valid_ipv4(ip):
        return False
    parts = [int(p) for p in ip.split(".")]
    b0, b3 = parts[0], parts[3]
    if b0 < 1 or b0 > 223 or b0 == 127:
        return False
    if b3 in (0, 255):
        return False
    if ip.startswith("169.254."):
        return False
    return True


def get_arp_neighbors(exclude_ips=None):
    """Return deduplicated dynamic unicast IPv4 ARP neighbors ordered by hotspot/LAN priority."""
    excl = set(exclude_ips or ())
    neighbors = []
    if sys.platform.startswith("win"):
        try:
            import ctypes

            class _MIB_IPNETROW(ctypes.Structure):
                _fields_ = [
                    ("dwIndex", ctypes.c_uint32),
                    ("dwPhysAddrLen", ctypes.c_uint32),
                    ("bPhysAddr", ctypes.c_ubyte * 8),
                    ("dwAddr", ctypes.c_ubyte * 4),
                    ("dwType", ctypes.c_uint32),
                ]

            iphlpapi = ctypes.windll.iphlpapi
            size = ctypes.c_uint32(0)
            rc = iphlpapi.GetIpNetTable(None, ctypes.byref(size), False)
            if rc == 122 and size.value >= 4:  # ERROR_INSUFFICIENT_BUFFER
                buf = ctypes.create_string_buffer(size.value)
                rc = iphlpapi.GetIpNetTable(buf, ctypes.byref(size), False)
                if rc == 0:
                    count = ctypes.c_uint32.from_buffer_copy(buf, 0).value
                    row_size = ctypes.sizeof(_MIB_IPNETROW)
                    for i in range(count):
                        off = 4 + i * row_size
                        if off + row_size > len(buf):
                            break
                        row = _MIB_IPNETROW.from_buffer_copy(buf, off)
                        if row.dwType != 3 or row.dwPhysAddrLen != 6:  # MIB_IPNET_TYPE_DYNAMIC
                            continue
                        ip = ".".join(str(b) for b in row.dwAddr)
                        if ip not in excl and _is_unicast_lan_ip(ip) and ip not in neighbors:
                            neighbors.append(ip)
        except Exception:
            pass
    else:
        try:
            with open("/proc/net/arp", "r", encoding="utf-8", errors="ignore") as fh:
                lines = fh.readlines()
            for line in lines[1:]:
                cols = line.split()
                if len(cols) < 4:
                    continue
                ip, _hw, flags, mac = cols[0], cols[1], cols[2], cols[3]
                if flags == "0x0" or mac == "00:00:00:00:00:00":
                    continue
                if ip not in excl and _is_unicast_lan_ip(ip) and ip not in neighbors:
                    neighbors.append(ip)
        except Exception:
            pass
    neighbors.sort(key=_ip_priority)
    return neighbors


def get_hotspot_clients_arp(local_ips=None):
    """Return ARP neighbors currently on known direct-hotspot subnets."""
    excl = set(local_ips if local_ips is not None else get_local_ipv4s())
    return [ip for ip in get_arp_neighbors(exclude_ips=excl) if ip.startswith(HOTSPOT_PREFIXES)]


def _ip_prefix24(ip):
    parts = (ip or "").split(".")
    return ".".join(parts[:3]) if len(parts) == 4 else ""


def same_subnet_any(target_ip, local_ips=None):
    """Return True if target_ip shares a /24 prefix with any non-loopback local IPv4."""
    t_ip = (target_ip or "").strip()
    if not _is_valid_ipv4(t_ip):
        return False
    t_pfx = _ip_prefix24(t_ip)
    ips = local_ips if local_ips is not None else get_local_ipv4s()
    for lip in ips:
        if not lip or lip.startswith("127."):
            continue
        if _ip_prefix24(lip) == t_pfx:
            return True
    return False


def _broadcast_targets(ip=None, mask_map=None):
    targets = ["255.255.255.255"]
    src_ips = [ip] if ip else get_local_ipv4s()
    mmap = mask_map or {}
    for addr in src_ips:
        if not _is_valid_ipv4(addr) or addr.startswith("127."):
            continue
        bcast = None
        if addr in mmap:
            bcast = _subnet_broadcast(addr, mmap[addr])
        if not bcast:
            parts = addr.split(".")
            bcast = f"{parts[0]}.{parts[1]}.{parts[2]}.255"
        if bcast not in targets:
            targets.append(bcast)
    return targets


def discover_devices(timeout=2.2, include_loopback=False, extra_hosts=None):
    """Multi-interface UDP broadcast + ARP/unicast discovery returning [(ip, name), ...]."""
    found = {}
    sock_entries = []  # [(sock, targets), ...]

    mask_map = dict(_windows_ip_addr_table()) if sys.platform.startswith("win") else {}
    local_ips = get_local_ipv4s()
    local_prefixes = {_ip_prefix24(ip) for ip in local_ips if not ip.startswith("127.")}

    extra_valid = []
    for host in (extra_hosts or []):
        h = (host or "").strip()
        if _is_valid_ipv4(h) and h not in extra_valid:
            extra_valid.append(h)

    arp_candidates = []
    for nip in get_arp_neighbors(exclude_ips=set(local_ips)):
        if _ip_prefix24(nip) in local_prefixes or nip.startswith(HOTSPOT_PREFIXES):
            arp_candidates.append(nip)

    unicast_targets = []
    for h in extra_valid + arp_candidates:
        if h not in unicast_targets:
            unicast_targets.append(h)
        if len(unicast_targets) >= 64:
            break

    # Default unbound socket covers primary route, extra_hosts, hotspot ARP, and loopback
    base = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    base.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    base.setblocking(False)
    base_targets = _broadcast_targets(mask_map=mask_map)
    for h in extra_valid + [ip for ip in arp_candidates if ip.startswith(HOTSPOT_PREFIXES)]:
        if h not in base_targets:
            base_targets.append(h)
    if include_loopback and "127.0.0.1" not in base_targets:
        base_targets.append("127.0.0.1")
    sock_entries.append((base, base_targets))

    # One per-interface bound socket ensures virtual/hotspot NICs (e.g. 192.168.137.1) also probe
    for ip in local_ips:
        if ip.startswith("127."):
            continue
        try:
            us = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            us.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            us.bind((ip, 0))
            us.setblocking(False)
            targets = _broadcast_targets(ip, mask_map=mask_map)
            pfx = _ip_prefix24(ip)
            for uip in unicast_targets:
                if _ip_prefix24(uip) == pfx and uip not in targets:
                    targets.append(uip)
            sock_entries.append((us, targets))
        except Exception:
            try:
                us.close()
            except Exception:
                pass

    all_socks = [s for s, _ in sock_entries]
    try:
        end = time.time() + timeout
        next_send = 0.0
        while time.time() < end:
            now = time.time()
            if now >= next_send:
                for sock, targets in sock_entries:
                    for tgt in targets:
                        try:
                            sock.sendto(b"X7DISCOVER", (tgt, DISCOVERY_PORT))
                        except Exception:
                            pass
                next_send = now + 0.6
            wait = min(0.25, max(0.02, end - time.time()))
            try:
                readable, _, _ = select.select(all_socks, [], [], wait)
            except Exception:
                break
            for rs in readable:
                while True:
                    try:
                        data, addr = rs.recvfrom(256)
                    except (BlockingIOError, OSError):
                        break
                    text = data.decode("utf-8", errors="ignore").strip()
                    if text.startswith("X7RECEIVER"):
                        parts = text.split("|", 1)
                        name = parts[1].strip() if len(parts) > 1 and parts[1].strip() else "X7 Receiver"
                        rip = addr[0]
                        if rip not in found:
                            found[rip] = name
    finally:
        for s in all_socks:
            try:
                s.close()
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
        self.params_fn = params_fn or (lambda: (65, 1080, 20))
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
                    quality, res_h, target_fps = self.params_fn()
                    shot = sct.grab(mon)
                    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                    if res_h and img.height > res_h:
                        nw = max(160, int(round(img.width * res_h / float(img.height))))
                        img = img.resize((nw, int(res_h)), Image.BILINEAR)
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


