"""Windows System Tray & Quick Settings controller:
- Battery & AC Power status + Power Plans (powercfg)
- Screen Brightness (WMI WmiMonitorBrightnessMethods)
- Live Real-Time Network Download / Upload Speed (iphlpapi.dll GetIfTable2)
- Lock Screen Countdown Timer (locks Windows automatically at 00:00!)
- Wi-Fi connected status + Nearby Wi-Fi Networks + Disconnect
- Bluetooth active devices WITH real battery percentages
- Live CPU %, RAM %, System Uptime
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import datetime
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import threading
import time
import urllib.request
import winreg
from typing import Any

from win32_audio import get_audio_device_state, set_audio_device_state
from win32_devices import scan_bluetooth_devices

kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
iphlpapi = ctypes.WinDLL("iphlpapi", use_last_error=True)


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", ctypes.c_ubyte),
        ("BatteryFlag", ctypes.c_ubyte),
        ("BatteryLifePercent", ctypes.c_ubyte),
        ("SystemStatusFlag", ctypes.c_ubyte),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class MIB_IF_ROW2(ctypes.Structure):
    _fields_ = [
        ("InterfaceLuid", ctypes.c_uint64),
        ("InterfaceIndex", wintypes.DWORD),
        ("InterfaceGuid", ctypes.c_ubyte * 16),
        ("Alias", wintypes.WCHAR * 257),
        ("Description", wintypes.WCHAR * 257),
        ("PhysicalAddressLength", wintypes.DWORD),
        ("PhysicalAddress", ctypes.c_ubyte * 32),
        ("PermanentPhysicalAddress", ctypes.c_ubyte * 32),
        ("Mtu", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TunnelType", wintypes.DWORD),
        ("MediaType", wintypes.DWORD),
        ("PhysicalMediumType", wintypes.DWORD),
        ("AccessType", wintypes.DWORD),
        ("DirectionType", wintypes.DWORD),
        ("InterfaceAndOperStatusFlags", ctypes.c_ubyte),
        ("OperStatus", wintypes.DWORD),
        ("AdminStatus", wintypes.DWORD),
        ("MediaConnectState", wintypes.DWORD),
        ("NetworkGuid", ctypes.c_ubyte * 16),
        ("ConnectionType", wintypes.DWORD),
        ("TransmitLinkSpeed", ctypes.c_uint64),
        ("ReceiveLinkSpeed", ctypes.c_uint64),
        ("InOctets", ctypes.c_uint64),
        ("InUcastPkts", ctypes.c_uint64),
        ("InNUcastPkts", ctypes.c_uint64),
        ("InDiscards", ctypes.c_uint64),
        ("InErrors", ctypes.c_uint64),
        ("InUnknownProtos", ctypes.c_uint64),
        ("InUcastOctets", ctypes.c_uint64),
        ("InMulticastOctets", ctypes.c_uint64),
        ("InBroadcastOctets", ctypes.c_uint64),
        ("OutOctets", ctypes.c_uint64),
        ("OutUcastPkts", ctypes.c_uint64),
        ("OutNUcastPkts", ctypes.c_uint64),
        ("OutDiscards", ctypes.c_uint64),
        ("OutErrors", ctypes.c_uint64),
        ("OutUcastOctets", ctypes.c_uint64),
        ("OutMulticastOctets", ctypes.c_uint64),
        ("OutBroadcastOctets", ctypes.c_uint64),
        ("OutQLen", ctypes.c_uint64),
    ]


kernel32.GetSystemPowerStatus.argtypes = [ctypes.POINTER(SYSTEM_POWER_STATUS)]
kernel32.GetSystemPowerStatus.restype = wintypes.BOOL
kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MEMORYSTATUSEX)]
kernel32.GlobalMemoryStatusEx.restype = wintypes.BOOL
kernel32.GetSystemTimes.argtypes = [ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME)]
kernel32.GetSystemTimes.restype = wintypes.BOOL
kernel32.GetTickCount64.argtypes = []
kernel32.GetTickCount64.restype = ctypes.c_uint64
user32.LockWorkStation.argtypes = []
user32.LockWorkStation.restype = wintypes.BOOL
iphlpapi.GetIfTable2.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
iphlpapi.GetIfTable2.restype = wintypes.DWORD
iphlpapi.FreeMibTable.argtypes = [ctypes.c_void_p]
iphlpapi.FreeMibTable.restype = None

_prev_cpu: tuple[int, int] | None = None
_net_lock = threading.Lock()
_prev_net: tuple[float, int, int] | None = None
_last_net_snap: dict[str, Any] = {
    "downBps": 0.0, "upBps": 0.0,
    "downDisplay": "0.00 Mbps", "upDisplay": "0.00 Mbps",
    "downSub": "0 KB/s", "upSub": "0 KB/s",
    "downMbps": 0.0, "upMbps": 0.0,
    "totalDownGb": 0.0, "totalUpGb": 0.0,
    "adapterName": "",
}
_speedtest_lock = threading.Lock()
_speedtest_state: dict[str, Any] = {
    "running": False,
    "downloadMbps": None,
    "uploadMbps": None,
    "pingMs": None,
    "testedAt": "",
    "error": "",
}

_cached_brightness: int | None = None
_cached_wifi: dict[str, Any] = {}
_cached_wifi_ts: float = 0.0
_cached_plans: list[dict[str, Any]] = []
_cached_plans_ts: float = 0.0
_cached_networks: list[dict[str, Any]] = []
_cached_networks_ts: float = 0.0

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


# --- LOCK SCREEN COUNTDOWN TIMER (PASSWORD-PROTECTED CANCEL!) ---
# Default generic password for fresh installs; users set their own password in Settings (stored locally in %AppData%).
LOCK_TIMER_CANCEL_PASSWORD = "1234"


def _settings_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "app_settings.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "app_settings.json"


DEFAULT_PHONE_MODULES: dict[str, bool] = {
    "telemetry": True,
    "weather": True,
    "spotify": True,
    "audio": True,
    "quickTools": True,
    "monster": True,
    "blicRgb": True,
    "laptopRgb": True,
    "mouseMacro": True,
    "lolAutoAccept": True,
    "appsLaunch": True,
    "appsClose": True,
    "usage": True,
    "series": True,
    "ytChannels": True,
    "mail": True,
    "lockTimer": True,
}

DEFAULT_PHONE_TABS_ORDER: list[str] = ["phone", "system", "games", "devices", "monster", "apps", "series", "mail", "connect"]
DEFAULT_PHONE_TABS_ENABLED: dict[str, bool] = {
    "phone": True,
    "system": True,
    "games": True,
    "devices": True,
    "monster": True,
    "apps": True,
    "series": True,
    "mail": True,
    "connect": True,
}


DEFAULT_PC_NAV_ORDER: list[str] = [
    "devices", "system", "monster", "usage", "series", "study", "deals", "notes", "tools", "creator"
]
DEFAULT_PC_NAV_ENABLED: dict[str, bool] = {k: True for k in DEFAULT_PC_NAV_ORDER}

_CACHED_HOST_PROFILE: dict[str, Any] | None = None


def detect_host_profile() -> dict[str, Any]:
    """Auto-detect PC manufacturer, model, CPU, and Monster/Generic capability (#12)."""
    global _CACHED_HOST_PROFILE
    if _CACHED_HOST_PROFILE is not None:
        return dict(_CACHED_HOST_PROFILE)
    mfg, prod, cpu = "", "", ""
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as k:
            try:
                mfg = str(winreg.QueryValueEx(k, "SystemManufacturer")[0]).strip()
            except Exception:
                pass
            try:
                prod = str(winreg.QueryValueEx(k, "SystemProductName")[0]).strip()
            except Exception:
                pass
    except Exception:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            cpu = str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
    except Exception:
        pass

    low = f"{mfg} {prod}".lower()
    is_monster = any(w in low for w in ("monster", "abra", "tulpar", "semruk", "huma", "tongfang", "uniwill"))
    if prod and prod.lower() not in ("system product name", "to be filled by o.e.m.", "default string"):
        title = prod if (mfg and mfg.lower() in prod.lower()) else f"{mfg} {prod}".strip()
    else:
        title = mfg or "Windows PC"
    _CACHED_HOST_PROFILE = {
        "manufacturer": mfg or "Windows",
        "model": prod or "PC",
        "cpuName": cpu or "CPU",
        "isMonster": is_monster,
        "displayTitle": title[:48],
        "perfTabLabel": "Monster" if is_monster else "Performans",
    }
    return dict(_CACHED_HOST_PROFILE)


def load_app_settings() -> dict[str, Any]:
    defaults: dict[str, Any] = {
        "lockPassword": LOCK_TIMER_CANCEL_PASSWORD,
        "browser": "opera",
        "accent": "#00e664",
        "bgImage": "",
        "bgOpacity": 78,
        "bgBlur": 4,
        "phoneAutoConnect": True,
        "showSpotify": True,
        "autostart": get_windows_autostart(),
        "phoneModules": dict(DEFAULT_PHONE_MODULES),
        "phoneTabsOrder": list(DEFAULT_PHONE_TABS_ORDER),
        "phoneTabsEnabled": dict(DEFAULT_PHONE_TABS_ENABLED),
        "pcNavOrder": list(DEFAULT_PC_NAV_ORDER),
        "pcNavEnabled": dict(DEFAULT_PC_NAV_ENABLED),
    }
    try:
        p = _settings_path()
        if p.exists():
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                saved_mods = raw.get("phoneModules")
                saved_order = raw.get("phoneTabsOrder")
                saved_tabs = raw.get("phoneTabsEnabled")
                defaults.update(raw)
                merged_mods = dict(DEFAULT_PHONE_MODULES)
                if isinstance(saved_mods, dict):
                    for k in merged_mods:
                        if k in saved_mods:
                            merged_mods[k] = bool(saved_mods[k])
                defaults["phoneModules"] = merged_mods
                if isinstance(saved_order, list):
                    clean_ord = [t for t in saved_order if t in DEFAULT_PHONE_TABS_ORDER]
                    for t in DEFAULT_PHONE_TABS_ORDER:
                        if t not in clean_ord:
                            clean_ord.append(t)
                    defaults["phoneTabsOrder"] = clean_ord
                else:
                    defaults["phoneTabsOrder"] = list(DEFAULT_PHONE_TABS_ORDER)
                merged_tabs = dict(DEFAULT_PHONE_TABS_ENABLED)
                if isinstance(saved_tabs, dict):
                    for k in merged_tabs:
                        if k in saved_tabs:
                            merged_tabs[k] = bool(saved_tabs[k])
                defaults["phoneTabsEnabled"] = merged_tabs
                saved_pc_ord = raw.get("pcNavOrder")
                if isinstance(saved_pc_ord, list):
                    clean_pc = [t for t in saved_pc_ord if t in DEFAULT_PC_NAV_ORDER]
                    for t in DEFAULT_PC_NAV_ORDER:
                        if t not in clean_pc:
                            clean_pc.append(t)
                    defaults["pcNavOrder"] = clean_pc
                else:
                    defaults["pcNavOrder"] = list(DEFAULT_PC_NAV_ORDER)
                merged_pc_en = dict(DEFAULT_PC_NAV_ENABLED)
                saved_pc_en = raw.get("pcNavEnabled")
                if isinstance(saved_pc_en, dict):
                    for k in merged_pc_en:
                        if k in saved_pc_en:
                            merged_pc_en[k] = bool(saved_pc_en[k])
                defaults["pcNavEnabled"] = merged_pc_en
    except Exception:
        pass
    defaults["autostart"] = get_windows_autostart()
    defaults["hostProfile"] = detect_host_profile()
    return defaults


def save_app_settings(patch: dict[str, Any]) -> dict[str, Any]:
    cur = load_app_settings()
    if "browser" in patch and patch["browser"] in ("opera", "default"):
        cur["browser"] = patch["browser"]
    if "accent" in patch and str(patch["accent"]).startswith("#"):
        cur["accent"] = str(patch["accent"])
    if "bgImage" in patch and isinstance(patch["bgImage"], str):
        bg = patch["bgImage"]
        if bg == "" or (bg.startswith("data:image/") and len(bg) <= 650_000):
            cur["bgImage"] = bg
    if "bgOpacity" in patch:
        try:
            cur["bgOpacity"] = max(20, min(96, int(patch["bgOpacity"])))
        except Exception:
            pass
    if "bgBlur" in patch:
        try:
            cur["bgBlur"] = max(0, min(20, int(patch["bgBlur"])))
        except Exception:
            pass
    if "phoneAutoConnect" in patch:
        cur["phoneAutoConnect"] = bool(patch["phoneAutoConnect"])
    if "showSpotify" in patch:
        cur["showSpotify"] = bool(patch["showSpotify"])
    if "phoneModules" in patch and isinstance(patch["phoneModules"], dict):
        mods = dict(cur.get("phoneModules") or DEFAULT_PHONE_MODULES)
        for k in DEFAULT_PHONE_MODULES:
            if k in patch["phoneModules"]:
                mods[k] = bool(patch["phoneModules"][k])
        cur["phoneModules"] = mods
    if "phoneTabsOrder" in patch and isinstance(patch["phoneTabsOrder"], list):
        clean_ord = [t for t in patch["phoneTabsOrder"] if t in DEFAULT_PHONE_TABS_ORDER]
        for t in DEFAULT_PHONE_TABS_ORDER:
            if t not in clean_ord:
                clean_ord.append(t)
        cur["phoneTabsOrder"] = clean_ord
    if "phoneTabsEnabled" in patch and isinstance(patch["phoneTabsEnabled"], dict):
        tabs = dict(cur.get("phoneTabsEnabled") or DEFAULT_PHONE_TABS_ENABLED)
        for k in DEFAULT_PHONE_TABS_ENABLED:
            if k in patch["phoneTabsEnabled"]:
                tabs[k] = bool(patch["phoneTabsEnabled"][k])
        cur["phoneTabsEnabled"] = tabs
    if "pcNavOrder" in patch and isinstance(patch["pcNavOrder"], list):
        clean_pc = [t for t in patch["pcNavOrder"] if t in DEFAULT_PC_NAV_ORDER]
        for t in DEFAULT_PC_NAV_ORDER:
            if t not in clean_pc:
                clean_pc.append(t)
        cur["pcNavOrder"] = clean_pc
    if "pcNavEnabled" in patch and isinstance(patch["pcNavEnabled"], dict):
        pen = dict(cur.get("pcNavEnabled") or DEFAULT_PC_NAV_ENABLED)
        for k in DEFAULT_PC_NAV_ENABLED:
            if k in patch["pcNavEnabled"]:
                pen[k] = bool(patch["pcNavEnabled"][k])
        cur["pcNavEnabled"] = pen
    if "autostart" in patch:
        set_windows_autostart(bool(patch["autostart"]))
        cur["autostart"] = get_windows_autostart()
    try:
        _settings_path().write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return cur


def change_lock_password(old_password: str, new_password: str) -> dict[str, Any]:
    """Verify current lock password BEFORE allowing a password change."""
    cur = load_app_settings()
    expected = str(cur.get("lockPassword") or LOCK_TIMER_CANCEL_PASSWORD)
    if (old_password or "").strip() != expected:
        return {"ok": False, "error": "Mevcut (eski) şifre hatalı! Şifre değiştirilemedi."}
    clean_new = (new_password or "").strip()
    if len(clean_new) < 3:
        return {"ok": False, "error": "Yeni şifre en az 3 karakter olmalı."}
    cur["lockPassword"] = clean_new
    try:
        _settings_path().write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        return {"ok": False, "error": f"Kaydedilemedi: {exc}"}
    return {"ok": True, "message": "Ekran kilidi zamanlayıcı şifresi başarıyla değiştirildi!"}


def get_windows_autostart() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            val, _ = winreg.QueryValueEx(k, "MelevenDriverM11")
            return bool(val)
    except Exception:
        return False


def set_windows_autostart(enabled: bool) -> bool:
    try:
        vbs = str((Path(__file__).parent.parent / "MelevenDriver.vbs").resolve())
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, "MelevenDriverM11", 0, winreg.REG_SZ, f'wscript.exe "{vbs}"')
            else:
                try:
                    winreg.DeleteValue(k, "MelevenDriverM11")
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def create_desktop_shortcut(admin_mode: bool = False) -> dict[str, Any]:
    """Create a real Desktop shortcut (Meleven driver (M11).lnk) pointing to the live silent launcher."""
    target_vbs = str((Path(__file__).parent.parent / ("MelevenDriver-Admin.vbs" if admin_mode else "MelevenDriver.vbs")).resolve())
    icon_ico = Path(__file__).parent.parent / "meleven.ico"
    icon_line = f"$s.IconLocation = '{icon_ico}'; " if icon_ico.exists() else "$s.IconLocation = 'shell32.dll,21'; "
    ps = (
        "$ErrorActionPreference = 'Stop'; "
        "$desk = [Environment]::GetFolderPath('Desktop'); "
        "$lnk = Join-Path $desk 'Meleven driver (M11).lnk'; "
        "$ws = New-Object -ComObject WScript.Shell; "
        "$s = $ws.CreateShortcut($lnk); "
        "$s.TargetPath = 'wscript.exe'; "
        f"$s.Arguments = '\"{target_vbs}\"'; "
        f"$s.WorkingDirectory = '{Path(target_vbs).parent}'; "
        f"{icon_line}"
        "$s.Description = 'Meleven driver (M11) — Donanım ve Sistem Kontrol Merkezi'; "
        "$s.Save(); "
        "Write-Output $lnk"
    )
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, encoding="utf-8", errors="ignore", creationflags=NO_WINDOW, timeout=6)
        out_path = (r.stdout or "").strip() or str(Path.home() / "Desktop" / "Meleven driver (M11).lnk")
        ok = r.returncode == 0 and os.path.isfile(out_path)
        return {"ok": ok, "path": out_path, "message": "Masaüstüne 'Meleven driver (M11)' kısayolu oluşturuldu!" if ok else (r.stderr or "Kısayol oluşturulamadı.")}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


class LockTimerManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active = False
        self._action = "lock"  # "lock" | "shutdown"
        self._total_sec = 0
        self._end_ts = 0.0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11LockTimer", daemon=True)
        self._thread.start()

    def start(self, seconds: int, action: str = "lock", password: str = "") -> dict[str, Any]:
        sec = max(5, min(86400, int(seconds)))
        act = "shutdown" if str(action or "lock").lower() == "shutdown" else "lock"
        with self._lock:
            if self._active:
                expected = load_app_settings().get("lockPassword") or LOCK_TIMER_CANCEL_PASSWORD
                if password.strip() != expected:
                    return {
                        "ok": False,
                        "requirePassword": True,
                        "error": "Süre aktifken değişiklik yapmak için şifre gerekli!",
                        **self._status_unlocked(),
                    }
            self._active = True
            self._action = act
            self._total_sec = sec
            self._end_ts = time.monotonic() + sec
        return {"ok": True, **self.get_status()}

    def cancel(self, password: str = "", bypass_verified: bool = False) -> dict[str, Any]:
        with self._lock:
            if not self._active:
                return {"ok": True, "message": "Aktif zamanlayıcı yok.", **self._status_unlocked()}
            was_shutdown = self._action == "shutdown"
            expected = load_app_settings().get("lockPassword") or LOCK_TIMER_CANCEL_PASSWORD
            if not bypass_verified and password.strip() != expected:
                return {
                    "ok": False,
                    "requirePassword": True,
                    "error": "Hatalı şifre! Zamanlayıcı çalışmaya devam ediyor.",
                    **self._status_unlocked(),
                }
            self._active = False
            self._total_sec = 0
            self._end_ts = 0.0
            msg = "Şifre doğrulandı — PC kapatma zamanlayıcısı iptal edildi." if was_shutdown else "Şifre doğrulandı — ekran kilidi zamanlayıcısı iptal edildi."
            return {"ok": True, "message": msg, **self._status_unlocked()}

    def _status_unlocked(self) -> dict[str, Any]:
        act_lbl = "PC Kapatma" if self._action == "shutdown" else "Ekran Kilidi"
        if not self._active:
            return {
                "active": False,
                "action": self._action,
                "actionLabel": act_lbl,
                "remainingSeconds": 0,
                "totalSeconds": 0,
                "formatted": "00:00",
            }
        rem = max(0, int(round(self._end_ts - time.monotonic())))
        hrs, r = divmod(rem, 3600)
        mins, secs = divmod(r, 60)
        fmt = f"{hrs:02d}:{mins:02d}:{secs:02d}" if hrs > 0 else f"{mins:02d}:{secs:02d}"
        return {
            "active": True,
            "action": self._action,
            "actionLabel": act_lbl,
            "remainingSeconds": rem,
            "totalSeconds": self._total_sec,
            "formatted": fmt,
        }

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return self._status_unlocked()

    def _loop(self) -> None:
        while not self._stop.is_set():
            trigger_action = ""
            with self._lock:
                if self._active and time.monotonic() >= self._end_ts:
                    self._active = False
                    self._total_sec = 0
                    self._end_ts = 0.0
                    trigger_action = self._action
            if trigger_action == "shutdown":
                try:
                    subprocess.Popen(["shutdown", "/s", "/t", "0", "/f"], creationflags=NO_WINDOW)
                except Exception:
                    pass
            elif trigger_action == "lock":
                try:
                    user32.LockWorkStation()
                except Exception:
                    pass
            time.sleep(0.25)


