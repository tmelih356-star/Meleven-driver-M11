from __future__ import annotations

import json
import secrets
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from storage import get_app_folder


def _safe_data_dir() -> Path:
    try:
        p = get_app_folder()
        p.mkdir(parents=True, exist_ok=True)
        return p
    except Exception:
        p = Path(__file__).parent / ".data"
        p.mkdir(parents=True, exist_ok=True)
        return p

# Comprehensive SofaScore / Mackolik style catalog (all ESPN public scoreboards + Esports)
SPORTS_CATALOG: list[dict[str, Any]] = [
    # FUTBOL
    {"key": "tur.1", "sport": "soccer", "cat": "football", "name": "Trendyol Süper Lig", "ico": "🇹🇷", "default": True},
    {"key": "uefa.champions", "sport": "soccer", "cat": "football", "name": "UEFA Şampiyonlar Ligi", "ico": "🏆", "default": True},
    {"key": "uefa.europa", "sport": "soccer", "cat": "football", "name": "UEFA Avrupa Ligi", "ico": "🟠", "default": True},
    {"key": "uefa.europa.conf", "sport": "soccer", "cat": "football", "name": "UEFA Konferans Ligi", "ico": "🟢", "default": False},
    {"key": "eng.1", "sport": "soccer", "cat": "football", "name": "Premier Lig", "ico": "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "default": True},
    {"key": "esp.1", "sport": "soccer", "cat": "football", "name": "La Liga", "ico": "🇪🇸", "default": False},
    {"key": "ita.1", "sport": "soccer", "cat": "football", "name": "Serie A", "ico": "🇮🇹", "default": False},
    {"key": "ger.1", "sport": "soccer", "cat": "football", "name": "Bundesliga", "ico": "🇩🇪", "default": False},
    {"key": "fra.1", "sport": "soccer", "cat": "football", "name": "Ligue 1", "ico": "🇫🇷", "default": False},
    # BASKETBOL
    {"key": "nba", "sport": "basketball", "cat": "basketball", "name": "NBA", "ico": "🏀", "default": True},
    {"key": "wnba", "sport": "basketball", "cat": "basketball", "name": "WNBA", "ico": "🏀", "default": False},
    # E-SPOR
    {"key": "esports.lol", "sport": "esports", "cat": "esports", "name": "League of Legends (LEC/LCK/Worlds)", "ico": "⚔️", "default": True},
    {"key": "esports.dota2", "sport": "esports", "cat": "esports", "name": "Dota 2 Canlı Maçlar", "ico": "🛡️", "default": True},
    # TENİS
    {"key": "atp", "sport": "tennis", "cat": "tennis", "name": "ATP Tenis", "ico": "🎾", "default": True},
    {"key": "wta", "sport": "tennis", "cat": "tennis", "name": "WTA Tenis", "ico": "🎾", "default": False},
    # MOTOR SPORLARI & DÖVÜŞ & DİĞER
    {"key": "f1", "sport": "racing", "cat": "motorsport", "name": "Formula 1", "ico": "🏎️", "default": True},
    {"key": "ufc", "sport": "mma", "cat": "mma", "name": "UFC / MMA", "ico": "🥊", "default": True},
    {"key": "nfl", "sport": "football", "cat": "other", "name": "NFL (Amerikan Futbolu)", "ico": "🏈", "default": False},
    {"key": "nhl", "sport": "hockey", "cat": "other", "name": "NHL (Buz Hokeyi)", "ico": "🏒", "default": False},
    {"key": "mlb", "sport": "baseball", "cat": "other", "name": "MLB (Beyzbol)", "ico": "⚾", "default": False},
]

CATALOG_BY_KEY = {c["key"]: c for c in SPORTS_CATALOG}

LOL_ESPORTS_URL = "https://esports-api.lolesports.com/persisted/gw/getSchedule?hl=tr-TR"
LOL_ESPORTS_KEY = "0TvQnueqKa5mxJntVWt0w4LpLfEkrV1Ta8rQBb9Z"
OPENDOTA_LIVE_URL = "https://api.opendota.com/api/live"


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: float = 8.0) -> Any:
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MelevenM11/7.0"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _format_kickoff_tr(iso_str: str) -> str:
    if not iso_str:
        return ""
    try:
        # Convert ISO UTC string (e.g. 2026-12-23T17:00Z) to TR UTC+3
        clean = iso_str.replace("Z", "")
        if "+" in clean:
            clean = clean.split("+")[0]
        parts = clean.split("T")
        if len(parts) < 2:
            return clean
        ymd = parts[0].split("-")
        hm = parts[1].split(":")
        hr = int(hm[0])
        mn = int(hm[1])
        day = int(ymd[2])
        mon = int(ymd[1])
        hr += 3
        if hr >= 24:
            hr -= 24
            day += 1
        return f"{day:02d}.{mon:02d} {hr:02d}:{mn:02d}"
    except Exception:
        return iso_str[:16]


