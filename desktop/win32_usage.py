"""Real-time Windows Application Screen Time / Usage Tracker (100% native ctypes).
Polls GetForegroundWindow() every 1 second, resolves the owning process name,
skips extended idle periods (> 5 min via GetLastInputInfo), and persists daily
usage statistics in %AppData%/M11.driver/app_usage.json.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import datetime
import json
import os
from pathlib import Path
import threading
import time
from typing import Any

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
user32.GetLastInputInfo.restype = wintypes.BOOL

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.GetTickCount.argtypes = []
kernel32.GetTickCount.restype = wintypes.DWORD

FRIENDLY_APPS: dict[str, str] = {
    "msedge.exe": "Microsoft Edge",
    "chrome.exe": "Google Chrome",
    "firefox.exe": "Mozilla Firefox",
    "opera.exe": "Opera",
    "brave.exe": "Brave Tarayıcı",
    "spotify.exe": "Spotify",
    "discord.exe": "Discord",
    "code.exe": "Visual Studio Code",
    "explorer.exe": "Windows Gezgini",
    "steam.exe": "Steam",
    "steamwebhelper.exe": "Steam",
    "epicgameslauncher.exe": "Epic Games",
    "valorant-win64-shipping.exe": "VALORANT",
    "riotclientux.exe": "Riot Client",
    "cs2.exe": "Counter-Strike 2",
    "league of legends.exe": "League of Legends",
    "leagueclientux.exe": "League of Legends",
    "gta5.exe": "GTA V",
    "javaw.exe": "Minecraft / Java",
    "minecraft.windows.exe": "Minecraft",
    "robloxplayerbeta.exe": "Roblox",
    "obs64.exe": "OBS Studio",
    "whatsapp.exe": "WhatsApp",
    "telegram.exe": "Telegram",
    "vlc.exe": "VLC Media Player",
    "notepad.exe": "Not Defteri",
    "taskmgr.exe": "Görev Yöneticisi",
    "windowsterminal.exe": "Windows Terminal",
    "powershell.exe": "PowerShell",
    "cmd.exe": "Komut İstemi",
    "winword.exe": "Microsoft Word",
    "excel.exe": "Microsoft Excel",
    "powerpnt.exe": "Microsoft PowerPoint",
    "photoshop.exe": "Adobe Photoshop",
    "premiere pro.exe": "Adobe Premiere Pro",
    "applicationframehost.exe": "Windows Uygulaması",
    "systemsettings.exe": "Windows Ayarları",
}

IGNORED_EXES = {
    "lockapp.exe", "searchhost.exe", "shellexperiencehost.exe",
    "startmenuexperiencehost.exe", "textinputhost.exe", "idle", "",
}


def _storage_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "app_usage.json"
    except Exception:
        fallback = Path(__file__).parent / ".data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback / "app_usage.json"


def _format_duration(seconds: int) -> str:
    sec = max(0, int(seconds))
    hrs, rem = divmod(sec, 3600)
    mins, s = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs} sa {mins} dk"
    if mins > 0:
        return f"{mins} dk {s} sn"
    return f"{s} sn"


def _get_idle_seconds() -> float:
    lii = LASTINPUTINFO(cbSize=ctypes.sizeof(LASTINPUTINFO), dwTime=0)
    if not user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    now_tick = kernel32.GetTickCount()
    diff = (now_tick - lii.dwTime) & 0xFFFFFFFF
    return diff / 1000.0


def _get_foreground_app() -> tuple[str, str, str] | None:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return None

    title_buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, title_buf, 256)
    title = title_buf.value.strip()

    hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not hproc:
        return None
    try:
        size = wintypes.DWORD(512)
        path_buf = ctypes.create_unicode_buffer(512)
        if not kernel32.QueryFullProcessImageNameW(hproc, 0, path_buf, ctypes.byref(size)):
            return None
        exe_name = Path(path_buf.value).name
    finally:
        kernel32.CloseHandle(hproc)

    low = exe_name.lower()
    if low in IGNORED_EXES:
        return None

    # Recognize Meleven driver (M11) window separately from regular Edge browsing!
    if low == "msedge.exe" and ("m11.driver" in title.lower() or "meleven driver" in title.lower()):
        return ("m11.driver", "Meleven driver (M11)", title)

    friendly = FRIENDLY_APPS.get(low)
    if not friendly:
        stem = Path(exe_name).stem.replace("_", " ").replace("-", " ").strip()
        friendly = stem[:1].upper() + stem[1:] if stem else exe_name
    return (low, friendly, title)


class AppUsageTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._path = _storage_path()
        self._data: dict[str, dict[str, dict[str, Any]]] = self._load()
        self._current_app: dict[str, Any] = {"key": "", "name": "Bekleniyor...", "title": "", "idle": False}
        self._dirty = False
        self._last_save = time.monotonic()
        self._thread = threading.Thread(target=self._loop, name="M11AppUsage", daemon=True)

    def start(self) -> None:
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._save()

    def _today_key(self) -> str:
        return datetime.date.today().isoformat()

    def _load(self) -> dict[str, dict[str, dict[str, Any]]]:
        try:
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return raw
        except Exception:
            pass
        return {}

    def _save(self) -> None:
        with self._lock:
            snapshot = json.dumps(self._data, ensure_ascii=False, indent=2)
            self._dirty = False
            self._last_save = time.monotonic()
        try:
            self._path.write_text(snapshot, encoding="utf-8")
        except Exception:
            pass

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                idle_sec = _get_idle_seconds()
                app = _get_foreground_app()
                if idle_sec > 300.0:
                    with self._lock:
                        self._current_app = {"key": "", "name": "Boşta (AFK)", "title": "", "idle": True}
                elif app:
                    key, name, title = app
                    day = self._today_key()
                    with self._lock:
                        day_map = self._data.setdefault(day, {})
                        entry = day_map.get(key)
                        if not entry:
                            entry = {"name": name, "seconds": 0, "lastTitle": title, "lastSeen": ""}
                            day_map[key] = entry
                        entry["seconds"] = int(entry.get("seconds", 0)) + 1
                        entry["name"] = name
                        if title:
                            entry["lastTitle"] = title[:90]
                        entry["lastSeen"] = datetime.datetime.now().strftime("%H:%M:%S")
                        self._current_app = {"key": key, "name": name, "title": title[:80], "idle": False}
                        self._dirty = True
                if self._dirty and (time.monotonic() - self._last_save) >= 15.0:
                    self._save()
            except Exception:
                pass
            time.sleep(1.0)

    def reset_today(self) -> dict[str, Any]:
        with self._lock:
            self._data[self._today_key()] = {}
            self._dirty = True
        self._save()
        return self.get_snapshot()

    def get_snapshot(self, period: str = "day") -> dict[str, Any]:
        period = (period or "day").lower()
        if period not in ("day", "week", "month"):
            period = "day"
        today = datetime.date.today()
        day_str = today.isoformat()
        span_days = 1 if period == "day" else (7 if period == "week" else 30)
        valid_dates = {(today - datetime.timedelta(days=i)).isoformat() for i in range(span_days)}
        period_labels = {"day": "Günlük (Bugün)", "week": "Haftalık (Son 7 Gün)", "month": "Aylık (Son 30 Gün)"}

        with self._lock:
            current = dict(self._current_app)
            agg: dict[str, dict[str, Any]] = {}
            all_totals: dict[str, int] = {}
            active_days = 0
            for d_key, dmap in self._data.items():
                if not isinstance(dmap, dict):
                    continue
                if d_key in valid_dates and dmap:
                    active_days += 1
                for k, v in dmap.items():
                    sec = int(v.get("seconds", 0))
                    all_totals[k] = all_totals.get(k, 0) + sec
                    if d_key in valid_dates:
                        cur = agg.get(k)
                        if not cur:
                            agg[k] = {
                                "name": v.get("name", k),
                                "seconds": sec,
                                "lastTitle": v.get("lastTitle", ""),
                                "lastSeen": v.get("lastSeen", ""),
                            }
                        else:
                            cur["seconds"] += sec
                            if d_key == day_str or not cur["lastTitle"]:
                                cur["name"] = v.get("name", cur["name"])
                                if v.get("lastTitle"):
                                    cur["lastTitle"] = v.get("lastTitle", "")
                                if v.get("lastSeen"):
                                    cur["lastSeen"] = v.get("lastSeen", "")

        total_period = sum(int(v.get("seconds", 0)) for v in agg.values())
        items = []
        for k, v in agg.items():
            sec = int(v.get("seconds", 0))
            if sec <= 0:
                continue
            pct = round((sec / total_period) * 100.0, 1) if total_period > 0 else 0.0
            items.append({
                "key": k,
                "name": v.get("name", k),
                "seconds": sec,
                "formatted": _format_duration(sec),
                "totalSeconds": all_totals.get(k, sec),
                "totalFormatted": _format_duration(all_totals.get(k, sec)),
                "percent": pct,
                "lastTitle": v.get("lastTitle", ""),
                "lastSeen": v.get("lastSeen", ""),
                "isActive": k == current.get("key") and not current.get("idle"),
            })
        items.sort(key=lambda x: -x["seconds"])
        return {
            "date": day_str,
            "period": period,
            "periodLabel": period_labels[period],
            "activeDays": max(1, active_days) if items else 0,
            "totalSeconds": total_period,
            "totalFormatted": _format_duration(total_period),
            "appCount": len(items),
            "currentApp": current,
            "apps": items[:30],
        }


USAGE_TRACKER = AppUsageTracker()