LOCK_TIMER = LockTimerManager()


# --- LIVE NETWORK THROUGHPUT IN ACCURATE MBPS (HARDWARE ADAPTERS ONLY, NO NDIS FILTER DUPLICATION!) ---
def _format_mbps(mbps: float) -> str:
    if mbps >= 100.0:
        return f"{mbps:.1f} Mbps"
    return f"{mbps:.2f} Mbps"


def _format_bytes_sec(bps: float) -> str:
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.2f} MB/s"
    if bps >= 1024:
        return f"{bps / 1024:.0f} KB/s"
    return f"{int(bps)} B/s"


def _read_total_octets() -> tuple[int, int, str]:
    ptr = ctypes.c_void_p(0)
    if iphlpapi.GetIfTable2(ctypes.byref(ptr)) != 0 or not ptr.value:
        return (0, 0, "")
    try:
        cnt = ctypes.cast(ptr, ctypes.POINTER(wintypes.DWORD)).contents.value
        rows = (MIB_IF_ROW2 * cnt).from_address(ptr.value + 8)
        tot_in = 0
        tot_out = 0
        adapters: list[str] = []
        seen_luids: set[int] = set()
        for row in rows:
            flags = int(row.InterfaceAndOperStatusFlags)
            is_hw = bool(flags & 0x01)       # HardwareInterface bit
            is_filter = bool(flags & 0x02)   # FilterInterface bit (WFP/QoS/Npcap duplicates!)
            if (
                row.OperStatus == 1
                and row.MediaConnectState == 1
                and row.Type in (6, 71)
                and is_hw
                and not is_filter
                and row.InterfaceLuid not in seen_luids
            ):
                seen_luids.add(int(row.InterfaceLuid))
                tot_in += int(row.InOctets)
                tot_out += int(row.OutOctets)
                desc = (row.Description or row.Alias or "").strip()
                if desc:
                    adapters.append(desc)
        return (tot_in, tot_out, adapters[0] if adapters else "")
    finally:
        iphlpapi.FreeMibTable(ptr)


