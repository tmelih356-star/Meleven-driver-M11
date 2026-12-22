"""Daily Schedule Planner with Targeted Notifications (PC / Mobile / Both / None)
for Meleven driver (M11):
- Plan daily routines & timed tasks with HH:MM clock trigger.
- Per-task notification target: "both" | "pc" | "mobile" | "none".
- Persists cleanly in %AppData%\\M11.driver\\daily_planner.json.
- Queues pending mobile alerts picked up live by mobile heartbeat for vibration + bell alert!
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import secrets
import threading
import time
from typing import Any, Callable


def _planner_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "daily_planner.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "daily_planner.json"


_TARGET_LABELS = {
    "both": "🖥️+📱 PC & Mobil",
    "pc": "🖥️ Sadece PC",
    "mobile": "📱 Sadece Mobil",
    "none": "🔕 Bildirimsiz",
}


class DailyPlannerManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _planner_path()
        self._items: list[dict[str, Any]] = self._load()
        self._mobile_alerts: list[dict[str, Any]] = []
        self._on_pc_notify: Callable[[str, str], None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11DailyPlanner", daemon=True)

    def start(self, on_pc_notify: Callable[[str, str], None] | None = None) -> None:
        self._on_pc_notify = on_pc_notify
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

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

    def _today(self) -> str:
        return datetime.datetime.now().strftime("%Y-%m-%d")

    def get_snapshot(self) -> dict[str, Any]:
        today = self._today()
        with self._lock:
            out = []
            for it in sorted(self._items, key=lambda x: (str(x.get("date") or "0000-00-00"), str(x.get("time") or "99:99"))):
                row = dict(it)
                row["doneToday"] = row.get("doneDay") == today
                row["notifyLabel"] = _TARGET_LABELS.get(str(row.get("notifyTarget") or "both"), "🖥️+📱 PC & Mobil")
                d_str = str(row.get("date") or "").strip()
                if d_str and len(d_str) == 10:
                    p = d_str.split("-")
                    row["dateLabel"] = f"{p[2]}.{p[1]}.{p[0]}" if len(p) == 3 else d_str
                else:
                    row["dateLabel"] = "Her Gün"
                out.append(row)
        return {"ok": True, "items": out, "today": today}

    def save_item(self, data: dict[str, Any]) -> dict[str, Any]:
        title = str(data.get("title") or "").strip()[:100]
        if not title:
            return {"ok": False, "error": "Plan başlığı boş olamaz!"}
        t_str = str(data.get("time") or "09:00").strip()[:5]
        if len(t_str) != 5 or ":" not in t_str:
            t_str = "09:00"
        d_str = str(data.get("date") or "").strip()[:10]
        if d_str and (len(d_str) != 10 or d_str.count("-") != 2):
            d_str = ""
        target = str(data.get("notifyTarget") or "both").lower()
        if target not in _TARGET_LABELS:
            target = "both"
        repeat = (not d_str) and (data.get("repeatDaily", True) is not False)
        iid = str(data.get("id") or "").strip()

        with self._lock:
            existing = next((x for x in self._items if x.get("id") == iid), None) if iid else None
            if existing:
                existing["title"] = title
                existing["time"] = t_str
                existing["date"] = d_str
                existing["notifyTarget"] = target
                existing["repeatDaily"] = repeat
                existing["lastNotifiedDay"] = ""
                msg = f"'{title}' güncellendi."
            else:
                self._items.append({
                    "id": f"pl_{secrets.token_hex(4)}",
                    "title": title,
                    "date": d_str,
                    "time": t_str,
                    "notifyTarget": target,
                    "repeatDaily": repeat,
                    "doneDay": "",
                    "lastNotifiedDay": "",
                })
                when_txt = f"{d_str} {t_str}" if d_str else f"Her Gün {t_str}"
                msg = f"📅 '{title}' ({when_txt}) planlandı!"
            self._save_unlocked()
        return {"ok": True, "message": msg, **self.get_snapshot()}

    def toggle_done(self, item_id: str) -> dict[str, Any]:
        today = self._today()
        with self._lock:
            it = next((x for x in self._items if x.get("id") == item_id), None)
            if not it:
                return {"ok": False, "error": "Plan bulunamadı."}
            it["doneDay"] = "" if it.get("doneDay") == today else today
            self._save_unlocked()
        return {"ok": True, **self.get_snapshot()}

    def delete_item(self, item_id: str) -> dict[str, Any]:
        with self._lock:
            self._items = [x for x in self._items if x.get("id") != item_id]
            self._save_unlocked()
        return {"ok": True, "message": "Plan silindi.", **self.get_snapshot()}

    def pop_mobile_alerts(self) -> list[dict[str, Any]]:
        now = time.time()
        with self._lock:
            # Keep alerts for up to 3 minutes so reconnecting phone receives them, then clear on read
            fresh = [a for a in self._mobile_alerts if (now - float(a.get("ts") or 0)) < 180]
            self._mobile_alerts = []
            return fresh

    def _loop(self) -> None:
        while not self._stop.is_set():
            now_dt = datetime.datetime.now()
            today = now_dt.strftime("%Y-%m-%d")
            hhmm = now_dt.strftime("%H:%M")
            pc_fires: list[tuple[str, str]] = []
            changed = False
            with self._lock:
                for it in self._items:
                    if it.get("doneDay") == today:
                        continue
                    if it.get("lastNotifiedDay") == today:
                        continue
                    item_date = str(it.get("date") or "").strip()
                    if item_date and item_date != today:
                        continue
                    if str(it.get("time") or "") != hhmm:
                        continue
                    it["lastNotifiedDay"] = today
                    changed = True
                    tgt = str(it.get("notifyTarget") or "both")
                    title = str(it.get("title") or "Günlük Plan")
                    if tgt in ("pc", "both"):
                        pc_fires.append((title, hhmm))
                    if tgt in ("mobile", "both"):
                        self._mobile_alerts.append({
                            "id": f"al_{secrets.token_hex(3)}",
                            "title": title,
                            "time": hhmm,
                            "ts": time.time(),
                        })
                if changed:
                    self._save_unlocked()

            for title, tm in pc_fires:
                if self._on_pc_notify:
                    try:
                        self._on_pc_notify(title, tm)
                    except Exception:
                        pass
            self._stop.wait(8.0)


DAILY_PLANNER = DailyPlannerManager()