def _parse_espn_scoreboard(cfg: dict[str, Any], raw: dict[str, Any]) -> list[dict[str, Any]]:
    matches: list[dict[str, Any]] = []
    events = raw.get("events") or []
    for ev in events[:25]:
        ev_id = str(ev.get("id") or "")
        comps = ev.get("competitions") or []
        if not comps:
            continue
        comp = comps[0]
        status_obj = comp.get("status") or ev.get("status") or {}
        st_type = status_obj.get("type") or {}
        state = str(st_type.get("state") or "pre").lower()  # pre | in | post
        short_detail = str(st_type.get("shortDetail") or st_type.get("description") or "")
        is_live = state == "in"
        is_finished = state == "post"

        competitors = comp.get("competitors") or []
        if len(competitors) >= 2:
            home = next((c for c in competitors if c.get("homeAway") == "home"), competitors[0])
            away = next((c for c in competitors if c.get("homeAway") == "away"), competitors[1])
            h_team = home.get("team") or home.get("athlete") or {}
            a_team = away.get("team") or away.get("athlete") or {}
            home_name = str(h_team.get("shortDisplayName") or h_team.get("displayName") or h_team.get("name") or "Ev Sahibi")
            away_name = str(a_team.get("shortDisplayName") or a_team.get("displayName") or a_team.get("name") or "Deplasman")
            home_logo = str(h_team.get("logo") or "")
            away_logo = str(a_team.get("logo") or "")
            home_score = str(home.get("score") if (is_live or is_finished) and home.get("score") is not None else "-")
            away_score = str(away.get("score") if (is_live or is_finished) and away.get("score") is not None else "-")
        else:
            # F1 / Tournament / Single-event scoreboard
            home_name = str(ev.get("shortName") or ev.get("name") or cfg["name"])
            away_name = str((comp.get("venue") or {}).get("fullName") or "")
            home_logo = ""
            away_logo = ""
            home_score = ""
            away_score = ""

        # Extract key scoring/card details when present (SofaScore style!)
        details: list[dict[str, Any]] = []
        for det in (comp.get("details") or [])[:12]:
            d_type = str((det.get("type") or {}).get("text") or "")
            clk = str((det.get("clock") or {}).get("displayValue") or "")
            aths = det.get("athletesInvolved") or []
            player = str(aths[0].get("shortName") or aths[0].get("displayName") or "") if aths else ""
            if d_type or player:
                details.append({
                    "clock": clk,
                    "type": d_type,
                    "player": player,
                    "isGoal": bool(det.get("scoringPlay")),
                    "isYellow": bool(det.get("yellowCard")),
                    "isRed": bool(det.get("redCard")),
                })

        status_label = short_detail
        if state == "pre":
            status_label = _format_kickoff_tr(str(ev.get("date") or ""))
        elif state == "post" and short_detail.upper() in ("FT", "FINAL"):
            status_label = "MS"

        matches.append({
            "id": f"espn_{cfg['key']}_{ev_id}",
            "eventId": ev_id,
            "leagueKey": cfg["key"],
            "leagueName": cfg["name"],
            "leagueIcon": cfg["ico"],
            "sport": cfg["sport"],
            "cat": cfg["cat"],
            "homeName": home_name,
            "awayName": away_name,
            "homeLogo": home_logo,
            "awayLogo": away_logo,
            "homeScore": home_score,
            "awayScore": away_score,
            "state": state,
            "isLive": is_live,
            "isFinished": is_finished,
            "statusLabel": status_label,
            "venue": str((comp.get("venue") or {}).get("fullName") or ""),
            "events": details,
            "startIso": str(ev.get("date") or ""),
            "canFetchDetail": True,
        })
    return matches