def get_network_speed() -> dict[str, Any]:
    global _prev_net, _last_net_snap
    with _net_lock:
        now = time.perf_counter()
        if _prev_net is not None and (now - _prev_net[0]) < 0.35:
            return dict(_last_net_snap)

        tot_in, tot_out, adapter = _read_total_octets()
        if _prev_net is None:
            _prev_net = (now, tot_in, tot_out)
            _last_net_snap = {
                "downBps": 0.0, "upBps": 0.0,
                "downDisplay": "0.00 Mbps", "upDisplay": "0.00 Mbps",
                "downSub": "0 KB/s", "upSub": "0 KB/s",
                "downMbps": 0.0, "upMbps": 0.0,
                "totalDownGb": round(tot_in / (1024 ** 3), 2),
                "totalUpGb": round(tot_out / (1024 ** 3), 2),
                "adapterName": adapter,
            }
            return dict(_last_net_snap)

        dt = max(0.1, now - _prev_net[0])
        # Handle counter reset safely
        d_in = max(0, tot_in - _prev_net[1])
        d_out = max(0, tot_out - _prev_net[2])
        down_bps = d_in / dt
        up_bps = d_out / dt
        down_mbps = (down_bps * 8.0) / 1_000_000.0
        up_mbps = (up_bps * 8.0) / 1_000_000.0
        _prev_net = (now, tot_in, tot_out)

        _last_net_snap = {
            "downBps": round(down_bps, 1),
            "upBps": round(up_bps, 1),
            "downDisplay": _format_mbps(down_mbps),
            "upDisplay": _format_mbps(up_mbps),
            "downSub": _format_bytes_sec(down_bps),
            "upSub": _format_bytes_sec(up_bps),
            "downMbps": round(down_mbps, 2),
            "upMbps": round(up_mbps, 2),
            "totalDownGb": round(tot_in / (1024 ** 3), 2),
            "totalUpGb": round(tot_out / (1024 ** 3), 2),
            "adapterName": adapter,
        }
        return dict(_last_net_snap)


