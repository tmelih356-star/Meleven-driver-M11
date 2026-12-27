"""Daily Planner & Quick Notes Manager v11.0:
- Multi-Day, Multi-Time, Editable Notes & Plans
- Selectable Custom Sound Tones (meleven, crystal, urgent, soft, classic) + Sound/Vibrate modes
- Non-destructive Two-Way Sync + Tombstone Deleted IDs so phone notes NEVER disappear when PC connects!
"""
from __future__ import annotations

import datetime
import json
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Callable


def _planner_dir() -> Path:
    base = Path(os.environ.get("APPDATA") or Path.home()) / "M11.driver"
    try:
        base.mkdir(parents=True, exist_ok=True)
        return base
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def _planner_path() -> Path:
    return _planner_dir() / "daily_planner.json"


def _deleted_path() -> Path:
    return _planner_dir() / "daily_planner_deleted.json"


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

_SOUND_TONE_LABELS = {
    "meleven": "⚡ Meleven Dijital",
    "crystal": "💎 Kristal Çan",
    "urgent": "🚨 Güçlü Alarm",
    "soft": "🌊 Yumuşak Dalga",
    "classic": "🔔 Klasik Zil",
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
    """Thread-safe unified planner & quick notes with custom sound tones and non-destructive 2-way sync."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _planner_path()
        self._del_path = _deleted_path()
        self._items: list[dict[str, Any]] = self._load()
        self._deleted_ids: set[str] = self._load_deleted()
        self._mobile_alerts: list[dict[str, Any]] = []
        self._pc_sound_events: list[dict[str, Any]] = []
        self._on_pc_notify: Callable[..., None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11DailyPlanner", daemon=True)

    def start(self, on_pc_notify: Callable[..., None] | None = None) -> None:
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

    def _load_deleted(self) -> set[str]:
        try:
            if self._del_path.is_file():
                raw = json.loads(self._del_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return {str(x) for x in raw[-400:] if x}
        except Exception:
            pass
        return set()

    def _save_unlocked(self) -> None:
        try:
            self._path.write_text(json.dumps(self._items, ensure_ascii=False, indent=2), encoding="utf-8")
            self._del_path.write_text(json.dumps(list(self._deleted_ids)[-400:], ensure_ascii=False), encoding="utf-8")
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

    def _enrich_row(self, it: dict[str, Any], today: str) -> dict[str, Any]:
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
        stone = str(row.get("soundTone") or "meleven").lower()
        if stone not in _SOUND_TONE_LABELS:
            stone = "meleven"
        row["soundTone"] = stone
        row["soundToneLabel"] = _SOUND_TONE_LABELS[stone]
        row["updatedAt"] = int(row.get("updatedAt") or 0)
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
        return row

    def get_snapshot(self) -> dict[str, Any]:
        today = self._today()
        now = time.time()
        with self._lock:
            out = [self._enrich_row(it, today) for it in self._items if it.get("id") not in self._deleted_ids]
            out.sort(key=lambda x: (1 if x.get("doneToday") else 0, 0 if x.get("hasTime") else 1, str(x.get("time") or "99:99")))
            del_ids = list(self._deleted_ids)[-300:]
            recent_sounds = [e for e in self._pc_sound_events if (now - float(e.get("ts") or 0)) < 30]
        return {"ok": True, "items": out, "deletedIds": del_ids, "soundEvents": recent_sounds, "today": today}

    def sync_merge(self, client_items: list[dict[str, Any]] | None, client_deleted_ids: list[str] | None) -> dict[str, Any]:
        """Two-way non-destructive merge so notes created offline on phone NEVER get lost when PC connects!"""
        now_ms = int(time.time() * 1000)
        today = self._today()
        changed = False
        with self._lock:
            if isinstance(client_deleted_ids, list):
                for did in client_deleted_ids:
                    sd = str(did or "").strip()
                    if sd and sd not in self._deleted_ids:
                        self._deleted_ids.add(sd)
                        changed = True
                before_len = len(self._items)
                self._items = [x for x in self._items if x.get("id") not in self._deleted_ids]
                if len(self._items) != before_len:
                    changed = True

            by_id: dict[str, dict[str, Any]] = {str(x["id"]): x for x in self._items if x.get("id")}
            if isinstance(client_items, list):
                for raw in client_items:
                    if not isinstance(raw, dict):
                        continue
                    iid = str(raw.get("id") or "").strip()[:64]
                    title = str(raw.get("title") or "").strip()[:160]
                    if not iid or not title or iid in self._deleted_ids:
                        continue
                    c_ts = int(raw.get("updatedAt") or now_ms)
                    existing = by_id.get(iid)
                    if existing is None or c_ts > int(existing.get("updatedAt") or 0):
                        times, dates, weekdays = self._norm_item_fields(raw)
                        target = str(raw.get("notifyTarget") or ("both" if times else "none")).lower()
                        if not times:
                            target = "none"
                        elif target not in _TARGET_LABELS:
                            target = "both"
                        astyle = str(raw.get("alertStyle") or "sound_vibrate").lower()
                        if astyle not in _ALERT_STYLE_LABELS:
                            astyle = "sound_vibrate"
                        stone = str(raw.get("soundTone") or "meleven").lower()
                        if stone not in _SOUND_TONE_LABELS:
                            stone = "meleven"
                        done_day = str(raw.get("doneDay") or (today if raw.get("doneToday") else ""))
                        merged = {
                            "id": iid,
                            "title": title,
                            "tag": str(raw.get("tag") or ("📅 Plan" if times else "💡 Genel"))[:24],
                            "date": dates[0] if dates else "",
                            "dates": dates,
                            "weekdays": weekdays,
                            "time": times[0] if times else "",
                            "times": times,
                            "notifyTarget": target,
                            "alertStyle": astyle,
                            "soundTone": stone,
                            "repeatDaily": bool(times) and (not dates),
                            "autoDeleteHours": max(0, min(168, int(raw.get("autoDeleteHours") or 0))),
                            "doneDay": done_day,
                            "updatedAt": c_ts,
                            "lastNotifiedSlots": (existing or {}).get("lastNotifiedSlots", []),
                        }
                        if existing is not None:
                            existing.update(merged)
                        else:
                            self._items.append(merged)
                            by_id[iid] = merged
                        changed = True
            if changed:
                self._save_unlocked()
        return self.get_snapshot()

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

        sound_tone = str(data.get("soundTone") or "meleven").lower()
        if sound_tone not in _SOUND_TONE_LABELS:
            sound_tone = "meleven"

        tag = str(data.get("tag") or ("📅 Plan" if times else "💡 Genel")).strip()[:24]
        repeat = bool(times) and (not dates) and (data.get("repeatDaily", True) is not False)
        iid = str(data.get("id") or "").strip()
        now_ms = int(time.time() * 1000)
        auto_del = max(0, min(168, int(data.get("autoDeleteHours") or 0)))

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
                existing["soundTone"] = sound_tone
                existing["repeatDaily"] = repeat
                existing["autoDeleteHours"] = auto_del
                existing["updatedAt"] = now_ms
                existing["lastNotifiedSlots"] = []
                msg = f"✏️ '{title}' güncellendi!"
            else:
                new_id = iid if (iid and iid not in self._deleted_ids) else f"pl_{secrets.token_hex(4)}"
                self._deleted_ids.discard(new_id)
                self._items.append({
                    "id": new_id,
                    "title": title,
                    "tag": tag,
                    "date": dates[0] if dates else "",
                    "dates": dates,
                    "weekdays": weekdays,
                    "time": times[0] if times else "",
                    "times": times,
                    "notifyTarget": target,
                    "alertStyle": alert_style,
                    "soundTone": sound_tone,
                    "repeatDaily": repeat,
                    "autoDeleteHours": auto_del,
                    "doneDay": "",
                    "updatedAt": now_ms,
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
            it["updatedAt"] = int(time.time() * 1000)
            self._save_unlocked()
        return {"ok": True, **self.get_snapshot()}

    def delete_item(self, item_id: str) -> dict[str, Any]:
        sid = str(item_id or "").strip()
        with self._lock:
            if sid:
                self._deleted_ids.add(sid)
            self._items = [x for x in self._items if x.get("id") != sid]
            self._save_unlocked()
        return {"ok": True, "message": "Kayıt silindi.", **self.get_snapshot()}

    def reset_all(self) -> dict[str, Any]:
        """Permanently clears all existing plans & alerts so old plans never notify again."""
        with self._lock:
            for it in self._items:
                if it.get("id"):
                    self._deleted_ids.add(str(it["id"]))
            self._items = []
            self._mobile_alerts = []
            self._pc_sound_events = []
            self._save_unlocked()
        return {"ok": True, "message": "Tüm eski planlar sıfırlandı!", **self.get_snapshot()}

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
            pc_fires: list[tuple[str, str, str, str]] = []
            changed = False
            with self._lock:
                # Optional user-selected auto-delete (ONLY if autoDeleteHours > 0 AND expired by that many hours!)
                kept_items = []
                for it in self._items:
                    ad_hrs = int(it.get("autoDeleteHours") or 0)
                    if ad_hrs > 0:
                        times_c, dates_c, _ = self._norm_item_fields(it)
                        if times_c and dates_c:
                            try:
                                latest_d = max(dates_c)
                                latest_t = max(times_c)
                                exp_dt = datetime.datetime.strptime(f"{latest_d} {latest_t}", "%Y-%m-%d %H:%M") + datetime.timedelta(hours=ad_hrs)
                                if now_dt >= exp_dt:
                                    if it.get("id"):
                                        self._deleted_ids.add(str(it["id"]))
                                    changed = True
                                    continue
                            except Exception:
                                pass
                    kept_items.append(it)
                if len(kept_items) != len(self._items):
                    self._items = kept_items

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
                    stone = str(it.get("soundTone") or "meleven")
                    title = str(it.get("title") or "Günlük Plan")
                    if tgt in ("pc", "both"):
                        pc_fires.append((title, hhmm, astyle, stone))
                        self._pc_sound_events.append({
                            "id": f"pcs_{secrets.token_hex(3)}",
                            "title": title,
                            "time": hhmm,
                            "alertStyle": astyle,
                            "soundTone": stone,
                            "ts": time.time(),
                        })
                        self._pc_sound_events = self._pc_sound_events[-20:]
                    if tgt in ("mobile", "both"):
                        self._mobile_alerts.append({
                            "id": f"al_{secrets.token_hex(3)}",
                            "title": title,
                            "time": hhmm,
                            "alertStyle": astyle,
                            "soundTone": stone,
                            "ts": time.time(),
                        })
                if changed:
                    self._save_unlocked()

            for title, tm, astyle, stone in pc_fires:
                if self._on_pc_notify:
                    try:
                        self._on_pc_notify(title, tm)
                    except Exception:
                        pass
            self._stop.wait(4.0)


DAILY_PLANNER = DailyPlannerManager()
