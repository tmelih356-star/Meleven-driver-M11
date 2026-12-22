"""Creator Studio & Multi-Platform Analytics (#17) for Meleven driver (M11):
- Dedicated studio for content creators across YouTube, TikTok, Instagram, Kick, and Twitch.
- Auto-fetches public channel statistics where exposed (YouTube channel / Kick API / TikTok / Instagram)
  AND supports daily analytics snapshots so creators can track followers, views, likes, comments,
  engagement rate %, and growth trends over time!
- Persists cleanly in %AppData%\\M11.driver\\creator_studio.json.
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


def _creator_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "creator_studio.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "creator_studio.json"


_PLAT_META = {
    "youtube": {"label": "YouTube", "icon": "📺", "color": "#ff3d54"},
    "tiktok": {"label": "TikTok", "icon": "🎵", "color": "#00f2ea"},
    "instagram": {"label": "Instagram", "icon": "📸", "color": "#e1306c"},
    "kick": {"label": "Kick", "icon": "🟢", "color": "#53fc18"},
    "twitch": {"label": "Twitch", "icon": "🟣", "color": "#9146ff"},
}


def _parse_compact_num(raw: str) -> int:
    s = str(raw or "").strip().upper().replace(" ", "").replace(",", ".")
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([KMBB])?", s)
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


class CreatorStudioManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _creator_path()
        self._accounts: list[dict[str, Any]] = self._load()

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
            self._path.write_text(json.dumps(self._accounts, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _build_analytics_unlocked(self) -> dict[str, Any]:
        tot_fol = sum(int(a.get("followers") or 0) for a in self._accounts)
        tot_views = sum(int(a.get("views") or 0) for a in self._accounts)
        tot_likes = sum(int(a.get("likes") or 0) for a in self._accounts)
        tot_comm = sum(int(a.get("comments") or 0) for a in self._accounts)

        eng_base = tot_views if tot_views > 0 else max(1, tot_fol)
        eng_rate = round(((tot_likes + tot_comm) / float(eng_base)) * 100.0, 2) if (tot_likes + tot_comm) > 0 else 0.0

        insights: list[str] = []
        if not self._accounts:
            insights.append("Başlamak için YouTube, TikTok, Instagram veya Kick kanalını ekle.")
        else:
            top_acc = max(self._accounts, key=lambda x: int(x.get("followers") or 0))
            pm = _PLAT_META.get(top_acc.get("platform", "youtube"), _PLAT_META["youtube"])
            insights.append(f"En güçlü platformun: {pm['icon']} {pm['label']} ({top_acc.get('name')}) — {int(top_acc.get('followers') or 0):,} takipçi/abone.")
            if eng_rate >= 6.0:
                insights.append(f"🔥 Etkileşim oranın çok yüksek (%{eng_rate}) — algoritma paylaşım ivmeni destekliyor!")
            elif eng_rate >= 2.0:
                insights.append(f"✅ Sağlıklı etkileşim oranı (%{eng_rate}) — düzenli kısa içerik (Shorts/Reels) büyümeyi hızlandırır.")
            elif eng_rate > 0:
                insights.append(f"💡 Etkileşim oranı %{eng_rate} — yorum çağrısı ve ilk 3 saniye kancalarıyla etkileşimi artırabilirsin.")

            # Growth delta from history
            growth_total = 0
            for a in self._accounts:
                hist = a.get("history") or []
                if len(hist) >= 2:
                    growth_total += int(hist[-1].get("followers") or 0) - int(hist[0].get("followers") or 0)
            if growth_total > 0:
                insights.append(f"📈 Kayıtlı geçmişte toplam +{growth_total:,} net takipçi/abone artışı yakaladın!")

        return {
            "totalFollowers": tot_fol,
            "totalViews": tot_views,
            "totalLikes": tot_likes,
            "totalComments": tot_comm,
            "engagementRate": eng_rate,
            "insights": insights,
        }

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            out = []
            for a in self._accounts:
                pm = _PLAT_META.get(a.get("platform", "youtube"), _PLAT_META["youtube"])
                row = dict(a)
                row["platformLabel"] = pm["label"]
                row["platformIcon"] = pm["icon"]
                row["platformColor"] = pm["color"]
                hist = row.get("history") or []
                row["deltaFollowers"] = (int(hist[-1].get("followers") or 0) - int(hist[-2].get("followers") or 0)) if len(hist) >= 2 else 0
                out.append(row)
            analytics = self._build_analytics_unlocked()
        return {"ok": True, "accounts": out, "analytics": analytics}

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
        url = str(data.get("url") or "").strip()
        name = handle

        # Try live auto-fetch if user didn't enter manual stats
        if followers == 0 and views == 0:
            if plat == "youtube":
                yt = _fetch_youtube_public_stats(handle)
                if yt:
                    name = yt.get("name") or handle
                    followers = int(yt.get("followers") or 0)
                    views = int(yt.get("views") or 0)
                    url = yt.get("url") or url
            elif plat == "kick":
                kc = fetch_kick_channel_info(handle)
                if kc:
                    name = kc.get("name") or handle
                    followers = int(kc.get("followers") or 0)
                    url = kc.get("url") or url
            elif plat == "tiktok":
                tt = _fetch_tiktok_public_stats(handle)
                if tt:
                    name = tt.get("name") or handle
                    followers = int(tt.get("followers") or 0)
                    likes = int(tt.get("likes") or 0)
                    url = tt.get("url") or url

        today = datetime.date.today().isoformat()
        aid = str(data.get("id") or "").strip()
        with self._lock:
            existing = next((x for x in self._accounts if x.get("id") == aid), None) if aid else None
            snap_pt = {"date": today, "followers": followers, "views": views, "likes": likes, "comments": comments}
            if existing:
                existing.update({
                    "platform": plat, "handle": handle, "name": name, "url": url,
                    "followers": followers, "views": views, "likes": likes, "comments": comments,
                    "updatedAt": time.strftime("%d.%m %H:%M"),
                })
                hist = existing.setdefault("history", [])
                if hist and hist[-1].get("date") == today:
                    hist[-1] = snap_pt
                else:
                    hist.append(snap_pt)
                    existing["history"] = hist[-30:]
                msg = f"'{name}' istatistikleri güncellendi!"
            else:
                self._accounts.insert(0, {
                    "id": f"cr_{secrets.token_hex(4)}",
                    "platform": plat,
                    "handle": handle,
                    "name": name,
                    "url": url,
                    "followers": followers,
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "history": [snap_pt],
                    "updatedAt": time.strftime("%d.%m %H:%M"),
                })
                msg = f"📈 '{name}' ({_PLAT_META[plat]['label']}) İçerik Üretici Stüdyosu'na eklendi!"
            self._save_unlocked()
        return {"ok": True, "message": msg, **self.get_snapshot()}

    def refresh_account(self, account_id: str) -> dict[str, Any]:
        with self._lock:
            acc = next((x for x in self._accounts if x.get("id") == account_id), None)
            if not acc:
                return {"ok": False, "error": "Kanal bulunamadı."}
            plat = acc.get("platform", "youtube")
            handle = acc.get("handle", "")

        fetched: dict[str, Any] | None = None
        if plat == "youtube":
            fetched = _fetch_youtube_public_stats(handle)
        elif plat == "kick":
            fetched = fetch_kick_channel_info(handle)
        elif plat == "tiktok":
            fetched = _fetch_tiktok_public_stats(handle)

        if not fetched:
            return {"ok": False, "error": "Platform şu an otomatik okumayı sınırlıyor — 'Güncelle' ile anlık verini elle girebilirsin.", **self.get_snapshot()}

        today = datetime.date.today().isoformat()
        with self._lock:
            acc = next((x for x in self._accounts if x.get("id") == account_id), None)
            if acc:
                if fetched.get("name"):
                    acc["name"] = fetched["name"]
                if fetched.get("followers"):
                    acc["followers"] = int(fetched["followers"])
                if fetched.get("views"):
                    acc["views"] = int(fetched["views"])
                if fetched.get("likes"):
                    acc["likes"] = int(fetched["likes"])
                acc["updatedAt"] = time.strftime("%d.%m %H:%M")
                pt = {"date": today, "followers": acc["followers"], "views": acc["views"], "likes": acc["likes"], "comments": acc.get("comments", 0)}
                hist = acc.setdefault("history", [])
                if hist and hist[-1].get("date") == today:
                    hist[-1] = pt
                else:
                    hist.append(pt)
                self._save_unlocked()
        return {"ok": True, "message": "İstatistikler canlı güncellendi!", **self.get_snapshot()}

    def delete_account(self, account_id: str) -> dict[str, Any]:
        with self._lock:
            self._accounts = [x for x in self._accounts if x.get("id") != account_id]
            self._save_unlocked()
        return {"ok": True, "message": "Kanal silindi.", **self.get_snapshot()}


CREATOR_STUDIO = CreatorStudioManager()