def get_speedtest_status() -> dict[str, Any]:
    with _speedtest_lock:
        return dict(_speedtest_state)


def _run_speedtest_worker() -> None:
    ping_ms: float | None = None
    down_mbps: float | None = None
    up_mbps: float | None = None
    err = ""
    try:
        # 1. Ping measurement (TCP handshake latency)
        pings: list[float] = []
        for host in ("1.1.1.1", "8.8.8.8"):
            for _ in range(2):
                try:
                    t0 = time.perf_counter()
                    s = socket.create_connection((host, 443), timeout=2.0)
                    pings.append((time.perf_counter() - t0) * 1000.0)
                    s.close()
                except Exception:
                    pass
            if pings:
                break
        if pings:
            ping_ms = round(min(pings), 1)

        # 2. Download test (Cloudflare edge 12 MB stream, capped at 5.5s)
        req = urllib.request.Request(
            "https://speed.cloudflare.com/__down?bytes=12000000",
            headers={"User-Agent": "M11.driver/2.2"},
        )
        t0 = time.perf_counter()
        total_bytes = 0
        with urllib.request.urlopen(req, timeout=7.0) as resp:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if (time.perf_counter() - t0) >= 5.5:
                    break
        elapsed = max(0.05, time.perf_counter() - t0)
        if total_bytes > 0:
            down_mbps = round((total_bytes * 8.0) / (elapsed * 1_000_000.0), 2)

        # 3. Upload test (Cloudflare edge 3 MB POST)
        payload = b"0" * (3 * 1024 * 1024)
        up_req = urllib.request.Request(
            "https://speed.cloudflare.com/__up",
            data=payload,
            method="POST",
            headers={"User-Agent": "M11.driver/2.2", "Content-Type": "application/octet-stream"},
        )
        t1 = time.perf_counter()
        with urllib.request.urlopen(up_req, timeout=8.0) as resp:
            resp.read(64)
        up_elapsed = max(0.05, time.perf_counter() - t1)
        up_mbps = round((len(payload) * 8.0) / (up_elapsed * 1_000_000.0), 2)
    except Exception as exc:
        err = f"Hız testi tamamlanamadı: {exc}"

    with _speedtest_lock:
        _speedtest_state["running"] = False
        if ping_ms is not None:
            _speedtest_state["pingMs"] = ping_ms
        if down_mbps is not None:
            _speedtest_state["downloadMbps"] = down_mbps
        if up_mbps is not None:
            _speedtest_state["uploadMbps"] = up_mbps
        _speedtest_state["testedAt"] = datetime.datetime.now().strftime("%H:%M:%S")
        _speedtest_state["error"] = err if down_mbps is None else ""


def start_speedtest() -> dict[str, Any]:
    with _speedtest_lock:
        if not _speedtest_state["running"]:
            _speedtest_state["running"] = True
            _speedtest_state["error"] = ""
            threading.Thread(target=_run_speedtest_worker, name="M11SpeedTest", daemon=True).start()
        return dict(_speedtest_state)


def _ft_to_int(ft: FILETIME) -> int:
    return (ft.dwHighDateTime << 32) | ft.dwLowDateTime


def get_cpu_percent() -> int:
    global _prev_cpu
    idle, kern, user = FILETIME(), FILETIME(), FILETIME()
    if not kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
        return 0
    idle_i = _ft_to_int(idle)
    total_i = _ft_to_int(kern) + _ft_to_int(user)
    if _prev_cpu is None:
        _prev_cpu = (idle_i, total_i)
        return 0
    d_idle = idle_i - _prev_cpu[0]
    d_total = total_i - _prev_cpu[1]
    _prev_cpu = (idle_i, total_i)
    return max(0, min(100, round((1.0 - d_idle / d_total) * 100))) if d_total > 0 else 0


