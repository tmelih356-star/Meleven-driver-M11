"""Central Notification Box + Real-Time Low Battery Alert Engine for M11.driver:
- Stores persistent notification history in %AppData%/M11.driver/notifications.json
- Tracks unread count & delivers bottom-right popups both inside M11.driver AND as
  native Windows bottom-right desktop tray notifications when battery is low!
- Watches Laptop battery (when unplugged) AND all actively connected Bluetooth/HID
  devices (e.g. QCY H3S) every 15 seconds.
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import subprocess
import threading
import time
from typing import Any
import uuid

from win32_devices import scan_bluetooth_devices
from win32_system import get_battery_info

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def _storage_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "notifications.json"
    except Exception:
        fallback = Path(__file__).parent / ".data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback / "notifications.json"


def _send_windows_bottom_right_balloon(title: str, message: str, icon_type: str = "Warning") -> None:
    """Display a real native Windows bottom-right desktop notification balloon in background."""
    safe_t = title.replace("'", "''").replace("\n", " ")[:80]
    safe_m = message.replace("'", "''").replace("\n", " ")[:220]
    ps = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "Add-Type -AssemblyName System.Drawing; "
        "$n = New-Object System.Windows.Forms.NotifyIcon; "
        "$n.Icon = [System.Drawing.SystemIcons]::Information; "
        "$n.BalloonTipIcon = [System.Windows.Forms.ToolTipIcon]::" + icon_type + "; "
        f"$n.BalloonTipTitle = '{safe_t}'; "
        f"$n.BalloonTipText = '{safe_m}'; "
        "$n.Visible = $true; "
        "$n.ShowBalloonTip(5500); "
        "Start-Sleep -Seconds 6; "
        "$n.Dispose()"
    )
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
        )
    except Exception:
        pass


class NotificationCenter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _storage_path()
        self._items: list[dict[str, Any]] = self._load()
        self._threshold: int = 20
        self._win_toasts_enabled: bool = True
        self._last_alerted: dict[str, tuple[int, float]] = {}  # device_name -> (pct, monotonic_ts)
        self._stop = threading.Event()
        self._watcher = threading.Thread(target=self._battery_watch_loop, name="M11BatteryAlert", daemon=True)

    def start(self) -> None:
        if not self._watcher.is_alive():
            self._watcher.start()

    def stop(self) -> None:
        self._stop.set()

    def _load(self) -> list[dict[str, Any]]:
        try:
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    # Prune legacy non-favorite YouTube channel notifications so only ★ favorite channels stay in the bell
                    cleaned = [
                        it for it in raw[:60]
                        if not (
                            isinstance(it, dict)
                            and it.get("category") == "youtube"
                            and not str(it.get("title") or "").startswith("★")
                        )
                    ]
                    if len(cleaned) != len(raw[:60]):
                        try:
                            self._path.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
                        except Exception:
                            pass
                    return cleaned
        except Exception:
            pass
        return []

    def _save(self) -> None:
        with self._lock:
            payload = json.dumps(self._items[:60], ensure_ascii=False, indent=2)
        try:
            self._path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def push(
        self,
        title: str,
        message: str,
        category: str = "system",
        level: str = "info",
        battery_pct: int | None = None,
        show_popup: bool = True,
        windows_balloon: bool = False,
        link: str = "",
    ) -> dict[str, Any]:
        item = {
            "id": uuid.uuid4().hex[:12],
            "title": title,
            "message": message,
            "category": category,  # battery | device | series | system
            "level": level,        # info | success | warn | danger
            "batteryPercent": battery_pct,
            "link": link or "",
            "showPopup": show_popup,
            "read": False,
            "time": datetime.datetime.now().strftime("%H:%M:%S"),
            "date": datetime.datetime.now().strftime("%d.%m.%Y"),
            "createdAt": time.time(),
        }
        with self._lock:
            self._items.insert(0, item)
            del self._items[60:]
            win_ok = self._win_toasts_enabled
        self._save()
        if windows_balloon and win_ok:
            _send_windows_bottom_right_balloon(f"Meleven driver (M11) · {title}", message, "Warning" if level in ("warn", "danger") else "Info")
        return item

    def mark_all_read(self) -> dict[str, Any]:
        with self._lock:
            for item in self._items:
                item["read"] = True
        self._save()
        return self.get_snapshot()

    def clear_all(self) -> dict[str, Any]:
        with self._lock:
            self._items.clear()
        self._save()
        return self.get_snapshot()

    def set_config(self, threshold: int | None = None, windows_toasts: bool | None = None) -> dict[str, Any]:
        with self._lock:
            if threshold is not None:
                self._threshold = max(5, min(50, int(threshold)))
            if windows_toasts is not None:
                self._win_toasts_enabled = bool(windows_toasts)
        return self.get_snapshot()

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            unread = sum(1 for i in self._items if not i.get("read"))
            return {
                "unreadCount": unread,
                "threshold": self._threshold,
                "windowsToasts": self._win_toasts_enabled,
                "items": list(self._items[:40]),
            }

    def check_batteries_now(self) -> None:
        now = time.monotonic()
        with self._lock:
            thresh = self._threshold

        # 1. Laptop battery (only when NOT plugged in)
        try:
            bat = get_battery_info()
            if bat.get("hasBattery") and not bat.get("pluggedIn"):
                pct = int(bat.get("percent", 100))
                if pct <= thresh:
                    self._maybe_alert_battery("Laptop Ana Pili", pct, now)
        except Exception:
            pass

        # 2. Actively connected Bluetooth / peripheral devices (e.g. QCY H3S)
        try:
            for dev in scan_bluetooth_devices():
                if not dev.get("connected"):
                    continue
                pct = dev.get("batteryPercent")
                if pct is None:
                    continue
                pct_i = int(pct)
                name = str(dev.get("name", "Cihaz"))
                if pct_i <= thresh:
                    self._maybe_alert_battery(name, pct_i, now)
                else:
                    # Reset cooldown if device was charged above threshold + 5%
                    if pct_i >= thresh + 5:
                        self._last_alerted.pop(name, None)
        except Exception:
            pass

    def _maybe_alert_battery(self, device_name: str, pct: int, now: float) -> None:
        prev = self._last_alerted.get(device_name)
        # Alert on first detection, or if battery dropped >= 5% further, or after 30 minutes
        if prev is not None:
            prev_pct, prev_ts = prev
            if (prev_pct - pct) < 5 and (now - prev_ts) < 1800.0:
                return
        self._last_alerted[device_name] = (pct, now)
        lvl = "danger" if pct <= 12 else "warn"
        self.push(
            title=f"Şarj Azalıyor: {device_name}",
            message=f"{device_name} şarjı %{pct} seviyesine düştü. Şarja takmayı unutma!",
            category="battery",
            level=lvl,
            battery_pct=pct,
            show_popup=True,
            windows_balloon=True,
        )

    def _battery_watch_loop(self) -> None:
        # Wait 4s after launch so UI is connected and can display the bottom-right toast!
        time.sleep(4.0)
        while not self._stop.is_set():
            try:
                self.check_batteries_now()
            except Exception:
                pass
            for _ in range(15):
                if self._stop.is_set():
                    return
                time.sleep(1.0)


NOTIFICATION_CENTER = NotificationCenter()
