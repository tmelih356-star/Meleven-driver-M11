"""Creator Studio & Multi-Platform Analytics v11.0 for Meleven driver (M11):
- Tracks all 6 platforms with live-verified 2026 extractors:
  YouTube (InnerTube + RSS), TikTok (SSR Link-Preview Meta), Instagram (Profile Meta),
  X / Twitter (Official Guest GraphQL + FxTwitter fallback), Kick (Public API), Twitch (Public GQL).
- Offline-Aware Background Collector:
  Continues monitoring & queuing local snapshots while internet is offline, watches connectivity
  every 15 seconds, and the instant internet reconnects, automatically collects all channel updates
  and presents an "Offline Period Collected Report" banner + Live Activity Feed log!
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import re
import secrets
import socket
import threading
import time
from typing import Any
import urllib.parse
import urllib.request

from kick_tracker import fetch_kick_channel_info

_UA_CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
_X_PUBLIC_BEARER = "Bearer AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"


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


def _offline_state_path() -> Path:
    return _safe_dir() / "creator_offline_state.json"


_PLAT_META = {
    "youtube": {"label": "YouTube", "icon": "📺", "color": "#ff3d54", "notifUrl": "https://studio.youtube.com/"},
    "tiktok": {"label": "TikTok", "icon": "🎵", "color": "#00f2ea", "notifUrl": "https://www.tiktok.com/tiktokstudio"},
    "instagram": {"label": "Instagram", "icon": "📸", "color": "#e1306c", "notifUrl": "https://www.instagram.com/"},
    "x": {"label": "X (Twitter)", "icon": "𝕏", "color": "#e7e9ea", "notifUrl": "https://x.com/notifications"},
    "kick": {"label": "Kick", "icon": "🟢", "color": "#53fc18", "notifUrl": "https://dashboard.kick.com/"},
    "twitch": {"label": "Twitch", "icon": "🟣", "color": "#9146ff", "notifUrl": "https://dashboard.twitch.tv/"},
}

_PERIOD_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
_PERIOD_LABELS = {
    "day": "Günlük (Son 24 Saat)",
    "week": "Haftalık (Son 7 Gün)",
    "month": "Aylık (Son 30 Gün)",
    "year": "Yıllık (Son 365 Gün)",
}


def _check_internet_alive(timeout: float = 2.5) -> bool:
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53)):
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except Exception:
            continue
    return False


def _parse_compact_num(raw: str) -> int:
    s = str(raw or "").strip().upper().replace(" ", "")
    # Distinguish "4,178" (thousands separator) vs "98.2M" / "1,5M" (decimal compact)
    m_suf = re.search(r"([0-9][0-9.,]*)\s*([KMB])\b", s)
    if m_suf:
        num_s = m_suf.group(1).replace(",", ".")
        # If multiple dots exist, keep only last as decimal
        if num_s.count(".") > 1:
            parts = num_s.split(".")
            num_s = "".join(parts[:-1]) + "." + parts[-1]
        val = float(num_s)
        suf = m_suf.group(2)
        if suf == "K":
            val *= 1_000
        elif suf == "M":
            val *= 1_000_000
        elif suf == "B":
            val *= 1_000_000_000
        return int(round(val))
    digits = re.sub(r"[^0-9]", "", s)
    return int(digits) if digits else 0


# ==================== 1. YOUTUBE (INNERTUBE + OFFICIAL RSS) ====================
def _fetch_youtube_public_stats(handle_or_url: str) -> dict[str, Any] | None:
    s = str(handle_or_url or "").strip()
    if not s:
        return None
    if not s.startswith("http"):
        if s.startswith("UC") and len(s) >= 22 and "/" not in s and "@" not in s:
            s = f"https://www.youtube.com/channel/{s}"
        else:
            s = f"https://www.youtube.com/@{s.lstrip('@')}"

    ctx = {"client": {"clientName": "WEB", "clientVersion": "2.20250312.01.00", "hl": "en", "gl": "US"}}
    hdr = {"Content-Type": "application/json", "User-Agent": _UA_CHROME}
    browse_id = ""
    m_cid = re.search(r"youtube\.com/channel/(UC[A-Za-z0-9_-]{20,})", s)
    if m_cid:
        browse_id = m_cid.group(1)
    else:
        try:
            r_res = urllib.request.Request(
                "https://www.youtube.com/youtubei/v1/navigation/resolve_url?prettyPrint=false",
                data=json.dumps({"context": ctx, "url": s}).encode("utf-8"),
                headers=hdr,
            )
            with urllib.request.urlopen(r_res, timeout=8.0) as resp:
                d_res = json.loads(resp.read().decode("utf-8", errors="ignore"))
            browse_id = str(((d_res.get("endpoint") or {}).get("browseEndpoint") or {}).get("browseId") or "")
        except Exception:
            pass

    name = ""
    subs = 0
    views = 0
    likes = 0
    latest_vid = ""

    if browse_id.startswith("UC"):
        try:
            rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={urllib.parse.quote(browse_id)}"
            with urllib.request.urlopen(urllib.request.Request(rss_url, headers={"User-Agent": _UA_CHROME}), timeout=8.0) as r_rss:
                rss = r_rss.read().decode("utf-8", errors="ignore")
            m_t = re.search(r"<title>([^<]+)</title>", rss)
            if m_t:
                name = m_t.group(1).strip()
            m_v = re.search(r"<yt:videoId>([^<]+)</yt:videoId>", rss)
            if m_v:
                latest_vid = m_v.group(1).strip()
            v_list = [int(x) for x in re.findall(r'views="(\d+)"', rss)]
            l_list = [int(x) for x in re.findall(r'count="(\d+)"', rss)]
            if v_list:
                views = sum(v_list)
            if l_list:
                likes = sum(l_list)
        except Exception:
            pass

    if latest_vid:
        try:
            r_nx = urllib.request.Request(
                "https://www.youtube.com/youtubei/v1/next?prettyPrint=false",
                data=json.dumps({"context": ctx, "videoId": latest_vid}).encode("utf-8"),
                headers=hdr,
            )
            with urllib.request.urlopen(r_nx, timeout=8.0) as resp:
                ntxt = resp.read().decode("utf-8", errors="ignore")
            idx_own = ntxt.find('"videoOwnerRenderer"')
            if idx_own >= 0:
                own_chunk = ntxt[idx_own:idx_own + 3500]
                m_sub = re.search(r'"subscriberCountText"\s*:\s*\{.*?"simpleText"\s*:\s*"([^"]+)"', own_chunk)
                if m_sub:
                    subs = _parse_compact_num(m_sub.group(1))
        except Exception:
            pass

    if subs == 0 or not name:
        try:
            sep = "&" if "?" in s else "?"
            req = urllib.request.Request(
                f"{s}{sep}hl=en",
                headers={"User-Agent": _UA_CHROME, "Accept-Language": "en-US,en;q=0.9", "Cookie": "CONSENT=YES+cb; SOCS=CAI"},
            )
            with urllib.request.urlopen(req, timeout=9.0) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            if not name:
                m_n = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html)
                if m_n:
                    name = m_n.group(1).strip()
            if subs == 0:
                m_s = re.search(r'([0-9.,]+\s*[KMB]?)\s+subscribers', html, re.I)
                if m_s:
                    subs = _parse_compact_num(m_s.group(1))
        except Exception:
            pass

    if name or subs or views or likes:
        return {"name": name or handle_or_url, "followers": subs, "views": views, "likes": likes, "url": s}
    return None


# ==================== 2. TIKTOK (LINK-PREVIEW SSR META) ====================
def _fetch_tiktok_public_stats(handle: str) -> dict[str, Any] | None:
    h = str(handle or "").strip().split("?")[0].rstrip("/").split("/")[-1].lstrip("@")
    if not h:
        return None
    url = f"https://www.tiktok.com/@{urllib.parse.quote(h)}"
    for ua in ("facebookexternalhit/1.1", "Twitterbot/1.0", _UA_CHROME):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                html = resp.read(500_000).decode("utf-8", errors="ignore")
            mf = re.search(r'"followerCount"\s*:\s*(\d+)', html)
            ml = re.search(r'"heartCount"\s*:\s*(\d+)', html) or re.search(r'"heart"\s*:\s*(\d+)', html)
            if mf or ml:
                return {
                    "name": f"@{h}",
                    "followers": int(mf.group(1)) if mf else 0,
                    "likes": int(ml.group(1)) if ml else 0,
                    "url": url,
                }
            # Parse og:description: "@user 98.2m Followers, 2 Following, 473.7m Likes"
            m_fol = re.search(r"([0-9][0-9.,]*\s*[KMB]?)\s+Followers", html, re.I)
            m_lik = re.search(r"([0-9][0-9.,]*\s*[KMB]?)\s+Likes", html, re.I)
            if m_fol or m_lik:
                m_t = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html)
                disp = m_t.group(1).split("(")[0].strip() if m_t else f"@{h}"
                return {
                    "name": disp or f"@{h}",
                    "followers": _parse_compact_num(m_fol.group(1)) if m_fol else 0,
                    "likes": _parse_compact_num(m_lik.group(1)) if m_lik else 0,
                    "url": url,
                }
        except Exception:
            continue
    return None


# ==================== 3. INSTAGRAM (PUBLIC PROFILE META) ====================
def _fetch_instagram_public_stats(handle: str) -> dict[str, Any] | None:
    h = str(handle or "").strip().split("?")[0].rstrip("/").split("/")[-1].lstrip("@")
    if not h:
        return None
    url = f"https://www.instagram.com/{urllib.parse.quote(h)}/"
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": _UA_CHROME,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Sec-Fetch-Mode": "navigate",
            },
        )
        with urllib.request.urlopen(req, timeout=9.0) as resp:
            html = resp.read(650_000).decode("utf-8", errors="ignore")
        ogd = (
            re.search(r'<meta[^>]+property="og:description"[^>]+content="([^"]+)"', html)
            or re.search(r'<meta[^>]+name="description"[^>]+content="([^"]+)"', html)
        )
        if ogd:
            desc = ogd.group(1)
            m_fol = re.search(r"([0-9][0-9.,]*\s*[KMB]?)\s+Followers", desc, re.I)
            if m_fol:
                ogt = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html)
                disp = ogt.group(1).split("(")[0].strip() if ogt else f"@{h}"
                return {
                    "name": disp or f"@{h}",
                    "followers": _parse_compact_num(m_fol.group(1)),
                    "url": url,
                }
    except Exception:
        pass
    return None


# ==================== 4. X / TWITTER (OFFICIAL GUEST GRAPHQL + FXTWITTER) ====================
def _fetch_x_public_stats(handle: str) -> dict[str, Any] | None:
    h = str(handle or "").strip().split("?")[0].rstrip("/").split("/")[-1].lstrip("@")
    if not h:
        return None
    url = f"https://x.com/{urllib.parse.quote(h)}"
    res: dict[str, Any] = {}

    # Primary: Official X Web Guest Token + UserByScreenName GraphQL (exact real-time followers & tweets!)
    try:
        g_req = urllib.request.Request(
            "https://api.x.com/1.1/guest/activate.json",
            data=b"",
            headers={"Authorization": _X_PUBLIC_BEARER, "User-Agent": _UA_CHROME},
        )
        with urllib.request.urlopen(g_req, timeout=7.5) as g_resp:
            gt = str(json.loads(g_resp.read().decode("utf-8", errors="ignore")).get("guest_token") or "")
        if gt:
            vars_j = json.dumps({"screen_name": h, "withSafetyModeUserFields": True})
            feats_j = json.dumps({
                "hidden_profile_subscriptions_enabled": True,
                "rweb_tipjar_consumption_enabled": True,
                "responsive_web_graphql_exclude_directive_enabled": True,
                "verified_phone_label_enabled": False,
                "highlights_tweets_tab_ui_enabled": True,
                "responsive_web_twitter_article_notes_tab_enabled": True,
                "subscriptions_feature_can_gift_premium": True,
                "creator_subscriptions_tweet_preview_api_enabled": True,
                "responsive_web_graphql_skip_user_profile_image_extensions_enabled": False,
                "responsive_web_graphql_timeline_navigation_enabled": True,
            })
            q_url = (
                f"https://api.x.com/graphql/xc8f1g7BYqr6VTzTbvNlGw/UserByScreenName"
                f"?variables={urllib.parse.quote(vars_j)}&features={urllib.parse.quote(feats_j)}"
            )
            u_req = urllib.request.Request(
                q_url,
                headers={
                    "Authorization": _X_PUBLIC_BEARER,
                    "x-guest-token": gt,
                    "User-Agent": _UA_CHROME,
                    "Content-Type": "application/json",
                },
            )
            with urllib.request.urlopen(u_req, timeout=8.0) as u_resp:
                ud = json.loads(u_resp.read().decode("utf-8", errors="ignore"))
            leg = ((((ud.get("data") or {}).get("user") or {}).get("result") or {}).get("legacy")) or {}
            if leg and ("followers_count" in leg or leg.get("name")):
                res = {
                    "name": str(leg.get("name") or f"@{h}"),
                    "followers": int(leg.get("followers_count") or 0),
                    "url": url,
                    "avatar": str(leg.get("profile_image_url_https") or ""),
                }
    except Exception:
        pass

    # Fallback: FxTwitter public user API
    if not res:
        fx_api = f"https://api.fxtwitter.com/{urllib.parse.quote(h)}"
        for attempt in range(2):
            try:
                req = urllib.request.Request(
                    fx_api,
                    headers={"User-Agent": "MelevenM11/11.0", "Accept": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=7.5) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="ignore"))
                u = data.get("user") if isinstance(data, dict) else None
                if isinstance(u, dict):
                    res = {
                        "name": str(u.get("name") or f"@{h}"),
                        "followers": int(u.get("followers") or 0),
                        "url": str(u.get("url") or url),
                        "avatar": str(u.get("avatar_url") or ""),
                    }
                    break
            except Exception:
                if attempt == 0:
                    time.sleep(0.5)

    # Optional enrichment: public timeline embed for recent post likes/reposts/replies
    try:
        t_url = f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{urllib.parse.quote(h)}"
        req2 = urllib.request.Request(t_url, headers={"User-Agent": _UA_CHROME})
        with urllib.request.urlopen(req2, timeout=6.5) as r2:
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


# ==================== 5. TWITCH (PUBLIC GQL) ====================
def _fetch_twitch_public_stats(handle: str) -> dict[str, Any] | None:
    h = str(handle or "").strip().split("?")[0].rstrip("/").split("/")[-1].lstrip("@").lower()
    if not h:
        return None
    url = f"https://www.twitch.tv/{urllib.parse.quote(h)}"
    try:
        gql = json.dumps({
            "query": "query($login:String!){user(login:$login){displayName followers{totalCount}}}",
            "variables": {"login": h},
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://gql.twitch.tv/gql",
            data=gql,
            headers={
                "Client-ID": "kimne78kx3ncx6brgo4mv6wki5h1ko",
                "User-Agent": _UA_CHROME,
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            d = json.loads(resp.read().decode("utf-8", errors="ignore"))
        u = ((d.get("data") or {}).get("user")) or {}
        if u:
            return {
                "name": str(u.get("displayName") or h),
                "followers": int(((u.get("followers") or {}).get("totalCount")) or 0),
                "url": url,
            }
    except Exception:
        pass
    return None


class CreatorStudioManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _creator_path()
        self._act_path = _activity_path()
        self._off_path = _offline_state_path()
        self._accounts: list[dict[str, Any]] = self._load()
        self._activity: list[dict[str, Any]] = self._load_activity()
        off = self._load_offline_state()
        self._is_online: bool = True
        self._pending_offline_sync: bool = bool(off.get("pendingOfflineSync", False))
        self._offline_since: str = str(off.get("offlineSince") or "")
        self._offline_checks: int = int(off.get("offlineChecks") or 0)
        self._reconnect_report: dict[str, Any] | None = off.get("reconnectReport") if isinstance(off.get("reconnectReport"), dict) else None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._auto_collect_loop, name="M11CreatorCollector", daemon=True)

    def start(self) -> None:
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _load(self) -> list[dict[str, Any]]:
        try:
            if self._path.is_file():
                d = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(d, list):
                    return [x for x in d if isinstance(x, dict) and x.get("id")]
        except Exception:
            pass
        return []

    def _load_activity(self) -> list[dict[str, Any]]:
        try:
            if self._act_path.is_file():
                d = json.loads(self._act_path.read_text(encoding="utf-8"))
                if isinstance(d, list):
                    return [x for x in d if isinstance(x, dict)][:80]
        except Exception:
            pass
        return []

    def _load_offline_state(self) -> dict[str, Any]:
        try:
            if self._off_path.is_file():
                d = json.loads(self._off_path.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    return d
        except Exception:
            pass
        return {}

    def _save_offline_state_unlocked(self) -> None:
        try:
            payload = {
                "pendingOfflineSync": self._pending_offline_sync,
                "offlineSince": self._offline_since,
                "offlineChecks": self._offline_checks,
                "reconnectReport": self._reconnect_report,
            }
            self._off_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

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
            "kind": kind,
            "author": author,
            "message": message,
            "at": time.strftime("%d.%m %H:%M"),
            "ts": int(time.time()),
        })
        self._activity = self._activity[:80]
        self._save_activity_unlocked()

    def _auto_collect_loop(self) -> None:
        """Offline-aware background collector:
        - While offline: records local snapshot queue & watches internet every 15s.
        - The instant internet connects: sweeps all channels and prepares an offline->online summary report!
        - While online: auto-collects every 20 minutes.
        """
        if self._stop.wait(4.0):
            return
        last_online_sweep = 0.0
        while not self._stop.is_set():
            alive = _check_internet_alive()
            now_mono = time.monotonic()
            with self._lock:
                has_accs = len(self._accounts) > 0

            if not alive:
                with self._lock:
                    self._is_online = False
                    if not self._pending_offline_sync:
                        self._pending_offline_sync = True
                        self._offline_since = time.strftime("%d.%m %H:%M")
                        self._offline_checks = 1
                    else:
                        self._offline_checks += 1
                    # Keep today's local offline snapshot warm on disk even without internet
                    today = datetime.date.today().isoformat()
                    for acc in self._accounts:
                        hist = acc.setdefault("history", [])
                        if not hist:
                            hist.append({
                                "date": today,
                                "followers": int(acc.get("followers") or 0),
                                "views": int(acc.get("views") or 0),
                                "likes": int(acc.get("likes") or 0),
                                "comments": int(acc.get("comments") or 0),
                                "reposts": int(acc.get("reposts") or 0),
                            })
                    self._save_unlocked()
                    self._save_offline_state_unlocked()
                if self._stop.wait(15.0):
                    return
                continue

            # Internet IS alive!
            was_pending_offline = False
            off_since = ""
            off_checks = 0
            with self._lock:
                self._is_online = True
                if self._pending_offline_sync:
                    was_pending_offline = True
                    off_since = self._offline_since
                    off_checks = self._offline_checks

            if has_accs and (was_pending_offline or last_online_sweep == 0.0 or (now_mono - last_online_sweep) >= 1200.0):
                try:
                    before_map: dict[str, int] = {}
                    with self._lock:
                        for a in self._accounts:
                            before_map[str(a.get("id"))] = int(a.get("followers") or 0)
                    self.refresh_all(silent=True)
                    last_online_sweep = time.monotonic()

                    if was_pending_offline:
                        with self._lock:
                            lines: list[str] = []
                            for a in self._accounts:
                                aid = str(a.get("id"))
                                pm = _PLAT_META.get(a.get("platform", "youtube"), _PLAT_META["youtube"])
                                cur_f = int(a.get("followers") or 0)
                                prev_f = before_map.get(aid, cur_f)
                                diff = cur_f - prev_f
                                d_txt = f" ({diff:+d})" if (prev_f > 0 and diff != 0) else ""
                                lines.append(f"{pm['icon']} {a.get('name') or a.get('handle')}: {cur_f:,} takipçi{d_txt}")
                            summary = " · ".join(lines[:6]) if lines else "Tüm kanallar güncellendi."
                            self._reconnect_report = {
                                "title": "📡 İnternet Bağlandı — Çevrimdışı Takip Raporu Hazır!",
                                "offlineSince": off_since or "--",
                                "offlineChecks": off_checks,
                                "collectedAt": time.strftime("%d.%m %H:%M"),
                                "summary": summary,
                            }
                            self._pending_offline_sync = False
                            self._offline_since = ""
                            self._offline_checks = 0
                            self._push_activity_unlocked(
                                "x" if any(x.get("platform") == "x" for x in self._accounts) else "youtube",
                                "Oto-Toplayıcı",
                                "update",
                                f"📡 İnternet geldi, arka plan verileri eşitlendi: {summary}",
                            )
                            self._save_offline_state_unlocked()
                except Exception:
                    pass

            if self._stop.wait(25.0):
                return

    def dismiss_reconnect_report(self) -> dict[str, Any]:
        with self._lock:
            self._reconnect_report = None
            self._save_offline_state_unlocked()
        return self.get_snapshot()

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
            insights.append("Başlamak için YouTube, X, TikTok, Instagram, Kick veya Twitch hesabını ekle.")
        else:
            top_acc = max(self._accounts, key=lambda x: int(x.get("followers") or 0))
            pm = _PLAT_META.get(top_acc.get("platform", "youtube"), _PLAT_META["youtube"])
            insights.append(f"En güçlü platformun: {pm['icon']} {pm['label']} ({top_acc.get('name')}) — {int(top_acc.get('followers') or 0):,} takipçi.")
            insights.append(f"📊 {_PERIOD_LABELS[p_key]} değişim: Takipçi {d_fol:+d} · Beğeni {d_likes:+d} · Yorum {d_comm:+d} · Repost {d_rep:+d}")
            if not self._is_online:
                insights.append(f"📡 Çevrimdışı koruma modu aktif ({self._offline_since}'den beri) — internet bağlandığı anda tüm kanallar arka planda taranıp sana raporlanacak!")
            elif eng_rate >= 6.0:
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
            online = self._is_online
            pend = self._pending_offline_sync
            off_since = self._offline_since
            rep = dict(self._reconnect_report) if self._reconnect_report else None
        return {
            "ok": True,
            "period": p_key,
            "isOnline": online,
            "pendingOfflineSync": pend,
            "offlineSince": off_since,
            "reconnectReport": rep,
            "accounts": out,
            "analytics": analytics,
            "activityFeed": feed,
        }

    def _fetch_platform(self, plat: str, handle: str) -> dict[str, Any] | None:
        if plat == "youtube":
            return _fetch_youtube_public_stats(handle)
        if plat == "kick":
            return fetch_kick_channel_info(handle)
        if plat == "tiktok":
            return _fetch_tiktok_public_stats(handle)
        if plat == "instagram":
            return _fetch_instagram_public_stats(handle)
        if plat == "x":
            return _fetch_x_public_stats(handle)
        if plat == "twitch":
            return _fetch_twitch_public_stats(handle)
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

        fetched = None
        if followers == 0 and views == 0 and likes == 0:
            if _check_internet_alive(2.0):
                fetched = self._fetch_platform(plat, handle)
                if fetched:
                    name = fetched.get("name") or handle
                    followers = int(fetched.get("followers") or 0)
                    views = int(fetched.get("views") or 0)
                    likes = int(fetched.get("likes") or 0)
                    comments = int(fetched.get("comments") or 0)
                    reposts = int(fetched.get("reposts") or 0)
                    url = fetched.get("url") or url
            else:
                with self._lock:
                    self._is_online = False
                    self._pending_offline_sync = True
                    if not self._offline_since:
                        self._offline_since = time.strftime("%d.%m %H:%M")
                    self._save_offline_state_unlocked()

        today = datetime.date.today().isoformat()
        aid = str(data.get("id") or "").strip()
        with self._lock:
            existing = next((x for x in self._accounts if x.get("id") == aid), None) if aid else None
            snap_pt = {"date": today, "followers": followers, "views": views, "likes": likes, "comments": comments, "reposts": reposts}
            if existing:
                old_f = int(existing.get("followers") or 0)
                old_l = int(existing.get("likes") or 0)
                old_c = int(existing.get("comments") or 0)
                old_r = int(existing.get("reposts") or 0)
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
                if followers != old_f and old_f > 0:
                    diffs.append(f"{followers - old_f:+d} takipçi")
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
                if not self._is_online:
                    self._push_activity_unlocked(plat, name, "follow", "Çevrimdışı kuyruğa alındı — internet gelince otomatik taranacak!")
                    msg = f"📡 '{name}' çevrimdışı eklendi — internet bağlanınca verileri otomatik toplanacak!"
                else:
                    self._push_activity_unlocked(plat, name, "follow", f"Takibe alındı ({followers:,} takipçi)")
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

        if not _check_internet_alive(2.0):
            with self._lock:
                self._is_online = False
                self._pending_offline_sync = True
                if not self._offline_since:
                    self._offline_since = time.strftime("%d.%m %H:%M")
                self._save_offline_state_unlocked()
            return {
                "ok": False,
                "error": "📡 Şu an internet yok — arka plan takipçisi devrede, internet açılınca otomatik toplayıp gösterecek!",
                **self.get_snapshot(period),
            }

        fetched = self._fetch_platform(plat, handle)
        if not fetched:
            return {"ok": False, "error": "Platform yanıt vermedi — kullanıcı adını kontrol et veya ✏️ ile güncelle.", **self.get_snapshot(period)}

        today = datetime.date.today().isoformat()
        with self._lock:
            self._is_online = True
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
                    hist[0]["views"] = acc.get("views", 0)
                    hist[0]["likes"] = acc.get("likes", 0)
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
                        diffs.append(f"{acc['followers'] - old_f:+d} takipçi")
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
        if not _check_internet_alive(2.0):
            with self._lock:
                self._is_online = False
                self._pending_offline_sync = True
                if not self._offline_since:
                    self._offline_since = time.strftime("%d.%m %H:%M")
                self._save_offline_state_unlocked()
            snap = self.get_snapshot(period)
            if not silent:
                snap["message"] = "📡 İnternet yok — arka plan toplayıcısı devrede, internet açılınca tüm verileri otomatik gösterecek!"
            return snap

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
