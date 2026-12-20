"""YouTube Followed Channels Live Video Tracker & Notifier for Meleven driver (M11):
- Uses official public YouTube Atom RSS feeds (https://www.youtube.com/feeds/videos.xml?channel_id=UC...)
- Accepts @handle, full YouTube channel URL, UC... channel ID, or plain channel name
- Sends notifications ONLY for fresh videos uploaded within the last 10 hours!
- Persists followed channels & seen video IDs in %AppData%/M11.driver/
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
import xml.etree.ElementTree as ET

MAX_VIDEO_NOTIFY_AGE_HOURS = 10.0

UA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}


def _storage_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "yt_channels.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "yt_channels.json"


def _seen_path() -> Path:
    return _storage_path().parent / "yt_channels_seen.json"


def _resolve_channel(query: str) -> dict[str, str] | None:
    """Resolve @handle, YouTube URL, UC... ID, or channel name -> {channelId, name, url}."""
    raw = (query or "").strip()
    if not raw:
        return None

    # Direct UC... channel ID
    m_uc = re.search(r"(UC[A-Za-z0-9_-]{20,26})", raw)
    if m_uc and ("youtube.com/channel/" in raw or raw.startswith("UC")):
        cid = m_uc.group(1)
        return {"channelId": cid, "name": cid, "url": f"https://www.youtube.com/channel/{cid}"}

    # Build candidate URL (direct URL, @handle, or YouTube search for channel)
    if raw.startswith(("http://", "https://")):
        target_url = raw
    elif raw.startswith("@"):
        target_url = f"https://www.youtube.com/{urllib.parse.quote(raw)}"
    else:
        # Try @handle first if no spaces, else YouTube search filtered to channels
        if " " not in raw:
            target_url = f"https://www.youtube.com/@{urllib.parse.quote(raw)}"
        else:
            target_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(raw)}&sp=EgIQAg%253D%253D"

    try:
        req = urllib.request.Request(target_url, headers=UA_HEADERS)
        html = urllib.request.urlopen(req, timeout=8.0).read().decode("utf-8", errors="ignore")
    except Exception:
        # Fallback to YouTube channel search
        try:
            search_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(raw)}&sp=EgIQAg%253D%253D"
            req = urllib.request.Request(search_url, headers=UA_HEADERS)
            html = urllib.request.urlopen(req, timeout=8.0).read().decode("utf-8", errors="ignore")
        except Exception:
            return None

    cid = ""
    for pat in (
        r'"externalId"\s*:\s*"(UC[A-Za-z0-9_-]{20,26})"',
        r'"browseId"\s*:\s*"(UC[A-Za-z0-9_-]{20,26})"',
        r'channel_id=(UC[A-Za-z0-9_-]{20,26})',
        r'/channel/(UC[A-Za-z0-9_-]{20,26})',
    ):
        m = re.search(pat, html)
        if m:
            cid = m.group(1)
            break
    if not cid:
        return None

    name = raw.lstrip("@")
    m_title = re.search(r'<meta\s+property="og:title"\s+content="([^"]+)"', html)
    if m_title and "youtube" not in m_title.group(1).lower():
        name = m_title.group(1).strip()
    return {"channelId": cid, "name": name, "url": f"https://www.youtube.com/channel/{cid}"}


def _format_age(dt_utc: datetime.datetime) -> tuple[float, str]:
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    diff_sec = max(0.0, (now_utc - dt_utc).total_seconds())
    hours = diff_sec / 3600.0
    if diff_sec < 120:
        return (hours, "Az önce")
    if diff_sec < 3600:
        return (hours, f"{int(diff_sec // 60)} dk önce")
    if hours < 24:
        return (hours, f"{int(hours)} sa önce")
    days = int(hours // 24)
    return (hours, f"{days} gün önce")


def _fetch_channel_feed(channel_id: str, limit: int = 2) -> tuple[str, list[dict[str, Any]]]:
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    req = urllib.request.Request(url, headers=UA_HEADERS)
    xml_bytes = urllib.request.urlopen(req, timeout=8.0).read()
    root = ET.fromstring(xml_bytes)
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
        "media": "http://search.yahoo.com/mrss/",
    }
    ch_title = (root.findtext("atom:title", "", ns) or "").strip()
    vids: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns)[:limit]:
        vid = (entry.findtext("yt:videoId", "", ns) or "").strip()
        title = (entry.findtext("atom:title", "", ns) or "").strip()
        pub_s = (entry.findtext("atom:published", "", ns) or "").strip()
        if not vid or not title:
            continue
        age_h = 999.0
        time_ago = ""
        try:
            dt = datetime.datetime.fromisoformat(pub_s.replace("Z", "+00:00"))
            age_h, time_ago = _format_age(dt)
        except Exception:
            pass
        vids.append({
            "videoId": vid,
            "channelId": channel_id,
            "channelName": ch_title or channel_id,
            "title": title,
            "link": f"https://www.youtube.com/watch?v={vid}",
            "thumbnail": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
            "published": pub_s,
            "ageHours": round(age_h, 2),
            "timeAgo": time_ago,
        })
    return (ch_title, vids)


class YouTubeChannelTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _storage_path()
        self._seen_path = _seen_path()
        self._channels: list[dict[str, Any]] = self._load_channels()
        self._seen_ids: set[str] = self._load_seen()
        self._videos_by_channel: dict[str, list[dict[str, Any]]] = {}
        self._last_updated = ""
        self._refreshing = False
        self._on_new_video: Callable[..., None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11YtChannels", daemon=True)

    def _load_channels(self) -> list[dict[str, Any]]:
        try:
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return raw
        except Exception:
            pass
        return []

    def _save_channels(self) -> None:
        with self._lock:
            payload = json.dumps(self._channels, ensure_ascii=False, indent=2)
        try:
            self._path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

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
            payload = json.dumps(sorted(self._seen_ids)[-500:], ensure_ascii=False, indent=2)
        try:
            self._seen_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def start(self, on_new_video: Callable[..., None] | None = None) -> None:
        self._on_new_video = on_new_video
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def add_channel(self, query: str) -> dict[str, Any]:
        resolved = _resolve_channel(query)
        if not resolved:
            return {"ok": False, "error": "YouTube kanalı bulunamadı. Örn: @BarisOzcan veya kanal linkini yapıştır."}
        cid = resolved["channelId"]
        try:
            feed_name, vids = _fetch_channel_feed(cid, limit=2)
            if feed_name:
                resolved["name"] = feed_name
        except Exception:
            vids = []

        with self._lock:
            if not any(c["channelId"] == cid for c in self._channels):
                self._channels.append(resolved)
            self._videos_by_channel[cid] = vids
            # Mark existing videos as seen so adding a channel only notifies future uploads (or <=10h)
            for v in vids:
                self._seen_ids.add(v["videoId"])
        self._save_channels()
        self._save_seen()
        return {"ok": True, "message": f"{resolved['name']} takip listesine eklendi!", **self.get_snapshot()}

    def remove_channel(self, channel_id: str) -> dict[str, Any]:
        with self._lock:
            self._channels = [c for c in self._channels if c["channelId"] != channel_id]
            self._videos_by_channel.pop(channel_id, None)
        self._save_channels()
        return {"ok": True, **self.get_snapshot()}

    def toggle_favorite(self, channel_id: str, favorite: bool | None = None) -> dict[str, Any]:
        cid = (channel_id or "").strip()
        found_name = ""
        new_val = False
        with self._lock:
            for c in self._channels:
                if c.get("channelId") == cid:
                    new_val = (not bool(c.get("favorite", False))) if favorite is None else bool(favorite)
                    c["favorite"] = new_val
                    found_name = c.get("name", cid)
                    break
        if not found_name:
            return {"ok": False, "error": "Kanal bulunamadı.", **self.get_snapshot()}
        self._save_channels()
        return {
            "ok": True,
            "favorite": new_val,
            "channelName": found_name,
            "message": f"{found_name} favorilere eklendi ★" if new_val else f"{found_name} favorilerden çıkarıldı.",
            **self.get_snapshot(),
        }

    def import_channels(self, items: list[dict[str, str]]) -> dict[str, Any]:
        """Bulk-import followed YouTube channels (from Google OAuth subscriptions) cleanly."""
        added = 0
        with self._lock:
            existing = {c["channelId"] for c in self._channels}
            for it in items:
                cid = (it.get("channelId") or "").strip()
                if cid and cid not in existing:
                    self._channels.append({
                        "channelId": cid,
                        "name": (it.get("name") or cid).strip(),
                        "url": it.get("url") or f"https://www.youtube.com/channel/{cid}",
                    })
                    existing.add(cid)
                    added += 1
        if added:
            self._save_channels()
            threading.Thread(target=self.refresh_all, args=(False,), daemon=True).start()
        return {"ok": True, "added": added, **self.get_snapshot()}

    def refresh_all(self, notify: bool = True) -> dict[str, Any]:
        with self._lock:
            if self._refreshing:
                return self.get_snapshot()
            self._refreshing = True
            ch_copy = list(self._channels)

        dirty_seen = False
        dirty_ch = False
        try:
            for ch in ch_copy:
                cid = ch["channelId"]
                try:
                    feed_name, vids = _fetch_channel_feed(cid, limit=2)
                except Exception:
                    continue
                with self._lock:
                    is_fav = False
                    for c in self._channels:
                        if c["channelId"] == cid:
                            is_fav = bool(c.get("favorite", False))
                            if feed_name and c.get("name") != feed_name:
                                c["name"] = feed_name
                                dirty_ch = True
                            break
                    self._videos_by_channel[cid] = vids
                    for v in vids:
                        vid = v["videoId"]
                        if vid not in self._seen_ids:
                            self._seen_ids.add(vid)
                            dirty_seen = True
                            if notify and v.get("ageHours", 999) <= MAX_VIDEO_NOTIFY_AGE_HOURS and self._on_new_video:
                                prefix = "★ Favori Video" if is_fav else "▶ Yeni Video"
                                self._on_new_video(
                                    f"{prefix}: {v['channelName']}",
                                    f"{v['title']} ({v['timeAgo']})",
                                    "info",
                                    v["link"],
                                    is_fav,
                                )
            if dirty_seen:
                self._save_seen()
            if dirty_ch:
                self._save_channels()
            with self._lock:
                self._last_updated = datetime.datetime.now().strftime("%H:%M:%S")
        finally:
            with self._lock:
                self._refreshing = False
        return self.get_snapshot()

    def _loop(self) -> None:
        time.sleep(4.0)
        if self._channels:
            self.refresh_all(notify=True)
        while not self._stop.is_set():
            for _ in range(300):  # Every 5 minutes
                if self._stop.is_set():
                    return
                time.sleep(1.0)
            if self._channels:
                self.refresh_all(notify=True)

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            all_vids: list[dict[str, Any]] = []
            channels_out = []
            fav_count = 0
            for c in self._channels:
                is_fav = bool(c.get("favorite", False))
                if is_fav:
                    fav_count += 1
                raw_vids = list(self._videos_by_channel.get(c["channelId"], []))[:2]
                vids = [{**v, "favorite": is_fav} for v in raw_vids]
                all_vids.extend(vids)
                channels_out.append({**c, "favorite": is_fav, "latestVideo": vids[0] if vids else None, "videos": vids})
            channels_out.sort(key=lambda x: (0 if x["favorite"] else 1, (x.get("name") or "").lower()))
            all_vids.sort(key=lambda x: (0 if x.get("favorite") else 1, x.get("ageHours", 999)))
            return {
                "refreshing": self._refreshing,
                "lastUpdated": self._last_updated or "--",
                "favoriteCount": fav_count,
                "channels": channels_out,
                "latestVideos": all_vids[:36],
            }


YOUTUBE_CHANNELS = YouTubeChannelTracker()
