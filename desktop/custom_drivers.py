"""Manual User-Added Device & Driver Manager (#11) for Meleven driver (M11):
- Lets any user add their own peripheral/hardware driver, software path (.exe/.bat/.inf/URL),
  category, DPI/profile notes, and launch it with 1 click right inside the Donanım tab!
- Persists cleanly in %AppData%\\M11.driver\\custom_drivers.json.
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
import webbrowser

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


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
        name = str(data.get("name") or "").strip()[:80]
        if not name:
            return {"ok": False, "error": "Cihaz veya driver adını yaz."}
        cat = str(data.get("category") or "Diğer").strip()[:30]
        brand = str(data.get("brand") or "").strip()[:50]
        target = str(data.get("driverPath") or "").strip().strip('"')[:300]
        notes = str(data.get("notes") or "").strip()[:300]

        with self._lock:
            entry = {
                "id": f"drv_{secrets.token_hex(4)}",
                "name": name,
                "category": cat,
                "brand": brand,
                "driverPath": target,
                "notes": notes,
                "settings": {
                    "dpi": 1600,
                    "pollingHz": 1000,
                    "rgbColor": "#00e664",
                    "rgbBrightness": 80,
                    "rgbMode": "Statik",
                    "volume": 100,
                    "profile": "Oyun",
                },
                "addedAt": time.strftime("%d.%m.%Y"),
            }
            self._items.insert(0, entry)
            self._save_unlocked()
        return {"ok": True, "added": dict(entry), "message": f"🔌 '{name}' manuel driver olarak eklendi!", **self.get_snapshot()}

    def launch_driver(self, drv_id: str) -> dict[str, Any]:
        with self._lock:
            it = next((x for x in self._items if x.get("id") == drv_id), None)
        if not it:
            return {"ok": False, "error": "Driver kaydı bulunamadı."}
        target = str(it.get("driverPath") or "").strip()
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
            if "driverPath" in patch:
                it["driverPath"] = str(patch["driverPath"] or "").strip().strip('"')[:300]
            it["settings"] = st
            self._save_unlocked()
        return {"ok": True, "message": f"✓ {it['name']} ayarları kaydedildi!", **self.get_snapshot()}

    def delete_driver(self, drv_id: str) -> dict[str, Any]:
        with self._lock:
            self._items = [x for x in self._items if x.get("id") != drv_id]
            self._save_unlocked()
        return {"ok": True, "message": "Manuel driver silindi.", **self.get_snapshot()}


CUSTOM_DRIVERS = CustomDriversManager()
