"""Creator Studio & Multi-Platform Analytics v9.0 for Meleven driver (M11):
- Tracks YouTube, TikTok, Instagram, X (Twitter — including Reposts!), Kick, and Twitch.
- Background Auto-Collector periodically fetches public channel stats & logs changes into a Live Activity Feed.
- Period Analytics: Günlük (day), Haftalık (week), Aylık (month), Yıllık (year) growth & engagement breakdown.
- Persists cleanly in %AppData%\\M11.driver\\creator_studio.json & creator_activity.json.
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from typing import Any
import urllib.parse
import urllib.request

from kick_tracker import fetch_kick_channel_info


def _safe_dir() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def _creator_path() -> Path:
    return _safe_dir() / "creator_studio.json"


def _activity_path() -> Path:
    return _safe_dir() / "creator_activity.json"


_PLAT_META = {
    "youtube": {"label": "YouTube", "icon": "📺", "color": "#ff3d54", "notifUrl": "https://studio.youtube.com/"},
    "tiktok": {"label": "TikTok", "icon": "🎵", "color": "#00f2ea", "notifUrl": "https://www.tiktok.com/tiktokstudio"},
    "instagram": {"label": "Instagram", "icon": "📸", "color": "#e1306c", "notifUrl": "https://www.instagram.com/"},
    "x": {"label": "X (Twitter)", "icon": "𝕏", "color": "#e7e9ea", "notifUrl": "https://x.com/notifications"},
    "kick": {"label": "Kick", "icon": "🟢", "color": "#53fc18", "notifUrl": "https://dashboard.kick.com/"},
    "twitch": {"label": "Twitch", "icon": "🟣", "color": "#9146ff", "notifUrl": "https://dashboard.twitch.tv/"},
}

_PERIOD_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
_PERIOD_LABELS = {"day": "Günlük (Son 24 Saat)", "week": "Haftalık (Son 7 Gün)", "month": "Aylık (Son 30 Gün)", "year": "Yıllık (Son 365 Gün)"}


def _parse_compact_num(raw: str) -> int:
    s = str(raw or "").strip().upper().replace(" ", "").replace(",", ".")
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([KMB])?", s)
    if not m:
        digits = re.sub(r"[^0-9]", "", str(raw or ""))
        return int(digits) if digits else 0
    val = float(m.group(1))
    suf = m.group(2) or ""
    if suf == "K":
        val *= 1_000
    elif suf == "M":
        val *= 1_000_000
    elif suf == "B":
        val *= 1_000_000_000
    return int(round(val))


def _fetch_youtube_public_stats(handle_or_url: str) -> dict[str, Any] | None:
    s = str(handle_or_url or "").strip()
    if not s:
        return None
    if not s.startswith("http"):
        s = f"https://www.youtube.com/@{s.lstrip('@')}"
    try:
        req = urllib.request.Request(
            s,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            html = resp.read(350_000).decode("utf-8", errors="ignore")
        name = ""
        m_n = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html)
        if m_n:
            name = m_n.group(1).strip()
        subs = 0
        m_s = re.search(r'"subscriberCountText":\{"(?:accessibility":\{[^}]+\},)?"simpleText":"([^"]+)"', html)
        if m_s:
            subs = _parse_compact_num(m_s.group(1))
        else:
            m_s2 = re.search(r'([0-9.,]+\s*[KMB]?)\s+subscribers', html, re.I)
            if m_s2:
                subs = _parse_compact_num(m_s2.group(1))
        views = 0
        m_v = re.search(r'"viewCountText":"([0-9,.\s]+)\s*views"', html, re.I)
        if m_v:
            views = _parse_compact_num(m_v.group(1).replace(",", ""))
        avatar = ""
        m_a = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html)
        if m_a:
            avatar = m_a.group(1)
        return {"name": name, "followers": subs, "views": views, "avatar": avatar, "url": s}
    except Exception:
        return None


def _fetch_tiktok_public_stats(handle: str) -> dict[str, Any] | None:
    h = str(handle or "").strip().lstrip("@").split("?")[0].split("/")[-1]
    if not h:
        return None
    url = f"https://www.tiktok.com/@{urllib.parse.quote(h)}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=7.5) as resp:
            html = resp.read(300_000).decode("utf-8", errors="ignore")
        mf = re.search(r'"followerCount"\s*:\s*(\d+)', html)
        ml = re.search(r'"heartCount"\s*:\s*(\d+)', html) or re.search(r'"heart"\s*:\s*(\d+)', html)
        mv = re.search(r'"videoCount"\s*:\s*(\d+)', html)
        if mf or ml:
            return {
                "name": f"@{h}",
                "followers": int(mf.group(1)) if mf else 0,
                "likes": int(ml.group(1)) if ml else 0,
                "posts": int(mv.group(1)) if mv else 0,
                "url": url,
            }
    except Exception:
        pass
    return None


def _fetch_x_public_stats(handle: str) -> dict[str, Any] | None:
    h = str(handle or "").strip().split("?")[0].rstrip("/").split("/")[-1].lstrip("@")
    if not h:
        return None
    url = f"https://x.com/{urllib.parse.quote(h)}"
    res: dict[str, Any] = {}
    # Primary reliable source: FxTwitter public user API (returns exact live follower count & profile name)
    fx_api = f"https://api.fxtwitter.com/{urllib.parse.quote(h)}"
    for attempt in range(2):
        try:
            req = urllib.request.Request(
                fx_api,
                headers={"User-Agent": "MelevenM11/9.3", "Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            u = data.get("user") if isinstance(data, dict) else None
            if isinstance(u, dict):
                # Note: u["likes"] on X user objects is outgoing likes given by the user, NOT received likes
                res = {
                    "name": str(u.get("name") or f"@{h}"),
                    "followers": int(u.get("followers") or 0),
                    "url": str(u.get("url") or url),
                    "avatar": str(u.get("avatar_url") or ""),
                }
                break
        except Exception:
            if attempt == 0:
                time.sleep(0.6)
    # Optional secondary enrichment: public X timeline syndication embed for received likes/reposts/replies
    try:
        t_url = f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{urllib.parse.quote(h)}"
        req2 = urllib.request.Request(t_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req2, timeout=7.5) as r2:
            body = r2.read(450_000).decode("utf-8", errors="ignore")
        m_next = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.S)
        if m_next:
            nd = json.loads(m_next.group(1))
            entries = (((nd.get("props") or {}).get("pageProps") or {}).get("timeline") or {}).get("entries") or []
            tot_likes, tot_rt, tot_rep = 0, 0, 0
            recent_posts: list[dict[str, Any]] = []
            for e in entries[:10]:
                tw = ((e.get("content") or {}).get("tweet")) or {}
                if not tw:
                    continue
                lk = int(tw.get("favorite_count") or 0)
                rt = int(tw.get("retweet_count") or 0)
                rp = int(tw.get("reply_count") or 0)
                tot_likes += lk
                tot_rt += rt
                tot_rep += rp
                txt = str(tw.get("full_text") or tw.get("text") or "").strip()[:120]
                if txt:
                    recent_posts.append({"text": txt, "likes": lk, "reposts": rt, "comments": rp})
            if tot_likes or tot_rt or tot_rep:
                res.setdefault("name", f"@{h}")
                res.setdefault("url", url)
                res["likes"] = tot_likes
                res["reposts"] = tot_rt
                res["comments"] = tot_rep
                res["recentPosts"] = recent_posts[:5]
    except Exception:
        pass
    return res if res else None


class CreatorStudioManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _creator_path()
        self._act_path = _activity_path()
        self._accounts: list[dict[str, Any]] = self._load()
        self._activity: list[dict[str, Any]] = self._load_activity()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._auto_collect_loop, name="M11CreatorCollector", daemon=True)

    def start(self) -> None:
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _auto_collect_loop(self) -> None:
        # Quick initial auto-collect after startup, then every 30 minutes
        if self._stop.wait(6.0):
            return
        while not self._stop.is_set():
            try:
                if self._accounts:
                    self.refresh_all(silent=True)
            except Exception:
                pass
            self._stop.wait(1800.0)

    def _load(self) -> list[dict[str, Any]]:
        try:
            if self._path.is_file():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return [x for x in raw if isinstance(x, dict) and x.get("id")]
        except Exception:
            pass
        return []

    def _load_activity(self) -> list[dict[str, Any]]:
        try:
            if self._act_path.is_file():
                raw = json.loads(self._act_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return [x for x in raw if isinstance(x, dict)][:80]
        except Exception:
            pass
        return []

    def _save_unlocked(self) -> None:
        try:
            self._path.write_text(json.dumps(self._accounts, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _save_activity_unlocked(self) -> None:
        try:
            self._act_path.write_text(json.dumps(self._activity[:80], ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _push_activity_unlocked(self, plat: str, account_name: str, kind: str, message: str, author: str = "") -> None:
        pm = _PLAT_META.get(plat, _PLAT_META["youtube"])
        self._activity.insert(0, {
            "id": f"act_{secrets.token_hex(4)}",
            "platform": plat,
            "platformLabel": pm["label"],
            "platformIcon": pm["icon"],
            "platformColor": pm["color"],
            "accountName": account_name,
            "kind": kind,  # follow | like | comment | repost | update
            "author": author,
            "message": message,
            "at": time.strftime("%d.%m %H:%M"),
            "ts": int(time.time()),
        })
        self._activity = self._activity[:80]
        self._save_activity_unlocked()

    def _period_delta(self, acc: dict[str, Any], days: int) -> dict[str, int]:
        hist = acc.get("history") or []
        if len(hist) < 2:
            return {"followers": 0, "views": 0, "likes": 0, "comments": 0, "reposts": 0}
        cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
        latest = hist[-1]
        base = hist[0]
        for pt in hist:
            if str(pt.get("date") or "") >= cutoff:
                base = pt
                break
        if base is latest and len(hist) >= 2:
            base = hist[-2]
        return {
            "followers": int(latest.get("followers") or 0) - int(base.get("followers") or 0),
            "views": int(latest.get("views") or 0) - int(base.get("views") or 0),
            "likes": int(latest.get("likes") or 0) - int(base.get("likes") or 0),
            "comments": int(latest.get("comments") or 0) - int(base.get("comments") or 0),
            "reposts": int(latest.get("reposts") or 0) - int(base.get("reposts") or 0),
        }

    def _build_analytics_unlocked(self, period: str = "month") -> dict[str, Any]:
        p_key = period if period in _PERIOD_DAYS else "month"
        days = _PERIOD_DAYS[p_key]
        tot_fol = sum(int(a.get("followers") or 0) for a in self._accounts)
        tot_views = sum(int(a.get("views") or 0) for a in self._accounts)
        tot_likes = sum(int(a.get("likes") or 0) for a in self._accounts)
        tot_comm = sum(int(a.get("comments") or 0) for a in self._accounts)
        tot_rep = sum(int(a.get("reposts") or 0) for a in self._accounts)

        d_fol = d_views = d_likes = d_comm = d_rep = 0
        for a in self._accounts:
            dl = self._period_delta(a, days)
            d_fol += dl["followers"]
            d_views += dl["views"]
            d_likes += dl["likes"]
            d_comm += dl["comments"]
            d_rep += dl["reposts"]

        eng_base = tot_views if tot_views > 0 else max(1, tot_fol)
        eng_rate = round(((tot_likes + tot_comm + tot_rep) / float(eng_base)) * 100.0, 2) if (tot_likes + tot_comm + tot_rep) > 0 else 0.0

        insights: list[str] = []
        if not self._accounts:
            insights.append("Başlamak için YouTube, X, TikTok, Instagram veya Kick hesabını ekle.")
        else:
            top_acc = max(self._accounts, key=lambda x: int(x.get("followers") or 0))
            pm = _PLAT_META.get(top_acc.get("platform", "youtube"), _PLAT_META["youtube"])
            insights.append(f"En güçlü platformun: {pm['icon']} {pm['label']} ({top_acc.get('name')}) — {int(top_acc.get('followers') or 0):,} takipçi.")
            insights.append(f"📊 {_PERIOD_LABELS[p_key]} değişim: Takipçi {d_fol:+d} · Beğeni {d_likes:+d} · Yorum {d_comm:+d} · Repost {d_rep:+d}")
            if eng_rate >= 6.0:
                insights.append(f"🔥 Etkileşim oranın çok yüksek (%{eng_rate}) — algoritma paylaşım ivmeni destekliyor!")
            elif eng_rate >= 2.0:
                insights.append(f"✅ Sağlıklı etkileşim oranı (%{eng_rate}) — düzenli kısa içerik ve X flood/repost akışı büyümeyi hızlandırır.")
            elif eng_rate > 0:
                insights.append(f"💡 Etkileşim oranı %{eng_rate} — yorum çağrısı ve düzenli paylaşım saatleriyle etkileşimi artırabilirsin.")

        return {
            "period": p_key,
            "periodLabel": _PERIOD_LABELS[p_key],
            "totalFollowers": tot_fol,
            "totalViews": tot_views,
            "totalLikes": tot_likes,
            "totalComments": tot_comm,
            "totalReposts": tot_rep,
            "deltaFollowers": d_fol,
            "deltaViews": d_views,
            "deltaLikes": d_likes,
            "deltaComments": d_comm,
            "deltaReposts": d_rep,
            "engagementRate": eng_rate,
            "insights": insights,
        }

    def get_snapshot(self, period: str = "month") -> dict[str, Any]:
        p_key = period if period in _PERIOD_DAYS else "month"
        days = _PERIOD_DAYS[p_key]
        with self._lock:
            out = []
            for a in self._accounts:
                pm = _PLAT_META.get(a.get("platform", "youtube"), _PLAT_META["youtube"])
                row = dict(a)
                row.setdefault("reposts", 0)
                row["platformLabel"] = pm["label"]
                row["platformIcon"] = pm["icon"]
                row["platformColor"] = pm["color"]
                row["notifUrl"] = pm["notifUrl"]
                dl = self._period_delta(row, days)
                row["periodDelta"] = dl
                row["deltaFollowers"] = dl["followers"]
                out.append(row)
            analytics = self._build_analytics_unlocked(p_key)
            feed = [dict(x) for x in self._activity[:60]]
        return {"ok": True, "period": p_key, "accounts": out, "analytics": analytics, "activityFeed": feed}

    def _fetch_platform(self, plat: str, handle: str) -> dict[str, Any] | None:
        if plat == "youtube":
            return _fetch_youtube_public_stats(handle)
        if plat == "kick":
            return fetch_kick_channel_info(handle)
        if plat == "tiktok":
            return _fetch_tiktok_public_stats(handle)
        if plat == "x":
            return _fetch_x_public_stats(handle)
        return None

    def add_or_update_account(self, data: dict[str, Any]) -> dict[str, Any]:
        plat = str(data.get("platform") or "youtube").lower()
        if plat not in _PLAT_META:
            plat = "youtube"
        handle = str(data.get("handle") or data.get("name") or "").strip()[:80]
        if not handle:
            return {"ok": False, "error": "Kanal adı veya kullanıcı adı (@handle) gir."}

        followers = max(0, int(data.get("followers") or 0))
        views = max(0, int(data.get("views") or 0))
        likes = max(0, int(data.get("likes") or 0))
        comments = max(0, int(data.get("comments") or 0))
        reposts = max(0, int(data.get("reposts") or 0))
        url = str(data.get("url") or "").strip()
        name = handle

        if followers == 0 and views == 0 and likes == 0:
            fetched = self._fetch_platform(plat, handle)
            if fetched:
                name = fetched.get("name") or handle
                followers = int(fetched.get("followers") or 0)
                views = int(fetched.get("views") or 0)
                likes = int(fetched.get("likes") or 0)
                comments = int(fetched.get("comments") or 0)
                reposts = int(fetched.get("reposts") or 0)
                url = fetched.get("url") or url

        today = datetime.date.today().isoformat()
        aid = str(data.get("id") or "").strip()
        with self._lock:
            existing = next((x for x in self._accounts if x.get("id") == aid), None) if aid else None
            snap_pt = {"date": today, "followers": followers, "views": views, "likes": likes, "comments": comments, "reposts": reposts}
            if existing:
                old_f, old_l, old_c, old_r = int(existing.get("followers") or 0), int(existing.get("likes") or 0), int(existing.get("comments") or 0), int(existing.get("reposts") or 0)
                existing.update({
                    "platform": plat, "handle": handle, "name": name, "url": url,
                    "followers": followers, "views": views, "likes": likes, "comments": comments, "reposts": reposts,
                    "updatedAt": time.strftime("%d.%m %H:%M"),
                })
                hist = existing.setdefault("history", [])
                if hist and hist[-1].get("date") == today:
                    hist[-1] = snap_pt
                else:
                    hist.append(snap_pt)
                    existing["history"] = hist[-365:]
                diffs = []
                if followers > old_f:
                    diffs.append(f"+{followers - old_f} takipçi")
                if likes > old_l:
                    diffs.append(f"+{likes - old_l} beğeni")
                if comments > old_c:
                    diffs.append(f"+{comments - old_c} yorum")
                if reposts > old_r:
                    diffs.append(f"+{reposts - old_r} repost")
                if diffs:
                    self._push_activity_unlocked(plat, name, "update", " · ".join(diffs))
                msg = f"'{name}' istatistikleri güncellendi!"
            else:
                self._accounts.insert(0, {
                    "id": f"cr_{secrets.token_hex(4)}",
                    "platform": plat, "handle": handle, "name": name, "url": url,
                    "followers": followers, "views": views, "likes": likes, "comments": comments, "reposts": reposts,
                    "history": [snap_pt],
                    "updatedAt": time.strftime("%d.%m %H:%M"),
                })
                self._push_activity_unlocked(plat, name, "follow", f"Takibe alındı ({followers:,} takipçi, {likes:,} beğeni, {reposts:,} repost)")
                msg = f"📈 '{name}' ({_PLAT_META[plat]['label']}) eklendi!"
            self._save_unlocked()
        return {"ok": True, "message": msg, **self.get_snapshot()}

    def refresh_account(self, account_id: str, period: str = "month") -> dict[str, Any]:
        with self._lock:
            acc = next((x for x in self._accounts if x.get("id") == account_id), None)
            if not acc:
                return {"ok": False, "error": "Kanal bulunamadı."}
            plat = acc.get("platform", "youtube")
            handle = acc.get("handle", "")

        fetched = self._fetch_platform(plat, handle)
        if not fetched:
            return {"ok": False, "error": "Platform şu an herkese açık veriyi sınırlıyor — ✏️ ile verini güncelleyebilirsin.", **self.get_snapshot(period)}

        today = datetime.date.today().isoformat()
        with self._lock:
            acc = next((x for x in self._accounts if x.get("id") == account_id), None)
            if acc:
                old_f = int(acc.get("followers") or 0)
                old_l = int(acc.get("likes") or 0)
                old_c = int(acc.get("comments") or 0)
                old_r = int(acc.get("reposts") or 0)
                if fetched.get("name"):
                    acc["name"] = fetched["name"]
                if fetched.get("followers") is not None:
                    acc["followers"] = int(fetched["followers"])
                if fetched.get("views"):
                    acc["views"] = int(fetched["views"])
                if fetched.get("likes"):
                    acc["likes"] = int(fetched["likes"])
                if fetched.get("comments"):
                    acc["comments"] = int(fetched["comments"])
                if fetched.get("reposts"):
                    acc["reposts"] = int(fetched["reposts"])
                acc["updatedAt"] = time.strftime("%d.%m %H:%M")

                pt = {
                    "date": today, "followers": acc["followers"], "views": acc.get("views", 0),
                    "likes": acc.get("likes", 0), "comments": acc.get("comments", 0), "reposts": acc.get("reposts", 0),
                }
                hist = acc.setdefault("history", [])
                initial_sync = (old_f == 0 and acc["followers"] > 0)
                if initial_sync and len(hist) == 1 and int(hist[0].get("followers") or 0) == 0:
                    hist[0]["followers"] = acc["followers"]
                elif hist and hist[-1].get("date") == today:
                    hist[-1] = pt
                else:
                    hist.append(pt)
                    acc["history"] = hist[-365:]

                if initial_sync:
                    self._push_activity_unlocked(
                        plat,
                        acc["name"],
                        "follow",
                        f"İlk canlı senkronizasyon: {acc['followers']:,} takipçi (bundan sonraki değişimler otomatik takip edilecek)",
                    )
                else:
                    diffs = []
                    if acc["followers"] != old_f:
                        f_diff = acc["followers"] - old_f
                        diffs.append(f"{f_diff:+d} takipçi")
                    if acc.get("likes", 0) > old_l:
                        diffs.append(f"+{acc['likes'] - old_l} beğeni")
                    if acc.get("comments", 0) > old_c:
                        diffs.append(f"+{acc['comments'] - old_c} yorum")
                    if acc.get("reposts", 0) > old_r:
                        diffs.append(f"+{acc['reposts'] - old_r} repost")
                    if diffs:
                        self._push_activity_unlocked(plat, acc["name"], "update", "Oto-tarama: " + " · ".join(diffs))
                for rp in (fetched.get("recentPosts") or [])[:2]:
                    summary = f"\"{rp['text'][:70]}\" — ❤️ {rp['likes']} · 🔁 {rp['reposts']} · 💬 {rp['comments']}"
                    if not any(x.get("message") == summary for x in self._activity[:15]):
                        self._push_activity_unlocked(plat, acc["name"], "repost", summary)
                self._save_unlocked()
        return {"ok": True, "message": "İstatistikler canlı toplandı!", **self.get_snapshot(period)}

    def refresh_all(self, period: str = "month", silent: bool = False) -> dict[str, Any]:
        with self._lock:
            ids = [str(a.get("id")) for a in self._accounts]
        ok_cnt = 0
        for aid in ids:
            r = self.refresh_account(aid, period=period)
            if r.get("ok"):
                ok_cnt += 1
        snap = self.get_snapshot(period)
        if not silent:
            snap["message"] = f"🔄 {ok_cnt}/{len(ids)} hesap otomatik tarandı ve akış güncellendi!"
        return snap

    def add_activity_note(self, data: dict[str, Any]) -> dict[str, Any]:
        plat = str(data.get("platform") or "x").lower()
        if plat not in _PLAT_META:
            plat = "x"
        kind = str(data.get("kind") or "comment").lower()
        author = str(data.get("author") or "").strip()[:50]
        msg = str(data.get("message") or "").strip()[:220]
        if not msg:
            return {"ok": False, "error": "Yorum / etkileşim notunu yaz!"}
        with self._lock:
            self._push_activity_unlocked(plat, author or _PLAT_META[plat]["label"], kind, msg, author=author)
        return {"ok": True, "message": "Akışa eklendi!", **self.get_snapshot()}

    def delete_account(self, account_id: str) -> dict[str, Any]:
        with self._lock:
            self._accounts = [x for x in self._accounts if x.get("id") != account_id]
            self._save_unlocked()
        return {"ok": True, "message": "Kanal silindi.", **self.get_snapshot()}


CREATOR_STUDIO = CreatorStudioManager()