def _fetch_lol_esports() -> list[dict[str, Any]]:
    raw = _http_get_json(LOL_ESPORTS_URL, headers={"x-api-key": LOL_ESPORTS_KEY})
    evs = (((raw or {}).get("data") or {}).get("schedule") or {}).get("events") or []
    out: list[dict[str, Any]] = []
    # Prioritize live, then upcoming, then recent completed
    live_list = [e for e in evs if e.get("state") == "inProgress"]
    upcoming = [e for e in evs if e.get("state") == "unstarted"][:14]
    completed = [e for e in evs if e.get("state") == "completed"][-8:]
    for ev in (live_list + upcoming + completed):
        match = ev.get("match") or {}
        teams = match.get("teams") or []
        if len(teams) < 2:
            continue
        t1, t2 = teams[0], teams[1]
        r1 = (t1.get("result") or {}).get("gameWins")
        r2 = (t2.get("result") or {}).get("gameWins")
        st = str(ev.get("state") or "unstarted")
        is_live = st == "inProgress"
        is_fin = st == "completed"
        lg = (ev.get("league") or {}).get("name") or "LoL Esports"
        mid = str(match.get("id") or ev.get("startTime") or secrets.token_hex(3))
        out.append({
            "id": f"lol_{mid}",
            "eventId": mid,
            "leagueKey": "esports.lol",
            "leagueName": f"LoL · {lg}",
            "leagueIcon": "⚔️",
            "sport": "esports",
            "cat": "esports",
            "homeName": str(t1.get("name") or t1.get("code") or "Takım 1"),
            "awayName": str(t2.get("name") or t2.get("code") or "Takım 2"),
            "homeLogo": str(t1.get("image") or ""),
            "awayLogo": str(t2.get("image") or ""),
            "homeScore": str(r1) if (is_live or is_fin) and r1 is not None else "-",
            "awayScore": str(r2) if (is_live or is_fin) and r2 is not None else "-",
            "state": "in" if is_live else ("post" if is_fin else "pre"),
            "isLive": is_live,
            "isFinished": is_fin,
            "statusLabel": "● CANLI" if is_live else ("MS" if is_fin else _format_kickoff_tr(str(ev.get("startTime") or ""))),
            "venue": str(ev.get("blockName") or "LoL Esports"),
            "events": [],
            "startIso": str(ev.get("startTime") or ""),
            "canFetchDetail": False,
        })
    return out


