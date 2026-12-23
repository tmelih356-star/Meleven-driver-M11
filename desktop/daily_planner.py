"""Daily Planner & Quick Notes Manager with Multi-Day, Multi-Time & Sound/Vibrate Alerts (v8.0)."""
from __future__ import annotations

import datetime
import json
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Callable


def _planner_path() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home()) / "M11.driver"
    try:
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

_ALERT_STYLE_LABELS = {
    "sound_vibrate": "🔊+📳 Ses & Titreşim",
    "vibrate": "📳 Sadece Titreşim",
    "sound": "🔊 Sadece Ses",
    "silent": "🔕 Sessiz Bildirim",
}

_WEEKDAY_SHORT = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


def _clean_time(t: Any) -> str:
    s = str(t or "").strip()[:5]
    if len(s) == 5 and s[2] == ":" and s[:2].isdigit() and s[3:].isdigit():
        h, m = int(s[:2]), int(s[3:])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return f"{h:02d}:{m:02d}"
    return ""


def _clean_date(d: Any) -> str:
    s = str(d or "").strip()[:10]
    if len(s) == 10 and s.count("-") == 2:
        p = s.split("-")
        if len(p[0]) == 4 and len(p[1]) == 2 and len(p[2]) == 2 and all(x.isdigit() for x in p):
            return s
    return ""


def _fmt_date_tr(d: str) -> str:
    p = d.split("-")
    return f"{p[2]}.{p[1]}.{p[0]}" if len(p) == 3 else d