def get_memory_info() -> dict[str, Any]:
    mem = MEMORYSTATUSEX(dwLength=ctypes.sizeof(MEMORYSTATUSEX))
    if not kernel32.GlobalMemoryStatusEx(ctypes.byref(mem)):
        return {"percent": 0, "usedGb": 0.0, "totalGb": 0.0}
    total_gb = mem.ullTotalPhys / (1024 ** 3)
    used_gb = (mem.ullTotalPhys - mem.ullAvailPhys) / (1024 ** 3)
    return {"percent": int(mem.dwMemoryLoad), "usedGb": round(used_gb, 1), "totalGb": round(total_gb, 1)}


def get_battery_info() -> dict[str, Any]:
    sps = SYSTEM_POWER_STATUS()
    if not kernel32.GetSystemPowerStatus(ctypes.byref(sps)):
        return {"hasBattery": False, "percent": 100, "pluggedIn": True, "saver": False, "remainingText": "Prizde"}

    has_battery = (sps.BatteryFlag & 128) == 0 and sps.BatteryLifePercent <= 100
    plugged = sps.ACLineStatus == 1
    pct = min(100, int(sps.BatteryLifePercent)) if has_battery else 100
    saver = bool(sps.SystemStatusFlag)

    if not has_battery:
        rem_text = "Prizde (Masaüstü)"
    elif plugged:
        rem_text = "Tam Dolu · Prizde" if pct >= 99 else "Prizde · Şarj Oluyor"
    elif sps.BatteryLifeTime != 0xFFFFFFFF and sps.BatteryLifeTime > 0:
        hrs, mins = sps.BatteryLifeTime // 3600, (sps.BatteryLifeTime % 3600) // 60
        rem_text = f"Tahmini {hrs} sa {mins} dk kaldı"
    else:
        rem_text = "Pilde çalışıyor"

    return {"hasBattery": has_battery, "percent": pct, "pluggedIn": plugged, "saver": saver, "remainingText": rem_text}


def get_uptime_text() -> str:
    secs = int(kernel32.GetTickCount64() // 1000)
    days, rem = divmod(secs, 86400)
    hrs, rem = divmod(rem, 3600)
    mins = rem // 60
    return f"{days}g {hrs}s {mins}dk" if days > 0 else f"{hrs}s {mins}dk"


def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.2)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def get_wifi_info(force: bool = False) -> dict[str, Any]:
    global _cached_wifi, _cached_wifi_ts
    now = time.monotonic()
    if not force and _cached_wifi and (now - _cached_wifi_ts) < 5.0:
        return dict(_cached_wifi)

    info: dict[str, Any] = {"connected": False, "ssid": "Bağlı Değil / Kablolu", "signal": 0, "speedMbps": "", "ip": get_local_ip()}
    try:
        out = subprocess.check_output(["netsh", "wlan", "show", "interfaces"], stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=2.5).decode("utf-8", errors="ignore")
        for line in out.splitlines():
            if ":" not in line:
                continue
            k, v = [p.strip() for p in line.split(":", 1)]
            kl = k.lower()
            if kl in ("state", "durum") and any(w in v.lower() for w in ("connected", "bağlı")):
                info["connected"] = True
            elif kl == "ssid" and v:
                info["ssid"] = v
            elif kl in ("signal", "sinyal") and "%" in v:
                m = re.search(r"(\d+)", v)
                if m:
                    info["signal"] = int(m.group(1))
            elif ("receive rate" in kl or "alma hızı" in kl) and v:
                info["speedMbps"] = f"{v} Mbps"
    except Exception:
        pass

    _cached_wifi = info
    _cached_wifi_ts = now
    return dict(info)


def get_nearby_wifi_networks(force: bool = False) -> list[dict[str, Any]]:
    global _cached_networks, _cached_networks_ts
    now = time.monotonic()
    if not force and _cached_networks and (now - _cached_networks_ts) < 12.0:
        return list(_cached_networks)

    nets: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        out = subprocess.check_output(["netsh", "wlan", "show", "networks", "mode=bssid"], stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=3).decode("utf-8", errors="ignore")
        cur_ssid = ""
        for line in out.splitlines():
            if ":" not in line:
                continue
            k, v = [p.strip() for p in line.split(":", 1)]
            kl = k.lower()
            if kl.startswith("ssid"):
                cur_ssid = v.strip()
            elif kl in ("signal", "sinyal") and cur_ssid and cur_ssid not in seen:
                m = re.search(r"(\d+)", v)
                seen.add(cur_ssid)
                nets.append({"ssid": cur_ssid, "signal": int(m.group(1)) if m else 0})
    except Exception:
        pass

    nets.sort(key=lambda x: -x["signal"])
    _cached_networks = nets[:8]
    _cached_networks_ts = now
    return list(_cached_networks)


