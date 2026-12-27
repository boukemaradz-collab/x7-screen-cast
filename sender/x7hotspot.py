"""Windows Wi-Fi Direct Legacy AP manager (PyWinRT + PowerShell fallback) and Wi-Fi QR helper."""

import asyncio
import atexit
import base64
import os
import socket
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


def has_pywinrt():
    """Return True if all required PyWinRT namespaces can be imported."""
    try:
        import winrt.windows.devices.wifidirect  # noqa: F401
        import winrt.windows.security.credentials  # noqa: F401
        import winrt.windows.devices.enumeration  # noqa: F401
        import winrt.windows.networking  # noqa: F401
        return True
    except Exception:
        return False


def _is_ipv4(val):
    if not val or not isinstance(val, str):
        return False
    try:
        socket.inet_aton(val)
    except OSError:
        return False
    return len(val.split(".")) == 4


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
    """Manages a Wi-Fi Direct Legacy AP via PyWinRT (preferred) with PowerShell 5.1 fallback."""

    def __init__(self):
        self.active = False
        self.status = "idle"  # idle | starting | active | error
        self.ssid = DEFAULT_HOTSPOT_SSID
        self.password = DEFAULT_HOTSPOT_PASS
        self.local_ip = ""
        self.clients = []  # [{"id": str, "name": str, "ip": str}, ...]
        self.backend = ""
        self.error_key = ""
        self.error_detail = ""
        self._proc = None
        self._loop = None
        self._stop_evt = None
        self._worker_thread = None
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

    def get_client_ips(self):
        """Return deduplicated IPv4 addresses of connected WinRT clients and hotspot ARP peers."""
        ips = []
        for c in list(self.clients):
            cip = (c.get("ip") or "").strip()
            if _is_ipv4(cip) and not cip.startswith("127.") and cip not in ips:
                ips.append(cip)
        if self.active:
            try:
                from x7core import get_hotspot_clients_arp
                for cip in get_hotspot_clients_arp():
                    if _is_ipv4(cip) and cip not in ips:
                        ips.append(cip)
            except Exception:
                pass
        return ips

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
        self.local_ip = ""
        self.clients = []
        self.backend = ""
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
        if has_pywinrt():
            t = threading.Thread(target=self._run_winrt, args=(ssid, password), daemon=True)
            with self._lock:
                self._worker_thread = t
            t.start()
        else:
            t = threading.Thread(target=self._run_ps, args=(ssid, password), daemon=True)
            with self._lock:
                self._worker_thread = t
            t.start()
        return True

    def _run_winrt(self, ssid, password):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        stop_evt = asyncio.Event()
        with self._lock:
            self._loop = loop
            self._stop_evt = stop_evt

        try:
            loop.run_until_complete(self._winrt_main(loop, stop_evt, ssid, password))
        except Exception as exc:
            self.active = False
            self.status = "error"
            self.error_key = "hotspot_err_wifi"
            self.error_detail = str(exc)
            self.clients = []
            self.local_ip = ""
            self._emit()
        finally:
            try:
                pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
                for t in pending:
                    t.cancel()
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
            except Exception:
                pass
            with self._lock:
                if self._loop is loop:
                    self._loop = None
                if self._stop_evt is stop_evt:
                    self._stop_evt = None
                if self._worker_thread is threading.current_thread():
                    self._worker_thread = None
            try:
                loop.close()
            except Exception:
                pass

    async def _winrt_main(self, loop, stop_evt, ssid, password):
        from winrt.windows.devices.wifidirect import (
            WiFiDirectAdvertisementListenStateDiscoverability,
            WiFiDirectAdvertisementPublisher,
            WiFiDirectAdvertisementPublisherStatus,
            WiFiDirectConnectionListener,
            WiFiDirectConnectionStatus,
            WiFiDirectDevice,
        )

        pub = WiFiDirectAdvertisementPublisher()
        adv = pub.advertisement
        adv.is_autonomous_group_owner_enabled = True
        adv.listen_state_discoverability = WiFiDirectAdvertisementListenStateDiscoverability.NORMAL
        adv.legacy_settings.is_enabled = True

        try:
            if ssid:
                adv.legacy_settings.ssid = ssid
        except Exception:
            pass
        try:
            if len(password) >= 8:
                adv.legacy_settings.passphrase.password = password
        except Exception:
            pass

        listener = WiFiDirectConnectionListener()
        connected_devices = {}  # dev_id -> WiFiDirectDevice
        client_info = {}  # dev_id -> {"id": str, "name": str, "ip": str}
        dev_tokens = {}  # dev_id -> status_changed token
        started_evt = asyncio.Event()
        pub_started_once = False

        def sync_clients():
            self.clients = [dict(v) for v in client_info.values()]

        def remove_client(dev_id):
            dev = connected_devices.pop(dev_id, None)
            tok = dev_tokens.pop(dev_id, None)
            client_info.pop(dev_id, None)
            if dev is not None:
                if tok is not None:
                    try:
                        dev.remove_connection_status_changed(tok)
                    except Exception:
                        pass
                try:
                    dev.close()
                except Exception:
                    pass
            sync_clients()
            if self.active:
                self._emit()

        async def accept_client(req, dev_id, dev_name):
            try:
                dev = await WiFiDirectDevice.from_id_async(dev_id)
                if dev is None:
                    return
                if stop_evt.is_set():
                    try:
                        dev.close()
                    except Exception:
                        pass
                    return

                old_dev = connected_devices.pop(dev_id, None)
                old_tok = dev_tokens.pop(dev_id, None)
                if old_dev is not None:
                    if old_tok is not None:
                        try:
                            old_dev.remove_connection_status_changed(old_tok)
                        except Exception:
                            pass
                    try:
                        old_dev.close()
                    except Exception:
                        pass

                connected_devices[dev_id] = dev
                client_ip = ""
                try:
                    pairs = dev.get_connection_endpoint_pairs()
                    for ep in pairs:
                        loc = ep.local_host_name.canonical_name if ep.local_host_name else ""
                        rem = ep.remote_host_name.canonical_name if ep.remote_host_name else ""
                        if _is_ipv4(loc) and not loc.startswith("127."):
                            self.local_ip = loc
                        if _is_ipv4(rem) and not rem.startswith("127.") and not client_ip:
                            client_ip = rem
                except Exception:
                    pass

                def on_conn_status(sender, _args, did=dev_id):
                    try:
                        st = sender.connection_status
                    except Exception:
                        return
                    if st == WiFiDirectConnectionStatus.DISCONNECTED:
                        if not loop.is_closed():
                            loop.call_soon_threadsafe(remove_client, did)

                try:
                    dev_tokens[dev_id] = dev.add_connection_status_changed(on_conn_status)
                except Exception:
                    pass

                client_info[dev_id] = {"id": dev_id, "name": dev_name or "Device", "ip": client_ip}
                sync_clients()
                self._emit()
            except Exception:
                pass
            finally:
                if req is not None:
                    try:
                        req.close()
                    except Exception:
                        pass

        def on_conn_requested(_sender, args):
            req = None
            try:
                req = args.get_connection_request()
                di = req.device_information
                dev_id = di.id
                dev_name = di.name or "Device"
            except Exception:
                if req is not None:
                    try:
                        req.close()
                    except Exception:
                        pass
                return

            def schedule():
                if not stop_evt.is_set():
                    loop.create_task(accept_client(req, dev_id, dev_name))
                else:
                    try:
                        req.close()
                    except Exception:
                        pass

            if not loop.is_closed():
                loop.call_soon_threadsafe(schedule)

        def on_pub_status(sender, args):
            try:
                st = args.status if hasattr(args, "status") else sender.status
            except Exception:
                return

            def handle():
                nonlocal pub_started_once
                if st == WiFiDirectAdvertisementPublisherStatus.STARTED:
                    pub_started_once = True
                    started_evt.set()
                elif st == WiFiDirectAdvertisementPublisherStatus.ABORTED:
                    started_evt.set()
                    if self.active:
                        self.active = False
                        self.status = "error"
                        self.error_key = "hotspot_err_wifi"
                        self.error_detail = "Aborted"
                        self.clients = []
                        self.local_ip = ""
                        self._emit()
                        stop_evt.set()
                elif st == WiFiDirectAdvertisementPublisherStatus.STOPPED and pub_started_once:
                    if self.active:
                        self.active = False
                        self.status = "idle"
                        self.clients = []
                        self.local_ip = ""
                        self._emit()
                    stop_evt.set()

            if not loop.is_closed():
                loop.call_soon_threadsafe(handle)

        listener_tok = None
        pub_tok = None
        try:
            listener_tok = listener.add_connection_requested(on_conn_requested)
            pub_tok = pub.add_status_changed(on_pub_status)
            pub.start()

            st = pub.status
            for _ in range(35):
                if stop_evt.is_set():
                    break
                st = pub.status
                if st in (
                    WiFiDirectAdvertisementPublisherStatus.STARTED,
                    WiFiDirectAdvertisementPublisherStatus.ABORTED,
                ):
                    break
                try:
                    await asyncio.wait_for(started_evt.wait(), timeout=0.2)
                except asyncio.TimeoutError:
                    pass
                st = pub.status
                if st in (
                    WiFiDirectAdvertisementPublisherStatus.STARTED,
                    WiFiDirectAdvertisementPublisherStatus.ABORTED,
                ):
                    break

            if stop_evt.is_set():
                return

            if st == WiFiDirectAdvertisementPublisherStatus.STARTED:
                pub_started_once = True
                try:
                    actual_ssid = adv.legacy_settings.ssid
                except Exception:
                    actual_ssid = ""
                try:
                    actual_pass = adv.legacy_settings.passphrase.password
                except Exception:
                    actual_pass = ""
                self.active = True
                self.status = "active"
                self.backend = "winrt"
                self.ssid = actual_ssid or ssid
                self.password = actual_pass or password
                self.error_key = ""
                self.error_detail = ""
                self._emit()
                await stop_evt.wait()
            else:
                self.active = False
                self.status = "error"
                self.error_key = "hotspot_err_wifi"
                self.error_detail = str(getattr(st, "name", st))
                self.clients = []
                self.local_ip = ""
                self._emit()
        finally:
            if listener_tok is not None:
                try:
                    listener.remove_connection_requested(listener_tok)
                except Exception:
                    pass
            if pub_tok is not None:
                try:
                    pub.remove_status_changed(pub_tok)
                except Exception:
                    pass
            for did in list(connected_devices.keys()):
                dev = connected_devices.pop(did, None)
                tok = dev_tokens.pop(did, None)
                if dev is not None:
                    if tok is not None:
                        try:
                            dev.remove_connection_status_changed(tok)
                        except Exception:
                            pass
                    try:
                        dev.close()
                    except Exception:
                        pass
            client_info.clear()
            self.clients = []
            self.local_ip = ""
            try:
                pub.stop()
            except Exception:
                pass
            if self.active:
                self.active = False
                self.status = "idle"
                self._emit()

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
            self.backend = "powershell"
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
                self.clients = []
                self.local_ip = ""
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
            loop = self._loop
            stop_evt = self._stop_evt
            worker = self._worker_thread
            proc = self._proc
            self._proc = None

        if loop is not None and stop_evt is not None and not loop.is_closed():
            try:
                loop.call_soon_threadsafe(stop_evt.set)
            except Exception:
                pass
        if worker is not None and worker is not threading.current_thread():
            try:
                worker.join(timeout=3.0)
            except Exception:
                pass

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
        self.clients = []
        self.local_ip = ""
        self.backend = ""
        if not silent:
            self.status = "idle"
            self.error_key = ""
            self.error_detail = ""
            self._emit()
