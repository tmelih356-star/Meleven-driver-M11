"""Smart Device & Driver Manager for Meleven Driver (M11):
- Auto-detects driver category (keyboard, mouse, audio, camera, gamepad, display, touchpad, other),
  brand, friendly display name, and matching currently connected hardware device!
- Reads Windows PE FileVersionInfo (ProductName / FileDescription / CompanyName) natively via version.dll.
- Provides a native Windows File Browse dialog and 1-click Auto-Discovery of installed driver apps on this PC.
- Persists cleanly in %AppData%\\M11.driver\\custom_drivers.json.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time
from typing import Any
import webbrowser

from win32_devices import scan_connected_devices

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

CATEGORY_TR = {
    "keyboard": "⌨️ Klavye",
    "mouse": "🖱️ Fare",
    "audio": "🎧 Ses & Kulaklık",
    "camera": "📷 Kamera",
    "gamepad": "🎮 Oyun Kolu",
    "display": "🖥️ Ekran & GPU",
    "touchpad": "👆 Touchpad",
    "other": "🔌 Diğer Donanım",
}

# Rich brand + product + keyword classification rules (ordered by specificity!)
_RULES: list[tuple[str, str, tuple[str, ...]]] = [
    # Keyboards
    ("keyboard", "Blic / SinoWealth", ("blic", "t60", "sinowealth", "gaming keyboard", "gk61", "sk61", "rk61", "royal kludge")),
    ("keyboard", "Wooting", ("wooting", "wootility")),
    ("keyboard", "Keychron / QMK", ("keychron", "qmk", "via", "vial")),
    ("keyboard", "Redragon", ("redragon", "k552", "k617", "fizz")),
    ("keyboard", "Akko / Epomaker", ("akko", "epomaker", "monsgeek", "ducky", "anne pro", "aula", "ajazz")),
    ("keyboard", "Klavye Sürücüsü", ("keyboard", "klavye", "keypad", "keycap", "blackwidow", "huntsman", "apex pro", "alloy", "k70", "k95")),
    # Mice
    ("mouse", "Sharkoon", ("sharkoon", "light2", "skiller")),
    ("mouse", "Logitech", ("lghub", "g hub", "logitech g", "logioptions", "logi options", "setpoint", "superlight", "g502", "g305", "g pro")),
    ("mouse", "Razer", ("synapse", "razer", "viper", "deathadder", "basilisk", "cobra")),
    ("mouse", "Pulsar / Lamzu / VXE", ("pulsar", "lamzu", "vxe", "vgn", "atk", "attack shark", "glorious", "finalmouse", "endgame", "zowie", "wlmouse", "darmoshark", "zaopin")),
    ("mouse", "SteelSeries", ("steelseries", "rival", "aerox", "sensei")),
    ("mouse", "Corsair", ("icue", "corsair", "scimitar", "dark core", "harpoon")),
    ("mouse", "Rampage / Gamepower", ("rampage", "gamepower", "everest", "inca", "james donkey", "rush", "bloody")),
    ("mouse", "Fare Sürücüsü", ("mouse", "fare", "dpi", "pointer", "trackball", "x-mouse", "rawaccel")),
    # Audio / Headsets / Mics
    ("audio", "Realtek Audio", ("realtek", "ravcpl", "rtkaud", "hd audio", "hdaudio")),
    ("audio", "Sound Blaster / Creative", ("sound blaster", "creative", "sbcommand", "soundblaster")),
    ("audio", "HyperX", ("ngenuity", "hyperx", "cloud ii", "cloud iii", "quadcast", "solocast")),
    ("audio", "Audio / EQ Suite", ("sonar", "dolby", "dts", "nahimic", "voicemeeter", "equalizer", "fx sound", "fxsound", "steelseries sonar", "focusrite", "fifine", "qcy", "jbl", "epos", "sennheiser", "astro", "ghub audio", "thx", "blue yeti")),
    ("audio", "Ses Sürücüsü", ("audio", "sound", "ses", "headset", "headphone", "kulaklık", "kulaklik", "mikrofon", "mic", "speaker", "hoparlör", "dac", "amp", "earbuds")),
    # Cameras
    ("camera", "Kamera Yazılımı", ("webcam", "camera", "kamera", "droidcam", "iriun", "elgato", "obs", "nvidia broadcast", "logi tune", "logitech capture", "manycam", "ivcam", "camo", "chicony")),
    # Gamepads / Controllers
    ("gamepad", "Oyun Kolu Sürücüsü", ("ds4windows", "dualsense", "xbox", "8bitdo", "flydigi", "gamepad", "controller", "joystick", "oyun kolu", "x360ce", "rewasd", "vjoy", "scuf", "gamesir")),
    # Display / GPU
    ("display", "NVIDIA / GPU", ("nvidia", "geforce", "nvapp", "nvcpl", "amd", "adrenalin", "radeon", "intel graphics", "igcc", "msi afterburner", "afterburner", "rivatuner", "twinkle tray", "f.lux", "monitor", "ekran", "display", "g-sync", "freesync")),
    # Touchpad
    ("touchpad", "Touchpad Sürücüsü", ("touchpad", "synaptics", "elan", "dokunmatik", "precision touchpad")),
]

# Known installed driver / peripheral suites for 1-click auto-discovery on any Windows PC
_KNOWN_INSTALL_PATTERNS: list[tuple[str, str, str, list[str]]] = [
    ("Monster Control Center", "display", "Monster", [
        r"C:\Program Files\OEM\Control Center\GamingCenter\ControlCenterU.exe",
    ]),
    ("NVIDIA App / Control Panel", "display", "NVIDIA", [
        r"C:\Program Files\NVIDIA Corporation\NVIDIA App\CEF\NVIDIA App.exe",
        r"C:\Program Files\NVIDIA Corporation\Control Panel Client\nvcplui.exe",
    ]),
    ("Logitech G HUB", "mouse", "Logitech", [
        r"C:\Program Files\LGHUB\lghub.exe",
        r"C:\Program Files\LGHUB\system_tray\lghub_system_tray.exe",
    ]),
    ("Razer Synapse", "mouse", "Razer", [
        r"C:\Program Files (x86)\Razer\Synapse3\WPFUI\Framework\Razer Synapse 3 Host\Razer Synapse 3.exe",
        r"C:\Program Files\Razer\RazerAppEngine\RazerAppEngine.exe",
    ]),
    ("SteelSeries GG", "audio", "SteelSeries", [
        r"C:\Program Files\SteelSeries\GG\SteelSeriesGG.exe",
    ]),
    ("Corsair iCUE", "keyboard", "Corsair", [
        r"C:\Program Files\Corsair\Corsair iCUE5 Software\iCUE.exe",
        r"C:\Program Files\Corsair\CORSAIR iCUE 4 Software\iCUE.exe",
    ]),
    ("HyperX NGENUITY", "audio", "HyperX", [
        r"C:\Program Files\HyperX\NGENUITY\NGENUITY2.exe",
    ]),
    ("MSI Afterburner", "display", "MSI", [
        r"C:\Program Files (x86)\MSI Afterburner\MSIAfterburner.exe",
    ]),
    ("Sound Blaster Command", "audio", "Creative", [
        r"C:\Program Files (x86)\Creative\Sound Blaster Command\Creative.SBCommand.exe",
    ]),
    ("OBS Studio", "camera", "OBS", [
        r"C:\Program Files\obs-studio\bin\64bit\obs64.exe",
    ]),
    ("Voicemeeter", "audio", "VB-Audio", [
        r"C:\Program Files (x86)\VB\Voicemeeter\voicemeeterpro.exe",
        r"C:\Program Files (x86)\VB\Voicemeeter\voicemeeter.exe",
    ]),
    ("DS4Windows", "gamepad", "Ryochan7", [
        r"C:\Program Files\DS4Windows\DS4Windows.exe",
    ]),
    ("Realtek Audio Console", "audio", "Realtek", [
        r"C:\Program Files\Realtek\Audio\HDA\RtkNGUI64.exe",
    ]),
]


def _read_pe_version_info(file_path: str) -> dict[str, str]:
    """Read ProductName, FileDescription & CompanyName from a Windows .exe/.dll via version.dll (<2ms)."""
    out: dict[str, str] = {}
    if not file_path or not os.path.isfile(file_path):
        return out
    try:
        ver = ctypes.WinDLL("version", use_last_error=True)
        ver.GetFileVersionInfoSizeW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
        ver.GetFileVersionInfoSizeW.restype = wintypes.DWORD
        ver.GetFileVersionInfoW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
        ver.GetFileVersionInfoW.restype = wintypes.BOOL
        ver.VerQueryValueW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.UINT)]
        ver.VerQueryValueW.restype = wintypes.BOOL

        dummy = wintypes.DWORD(0)
        size = ver.GetFileVersionInfoSizeW(file_path, ctypes.byref(dummy))
        if not size:
            return out
        buf = ctypes.create_string_buffer(size)
        if not ver.GetFileVersionInfoW(file_path, 0, size, buf):
            return out

        trans_ptr = ctypes.c_void_p(0)
        trans_len = wintypes.UINT(0)
        lang_cp = "040904b0"
        if ver.VerQueryValueW(buf, r"\VarFileInfo\Translation", ctypes.byref(trans_ptr), ctypes.byref(trans_len)) and trans_len.value >= 4:
            arr = ctypes.cast(trans_ptr, ctypes.POINTER(wintypes.WORD))
            lang_cp = f"{arr[0]:04x}{arr[1]:04x}"

        for field in ("ProductName", "FileDescription", "CompanyName"):
            for cp in (lang_cp, "040904b0", "040904e4", "041f04b0"):
                val_ptr = ctypes.c_void_p(0)
                val_len = wintypes.UINT(0)
                sub = rf"\StringFileInfo\{cp}\{field}"
                if ver.VerQueryValueW(buf, sub, ctypes.byref(val_ptr), ctypes.byref(val_len)) and val_len.value > 0:
                    txt = ctypes.wstring_at(val_ptr.value).strip()
                    if txt:
                        out[field] = txt
                        break
    except Exception:
        pass
    return out


def _normalize_cat(raw_cat: str) -> str:
    low = (raw_cat or "").strip().lower()
    if low in ("auto", "otomatik", ""):
        return ""
    if low in ("keyboard", "klavye"):
        return "keyboard"
    if low in ("mouse", "fare"):
        return "mouse"
    if low in ("audio", "kulaklık", "kulaklik", "ses", "mikrofon"):
        return "audio"
    if low in ("camera", "kamera", "webcam"):
        return "camera"
    if low in ("gamepad", "oyun kolu", "controller"):
        return "gamepad"
    if low in ("display", "ekran", "gpu", "monitör", "monitor"):
        return "display"
    if low in ("touchpad", "dokunmatik"):
        return "touchpad"
    return "other"


def detect_driver_metadata(name: str = "", path: str = "", explicit_cat: str = "", match_connected: bool = True) -> dict[str, Any]:
    """Automatically identify category, brand, suggested name & matching connected device!"""
    clean_path = (path or "").strip().strip('"')
    pe_info = _read_pe_version_info(clean_path) if clean_path.lower().endswith((".exe", ".dll")) else {}

    stem = Path(clean_path).stem if clean_path and not clean_path.startswith(("http://", "https://")) else ""
    parent_name = Path(clean_path).parent.name if clean_path and not clean_path.startswith(("http://", "https://")) else ""

    suggested_name = (name or "").strip()
    if not suggested_name:
        suggested_name = pe_info.get("ProductName") or pe_info.get("FileDescription") or stem.replace("_", " ").replace("-", " ").title() or "Yeni Driver"

    haystack = " ".join(
        [
            suggested_name,
            clean_path,
            stem,
            parent_name,
            pe_info.get("ProductName", ""),
            pe_info.get("FileDescription", ""),
            pe_info.get("CompanyName", ""),
        ]
    ).lower()

    # 1) Try matching against ACTUALLY CONNECTED hardware devices first (highest accuracy!)
    conn_devs: list[dict[str, Any]] = []
    matched_dev: dict[str, Any] | None = None
    if match_connected:
        try:
            conn_devs = scan_connected_devices()
            best_score = 0
            for d in conn_devs:
                d_name = str(d.get("name") or "").lower()
                d_mfg = str(d.get("manufacturer") or "").lower()
                d_fw = str(d.get("firmwareName") or "").lower()
                tokens = [t for t in (d_name + " " + d_mfg + " " + d_fw).replace("(", " ").replace(")", " ").replace("/", " ").split() if len(t) >= 3]
                skip_toks = {"usb", "hid", "device", "aygıt", "aygit", "dahili", "laptop", "standart", "generic", "driver", "sürücü", "surucu", "gaming", "audio", "ses", "sistem", "sistemi", "donanım", "donanim", "klavyesi"}
                score = 0
                for tok in set(tokens):
                    if tok in skip_toks:
                        continue
                    if tok in haystack:
                        score += 3 if len(tok) >= 4 else 1
                if score > best_score:
                    best_score = score
                    matched_dev = d
            if best_score < 3:
                matched_dev = None
        except Exception:
            matched_dev = None

    det_cat = ""
    det_brand = pe_info.get("CompanyName", "")

    # 2) Rule-based classification from name / PE metadata / path
    for cat_key, brand_lbl, keywords in _RULES:
        if any(k in haystack for k in keywords):
            det_cat = cat_key
            if not det_brand:
                det_brand = brand_lbl
            break

    # 3) If matched a real connected device, prefer its exact category (unless explicit keyboard/mouse rule matched differently)
    if matched_dev and not det_cat:
        det_cat = _normalize_cat(str(matched_dev.get("category") or ""))
    if matched_dev and not det_brand:
        det_brand = str(matched_dev.get("manufacturer") or "")

    manual_cat = _normalize_cat(explicit_cat)
    final_cat = manual_cat or det_cat or "other"

    # If still no matched device, pick the primary external device of the same category (so controls bind directly!)
    if match_connected and not matched_dev and final_cat in ("keyboard", "mouse", "audio", "camera", "touchpad", "gamepad"):
        try:
            same = [d for d in conn_devs if _normalize_cat(str(d.get("category") or "")) == final_cat]
            ext_first = [d for d in same if not d.get("isInternal")]
            matched_dev = ext_first[0] if ext_first else (same[0] if same else None)
        except Exception:
            pass

    return {
        "ok": True,
        "suggestedName": suggested_name[:80],
        "category": final_cat,
        "categoryLabel": CATEGORY_TR.get(final_cat, "🔌 Diğer Donanım"),
        "brand": (det_brand or "Özel Sürücü")[:50],
        "matchedDevice": {
            "instanceId": matched_dev.get("instanceId", ""),
            "name": matched_dev.get("name", ""),
            "category": _normalize_cat(str(matched_dev.get("category") or "")),
        } if matched_dev else None,
        "peInfo": pe_info,
        "autoDetected": bool(det_cat or matched_dev),
    }


def browse_driver_file_dialog() -> dict[str, Any]:
    """Open native Windows OpenFileDialog for picking a driver .exe/.lnk/.inf and auto-classify it!"""
    ps = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$f = New-Object System.Windows.Forms.OpenFileDialog; "
        "$f.Title = 'Meleven Driver — Sürücü veya Yazılım Seç (.exe / .lnk / .inf)'; "
        "$f.Filter = 'Sürücü / Uygulama (*.exe;*.lnk;*.bat;*.inf;*.msi)|*.exe;*.lnk;*.bat;*.inf;*.msi|Tüm Dosyalar (*.*)|*.*'; "
        "$f.InitialDirectory = 'C:\\Program Files'; "
        "$top = New-Object System.Windows.Forms.Form; $top.TopMost = $true; $top.StartPosition = 'CenterScreen'; "
        "if ($f.ShowDialog($top) -eq 'OK') { Write-Output $f.FileName }; "
        "$top.Dispose()"
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-STA", "-Command", ps],
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
            timeout=90,
        ).decode("utf-8", errors="ignore").strip()
        if not out:
            return {"ok": False, "cancelled": True}
        meta = detect_driver_metadata(name="", path=out)
        return {"ok": True, "path": out, **meta}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def discover_installed_drivers() -> list[dict[str, Any]]:
    """Fast scan of well-known installed peripheral/hardware suites on this PC for 1-click adding."""
    found: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    for title, cat, brand, paths in _KNOWN_INSTALL_PATTERNS:
        for p in paths:
            if os.path.isfile(p) and p.lower() not in seen_paths:
                seen_paths.add(p.lower())
                found.append({
                    "name": title,
                    "category": cat,
                    "categoryLabel": CATEGORY_TR.get(cat, "🔌 Diğer Donanım"),
                    "brand": brand,
                    "driverPath": p,
                })
                break

    # Also scan Start Menu shortcuts for peripheral brands
    brand_hints = ("logitech", "razer", "steelseries", "corsair", "hyperx", "blic", "wooting", "keychron", "redragon", "sharkoon", "rampage", "gamepower", "creative", "sound blaster", "elgato", "realtek", "dolby", "nahimic", "afterburner", "ds4", "voicemeeter", "obs")
    start_dirs = [
        Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
        Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
    ]
    for sd in start_dirs:
        if not sd.is_dir():
            continue
        try:
            for lnk in sd.rglob("*.lnk"):
                low = lnk.stem.lower()
                if any(b in low for b in brand_hints) and "uninstall" not in low and "kaldır" not in low:
                    p_str = str(lnk)
                    if p_str.lower() in seen_paths:
                        continue
                    seen_paths.add(p_str.lower())
                    meta = detect_driver_metadata(name=lnk.stem, path=p_str, match_connected=False)
                    found.append({
                        "name": lnk.stem,
                        "category": meta["category"],
                        "categoryLabel": meta["categoryLabel"],
                        "brand": meta["brand"],
                        "driverPath": p_str,
                    })
                    if len(found) >= 18:
                        break
        except Exception:
            pass
    return found


def _drivers_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "custom_drivers.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "custom_drivers.json"


class CustomDriversManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _drivers_path()
        self._items: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        try:
            if self._path.is_file():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return [x for x in raw if isinstance(x, dict) and x.get("id")]
        except Exception:
            pass
        return []

    def _save_unlocked(self) -> None:
        try:
            self._path.write_text(json.dumps(self._items, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {"ok": True, "drivers": [dict(x) for x in self._items]}

    def add_driver(self, data: dict[str, Any]) -> dict[str, Any]:
        raw_name = str(data.get("name") or "").strip()[:80]
        target = str(data.get("driverPath") or data.get("exePath") or "").strip().strip('"')[:300]
        raw_cat = str(data.get("category") or "auto").strip()
        if not raw_name and not target:
            return {"ok": False, "error": "Cihaz/driver adını yaz veya bir dosya seç."}

        meta = detect_driver_metadata(name=raw_name, path=target, explicit_cat=raw_cat)
        name = raw_name or meta["suggestedName"]
        cat = meta["category"]
        brand = str(data.get("brand") or "").strip()[:50] or meta["brand"]
        notes = str(data.get("notes") or "").strip()[:300]
        matched = meta.get("matchedDevice")

        with self._lock:
            entry = {
                "id": f"drv_{secrets.token_hex(4)}",
                "name": name,
                "category": cat,
                "categoryLabel": CATEGORY_TR.get(cat, "🔌 Diğer Donanım"),
                "brand": brand,
                "driverPath": target,
                "exePath": target,
                "matchedDeviceId": matched["instanceId"] if matched else "",
                "matchedDeviceName": matched["name"] if matched else "",
                "notes": notes,
                "settings": {
                    "dpi": 1600,
                    "pollingHz": 1000,
                    "rgbColor": "#00e664",
                    "rgbBrightness": 4,
                    "rgbMode": "static",
                    "volume": 100,
                    "profile": "Oyun",
                },
                "addedAt": time.strftime("%d.%m.%Y"),
            }
            self._items.insert(0, entry)
            self._save_unlocked()
        return {
            "ok": True,
            "added": dict(entry),
            "detected": meta,
            "message": f"✓ '{name}' otomatik algılandı → {CATEGORY_TR.get(cat, cat)} sekmesine eklendi!",
            **self.get_snapshot(),
        }

    def launch_driver(self, drv_id: str) -> dict[str, Any]:
        with self._lock:
            it = next((x for x in self._items if x.get("id") == drv_id), None)
        if not it:
            return {"ok": False, "error": "Driver kaydı bulunamadı."}
        target = str(it.get("driverPath") or it.get("exePath") or "").strip()
        if not target:
            return {"ok": False, "error": "Bu kayıt için çalıştırılabilir yazılım/driver yolu girilmemiş."}
        try:
            if target.startswith(("http://", "https://")):
                webbrowser.open(target)
                return {"ok": True, "message": f"'{it['name']}' driver sayfası açıldı."}
            p = Path(target)
            if p.exists():
                os.startfile(str(p))
                return {"ok": True, "message": f"▶ '{it['name']}' başlatıldı!"}
            subprocess.Popen(target, shell=True, creationflags=NO_WINDOW)
            return {"ok": True, "message": f"▶ '{it['name']}' komutu çalıştırıldı!"}
        except Exception as e:
            return {"ok": False, "error": f"Başlatılamadı: {e}"}

    def update_settings(self, drv_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            it = next((x for x in self._items if x.get("id") == drv_id), None)
            if not it:
                return {"ok": False, "error": "Driver kaydı bulunamadı."}
            st = dict(it.get("settings") or {})
            for k in ("dpi", "pollingHz", "rgbColor", "rgbBrightness", "rgbMode", "volume", "profile"):
                if k in patch:
                    st[k] = patch[k]
            if "notes" in patch:
                it["notes"] = str(patch["notes"] or "")[:300]
            if "driverPath" in patch or "exePath" in patch:
                dp = str(patch.get("driverPath") or patch.get("exePath") or "").strip().strip('"')[:300]
                it["driverPath"] = dp
                it["exePath"] = dp
            it["settings"] = st
            self._save_unlocked()
        return {"ok": True, "message": f"✓ {it['name']} ayarları kaydedildi!", **self.get_snapshot()}

    def delete_driver(self, drv_id: str) -> dict[str, Any]:
        with self._lock:
            self._items = [x for x in self._items if x.get("id") != drv_id]
            self._save_unlocked()
        return {"ok": True, "message": "Manuel driver silindi.", **self.get_snapshot()}


CUSTOM_DRIVERS = CustomDriversManager()
