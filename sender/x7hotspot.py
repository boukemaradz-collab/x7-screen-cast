"""Windows Wi-Fi Direct Legacy AP manager and Wi-Fi QR helper for Noursoftdz Scr Cast."""

import atexit
import base64
import os
import subprocess
import sys
import threading

DEFAULT_HOTSPOT_SSID = "DIRECT-NS-ScrCast"
DEFAULT_HOTSPOT_PASS = "12345678"

_PS_WIFIDIRECT_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
try {
    $null = [Windows.Devices.WiFiDirect.WiFiDirectAdvertisementPublisher, Windows.Devices.WiFiDirect, ContentType=WindowsRuntime]
    $null = [Windows.Devices.WiFiDirect.WiFiDirectAdvertisementListenStateDiscoverability, Windows.Devices.WiFiDirect, ContentType=WindowsRuntime]
    $null = [Windows.Devices.WiFiDirect.WiFiDirectConnectionListener, Windows.Devices.WiFiDirect, ContentType=WindowsRuntime]

    $pub = [Windows.Devices.WiFiDirect.WiFiDirectAdvertisementPublisher]::new()
    $adv = $pub.Advertisement
    $adv.IsAutonomousGroupOwnerEnabled = $true
    $adv.ListenStateDiscoverability = [Windows.Devices.WiFiDirect.WiFiDirectAdvertisementListenStateDiscoverability]::Normal
    $adv.LegacySettings.IsEnabled = $true

    if ($env:NS_SSID -and $env:NS_SSID.Length -gt 0) {
        try { $adv.LegacySettings.Ssid = $env:NS_SSID } catch {}
    }
    if ($env:NS_PASS -and $env:NS_PASS.Length -ge 8) {
        try { $adv.LegacySettings.Passphrase.Password = $env:NS_PASS } catch {}
    }

    $listener = [Windows.Devices.WiFiDirect.WiFiDirectConnectionListener]::new()
    $pub.Start()

    $status = $pub.Status.ToString()
    for ($i = 0; $i -lt 35; $i++) {
        Start-Sleep -Milliseconds 200
        $status = $pub.Status.ToString()
        if ($status -eq 'Started' -or $status -eq 'Aborted') { break }
    }

    $actualSsid = $adv.LegacySettings.Ssid
    $actualPass = $adv.LegacySettings.Passphrase.Password
    [Console]::Out.WriteLine("STATUS=$status|SSID=$actualSsid|PASS=$actualPass")
    [Console]::Out.Flush()

    if ($status -eq 'Started') {
        while ($true) {
            $line = [Console]::In.ReadLine()
            if ($null -eq $line -or $line.Trim().ToUpper() -eq 'STOP') { break }
        }
        try { $pub.Stop() } catch {}
    }
} catch {
    $msg = ($_.Exception.Message -replace "[\r\n|]", " ").Trim()
    [Console]::Out.WriteLine("STATUS=Error|MSG=$msg")
    [Console]::Out.Flush()
    exit 1
}
"""


def encode_powershell_command(script=_PS_WIFIDIRECT_SCRIPT):
    """Encode a PowerShell script as UTF-16LE base64 for -EncodedCommand."""
    return base64.b64encode(script.encode("utf-16-le")).decode("ascii")


def wifi_qr_payload(ssid, password):
    """Build standard Wi-Fi QR string with required escaping."""
    def esc(val):
        out = str(val or "")
        for ch in ("\\", ";", ",", ":"):
            out = out.replace(ch, "\\" + ch)
        return out
    return f"WIFI:T:WPA;S:{esc(ssid)};P:{esc(password)};;"


def make_wifi_qr_image(ssid, password, size=180):
    """Return a crisp RGB Pillow Image containing a scannable Wi-Fi QR code, or None."""
    try:
        import qrcode
        from PIL import Image
    except ImportError:
        return None
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(wifi_qr_payload(ssid, password))
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    if size and img.size != (size, size):
        img = img.resize((size, size), Image.NEAREST)
    return img


def open_system_hotspot_settings():
    """Open Windows Mobile Hotspot settings page as a fallback."""
    if not sys.platform.startswith("win"):
        return False, "windows_only"
    try:
        os.startfile("ms-settings:network-mobilehotspot")
        return True, ""
    except Exception as exc:
        return False, str(exc)


class DirectHotspotManager:
    """Manages a Wi-Fi Direct Legacy Access Point via hidden Windows PowerShell 5.1."""

    def __init__(self):
        self.active = False
        self.status = "idle"  # idle | starting | active | error
        self.ssid = DEFAULT_HOTSPOT_SSID
        self.password = DEFAULT_HOTSPOT_PASS
        self.error_key = ""
        self.error_detail = ""
        self._proc = None
        self._lock = threading.Lock()
        self._on_update = None
        atexit.register(self.stop)

    def _emit(self):
        cb = self._on_update
        if cb:
            try:
                cb(self.status, self.ssid, self.password, self.error_key, self.error_detail)
            except Exception:
                pass

    def start(self, ssid, password, on_update=None):
        ssid = (ssid or "").strip()
        password = (password or "").strip()
        self._on_update = on_update

        if not ssid or len(ssid.encode("utf-8")) > 32:
            self.active = False
            self.status = "error"
            self.error_key = "hotspot_err_ssid"
            self.error_detail = ""
            self._emit()
            return False

        if len(password) < 8 or len(password) > 63:
            self.active = False
            self.status = "error"
            self.error_key = "hotspot_err_pass"
            self.error_detail = ""
            self._emit()
            return False

        self.stop()
        self.ssid = ssid
        self.password = password
        self.error_key = ""
        self.error_detail = ""

        if not sys.platform.startswith("win"):
            self.active = False
            self.status = "error"
            self.error_key = "hotspot_err_os"
            self.error_detail = ""
            self._emit()
            return False

        self.status = "starting"
        self._emit()
        threading.Thread(target=self._run_ps, args=(ssid, password), daemon=True).start()
        return True

    def _run_ps(self, ssid, password):
        ps_exe = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
        if not os.path.exists(ps_exe):
            ps_exe = "powershell.exe"
        encoded = encode_powershell_command()
        env = dict(os.environ)
        env["NS_SSID"] = ssid
        env["NS_PASS"] = password
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

        try:
            proc = subprocess.Popen(
                [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=creationflags,
            )
            with self._lock:
                self._proc = proc
        except Exception as exc:
            self.active = False
            self.status = "error"
            self.error_key = "hotspot_status_error"
            self.error_detail = str(exc)
            self._emit()
            return

        status_line = ""
        try:
            for line in proc.stdout:
                line = line.strip()
                if line.startswith("STATUS="):
                    status_line = line
                    break
        except Exception:
            pass

        if not status_line:
            err = ""
            try:
                err = (proc.stderr.read() or "").strip()
            except Exception:
                pass
            self.stop(silent=True)
            self.status = "error"
            self.error_key = "hotspot_err_wifi"
            self.error_detail = err
            self._emit()
            return

        parts = {}
        for item in status_line.split("|"):
            if "=" in item:
                k, v = item.split("=", 1)
                parts[k.strip().upper()] = v.strip()

        st = parts.get("STATUS", "")
        if st == "Started":
            self.active = True
            self.status = "active"
            self.ssid = parts.get("SSID") or ssid
            self.password = parts.get("PASS") or password
            self.error_key = ""
            self.error_detail = ""
            self._emit()
            try:
                proc.wait()
            except Exception:
                pass
            with self._lock:
                was_current = self._proc is proc
                if was_current:
                    self._proc = None
            if was_current and self.active:
                self.active = False
                self.status = "idle"
                self._emit()
        else:
            msg = parts.get("MSG", "") or st
            self.stop(silent=True)
            self.status = "error"
            self.error_key = "hotspot_err_wifi"
            self.error_detail = msg
            self._emit()

    def stop(self, silent=False):
        with self._lock:
            proc = self._proc
            self._proc = None
        if proc is not None:
            try:
                if proc.stdin and not proc.stdin.closed:
                    proc.stdin.write("STOP\n")
                    proc.stdin.flush()
                    proc.stdin.close()
            except Exception:
                pass
            try:
                proc.wait(timeout=2.0)
            except Exception:
                try:
                    proc.terminate()
                    proc.wait(timeout=1.0)
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
        self.active = False
        if not silent:
            self.status = "idle"
            self.error_key = ""
            self.error_detail = ""
            self._emit()
