"""Native Windows Running Applications Manager (100% ctypes, zero external packages):
- Lists currently open user applications (visible top-level windows with titles)
- Reads RAM usage (WorkingSetSize in MB) via psapi.dll
- Closes any app cleanly via WM_CLOSE (or terminates gracefully with force=True)
- Protects Meleven driver itself and critical Windows shell processes from accidental closure
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from typing import Any

from win32_usage import FRIENDLY_APPS

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_VM_READ = 0x0010
PROCESS_TERMINATE = 0x0001
WM_CLOSE = 0x0010

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel32.TerminateProcess.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

PROTECTED_EXES = {
    "explorer.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "searchhost.exe", "textinputhost.exe", "lockapp.exe", "dwm.exe",
    "csrss.exe", "winlogon.exe", "applicationframehost.exe", "systemsettings.exe",
}
MY_PID = os.getpid()


def _get_proc_ram_mb(pid: int) -> int:
    hp = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, False, pid)
    if not hp:
        return 0
    try:
        pmc = PROCESS_MEMORY_COUNTERS(cb=ctypes.sizeof(PROCESS_MEMORY_COUNTERS))
        if psapi.GetProcessMemoryInfo(hp, ctypes.byref(pmc), pmc.cb):
            return max(1, round(pmc.WorkingSetSize / (1024 * 1024)))
    finally:
        kernel32.CloseHandle(hp)
    return 0


def list_running_apps() -> list[dict[str, Any]]:
    """Return all currently visible user desktop windows grouped cleanly by PID/app."""
    by_pid: dict[int, dict[str, Any]] = {}

    def _cb(hwnd: int, _lparam: int) -> bool:
        if not user32.IsWindowVisible(hwnd):
            return True
        tbuf = ctypes.create_unicode_buffer(256)
        if user32.GetWindowTextW(hwnd, tbuf, 256) <= 0:
            return True
        title = tbuf.value.strip()
        if not title or title in ("Program Manager", "Settings", "Windows Input Experience"):
            return True
        # Never list Meleven driver's own window so user doesn't accidentally kill it
        if "meleven driver" in title.lower():
            return True

        pid_dw = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid_dw))
        pid = int(pid_dw.value)
        if not pid or pid == MY_PID:
            return True

        hp = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not hp:
            return True
        try:
            sz = wintypes.DWORD(512)
            pbuf = ctypes.create_unicode_buffer(512)
            if not kernel32.QueryFullProcessImageNameW(hp, 0, pbuf, ctypes.byref(sz)):
                return True
            exe = Path(pbuf.value).name
        finally:
            kernel32.CloseHandle(hp)

        low = exe.lower()
        if low in PROTECTED_EXES:
            return True

        friendly = FRIENDLY_APPS.get(low)
        if not friendly:
            stem = Path(exe).stem.replace("_", " ").replace("-", " ").strip()
            friendly = stem[:1].upper() + stem[1:] if stem else exe

        if pid not in by_pid:
            by_pid[pid] = {
                "pid": pid,
                "hwnd": int(hwnd),
                "exe": exe,
                "name": friendly,
                "title": title[:85],
                "ramMb": _get_proc_ram_mb(pid),
            }
        return True

    cb = WNDENUMPROC(_cb)
    user32.EnumWindows(cb, 0)
    apps = list(by_pid.values())
    apps.sort(key=lambda x: (-x["ramMb"], x["name"].lower()))
    return apps


def close_running_app(pid: int, hwnd: int = 0, force: bool = False) -> dict[str, Any]:
    pid_i = int(pid or 0)
    if pid_i <= 4 or pid_i == MY_PID:
        return {"ok": False, "message": "Bu sistem işlemi kapatılamaz."}

    if not force and hwnd:
        ok = bool(user32.PostMessageW(int(hwnd), WM_CLOSE, 0, 0))
        if ok:
            return {"ok": True, "message": "Uygulamaya kapatma komutu gönderildi."}

    # Force close or fallback via TerminateProcess
    hp = kernel32.OpenProcess(PROCESS_TERMINATE, False, pid_i)
    if not hp:
        return {"ok": False, "message": "Uygulama kapatılamadı (yetki veya işlem zaten kapandı)."}
    try:
        ok = bool(kernel32.TerminateProcess(hp, 0))
        return {"ok": ok, "message": "Uygulama kapatıldı." if ok else "Uygulama sonlandırılamadı."}
    finally:
        kernel32.CloseHandle(hp)


# --- FULL LAPTOP APPS SCANNER & LAUNCHER (UWP / STORE + WIN32 + START MENU + ALIASES!) ---
_apps_cache: list[dict[str, str]] = []
_apps_cache_ts: float = 0.0

_SKIP_SHORTCUT_WORDS = (
    "uninstall", "kaldır", "kaldir", "readme", "help", "yardım", "documentation",
    "license", "lisans", "release notes", "manual", "website", "bug report",
    "meleven driver", "updater", "güncelleyici",
)

# Smart Turkish/English semantic aliases so Google-like search finds apps even with descriptive words or typos!
_APP_ALIASES: dict[str, str] = {
    "spotify": "müzik sarki şarkı dinle spoty spoti audio",
    "opera": "tarayıcı tarayici internet web google browser gx",
    "edge": "tarayıcı tarayici internet web microsoft browser",
    "chrome": "tarayıcı tarayici internet web google browser",
    "whatsapp": "mesaj wp vatsap watsap sohbet chat arama",
    "discord": "dc sesli sohbet oyun chat konusma konuşma",
    "telegram": "mesaj tg sohbet chat",
    "steam": "oyun stim magaza mağaza cs2 gta games",
    "riot": "oyun games valorant league lol istemci client fps",
    "valorant": "oyun valo vlr riot games fps",
    "league": "oyun lol moba riot games",
    "epic": "oyun fortnite rocket",
    "minecraft": "oyun mc blok",
    "roblox": "oyun rblx",
    "xbox": "oyun gamepass",
    "hesap makinesi": "calc calculator matematik toplama hesapla",
    "calculator": "hesap makinesi matematik hesapla",
    "not defteri": "notepad yazi yazı metin notlar txt",
    "notepad": "not defteri yazi yazı metin",
    "görev yöneticisi": "taskmgr performans cpu ram kapat",
    "dosya gezgini": "explorer klasor klasör dosyalar bilgisayarim",
    "ayarlar": "settings sistem kontrol wifi bluetooth",
    "kamera": "camera webcam fotograf fotoğraf video",
    "fotoğraflar": "photos resim galeri goruntu görüntü",
    "paint": "çizim cizim resim boya",
    "ekran alıntısı": "snip screenshot ss ekran goruntusu görüntüsü",
    "monster": "fan kontrol merkezi rgb laptop oyun cc",
    "vlc": "video film medya oynatici oynatıcı",
    "obs": "yayin yayın kayit kayıt ekran video",
    "word": "belge dokuman doküman yazi yazı office",
    "excel": "tablo hesap office",
    "powerpoint": "sunum slayt office",
    "visual studio": "kod code yazilim yazılım programlama",
    "terminal": "komut cmd powershell konsol",
    "microsoft store": "magaza mağaza uygulama indir market",
    "saat": "clock alarm kronometre zamanlayici zamanlayıcı",
    "posta": "mail eposta gmail outlook",
}

_BUILTIN_APPS: list[dict[str, str]] = [
    {"name": "Opera GX", "target": os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Opera GX", "opera.exe"), "category": "Tarayıcı"},
    {"name": "Spotify", "target": os.path.join(os.environ.get("APPDATA", ""), "Spotify", "Spotify.exe"), "category": "Müzik"},
    {"name": "Hesap Makinesi", "target": "calc.exe", "category": "Araç"},
    {"name": "Not Defteri", "target": "notepad.exe", "category": "Araç"},
    {"name": "Görev Yöneticisi", "target": "taskmgr.exe", "category": "Sistem"},
    {"name": "Dosya Gezgini", "target": "explorer.exe", "category": "Sistem"},
    {"name": "Windows Ayarları", "target": "ms-settings:", "category": "Sistem"},
    {"name": "Denetim Masası", "target": "control.exe", "category": "Sistem"},
    {"name": "Monster Control Center", "target": r"C:\Program Files\OEM\Control Center\ControlCenter.exe", "category": "Monster"},
]


def _build_tags(name: str) -> str:
    low = name.lower()
    tags: list[str] = []
    for k, v in _APP_ALIASES.items():
        if k in low:
            tags.append(v)
    return " ".join(tags)


def _scan_start_apps_uwp() -> list[dict[str, str]]:
    """Use Windows Get-StartApps to discover EVERY installed Win32 + Microsoft Store / UWP app on the laptop!"""
    import json as _json
    import subprocess as _sp
    ps = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"
    try:
        out = _sp.check_output(
            ["powershell", "-NoProfile", "-Command", ps],
            stderr=_sp.DEVNULL,
            creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0x08000000),
            timeout=5.0,
        ).decode("utf-8", errors="ignore").strip()
        if not out:
            return []
        raw = _json.loads(out)
        if isinstance(raw, dict):
            raw = [raw]
        res: list[dict[str, str]] = []
        for item in raw:
            name = str(item.get("Name") or "").strip()
            app_id = str(item.get("AppID") or "").strip()
            low = name.lower()
            if not name or not app_id or any(w in low for w in _SKIP_SHORTCUT_WORDS):
                continue
            res.append({
                "name": name,
                "target": f"uwp:{app_id}",
                "category": "Uygulama",
                "tags": _build_tags(name),
            })
        return res
    except Exception:
        return []


def _scan_installed_apps(force: bool = False) -> list[dict[str, str]]:
    global _apps_cache, _apps_cache_ts
    import time as _t
    now = _t.monotonic()
    if not force and _apps_cache and (now - _apps_cache_ts) < 120.0:
        return list(_apps_cache)

    found: dict[str, dict[str, str]] = {}
    for b in _BUILTIN_APPS:
        tgt = b["target"]
        if tgt.endswith(".exe") and "\\" in tgt and not os.path.isfile(tgt):
            continue
        found[b["name"].lower()] = {**b, "tags": _build_tags(b["name"])}

    # 1. Every single app in Windows shell:AppsFolder (Store/UWP + Win32!)
    for u in _scan_start_apps_uwp():
        key = u["name"].lower()
        if key not in found:
            found[key] = u

    # 2. Start Menu & Desktop .lnk shortcuts
    roots = [
        Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path.home() / "Desktop",
    ]
    for root in roots:
        if not root.exists():
            continue
        try:
            for p in root.rglob("*.lnk"):
                stem = p.stem.strip()
                low = stem.lower()
                if not stem or any(w in low for w in _SKIP_SHORTCUT_WORDS):
                    continue
                if low not in found:
                    found[low] = {"name": stem, "target": str(p), "category": "Uygulama", "tags": _build_tags(stem)}
        except Exception:
            pass

    items = sorted(found.values(), key=lambda x: x["name"].lower())
    _apps_cache = items
    _apps_cache_ts = now
    return list(items)


def list_launchable_apps(query: str = "", limit: int = 300) -> list[dict[str, str]]:
    items = _scan_installed_apps(force=False)
    q = (query or "").strip().lower()
    if q:
        starts = [a for a in items if a["name"].lower().startswith(q)]
        contains = [a for a in items if (q in a["name"].lower() or q in a.get("tags", "")) and not a["name"].lower().startswith(q)]
        items = starts + contains
    return items[:limit]


def launch_app(target: str) -> dict[str, Any]:
    import subprocess as _sp
    clean = (target or "").strip()
    if not clean:
        return {"ok": False, "message": "Uygulama hedefi boş."}
    allowed = {a["target"].lower(): a["name"] for a in _scan_installed_apps(force=False)}
    if clean.lower() not in allowed:
        return {"ok": False, "message": "Seçilen uygulama bulunamadı."}
    app_name = allowed[clean.lower()]
    try:
        if clean.startswith("uwp:"):
            app_id = clean[4:]
            _sp.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"], stdout=_sp.DEVNULL, stderr=_sp.DEVNULL)
        else:
            os.startfile(clean)  # type: ignore[attr-defined]
        return {"ok": True, "message": f"{app_name} başlatıldı!"}
    except Exception as exc:
        return {"ok": False, "message": f"Başlatılamadı: {exc}"}
