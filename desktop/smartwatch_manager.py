"""Smartwatch Bluetooth Connection & Manual Model Manager (#8) for Meleven driver (M11):
- Pre-configured for Samsung Galaxy Watch 6 AND allows any user to manually add/select
  their own smartwatch brand & model (Wear OS, Samsung Watch, Huawei, Xiaomi, Apple Watch, etc.).
- Scans Windows Bluetooth devices (PnP) for live connection status & Bluetooth battery % when paired.
- Provides 1-click Windows Bluetooth pairing launcher (ms-settings:bluetooth) on PC,
  and direct Galaxy Wearable app launcher + Bluetooth pairing controls on Mobile.
- Persists in %AppData%\\M11.driver\\smartwatch.json.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time
from typing import Any

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

_WATCH_KEYWORDS = (
    "watch", "galaxy watch", "band", "mi band", "smart band", "amazfit",
    "garmin", "fitbit", "huawei watch", "redmi watch", "ticwatch", "wear",
)


def _watch_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "smartwatch.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "smartwatch.json"


def _scan_bluetooth_watches(extra_names: list[str]) -> list[dict[str, Any]]:
    ps = (
        "$ErrorActionPreference = 'SilentlyContinue'; "
        "$devs = Get-PnpDevice -Class Bluetooth | Where-Object { $_.FriendlyName }; "
        "$out = @(); "
        "foreach ($d in $devs) { "
        "  $bat = $null; "
        "  $prop = Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName '{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2'; "
        "  if ($prop -and $prop.Data -ne $null) { $bat = [int]$prop.Data }; "
        "  $out += [PSCustomObject]@{ name=$d.FriendlyName; status=$d.Status; present=[bool]$d.Present; id=$d.InstanceId; battery=$bat }; "
        "} "
        "$out | ConvertTo-Json -Compress"
    )
    found: list[dict[str, Any]] = []
    try:
        raw = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps],
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
            timeout=5.0,
        ).decode("utf-8", errors="ignore").strip()
        if not raw:
            return []
        parsed = json.loads(raw)
        rows = parsed if isinstance(parsed, list) else ([parsed] if isinstance(parsed, dict) else [])
        extra_low = [x.lower() for x in extra_names if x and len(x) >= 3]
        seen: set[str] = set()
        for r in rows:
            nm = str(r.get("name") or "").strip()
            low = nm.lower()
            if not nm or low in seen:
                continue
            is_watch = any(k in low for k in _WATCH_KEYWORDS) or any(e in low for e in extra_low)
            if not is_watch:
                continue
            seen.add(low)
            connected = str(r.get("status") or "").upper() == "OK" and bool(r.get("present", True))
            found.append({
                "name": nm,
                "connected": connected,
                "battery": r.get("battery"),
                "instanceId": str(r.get("id") or ""),
            })
    except Exception:
        pass
    return found


class SmartwatchManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _watch_path()
        self._watches: list[dict[str, Any]] = self._load()
        self._bt_devices: list[dict[str, Any]] = []
        self._last_scan_at: str = ""

    def _load(self) -> list[dict[str, Any]]:
        try:
            if self._path.is_file():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list) and raw:
                    return [x for x in raw if isinstance(x, dict) and x.get("id")]
        except Exception:
            pass
        return [{
            "id": "sw_samsung_w6",
            "brand": "Samsung",
            "model": "Galaxy Watch 6",
            "appPackage": "com.samsung.android.app.watchmanager",
            "appName": "Galaxy Wearable",
            "active": True,
        }]

    def _save_unlocked(self) -> None:
        try:
            self._path.write_text(json.dumps(self._watches, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_snapshot(self, scan: bool = False) -> dict[str, Any]:
        with self._lock:
            names = [f"{w.get('brand', '')} {w.get('model', '')}".strip() for w in self._watches]
        if scan or not self._last_scan_at:
            bt = _scan_bluetooth_watches(names)
            with self._lock:
                self._bt_devices = bt
                self._last_scan_at = time.strftime("%H:%M")

        with self._lock:
            watches_out = []
            for w in self._watches:
                row = dict(w)
                full_low = f"{row.get('brand', '')} {row.get('model', '')}".lower()
                mod_low = str(row.get("model") or "").lower()
                match = next((b for b in self._bt_devices if (mod_low and mod_low in b["name"].lower()) or (full_low and full_low in b["name"].lower())), None)
                row["connected"] = bool(match and match.get("connected"))
                row["battery"] = match.get("battery") if match else None
                row["btName"] = match.get("name") if match else ""
                watches_out.append(row)
            return {
                "ok": True,
                "watches": watches_out,
                "bluetoothFound": list(self._bt_devices),
                "lastScanAt": self._last_scan_at or "--",
            }

    def add_watch(self, brand: str, model: str, app_name: str = "") -> dict[str, Any]:
        b = str(brand or "").strip()[:40]
        m = str(model or "").strip()[:60]
        if not m:
            return {"ok": False, "error": "Saat modelini gir (örn: Galaxy Watch 6, Huawei Watch GT 4)."}
        low = f"{b} {m}".lower()
        pkg = "com.samsung.android.app.watchmanager"
        aname = app_name.strip() or "Galaxy Wearable"
        if "huawei" in low:
            pkg, aname = "com.huawei.health", "Huawei Sağlık"
        elif "xiaomi" in low or "redmi" in low or "mi band" in low:
            pkg, aname = "com.mi.health", "Mi Fitness"
        elif "amazfit" in low:
            pkg, aname = "com.huami.watch.hmwatchmanager", "Zepp"
        elif "garmin" in low:
            pkg, aname = "com.garmin.android.apps.connectmobile", "Garmin Connect"
        elif "samsung" not in low and "galaxy" not in low and not app_name:
            pkg, aname = "com.samsung.android.app.watchmanager", "Wearable / Bluetooth"

        with self._lock:
            self._watches.insert(0, {
                "id": f"sw_{secrets.token_hex(4)}",
                "brand": b or "Akıllı Saat",
                "model": m,
                "appPackage": pkg,
                "appName": aname,
                "active": True,
            })
            self._save_unlocked()
        return {"ok": True, "message": f"⌚ {b} {m} eklendi!", **self.get_snapshot(scan=True)}

    def delete_watch(self, watch_id: str) -> dict[str, Any]:
        with self._lock:
            self._watches = [w for w in self._watches if w.get("id") != watch_id]
            self._save_unlocked()
        return {"ok": True, "message": "Saat kaldırıldı.", **self.get_snapshot(scan=False)}

    def open_windows_bluetooth(self) -> dict[str, Any]:
        try:
            os.startfile("ms-settings:bluetooth")
            return {"ok": True, "message": "Windows Bluetooth ayarları açıldı — saatini eşleştirebilirsin!"}
        except Exception as e:
            return {"ok": False, "error": str(e)}


SMARTWATCH = SmartwatchManager()
