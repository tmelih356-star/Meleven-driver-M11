"""Kick Live Stream Tracker & Favorite Streamer PC Notifications (#22) for Meleven driver (M11):
- Connects your Kick username (and lets you add/import Kick streamers by slug).
- Polls Kick API for live status, stream title, game/category, viewer count, and thumbnail.
- Supports ★ Favorites + 'Only notify favorites' toggle (default ON) so PC notifications
  fire ONLY for your favorite streamers going live!
- Persists cleanly in %AppData%\\M11.driver\\kick_tracker.json.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable
import urllib.error
import urllib.parse
import urllib.request


def _kick_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "kick_tracker.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "kick_tracker.json"


def _clean_slug(raw: str) -> str:
    s = str(raw or "").strip()
    s = re.sub(r"^https?://(www\.)?kick\.com/", "", s, flags=re.I)
    s = s.split("?")[0].split("/")[0].strip().lstrip("@")
    return re.sub(r"[^a-zA-Z0-9_\-]", "", s).lower()


def _kick_get_json(url: str, timeout: float = 8.0) -> Any:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
            "Referer": "https://kick.com/",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def fetch_kick_channel_info(slug: str) -> dict[str, Any] | None:
    cl = _clean_slug(slug)
    if not cl:
        return None
    for ver in ("v2", "v1"):
        try:
            d = _kick_get_json(f"https://kick.com/api/{ver}/channels/{urllib.parse.quote(cl)}", timeout=7.5)
            if isinstance(d, dict) and (d.get("slug") or d.get("id")):
                user = d.get("user") if isinstance(d.get("user"), dict) else {}
                ls = d.get("livestream") if isinstance(d.get("livestream"), dict) else None
                cats = (ls.get("categories") or []) if ls else []
                cat_name = str(cats[0].get("name") or "") if cats and isinstance(cats[0], dict) else ""
                thumb_obj = ls.get("thumbnail") if ls else None
                thumb = str(thumb_obj.get("url") or "") if isinstance(thumb_obj, dict) else (str(thumb_obj or ""))
                return {
                    "slug": str(d.get("slug") or cl).lower(),
                    "name": str(user.get("username") or d.get("slug") or cl),
                    "avatar": str(user.get("profile_pic") or ""),
                    "followers": int(d.get("followers_count") or d.get("followersCount") or 0),
                    "isLive": bool(ls and ls.get("is_live", True)),
                    "streamTitle": str((ls or {}).get("session_title") or ""),
                    "viewers": int((ls or {}).get("viewer_count") or 0),
                    "category": cat_name,
                    "thumbnail": thumb,
                    "url": f"https://kick.com/{str(d.get('slug') or cl)}",
                }
        except Exception:
            continue
    return None


class KickTrackerService:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._path = _kick_path()
        self._account_username: str = ""
        self._only_favorites_notify: bool = True
        self._channels: list[dict[str, Any]] = []
        self._prev_live: set[str] = set()
        self._last_sync_at: str = ""
        self._on_live: Callable[[str, str, str], None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11KickTracker", daemon=True)
        self._load()

    def _load(self) -> None:
        try:
            if self._path.is_file():
                d = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    self._account_username = str(d.get("accountUsername") or "")
                    self._only_favorites_notify = bool(d.get("onlyFavoritesNotify", True))
                    self._channels = [c for c in (d.get("channels") or []) if isinstance(c, dict) and c.get("slug")]
                    self._prev_live = {c["slug"] for c in self._channels if c.get("isLive")}
        except Exception:
            pass

    def _save_unlocked(self) -> None:
        try:
            payload = {
                "accountUsername": self._account_username,
                "onlyFavoritesNotify": self._only_favorites_notify,
                "channels": self._channels,
            }
            self._path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def start(self, on_live: Callable[[str, str, str], None] | None = None) -> None:
        self._on_live = on_live
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            chans = sorted(
                [dict(c) for c in self._channels],
                key=lambda x: (0 if x.get("isLive") else 1, 0 if x.get("favorite") else 1, str(x.get("name") or "").lower()),
            )
            live_cnt = sum(1 for c in chans if c.get("isLive"))
            return {
                "ok": True,
                "accountUsername": self._account_username,
                "onlyFavoritesNotify": self._only_favorites_notify,
                "channels": chans,
                "liveCount": live_cnt,
                "totalCount": len(chans),
                "lastSyncAt": self._last_sync_at or "--",
            }

    def connect_account(self, username: str) -> dict[str, Any]:
        slug = _clean_slug(username)
        if not slug:
            return {"ok": False, "error": "Geçerli bir Kick kullanıcı adı gir."}
        with self._lock:
            self._account_username = slug
            self._save_unlocked()

        # Attempt to pull public followed channels if exposed by Kick API
        imported = 0
        for ep in (
            f"https://kick.com/api/v2/channels/{urllib.parse.quote(slug)}/following",
            f"https://kick.com/api/v1/users/{urllib.parse.quote(slug)}/following",
        ):
            try:
                res = _kick_get_json(ep, timeout=6.0)
                rows = res if isinstance(res, list) else (res.get("channels") or res.get("data") or [] if isinstance(res, dict) else [])
                for r in rows[:40]:
                    if not isinstance(r, dict):
                        continue
                    cslug = _clean_slug(r.get("slug") or r.get("channel_slug") or (r.get("channel") or {}).get("slug") or "")
                    if cslug:
                        self._upsert_channel_slug(cslug, fav=False)
                        imported += 1
                if imported > 0:
                    break
            except Exception:
                continue

        if imported > 0:
            self.refresh_all(notify=False)
            msg = f"Kick hesabı (@{slug}) bağlandı ve {imported} takip edilen kanal aktarıldı!"
        else:
            msg = f"Kick hesabı (@{slug}) bağlandı! (Kick gizlilik ayarı takip listesini gizliyorsa aşağıdan yayıncı adı yazarak 1 tıkla ekleyebilirsin.)"
        return {"ok": True, "imported": imported, "message": msg, **self.get_snapshot()}

    def _upsert_channel_slug(self, slug: str, fav: bool = False) -> dict[str, Any] | None:
        cl = _clean_slug(slug)
        if not cl:
            return None
        with self._lock:
            for c in self._channels:
                if c.get("slug") == cl:
                    if fav:
                        c["favorite"] = True
                    return c
            entry = {
                "slug": cl,
                "name": cl,
                "avatar": "",
                "followers": 0,
                "isLive": False,
                "streamTitle": "",
                "viewers": 0,
                "category": "",
                "thumbnail": "",
                "url": f"https://kick.com/{cl}",
                "favorite": fav,
            }
            self._channels.append(entry)
            self._save_unlocked()
            return entry

    def add_channel(self, raw_slug: str, favorite: bool = False) -> dict[str, Any]:
        # Support comma-separated bulk add too (e.g. "elraenn, wtcn, jahrein")
        parts = [p.strip() for p in re.split(r"[,;\n]+", str(raw_slug or "")) if p.strip()]
        if not parts:
            return {"ok": False, "error": "Yayıncı adı veya Kick linki gir."}
        added_names: list[str] = []
        for p in parts[:15]:
            cl = _clean_slug(p)
            if not cl:
                continue
            info = fetch_kick_channel_info(cl)
            entry = self._upsert_channel_slug(cl, fav=favorite)
            if entry and info:
                with self._lock:
                    entry.update(info)
                    if favorite:
                        entry["favorite"] = True
                    if entry.get("isLive"):
                        self._prev_live.add(entry["slug"])
                    self._save_unlocked()
                added_names.append(info["name"])
            elif entry:
                added_names.append(cl)
        if not added_names:
            return {"ok": False, "error": "Geçerli Kick kanalı bulunamadı."}
        return {"ok": True, "message": f"Kick kanalı eklendi: {', '.join(added_names)}", **self.get_snapshot()}

    def toggle_favorite(self, slug: str) -> dict[str, Any]:
        cl = _clean_slug(slug)
        with self._lock:
            for c in self._channels:
                if c.get("slug") == cl:
                    c["favorite"] = not bool(c.get("favorite"))
                    nm = c.get("name") or cl
                    fav = c["favorite"]
                    self._save_unlocked()
                    return {"ok": True, "message": f"{nm} {'★ favorilere eklendi' if fav else 'favorilerden çıkarıldı'}.", **self.get_snapshot()}
        return {"ok": False, "error": "Kanal bulunamadı."}

    def remove_channel(self, slug: str) -> dict[str, Any]:
        cl = _clean_slug(slug)
        with self._lock:
            self._channels = [c for c in self._channels if c.get("slug") != cl]
            self._prev_live.discard(cl)
            self._save_unlocked()
        return {"ok": True, "message": f"{cl} kaldırıldı.", **self.get_snapshot()}

    def set_notify_prefs(self, only_favorites: bool) -> dict[str, Any]:
        with self._lock:
            self._only_favorites_notify = bool(only_favorites)
            self._save_unlocked()
        return {
            "ok": True,
            "message": "Sadece ★ Favori Kick yayıncıları için bildirim gelecek." if self._only_favorites_notify else "Tüm takip edilen Kick yayıncıları için bildirim açıldı.",
            **self.get_snapshot(),
        }

    def refresh_all(self, notify: bool = True) -> dict[str, Any]:
        with self._lock:
            slugs = [c["slug"] for c in self._channels]
            only_fav = self._only_favorites_notify
        if not slugs:
            return self.get_snapshot()

        newly_live: list[dict[str, Any]] = []
        for sl in slugs:
            info = fetch_kick_channel_info(sl)
            if not info:
                continue
            with self._lock:
                target = next((c for c in self._channels if c.get("slug") == sl), None)
                if not target:
                    continue
                was_live = sl in self._prev_live
                target.update(info)
                is_live = bool(info.get("isLive"))
                if is_live:
                    self._prev_live.add(sl)
                    if notify and not was_live:
                        if (not only_fav) or bool(target.get("favorite")):
                            newly_live.append(dict(target))
                else:
                    self._prev_live.discard(sl)

        with self._lock:
            self._last_sync_at = time.strftime("%H:%M")
            self._save_unlocked()

        for ch in newly_live:
            if self._on_live:
                try:
                    t_title = f"🟢 Kick Canlı: {ch['name']}"
                    t_msg = f"{ch.get('streamTitle') or 'Yayında!'} ({ch.get('category') or 'Kick'} · {ch.get('viewers', 0)} izleyici)"
                    self._on_live(t_title, t_msg, ch.get("url") or f"https://kick.com/{ch['slug']}")
                except Exception:
                    pass
        return self.get_snapshot()

    def _loop(self) -> None:
        self._stop.wait(12.0)
        while not self._stop.is_set():
            try:
                self.refresh_all(notify=True)
            except Exception:
                pass
            self._stop.wait(75.0)


KICK_TRACKER = KickTrackerService()
