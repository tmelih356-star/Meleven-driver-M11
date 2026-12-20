"""YouTube-Only Fragman (Trailer) Video Tracker for Meleven driver (M11):
- Tracks user-added TV series, broadcast countdowns, and watched episode numbers
- Fetches ONLY real YouTube fragman/tanıtım videos (https://www.youtube.com/watch?v=...)
  with thumbnails, duration, channel name, and publish time.
- Sends notifications to Bildirim Kutusu ONLY for fresh YouTube fragman videos (<= 8h & newer episode).
- Persists watched episode numbers, custom series, and seen video IDs in %AppData%/M11.driver/.
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable
import urllib.parse
import urllib.request

WEEKDAY_TR = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
MAX_NOTIFY_AGE_HOURS = 8.0  # Only notify fragmans uploaded within the last 8 hours!


def _parse_age_hours(pub_text: str) -> float | None:
    """Parse YouTube relative publish time (TR/EN) into age in hours. Returns None if unknown."""
    low = (pub_text or "").lower().strip()
    if not low:
        return None
    if any(w in low for w in ("az önce", "just now", "şimdi", "moments ago")):
        return 0.05
    m = re.search(r"(\d+)\s*(saniye|sn|sec|second)", low)
    if m:
        return int(m.group(1)) / 3600.0
    m = re.search(r"(\d+)\s*(dakika|dk|min|minute)", low)
    if m:
        return int(m.group(1)) / 60.0
    m = re.search(r"(\d+)\s*(saat|hour|hr)", low)
    if m:
        return float(int(m.group(1)))
    m = re.search(r"(\d+)\s*(gün|gun|day)", low)
    if m:
        return float(int(m.group(1))) * 24.0
    m = re.search(r"(\d+)\s*(hafta|week)", low)
    if m:
        return float(int(m.group(1))) * 168.0
    m = re.search(r"(\d+)\s*(ay|month)", low)
    if m:
        return float(int(m.group(1))) * 720.0
    m = re.search(r"(\d+)\s*(yıl|yil|year)", low)
    if m:
        return float(int(m.group(1))) * 8760.0
    return None


def _extract_episode_number(title: str) -> int | None:
    """Extract Turkish/English episode number from video title (e.g. '30. Bölüm Fragmanı' -> 30)."""
    low = (title or "").lower()
    m = re.search(r"(\d{1,3})\s*\.?\s*b[öo]l[üu]m", low)
    if m:
        return int(m.group(1))
    m = re.search(r"b[öo]l[üu]m\s*(\d{1,3})", low)
    if m:
        return int(m.group(1))
    m = re.search(r"\bep\.?\s*(\d{1,3})\b", low)
    if m:
        return int(m.group(1))
    return None

DEFAULT_SERIES: list[dict[str, Any]] = []


def _storage_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "series.json"
    except Exception:
        fallback = Path(__file__).parent / ".data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback / "series.json"


def _seen_yt_path() -> Path:
    return _storage_path().parent / "seen_yt_fragmans.json"


def _compute_next_air(day_of_week: int | None, hour: int = 20, minute: int = 0) -> dict[str, Any]:
    if day_of_week is None or not (0 <= day_of_week <= 6):
        return {"scheduleLabel": "Yayın günü belirtilmedi", "countdownText": "", "isTonight": False}
    now = datetime.datetime.now()
    days_ahead = (day_of_week - now.weekday()) % 7
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0) + datetime.timedelta(days=days_ahead)
    if target < now - datetime.timedelta(hours=3):
        target += datetime.timedelta(days=7)

    sched = f"{WEEKDAY_TR[day_of_week]} {hour:02d}:{minute:02d}"
    if target <= now <= target + datetime.timedelta(hours=3):
        return {"scheduleLabel": sched, "countdownText": "ŞU AN YAYINDA!", "isTonight": True}

    diff = target - now
    total_mins = int(diff.total_seconds() // 60)
    d, rem = divmod(total_mins, 1440)
    h, m = divmod(rem, 60)
    if d == 0:
        return {"scheduleLabel": sched, "countdownText": f"Bu akşam! {h} sa {m} dk kaldı", "isTonight": True}
    return {"scheduleLabel": sched, "countdownText": f"{d} gün {h} sa kaldı", "isTonight": False}


def _fetch_youtube_fragmans(series_title: str, limit: int = 6) -> list[dict[str, Any]]:
    """Fetch ONLY real YouTube fragman/tanıtım videos (https://www.youtube.com/watch?v=...)."""
    q = urllib.parse.quote(f"{series_title} fragman")
    # sp=CAI%253D sorts by upload date so newest fragmans come first!
    url = f"https://www.youtube.com/results?search_query={q}&sp=CAI%253D"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept-Language": "tr-TR,tr;q=0.9",
        },
    )
    html = urllib.request.urlopen(req, timeout=8.0).read().decode("utf-8", errors="ignore")
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", html)
    if not m:
        return []

    data = json.loads(m.group(1))
    title_tokens = [w for w in re.split(r"\s+", series_title.lower()) if len(w) >= 2]
    seen_ids: set[str] = set()
    videos: list[dict[str, Any]] = []

    def walk(obj: Any) -> None:
        if isinstance(obj, dict):
            if "videoRenderer" in obj:
                vr = obj["videoRenderer"]
                vid = str(vr.get("videoId") or "").strip()
                if not vid or vid in seen_ids:
                    return
                runs = (vr.get("title") or {}).get("runs") or []
                vtitle = "".join(r.get("text", "") for r in runs).strip()
                low_t = vtitle.lower()
                # STRICT filter: MUST be a fragman/tanıtım video AND match the series name!
                if not ("fragman" in low_t or "tanıtım" in low_t):
                    return
                if title_tokens and not all(tok in low_t for tok in title_tokens[:2]):
                    return

                ch_runs = (vr.get("ownerText") or {}).get("runs") or []
                ch_name = "".join(r.get("text", "") for r in ch_runs).strip() or "YouTube"
                pub = (vr.get("publishedTimeText") or {}).get("simpleText", "").strip()
                dur = (vr.get("lengthText") or {}).get("simpleText", "").strip()
                age_h = _parse_age_hours(pub)
                ep_num = _extract_episode_number(vtitle)
                seen_ids.add(vid)
                videos.append({
                    "videoId": vid,
                    "title": vtitle,
                    "source": ch_name,
                    "link": f"https://www.youtube.com/watch?v={vid}",
                    "thumbnail": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
                    "duration": dur,
                    "timeAgo": pub or "Tarih belirsiz",
                    "ageHours": round(age_h, 2) if age_h is not None else None,
                    "episodeNum": ep_num,
                    "tag": "YOUTUBE FRAGMAN",
                })
                return
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for it in obj:
                walk(it)

    walk(data)
    return videos[:limit]


class SeriesTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _storage_path()
        self._seen_path = _seen_yt_path()
        self._series: list[dict[str, Any]] = self._load()
        self._video_cache: dict[str, list[dict[str, Any]]] = {}
        self._seen_video_ids: set[str] = self._load_seen()
        self._last_updated: str = ""
        self._refreshing = False
        self._on_new_fragman: Callable[[str, str, str, str], None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._auto_loop, name="M11YouTubeFragman", daemon=True)

    def start(self, on_new_item: Callable[[str, str, str, str], None] | None = None) -> None:
        self._on_new_fragman = on_new_item
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _load(self) -> list[dict[str, Any]]:
        try:
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list) and raw:
                    return raw
        except Exception:
            pass
        return [dict(s) for s in DEFAULT_SERIES]

    def _load_seen(self) -> set[str]:
        try:
            if self._seen_path.exists():
                raw = json.loads(self._seen_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return {str(x) for x in raw}
        except Exception:
            pass
        return set()

    def _save_seen(self) -> None:
        with self._lock:
            payload = json.dumps(sorted(self._seen_video_ids)[-300:], ensure_ascii=False, indent=2)
        try:
            self._seen_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _save(self) -> None:
        with self._lock:
            payload = json.dumps(self._series, ensure_ascii=False, indent=2)
        try:
            self._path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _auto_loop(self) -> None:
        time.sleep(2.5)
        self.refresh_all(notify_fragmans=True, max_per_series=1)
        while not self._stop.is_set():
            for _ in range(600):  # Check YouTube every 10 minutes
                if self._stop.is_set():
                    return
                time.sleep(1.0)
            self.refresh_all(notify_fragmans=True, max_per_series=2)

    def refresh_all(self, notify_fragmans: bool = True, max_per_series: int = 2) -> dict[str, Any]:
        with self._lock:
            if self._refreshing:
                return self.get_snapshot()
            self._refreshing = True
            series_copy = [dict(s) for s in self._series]

        new_seen = False
        try:
            for s in series_copy:
                sid = s["id"]
                try:
                    vids = _fetch_youtube_fragmans(s["title"], limit=6)
                except Exception:
                    vids = self._video_cache.get(sid, [])

                with self._lock:
                    self._video_cache[sid] = vids

                if vids and notify_fragmans:
                    sent = 0
                    min_ep = int(s.get("watchedEpisode", 0) or 0)
                    for v in vids:
                        vid = v["videoId"]
                        if vid not in self._seen_video_ids:
                            self._seen_video_ids.add(vid)
                            new_seen = True
                            # STRICT RULE 1: Only notify if published within the last 8 hours (never old videos!)
                            age_h = v.get("ageHours")
                            is_fresh = age_h is not None and age_h <= MAX_NOTIFY_AGE_HOURS
                            # STRICT RULE 2: Only notify for episodes STRICTLY AFTER the current/watched episode!
                            ep_num = v.get("episodeNum")
                            is_upcoming_ep = (ep_num is None) or (ep_num > min_ep)
                            if is_fresh and is_upcoming_ep and sent < max_per_series and self._on_new_fragman:
                                dur_txt = f" · {v['duration']}" if v.get("duration") else ""
                                self._on_new_fragman(
                                    f"▶ Yeni Fragman: {s['title']}",
                                    f"{v['title']} ({v['source']}{dur_txt} · {v['timeAgo']})",
                                    "warn",
                                    v["link"],  # Direct https://www.youtube.com/watch?v=... link!
                                )
                                sent += 1
            if new_seen:
                self._save_seen()

            with self._lock:
                self._last_updated = datetime.datetime.now().strftime("%H:%M:%S")
        finally:
            with self._lock:
                self._refreshing = False
        return self.get_snapshot()

    def set_episode(self, series_id: str, episode: int) -> dict[str, Any]:
        with self._lock:
            for s in self._series:
                if s["id"] == series_id:
                    s["watchedEpisode"] = max(0, min(999, int(episode)))
                    break
        self._save()
        return self.get_snapshot()

    def add_series(self, title: str, channel: str = "", day_of_week: int | None = None, episode: int = 1) -> dict[str, Any]:
        clean = title.strip()
        if not clean:
            return self.get_snapshot()
        slug = re.sub(r"[^a-z0-9]+", "-", clean.lower()).strip("-") or f"dizi-{int(time.time())}"
        entry = {
            "id": slug,
            "title": clean,
            "channel": channel.strip() or "TV / Dijital",
            "dayOfWeek": day_of_week if isinstance(day_of_week, int) else None,
            "hour": 20,
            "minute": 0,
            "watchedEpisode": max(0, int(episode)),
            "officialUrl": f"https://www.youtube.com/results?search_query={urllib.parse.quote(clean + ' fragman')}",
            "summary": "YouTube fragman takibine eklendi.",
        }
        with self._lock:
            if not any(s["id"] == slug for s in self._series):
                self._series.append(entry)
        self._save()
        threading.Thread(target=self.refresh_all, args=(True, 1), daemon=True).start()
        return self.get_snapshot()

    def remove_series(self, series_id: str) -> dict[str, Any]:
        with self._lock:
            self._series = [s for s in self._series if s["id"] != series_id]
        self._save()
        return self.get_snapshot()

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            items = []
            for s in self._series:
                air = _compute_next_air(s.get("dayOfWeek"), int(s.get("hour", 20)), int(s.get("minute", 0)))
                items.append({
                    **s,
                    **air,
                    "news": list(self._video_cache.get(s["id"], [])),
                })
            return {
                "refreshing": self._refreshing,
                "lastUpdated": self._last_updated or "Henüz güncellenmedi",
                "series": items,
            }


SERIES_TRACKER = SeriesTracker()