def _fetch_dota2_live() -> list[dict[str, Any]]:
    raw = _http_get_json(OPENDOTA_LIVE_URL)
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for g in raw[:10]:
        rad = str(g.get("team_name_radiant") or "Radiant")
        dire = str(g.get("team_name_dire") or "Dire")
        gt = int(g.get("game_time") or 0)
        mins = max(0, gt // 60)
        gid = str(g.get("match_id") or g.get("lobby_id") or secrets.token_hex(3))
        out.append({
            "id": f"dota_{gid}",
            "eventId": gid,
            "leagueKey": "esports.dota2",
            "leagueName": "Dota 2 Canlı",
            "leagueIcon": "🛡️",
            "sport": "esports",
            "cat": "esports",
            "homeName": rad,
            "awayName": dire,
            "homeLogo": "",
            "awayLogo": "",
            "homeScore": str(g.get("radiant_score") or 0),
            "awayScore": str(g.get("dire_score") or 0),
            "state": "in",
            "isLive": True,
            "isFinished": False,
            "statusLabel": f"● {mins}'",
            "venue": f"Ort. MMR: {g.get('average_mmr') or '--'}",
            "events": [],
            "startIso": "",
            "canFetchDetail": False,
        })
    return out


class SportsTrackerManager:
    """Mackolik / SofaScore-style live multi-sport & esports tracker with favorites and custom leagues."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path: Path = _safe_data_dir() / "sports_prefs.json"
        self._prefs: dict[str, Any] = self._load()
        self._cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}
        self._cache_ttl = 35.0

    def _load(self) -> dict[str, Any]:
        default_enabled = [c["key"] for c in SPORTS_CATALOG if c.get("default")]
        try:
            if self._path.is_file():
                d = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    d.setdefault("enabledLeagues", default_enabled)
                    d.setdefault("favoriteTeams", [])
                    d.setdefault("favoriteMatches", [])
                    d.setdefault("customMatches", [])
                    return d
        except Exception:
            pass
        return {
            "enabledLeagues": default_enabled,
            "favoriteTeams": [],
            "favoriteMatches": [],
            "customMatches": [],
        }

    def _save_unlocked(self) -> None:
        try:
            self._path.write_text(json.dumps(self._prefs, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _fetch_league(self, key: str, force: bool = False) -> list[dict[str, Any]]:
        now = time.time()
        with self._lock:
            cached = self._cache.get(key)
            if not force and cached and (now - cached[0]) < self._cache_ttl:
                return list(cached[1])

        cfg = CATALOG_BY_KEY.get(key)
        if not cfg:
            return []

        items: list[dict[str, Any]] = []
        try:
            if key == "esports.lol":
                items = _fetch_lol_esports()
            elif key == "esports.dota2":
                items = _fetch_dota2_live()
            else:
                url = f"https://site.api.espn.com/apis/site/v2/sports/{cfg['sport']}/{cfg['key']}/scoreboard"
                raw = _http_get_json(url)
                items = _parse_espn_scoreboard(cfg, raw)
        except Exception:
            items = []

        with self._lock:
            self._cache[key] = (time.time(), items)
        return list(items)

    def get_scoreboard(self, category: str = "all", force: bool = False) -> dict[str, Any]:
        cat = str(category or "all").lower()
        with self._lock:
            enabled_keys = list(self._prefs.get("enabledLeagues") or [])
            fav_teams = [str(t).lower() for t in (self._prefs.get("favoriteTeams") or [])]
            fav_matches = set(self._prefs.get("favoriteMatches") or [])
            custom_matches = [dict(x) for x in (self._prefs.get("customMatches") or [])]

        target_keys = []
        for k in enabled_keys:
            cfg = CATALOG_BY_KEY.get(k)
            if not cfg:
                continue
            if cat in ("all", "favorites", "live") or cfg["cat"] == cat:
                target_keys.append(k)

        # Fetch enabled leagues in parallel for snappy SofaScore speed
        results: list[dict[str, Any]] = []
        res_lock = threading.Lock()

        def _worker(lk: str) -> None:
            rows = self._fetch_league(lk, force=force)
            with res_lock:
                results.extend(rows)

        threads = [threading.Thread(target=_worker, args=(k,), daemon=True) for k in target_keys]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=8.5)

        # Add user-created custom matches (e.g. Valorant, CS2, Voleybol, local tournaments)
        for cm in custom_matches:
            if cat in ("all", "favorites", "live") or cm.get("cat") == cat:
                results.append(cm)

        # Decorate favorites & sort (Favorites + Live on top!)
        for m in results:
            nm_l = f"{m.get('homeName', '')} {m.get('awayName', '')} {m.get('leagueName', '')}".lower()
            is_fav = (m.get("id") in fav_matches) or any(ft and ft in nm_l for ft in fav_teams)
            m["isFavorite"] = is_fav

        if cat == "favorites":
            results = [m for m in results if m.get("isFavorite")]
        elif cat == "live":
            results = [m for m in results if m.get("isLive")]

        results.sort(key=lambda x: (
            0 if x.get("isFavorite") else 1,
            0 if x.get("isLive") else (1 if x.get("state") == "pre" else 2),
            str(x.get("leagueName") or ""),
        ))

        return {
            "ok": True,
            "category": cat,
            "matches": results,
            "liveCount": sum(1 for m in results if m.get("isLive")),
            "catalog": SPORTS_CATALOG,
            "enabledLeagues": enabled_keys,
            "favoriteTeams": self._prefs.get("favoriteTeams") or [],
            "updatedAt": time.strftime("%H:%M:%S"),
        }

    def get_match_detail(self, sport: str, league: str, event_id: str) -> dict[str, Any]:
        if not sport or not league or not event_id:
            return {"ok": False, "error": "Maç detayı bulunamadı."}
        try:
            url = f"https://site.api.espn.com/apis/site/v2/sports/{urllib.parse.quote(sport)}/{urllib.parse.quote(league)}/summary?event={urllib.parse.quote(event_id)}"
            raw = _http_get_json(url, timeout=8.0)
            box = raw.get("boxscore") or {}
            stats_out: list[dict[str, Any]] = []
            teams_box = box.get("teams") or []
            if len(teams_box) >= 2:
                s0 = {st.get("label") or st.get("name"): st.get("displayValue") for st in (teams_box[0].get("statistics") or [])}
                s1 = {st.get("label") or st.get("name"): st.get("displayValue") for st in (teams_box[1].get("statistics") or [])}
                for k in list(s0.keys())[:10]:
                    if k and k in s1:
                        stats_out.append({"label": str(k), "home": str(s0[k]), "away": str(s1[k])})

            key_events: list[dict[str, Any]] = []
            for ke in (raw.get("keyEvents") or [])[:16]:
                key_events.append({
                    "clock": str((ke.get("clock") or {}).get("displayValue") or ""),
                    "type": str((ke.get("type") or {}).get("text") or ""),
                    "text": str(ke.get("text") or ""),
                    "isGoal": bool(ke.get("scoringPlay")),
                })

            venue = ((raw.get("gameInfo") or {}).get("venue") or {}).get("fullName") or ""
            attendance = (raw.get("gameInfo") or {}).get("attendance")
            return {
                "ok": True,
                "venue": str(venue),
                "attendance": attendance,
                "stats": stats_out,
                "keyEvents": key_events,
            }
        except Exception as e:
            return {"ok": False, "error": f"Detay alınamadı: {e}"}

    def toggle_league(self, league_key: str) -> dict[str, Any]:
        if league_key not in CATALOG_BY_KEY:
            return {"ok": False, "error": "Bilinmeyen lig."}
        with self._lock:
            en = list(self._prefs.get("enabledLeagues") or [])
            if league_key in en:
                en.remove(league_key)
                msg = f"{CATALOG_BY_KEY[league_key]['name']} takipten çıkarıldı."
            else:
                en.append(league_key)
                msg = f"✓ {CATALOG_BY_KEY[league_key]['name']} eklendi!"
            self._prefs["enabledLeagues"] = en
            self._save_unlocked()
        return {"ok": True, "message": msg, "enabledLeagues": en}

    def toggle_favorite_match(self, match_id: str) -> dict[str, Any]:
        mid = str(match_id or "").strip()
        if not mid:
            return {"ok": False, "error": "Geçersiz maç."}
        with self._lock:
            favs = list(self._prefs.get("favoriteMatches") or [])
            if mid in favs:
                favs.remove(mid)
                on = False
            else:
                favs.append(mid)
                on = True
            self._prefs["favoriteMatches"] = favs
            self._save_unlocked()
        return {"ok": True, "favorite": on, "message": "⭐ Maç favorilere eklendi!" if on else "Favorilerden çıkarıldı."}

    def add_favorite_team(self, team_name: str) -> dict[str, Any]:
        t = str(team_name or "").strip()[:50]
        if not t:
            return {"ok": False, "error": "Takım veya oyuncu adı yaz!"}
        with self._lock:
            favs = list(self._prefs.get("favoriteTeams") or [])
            if not any(x.lower() == t.lower() for x in favs):
                favs.append(t)
                self._prefs["favoriteTeams"] = favs
                self._save_unlocked()
        return {"ok": True, "favoriteTeams": self._prefs["favoriteTeams"], "message": f"⭐ '{t}' favori takımlara eklendi!"}

    def remove_favorite_team(self, team_name: str) -> dict[str, Any]:
        t = str(team_name or "").strip().lower()
        with self._lock:
            self._prefs["favoriteTeams"] = [x for x in (self._prefs.get("favoriteTeams") or []) if x.lower() != t]
            self._save_unlocked()
        return {"ok": True, "favoriteTeams": self._prefs["favoriteTeams"]}

    def add_custom_match(self, data: dict[str, Any]) -> dict[str, Any]:
        sport_name = str(data.get("sportName") or "Özel Spor").strip()[:40]
        home = str(data.get("homeName") or "").strip()[:50]
        away = str(data.get("awayName") or "").strip()[:50]
        if not home:
            return {"ok": False, "error": "En az 1 takım / oyuncu adı yaz!"}
        cat = str(data.get("cat") or "esports").lower()
        status = str(data.get("statusLabel") or "Yaklaşan").strip()[:30]
        h_sc = str(data.get("homeScore") or "-")[:8]
        a_sc = str(data.get("awayScore") or "-")[:8]
        raw_cid = str(data.get("id") or "").strip()
        cid = raw_cid if raw_cid.startswith("cust_") else f"cust_{secrets.token_hex(4)}"
        entry = {
            "id": cid,
            "eventId": "",
            "leagueKey": "custom",
            "leagueName": sport_name,
            "leagueIcon": "🏅" if cat != "esports" else "🎮",
            "sport": cat,
            "cat": cat,
            "homeName": home,
            "awayName": away or "Turnuva",
            "homeLogo": "",
            "awayLogo": "",
            "homeScore": h_sc,
            "awayScore": a_sc,
            "state": "in" if "canlı" in status.lower() else "pre",
            "isLive": "canlı" in status.lower(),
            "isFinished": False,
            "statusLabel": status,
            "venue": "Kullanıcı Takibi",
            "events": [],
            "startIso": "",
            "canFetchDetail": False,
            "isCustom": True,
        }
        with self._lock:
            self._prefs.setdefault("customMatches", []).insert(0, entry)
            self._save_unlocked()
        return {"ok": True, "message": f"🏅 '{home} vs {away}' takibe eklendi!"}

    def delete_custom_match(self, match_id: str) -> dict[str, Any]:
        with self._lock:
            self._prefs["customMatches"] = [
                x for x in (self._prefs.get("customMatches") or []) if x.get("id") != match_id
            ]
            self._save_unlocked()
        return {"ok": True}


SPORTS_TRACKER = SportsTrackerManager()