def disconnect_wifi() -> bool:
    try:
        return subprocess.run(["netsh", "wlan", "disconnect"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=3).returncode == 0
    except Exception:
        return False


def get_power_plans(force: bool = False) -> list[dict[str, Any]]:
    global _cached_plans, _cached_plans_ts
    now = time.monotonic()
    if not force and _cached_plans and (now - _cached_plans_ts) < 8.0:
        return list(_cached_plans)

    plans: list[dict[str, Any]] = []
    try:
        out = subprocess.check_output(["powercfg", "/list"], stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=2.5).decode("utf-8", errors="ignore")
        pat = re.compile(r"([0-9a-fA-F\-]{36})\s+\(([^)]+)\)\s*(\*)?")
        for line in out.splitlines():
            m = pat.search(line)
            if m:
                plans.append({"guid": m.group(1), "name": m.group(2).strip(), "active": bool(m.group(3))})
    except Exception:
        pass

    _cached_plans = plans
    _cached_plans_ts = now
    return list(plans)


def set_power_plan(guid: str) -> list[dict[str, Any]]:
    if re.fullmatch(r"[0-9a-fA-F\-]{36}", guid.strip()):
        try:
            subprocess.run(["powercfg", "/setactive", guid.strip()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=3)
        except Exception:
            pass
    return get_power_plans(force=True)


def get_brightness() -> int | None:
    global _cached_brightness
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", "(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness -ErrorAction Stop | Select-Object -First 1).CurrentBrightness"],
            stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=3,
        ).decode("utf-8", errors="ignore").strip()
        if out.isdigit():
            _cached_brightness = max(0, min(100, int(out)))
            return _cached_brightness
    except Exception:
        pass
    return _cached_brightness


def set_brightness(percent: int) -> dict[str, Any]:
    global _cached_brightness
    val = max(0, min(100, int(percent)))
    ok = False
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods -ErrorAction Stop | Select-Object -First 1) | Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=1; Brightness={val}}} | Out-Null"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=4,
        )
        ok = r.returncode == 0
        if ok:
            _cached_brightness = val
    except Exception:
        pass
    return {"ok": ok, "brightness": _cached_brightness if _cached_brightness is not None else val}


def _send_win_chord(vk_key: int) -> None:
    """Press Win+<key> safely via keybd_event."""
    VK_LWIN = 0x5B
    KEYEVENTF_KEYUP = 0x0002
    user32.keybd_event(VK_LWIN, 0, 0, 0)
    user32.keybd_event(vk_key, 0, 0, 0)
    time.sleep(0.04)
    user32.keybd_event(vk_key, 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_LWIN, 0, KEYEVENTF_KEYUP, 0)


def _toggle_bluetooth_radio() -> tuple[bool, str]:
    """Toggle Windows Bluetooth radio directly via WinRT Windows.Devices.Radios."""
    ps = (
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
        "$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
        "$null = [Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime]; "
        "$null = [Windows.Devices.Radios.RadioState,Windows.System.Devices,ContentType=WindowsRuntime]; "
        "$radios = $asTask.MakeGenericMethod([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]]).Invoke($null, @([Windows.Devices.Radios.Radio]::GetRadiosAsync())).GetAwaiter().GetResult(); "
        "$bt = $radios | Where-Object { $_.Kind -eq 'Bluetooth' } | Select-Object -First 1; "
        "if ($null -eq $bt) { Write-Output 'NONE'; exit 1 }; "
        "$next = if ($bt.State -eq 'On') { [Windows.Devices.Radios.RadioState]::Off } else { [Windows.Devices.Radios.RadioState]::On }; "
        "$null = $asTask.MakeGenericMethod([Windows.Devices.Radios.RadioAccessStatus]).Invoke($null, @($bt.SetStateAsync($next))).GetAwaiter().GetResult(); "
        "Write-Output $next"
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps],
            stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=6,
        ).decode("utf-8", errors="ignore").strip()
        if out in ("On", "Off"):
            return (True, "Bluetooth açıldı." if out == "On" else "Bluetooth kapatıldı.")
    except Exception:
        pass
    _send_win_chord(0x41)  # Fallback: Win+A Quick Settings
    return (True, "Windows Hızlı Bluetooth menüsü açıldı.")


SETTINGS_TARGETS: dict[str, str] = {
    "wifi": "ms-settings:network-wifi",
    "bluetooth": "ms-settings:bluetooth",
    "airplane": "ms-settings:network-airplanemode",
    "nightlight": "ms-settings:nightlight",
    "focus": "ms-settings:quiethours",
    "display": "ms-settings:display",
    "volumeMixer": "ms-settings:apps-volume",
    "snip": "ms-settings:easeofaccess-keyboard",
    "taskmgr": "ms-settings:startupapps",
    "power": "ms-settings:powersleep",
    "storage": "ms-settings:storagesense",
    "updates": "ms-settings:windowsupdate",
    "sound": "ms-settings:sound",
    "camera": "ms-settings:privacy-webcam",
    "settings": "ms-settings:",
}