class DailyPlannerManager:
    """Thread-safe unified planner & quick notes with multi-day, multi-time & sound/vibration alerts."""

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

    def _norm_item_fields(self, it: dict[str, Any]) -> tuple[list[str], list[str], list[int]]:
        raw_times = it.get("times")
        times: list[str] = []
        if isinstance(raw_times, list):
            for x in raw_times:
                ct = _clean_time(x)
                if ct and ct not in times:
                    times.append(ct)
        if not times:
            single_t = _clean_time(it.get("time"))
            if single_t:
                times = [single_t]
        times.sort()

        raw_dates = it.get("dates")
        dates: list[str] = []
        if isinstance(raw_dates, list):
            for x in raw_dates:
                cd = _clean_date(x)
                if cd and cd not in dates:
                    dates.append(cd)
        if not dates:
            single_d = _clean_date(it.get("date"))
            if single_d:
                dates = [single_d]
        dates.sort()

        raw_wds = it.get("weekdays")
        weekdays: list[int] = []
        if isinstance(raw_wds, list):
            for x in raw_wds:
                try:
                    w = int(x)
                    if 0 <= w <= 6 and w not in weekdays:
                        weekdays.append(w)
                except Exception:
                    pass
        weekdays.sort()
        return times, dates, weekdays

    def get_snapshot(self) -> dict[str, Any]:
        today = self._today()
        with self._lock:
            out = []
            for it in self._items:
                row = dict(it)
                times, dates, weekdays = self._norm_item_fields(row)
                has_time = len(times) > 0
                row["times"] = times
                row["time"] = times[0] if times else ""
                row["dates"] = dates
                row["date"] = dates[0] if dates else ""
                row["weekdays"] = weekdays
                row["hasTime"] = has_time
                row["doneToday"] = row.get("doneDay") == today
                row["tag"] = str(row.get("tag") or ("📅 Plan" if has_time else "💡 Genel"))
                astyle = str(row.get("alertStyle") or "sound_vibrate")
                if astyle not in _ALERT_STYLE_LABELS:
                    astyle = "sound_vibrate"
                row["alertStyle"] = astyle
                row["alertStyleLabel"] = _ALERT_STYLE_LABELS[astyle]
                row["notifyLabel"] = (
                    _TARGET_LABELS.get(str(row.get("notifyTarget") or "both"), "🖥️+📱 PC & Mobil")
                    if has_time else "📝 Süresiz Not"
                )
                if not has_time:
                    row["dateLabel"] = "Not"
                elif dates:
                    row["dateLabel"] = ", ".join(_fmt_date_tr(d) for d in dates[:2]) + (f" +{len(dates)-2}" if len(dates) > 2 else "")
                elif weekdays:
                    row["dateLabel"] = ", ".join(_WEEKDAY_SHORT[w] for w in weekdays)
                else:
                    row["dateLabel"] = "Her Gün"
                out.append(row)
            out.sort(key=lambda x: (1 if x.get("doneToday") else 0, 0 if x.get("hasTime") else 1, str(x.get("time") or "99:99")))
        return {"ok": True, "items": out, "today": today}

    def save_item(self, data: dict[str, Any]) -> dict[str, Any]:
        title = str(data.get("title") or "").strip()[:160]
        if not title:
            return {"ok": False, "error": "Not / Plan metni boş olamaz!"}

        use_time = data.get("useTime")
        times: list[str] = []
        if use_time is not False:
            if isinstance(data.get("times"), list):
                for x in data["times"]:
                    ct = _clean_time(x)
                    if ct and ct not in times:
                        times.append(ct)
            if not times:
                single_t = _clean_time(data.get("time"))
                if single_t:
                    times = [single_t]
            times.sort()

        dates: list[str] = []
        weekdays: list[int] = []
        if times:
            if isinstance(data.get("dates"), list):
                for x in data["dates"]:
                    cd = _clean_date(x)
                    if cd and cd not in dates:
                        dates.append(cd)
            if not dates:
                single_d = _clean_date(data.get("date"))
                if single_d:
                    dates = [single_d]
            dates.sort()

            if isinstance(data.get("weekdays"), list):
                for x in data["weekdays"]:
                    try:
                        w = int(x)
                        if 0 <= w <= 6 and w not in weekdays:
                            weekdays.append(w)
                    except Exception:
                        pass
            weekdays.sort()

        target = str(data.get("notifyTarget") or ("both" if times else "none")).lower()
        if not times:
            target = "none"
        elif target not in _TARGET_LABELS:
            target = "both"

        alert_style = str(data.get("alertStyle") or "sound_vibrate").lower()
        if alert_style not in _ALERT_STYLE_LABELS:
            alert_style = "sound_vibrate"

        tag = str(data.get("tag") or ("📅 Plan" if times else "💡 Genel")).strip()[:24]
        repeat = bool(times) and (not dates) and (data.get("repeatDaily", True) is not False)
        iid = str(data.get("id") or "").strip()

        with self._lock:
            existing = next((x for x in self._items if x.get("id") == iid), None) if iid else None
            if existing:
                existing["title"] = title
                existing["time"] = times[0] if times else ""
                existing["times"] = times
                existing["date"] = dates[0] if dates else ""
                existing["dates"] = dates
                existing["weekdays"] = weekdays
                existing["tag"] = tag
                existing["notifyTarget"] = target
                existing["alertStyle"] = alert_style
                existing["repeatDaily"] = repeat
                existing["lastNotifiedSlots"] = []
                msg = f"'{title}' güncellendi."
            else:
                self._items.append({
                    "id": f"pl_{secrets.token_hex(4)}",
                    "title": title,
                    "tag": tag,
                    "date": dates[0] if dates else "",
                    "dates": dates,
                    "weekdays": weekdays,
                    "time": times[0] if times else "",
                    "times": times,
                    "notifyTarget": target,
                    "alertStyle": alert_style,
                    "repeatDaily": repeat,
                    "doneDay": "",
                    "lastNotifiedSlots": [],
                })
                if times:
                    t_lbl = ", ".join(times[:3]) + (f" +{len(times)-3}" if len(times) > 3 else "")
                    msg = f"📅 '{title}' ({t_lbl}) planlandı!"
                else:
                    msg = f"📝 '{title}' hızlı notlara eklendi!"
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
            fresh = [a for a in self._mobile_alerts if (now - float(a.get("ts") or 0)) < 180]
            self._mobile_alerts = []
            return fresh

    def _loop(self) -> None:
        while not self._stop.is_set():
            now_dt = datetime.datetime.now()
            today = now_dt.strftime("%Y-%m-%d")
            today_wd = now_dt.weekday()  # 0=Mon..6=Sun
            hhmm = now_dt.strftime("%H:%M")
            slot_key = f"{today} {hhmm}"
            pc_fires: list[tuple[str, str, str]] = []
            changed = False
            with self._lock:
                for it in self._items:
                    if it.get("doneDay") == today:
                        continue
                    times, dates, weekdays = self._norm_item_fields(it)
                    if not times or hhmm not in times:
                        continue
                    if dates and today not in dates:
                        continue
                    if not dates and weekdays and today_wd not in weekdays:
                        continue
                    fired_slots = list(it.get("lastNotifiedSlots") or [])
                    if slot_key in fired_slots:
                        continue
                    fired_slots.append(slot_key)
                    it["lastNotifiedSlots"] = fired_slots[-12:]
                    changed = True
                    tgt = str(it.get("notifyTarget") or "both")
                    astyle = str(it.get("alertStyle") or "sound_vibrate")
                    title = str(it.get("title") or "Günlük Plan")
                    if tgt in ("pc", "both"):
                        pc_fires.append((title, hhmm, astyle))
                    if tgt in ("mobile", "both"):
                        self._mobile_alerts.append({
                            "id": f"al_{secrets.token_hex(3)}",
                            "title": title,
                            "time": hhmm,
                            "alertStyle": astyle,
                            "ts": time.time(),
                        })
                if changed:
                    self._save_unlocked()

            for title, tm, astyle in pc_fires:
                if self._on_pc_notify:
                    try:
                        self._on_pc_notify(title, tm)
                    except Exception:
                        pass
            self._stop.wait(8.0)


DAILY_PLANNER = DailyPlannerManager()
