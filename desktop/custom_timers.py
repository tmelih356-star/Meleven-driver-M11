"""Custom Unlimited Multi-Countdown Timers (Özel Sayaçlarım) for Meleven driver (M11):
- Unlimited duration (Days : Hours : Minutes : Seconds) OR Target Date/Time countdown.
- Custom name, custom image/photo (compressed data URI), emoji, accent color.
- Optional finish action: notify (alert + bell), lock (Windows LockWorkStation), or shutdown (PC shutdown).
- Persisted cleanly in %AppData%\\M11.driver\\custom_timers.json and live-synced between PC and Mobile!
"""
from __future__ import annotations

import ctypes
import datetime
import json
import os
from pathlib import Path
import secrets
import subprocess
import threading
import time
from typing import Any, Callable

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
_user32 = ctypes.WinDLL("user32", use_last_error=True)


def _timers_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "custom_timers.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "custom_timers.json"


def _fmt_duration(sec_total: int) -> tuple[str, dict[str, int]]:
    rem = max(0, int(sec_total))
    days, r = divmod(rem, 86400)
    hrs, r = divmod(r, 3600)
    mins, secs = divmod(r, 60)
    if days > 0:
        fmt = f"{days}g {hrs:02d}:{mins:02d}:{secs:02d}"
    elif hrs > 0:
        fmt = f"{hrs:02d}:{mins:02d}:{secs:02d}"
    else:
        fmt = f"{mins:02d}:{secs:02d}"
    return fmt, {"days": days, "hours": hrs, "mins": mins, "secs": secs}


def _parse_target_epoch(iso_str: str) -> float | None:
    s = str(iso_str or "").strip()
    if not s:
        return None
    try:
        # Handle "YYYY-MM-DDTHH:MM" or "YYYY-MM-DD HH:MM:SS"
        s_norm = s.replace(" ", "T")
        dt = datetime.datetime.fromisoformat(s_norm)
        return dt.timestamp()
    except Exception:
        return None


class CustomTimersManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _timers_path()
        self._timers: list[dict[str, Any]] = []
        self._on_finish: Callable[[str, str], None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11CustomTimers", daemon=True)
        self._load()

    def start_service(self, on_finish: Callable[[str, str], None] | None = None) -> None:
        self._on_finish = on_finish
        if not self._thread.is_alive():
            self._thread.start()

    def stop_service(self) -> None:
        self._stop.set()

    def _load(self) -> None:
        try:
            if self._path.is_file():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    self._timers = [t for t in raw if isinstance(t, dict) and t.get("id")]
        except Exception:
            self._timers = []

    def _save_unlocked(self) -> None:
        try:
            payload = json.dumps(self._timers, ensure_ascii=False, indent=2)
            self._path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _compute_remaining_unlocked(self, t: dict[str, Any], now: float) -> int:
        if t.get("mode") == "target":
            end_ep = float(t.get("targetEpoch") or 0.0)
            if end_ep <= 0:
                return 0
            return max(0, int(round(end_ep - now)))
        if t.get("running"):
            end_ep = float(t.get("endEpoch") or 0.0)
            return max(0, int(round(end_ep - now)))
        return max(0, int(t.get("pausedRemaining") or 0))

    def _serialize_unlocked(self, t: dict[str, Any], now: float) -> dict[str, Any]:
        rem = self._compute_remaining_unlocked(t, now)
        tot = max(1, int(t.get("totalSeconds") or 1))
        fmt, parts = _fmt_duration(rem)
        pct = max(0, min(100, int(round((rem / float(tot)) * 100.0))))
        act = str(t.get("finishAction") or "notify")
        act_lbl = {"notify": "🔔 Bildir", "lock": "🔒 Ekranı Kilitle", "shutdown": "⏻ PC Kapat"}.get(act, "🔔 Bildir")
        return {
            "id": str(t["id"]),
            "name": str(t.get("name") or "Sayaç"),
            "imageData": str(t.get("imageData") or ""),
            "emoji": str(t.get("emoji") or "⏱️"),
            "color": str(t.get("color") or "#00e664"),
            "mode": str(t.get("mode") or "duration"),
            "targetIso": str(t.get("targetIso") or ""),
            "totalSeconds": tot,
            "remainingSeconds": rem,
            "formatted": fmt,
            "parts": parts,
            "progressPct": pct,
            "running": bool(t.get("running")) and rem > 0,
            "finished": bool(t.get("finished")) or (rem <= 0 and bool(t.get("running"))),
            "finishAction": act,
            "finishActionLabel": act_lbl,
            "createdAt": int(t.get("createdAt") or 0),
        }

    def get_snapshot(self) -> dict[str, Any]:
        now = time.time()
        with self._lock:
            items = [self._serialize_unlocked(t, now) for t in self._timers]
        return {"ok": True, "timers": items, "count": len(items)}

    def save_timer(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = time.time()
        tid = str(payload.get("id") or "").strip()
        name = str(payload.get("name") or "").strip()[:60] or "Özel Sayaç"
        emoji = str(payload.get("emoji") or "⏱️").strip()[:6] or "⏱️"
        color = str(payload.get("color") or "#00e664").strip()
        if not color.startswith("#") or len(color) > 9:
            color = "#00e664"
        finish_act = str(payload.get("finishAction") or "notify").lower()
        if finish_act not in ("notify", "lock", "shutdown"):
            finish_act = "notify"

        # Limit image data size cleanly (~180 KB base64 max)
        img_raw = payload.get("imageData")
        image_data: str | None = None
        if isinstance(img_raw, str):
            if img_raw == "":
                image_data = ""
            elif img_raw.startswith("data:image/") and len(img_raw) <= 240_000:
                image_data = img_raw

        mode = "target" if str(payload.get("mode") or "duration").lower() == "target" else "duration"
        target_iso = str(payload.get("targetIso") or "").strip()
        auto_start = payload.get("autoStart", True) is not False

        if mode == "target":
            t_ep = _parse_target_epoch(target_iso)
            if not t_ep or t_ep <= now + 2:
                return {"ok": False, "error": "Gelecekte bir tarih ve saat seçmelisin!"}
            tot_sec = max(5, int(round(t_ep - now)))
            end_ep = t_ep
            paused_rem = tot_sec
            running = True
        else:
            days = max(0, min(9999, int(payload.get("days") or 0)))
            hours = max(0, min(999, int(payload.get("hours") or 0)))
            mins = max(0, min(9999, int(payload.get("mins") or 0)))
            secs = max(0, min(9999, int(payload.get("secs") or 0)))
            if "totalSeconds" in payload and not (days or hours or mins or secs):
                tot_sec = max(1, int(payload.get("totalSeconds") or 0))
            else:
                tot_sec = days * 86400 + hours * 3600 + mins * 60 + secs
            if tot_sec < 1:
                return {"ok": False, "error": "En az 1 saniye süre girmelisin!"}
            t_ep = 0.0
            running = bool(auto_start)
            end_ep = now + tot_sec if running else 0.0
            paused_rem = tot_sec

        with self._lock:
            existing = None
            if tid:
                for t in self._timers:
                    if t.get("id") == tid:
                        existing = t
                        break
            if existing is not None:
                existing["name"] = name
                existing["emoji"] = emoji
                existing["color"] = color
                existing["finishAction"] = finish_act
                if image_data is not None:
                    existing["imageData"] = image_data
                existing["mode"] = mode
                existing["targetIso"] = target_iso if mode == "target" else ""
                existing["targetEpoch"] = t_ep
                existing["totalSeconds"] = tot_sec
                existing["endEpoch"] = end_ep
                existing["pausedRemaining"] = paused_rem
                existing["running"] = running
                existing["finished"] = False
                msg = f"'{name}' sayacı güncellendi!"
            else:
                new_item = {
                    "id": f"ct_{secrets.token_hex(4)}",
                    "name": name,
                    "imageData": image_data or "",
                    "emoji": emoji,
                    "color": color,
                    "mode": mode,
                    "targetIso": target_iso if mode == "target" else "",
                    "targetEpoch": t_ep,
                    "totalSeconds": tot_sec,
                    "endEpoch": end_ep,
                    "pausedRemaining": paused_rem,
                    "running": running,
                    "finished": False,
                    "finishAction": finish_act,
                    "createdAt": int(now),
                }
                self._timers.insert(0, new_item)
                msg = f"'{name}' sayacı eklendi!"
            self._save_unlocked()
            snap = [self._serialize_unlocked(t, now) for t in self._timers]
        return {"ok": True, "message": msg, "timers": snap, "count": len(snap)}

    def control_timer(self, timer_id: str, action: str) -> dict[str, Any]:
        now = time.time()
        tid = str(timer_id or "").strip()
        act = str(action or "").lower()
        with self._lock:
            idx = -1
            for i, t in enumerate(self._timers):
                if t.get("id") == tid:
                    idx = i
                    break
            if idx < 0:
                return {"ok": False, "error": "Sayaç bulunamadı."}
            t = self._timers[idx]
            name = str(t.get("name") or "Sayaç")
            msg = ""

            if act == "delete":
                self._timers.pop(idx)
                msg = f"'{name}' silindi."
            elif act == "reset":
                if t.get("mode") == "target":
                    t["finished"] = False
                    t["running"] = True
                else:
                    t["running"] = False
                    t["finished"] = False
                    t["pausedRemaining"] = int(t.get("totalSeconds") or 60)
                    t["endEpoch"] = 0.0
                msg = f"'{name}' sıfırlandı."
            elif act in ("start", "pause", "toggle"):
                if t.get("mode") == "target":
                    # Target date timers always tick toward targetIso
                    t["running"] = True
                    msg = f"'{name}' hedef tarihe doğru sayıyor."
                else:
                    currently_running = bool(t.get("running"))
                    want_run = (not currently_running) if act == "toggle" else (act == "start")
                    if want_run:
                        rem = int(t.get("pausedRemaining") or 0)
                        if rem <= 0 or t.get("finished"):
                            rem = int(t.get("totalSeconds") or 60)
                        t["running"] = True
                        t["finished"] = False
                        t["endEpoch"] = now + rem
                        msg = f"'{name}' başlatıldı ▶"
                    else:
                        rem = self._compute_remaining_unlocked(t, now)
                        t["running"] = False
                        t["pausedRemaining"] = rem
                        t["endEpoch"] = 0.0
                        msg = f"'{name}' duraklatıldı ⏸"
            else:
                return {"ok": False, "error": "Geçersiz işlem."}

            self._save_unlocked()
            snap = [self._serialize_unlocked(x, now) for x in self._timers]
        return {"ok": True, "message": msg, "timers": snap, "count": len(snap)}

    def _loop(self) -> None:
        while not self._stop.is_set():
            triggered: list[tuple[str, str]] = []
            now = time.time()
            changed = False
            with self._lock:
                for t in self._timers:
                    if not t.get("running") or t.get("finished"):
                        continue
                    rem = self._compute_remaining_unlocked(t, now)
                    if rem <= 0:
                        t["running"] = False
                        t["finished"] = True
                        t["pausedRemaining"] = 0
                        t["endEpoch"] = 0.0
                        triggered.append((str(t.get("name") or "Sayaç"), str(t.get("finishAction") or "notify")))
                        changed = True
                if changed:
                    self._save_unlocked()

            for name, act in triggered:
                if act == "shutdown":
                    try:
                        subprocess.Popen(["shutdown", "/s", "/t", "0", "/f"], creationflags=NO_WINDOW)
                    except Exception:
                        pass
                elif act == "lock":
                    try:
                        _user32.LockWorkStation()
                    except Exception:
                        pass
                if self._on_finish:
                    try:
                        self._on_finish(name, act)
                    except Exception:
                        pass
            self._stop.wait(0.5)


CUSTOM_TIMERS = CustomTimersManager()