def run_quick_action(action: str, mode: str = "settings") -> dict[str, Any]:
    if action == "lock":
        ok = bool(user32.LockWorkStation())
        return {"ok": ok, "message": "Ekran kilitlendi."}

    # Mode 1: Open Windows Settings page for this tool
    if mode == "settings":
        target = SETTINGS_TARGETS.get(action)
        if not target:
            return {"ok": False, "message": "Ayar sayfası bulunamadı."}
        try:
            os.startfile(target)  # type: ignore[attr-defined]
            return {"ok": True, "message": "Windows ayar sayfası açıldı."}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    # Mode 2: Execute the direct action immediately!
    try:
        if action == "wifi":
            wifi = get_wifi_info(force=True)
            if wifi.get("connected"):
                ok = disconnect_wifi()
                return {"ok": ok, "message": "Wi-Fi bağlantısı kesildi."}
            os.startfile("ms-availablenetworks:")  # type: ignore[attr-defined]
            return {"ok": True, "message": "Wi-Fi ağ listesi açıldı."}

        if action == "bluetooth":
            ok, msg = _toggle_bluetooth_radio()
            return {"ok": ok, "message": msg}

        if action == "airplane":
            _send_win_chord(0x41)  # Win+A Quick Settings panel
            return {"ok": True, "message": "Hızlı Ayarlar paneli açıldı."}

        if action == "nightlight":
            cur = get_brightness()
            next_val = 25 if (cur is None or cur > 40) else 75
            res = set_brightness(next_val)
            return {"ok": res["ok"], "message": f"Gece modu parlaklığı %{res['brightness']} yapıldı."}

        if action == "focus":
            _send_win_chord(0x4E)  # Win+N Notification / Focus panel
            return {"ok": True, "message": "Bildirim ve Odak paneli açıldı."}

        if action == "display":
            os.startfile("DisplaySwitch.exe")  # type: ignore[attr-defined]
            return {"ok": True, "message": "Ekran yansıtma menüsü açıldı."}

        if action == "volumeMixer":
            cur = get_audio_device_state("")
            new_mute = not bool(cur.get("muted", False))
            set_audio_device_state("", {"muted": new_mute})
            return {"ok": True, "message": "Sistem sesi susturuldu." if new_mute else "Sistem sesi açıldı."}

        if action == "snip":
            os.startfile("ms-screenclip:")  # type: ignore[attr-defined]
            return {"ok": True, "message": "Ekran alıntısı başlatıldı."}

        if action == "taskmgr":
            os.startfile("taskmgr.exe")  # type: ignore[attr-defined]
            return {"ok": True, "message": "Görev Yöneticisi açıldı."}

        if action == "power":
            ok = bool(user32.LockWorkStation())
            return {"ok": ok, "message": "Ekran kilitlendi."}

        if action == "storage":
            os.startfile("cleanmgr.exe")  # type: ignore[attr-defined]
            return {"ok": True, "message": "Disk Temizleyici başlatıldı."}

        if action == "updates":
            os.startfile("ms-settings:windowsupdate-action")  # type: ignore[attr-defined]
            return {"ok": True, "message": "Windows güncelleme taraması başlatıldı."}

        # Fallback
        target = SETTINGS_TARGETS.get(action)
        if target:
            os.startfile(target)  # type: ignore[attr-defined]
            return {"ok": True, "message": "İşlem başlatıldı."}
        return {"ok": False, "message": "Bilinmeyen işlem."}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


def run_power_action(action: str, delay_sec: int = 3) -> dict[str, Any]:
    """Execute Windows power commands (shutdown, restart, sleep, lock, abort) cleanly."""
    act = (action or "").strip().lower()
    sec = max(0, min(86400, int(delay_sec or 0)))
    try:
        if act == "shutdown":
            t = max(2, sec) if sec <= 5 else sec
            subprocess.Popen(["shutdown", "/s", "/t", str(t)], creationflags=NO_WINDOW)
            msg = f"PC {t} saniye içinde kapatılıyor..." if t < 60 else f"PC {t // 60} dakika sonra kapanacak şekilde ayarlandı!"
            return {"ok": True, "action": act, "delaySec": t, "message": msg}

        if act == "restart":
            t = max(2, sec) if sec <= 5 else sec
            subprocess.Popen(["shutdown", "/r", "/t", str(t)], creationflags=NO_WINDOW)
            return {"ok": True, "action": act, "delaySec": t, "message": f"PC {t} saniye içinde yeniden başlatılıyor..."}

        if act == "sleep":
            def _do_sleep() -> None:
                time.sleep(0.9)
                try:
                    ctypes.windll.powrprof.SetSuspendState(False, False, False)
                except Exception:
                    subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], creationflags=NO_WINDOW)
            threading.Thread(target=_do_sleep, daemon=True).start()
            return {"ok": True, "action": act, "message": "PC uyku moduna alınıyor..."}

        if act == "lock":
            ctypes.windll.user32.LockWorkStation()
            return {"ok": True, "action": act, "message": "PC ekranı kilitlendi."}

        if act == "abort":
            r = subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=NO_WINDOW)
            if r.returncode == 0:
                return {"ok": True, "action": act, "message": "Zamanlanmış PC kapatma iptal edildi ✓"}
            return {"ok": True, "action": act, "message": "Aktif bir kapatma sayacı bulunamadı."}

        return {"ok": False, "message": "Bilinmeyen güç komutu."}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


def find_opera_executable() -> str | None:
    """Locate Opera GX or Opera browser on Windows so all external links open in Opera, not Edge."""
    local_app = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        os.path.join(local_app, "Programs", "Opera GX", "opera.exe"),
        os.path.join(local_app, "Programs", "Opera", "opera.exe"),
        r"C:\Program Files\Opera GX\opera.exe",
        r"C:\Program Files\Opera\opera.exe",
        r"C:\Program Files (x86)\Opera\opera.exe",
    ]
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def open_url_in_opera(url: str) -> dict[str, Any]:
    clean = (url or "").strip()
    if not clean.startswith(("http://", "https://")):
        return {"ok": False, "message": "Geçersiz URL."}
    pref = load_app_settings().get("browser", "opera")
    opera = find_opera_executable() if pref == "opera" else None
    try:
        if opera:
            subprocess.Popen([opera, clean], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "browser": "Opera GX" if "gx" in opera.lower() else "Opera", "url": clean}
        os.startfile(clean)  # type: ignore[attr-defined]
        return {"ok": True, "browser": "Default", "url": clean}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}


def get_system_tray_snapshot(include_slow: bool = False) -> dict[str, Any]:
    now_dt = datetime.datetime.now()
    snap: dict[str, Any] = {
        "time": now_dt.strftime("%H:%M:%S"),
        "timeShort": now_dt.strftime("%H:%M"),
        "date": now_dt.strftime("%d.%m.%Y"),
        "battery": get_battery_info(),
        "cpu": get_cpu_percent(),
        "memory": get_memory_info(),
        "uptime": get_uptime_text(),
        "netSpeed": get_network_speed(),
        "lockTimer": LOCK_TIMER.get_status(),
        "wifi": get_wifi_info(force=include_slow),
        "wifiNetworks": get_nearby_wifi_networks(force=include_slow),
        "bluetoothDevices": scan_bluetooth_devices(),
        "powerPlans": get_power_plans(force=include_slow),
        "brightness": _cached_brightness,
    }
    if include_slow or _cached_brightness is None:
        snap["brightness"] = get_brightness()
    return snap
