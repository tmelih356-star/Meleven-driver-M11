"""Live Steam & Epic Games Deals Tracker + Favorites & Smart 80%+ Notifier for Meleven driver (M11):
- Fetches real live discounts from:
  1. Steam Store Official Specials & Top Sellers (TR/MENA USD + Turkish titles)
  2. Epic Games Store Official Free Games Promotions (100% Free weekly games in TR!)
  3. CheapShark Public API for broad Steam (storeID=1) & Epic Games (storeID=25) sales (including 80%+ mega deals)
- Favorites (Wishlist):
  - Favorite games ALWAYS appear pinned at the very top of the deals list
  - Users can favorite any live deal OR search & add any Steam/Epic game by name
- Smart Notification Policy:
  - Favorite game on sale -> Notify (bottom-right popup + bell)
  - Any game with discount >= 80% (or 100% FREE!) -> Notify (bottom-right popup + bell)
  - All other deals (<80% and not favorite) -> SILENT (visible only when user browses the Deals tab)
- Persists favorites & notified deal history in %AppData%/M11.driver/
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

UA_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}

MEGA_DISCOUNT_THRESHOLD = 80  # Notify for any game with >= 80% discount!

_USD_TRY_CACHE: dict[str, Any] = {"rate": 36.0, "ts": 0.0}


def get_live_usd_try_rate() -> float:
    """Fetch live USD -> TRY exchange rate (cached 60 minutes, zero API key)."""
    now = time.monotonic()
    if _USD_TRY_CACHE["ts"] > 0 and (now - _USD_TRY_CACHE["ts"]) < 3600.0:
        return float(_USD_TRY_CACHE["rate"])
    for url, extractor in (
        ("https://open.er-api.com/v6/latest/USD", lambda d: (d.get("rates") or {}).get("TRY")),
        ("https://api.frankfurter.app/latest?from=USD&to=TRY", lambda d: (d.get("rates") or {}).get("TRY")),
    ):
        try:
            data = _http_json(url, timeout=6.0)
            val = float(extractor(data) or 0)
            if 10.0 <= val <= 500.0:
                _USD_TRY_CACHE["rate"] = round(val, 2)
                _USD_TRY_CACHE["ts"] = now
                return float(_USD_TRY_CACHE["rate"])
        except Exception:
            continue
    return float(_USD_TRY_CACHE["rate"])


def _fmt_try(amount_try: float) -> str:
    if amount_try <= 0.01:
        return "ÜCRETSİZ 🎁"
    # Turkish formatting: 1.249,90 ₺
    s = f"{amount_try:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{s} ₺"


def _to_try(val: float, currency: str, usd_try: float) -> float:
    if val <= 0.001:
        return 0.0
    cur = (currency or "USD").upper()
    if cur == "TRY":
        return round(val, 2)
    if cur == "EUR":
        return round(val * usd_try * 1.08, 2)
    return round(val * usd_try, 2)


def _enrich_steam_turkey_prices(deals: list[dict[str, Any]], usd_try: float) -> None:
    """Batch-fetch official Steam Turkey (cc=tr MENA-USD) prices for Steam deals and convert to TL."""
    targets = [d for d in deals if d.get("store") == "steam" and d.get("steamAppId") and not d.get("trVerified")]
    if targets:
        by_aid = {str(d["steamAppId"]): d for d in targets}
        aids = list(by_aid.keys())
        # Steam allows batching ~35 appids per request with filters=price_overview
        for start in range(0, min(len(aids), 105), 35):
            batch = aids[start:start + 35]
            try:
                url = f"https://store.steampowered.com/api/appdetails?appids={','.join(batch)}&cc=tr&l=turkish&filters=price_overview"
                res = _http_json(url, timeout=6.0)
                if not isinstance(res, dict):
                    continue
                for aid, info in res.items():
                    d = by_aid.get(str(aid))
                    if not d or not isinstance(info, dict) or not info.get("success"):
                        continue
                    po = (info.get("data") or {}).get("price_overview")
                    if not isinstance(po, dict):
                        continue
                    cur = str(po.get("currency") or "USD")
                    disc = int(po.get("discount_percent") or 0)
                    orig = round(float(po.get("initial") or 0) / 100.0, 2)
                    final = round(float(po.get("final") or 0) / 100.0, 2)
                    if disc > 0:
                        d["discount"] = disc
                    if orig > 0:
                        d["normalPrice"] = orig
                        d["salePrice"] = final
                        d["currency"] = cur
                        d["trVerified"] = True
            except Exception:
                continue

    # Convert every deal cleanly to Turkish Lira (₺)
    for d in deals:
        cur = str(d.get("currency") or "USD")
        orig_try = _to_try(float(d.get("normalPrice") or 0), cur, usd_try)
        sale_try = _to_try(float(d.get("salePrice") or 0), cur, usd_try)
        d["salePriceTry"] = sale_try
        d["normalPriceTry"] = orig_try
        d["isFree"] = sale_try <= 0.01 or int(d.get("discount") or 0) >= 100
        d["salePriceText"] = "ÜCRETSİZ 🎁" if d["isFree"] else _fmt_try(sale_try)
        d["normalPriceText"] = _fmt_try(orig_try) if orig_try > 0 else ""


def _data_dir() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def _favs_path() -> Path:
    return _data_dir() / "deals_favorites.json"


def _seen_path() -> Path:
    return _data_dir() / "deals_notified.json"


def _owned_path() -> Path:
    return _data_dir() / "deals_owned.json"


def _find_steam_root() -> Path | None:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            val, _ = winreg.QueryValueEx(k, "SteamPath")
            p = Path(str(val))
            if p.is_dir():
                return p
    except Exception:
        pass
    for cand in (Path(r"C:\Program Files (x86)\Steam"), Path(r"C:\Program Files\Steam"), Path(r"D:\Steam")):
        if cand.is_dir():
            return cand
    return None


def _scan_local_steam_library() -> tuple[set[str], set[str], str]:
    """Scan local Steam installation (appmanifests, libraryfolders.vdf, localconfig.vdf).
    Returns (steam_app_ids, norm_titles, detected_steam_id64). Zero login required!
    """
    app_ids: set[str] = set()
    titles: set[str] = set()
    detected_sid = ""
    root = _find_steam_root()
    if not root:
        return (app_ids, titles, detected_sid)

    lib_dirs: list[Path] = [root]
    vdf_lib = root / "steamapps" / "libraryfolders.vdf"
    if vdf_lib.is_file():
        try:
            txt = vdf_lib.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'"path"\s+"([^"]+)"', txt):
                p = Path(m.group(1).replace("\\\\", "\\"))
                if p.is_dir() and p not in lib_dirs:
                    lib_dirs.append(p)
            # libraryfolders.vdf also lists app IDs under "apps" { "730" "12345" }
            for blk in re.finditer(r'"apps"\s*\{([^}]*)\}', txt, re.DOTALL):
                for am in re.finditer(r'"(\d{2,9})"\s+"', blk.group(1)):
                    app_ids.add(am.group(1))
        except Exception:
            pass

    for lib in lib_dirs:
        sa = lib / "steamapps"
        if not sa.is_dir():
            continue
        for acf in sa.glob("appmanifest_*.acf"):
            try:
                t = acf.read_text(encoding="utf-8", errors="ignore")
                ma = re.search(r'"appid"\s+"(\d+)"', t, re.IGNORECASE)
                mn = re.search(r'"name"\s+"([^"]+)"', t, re.IGNORECASE)
                if ma:
                    app_ids.add(ma.group(1))
                if mn:
                    titles.add(_norm_title(mn.group(1)))
            except Exception:
                pass

    # Also read localconfig.vdf (lists previously played/owned Steam apps even if uninstalled)
    ud = root / "userdata"
    if ud.is_dir():
        for cfg in ud.glob("*/config/localconfig.vdf"):
            try:
                t = cfg.read_text(encoding="utf-8", errors="ignore")
                m_apps = re.search(r'"apps"\s*\{', t, re.IGNORECASE)
                if m_apps:
                    # Scan numeric app ID keys within the apps section
                    for am in re.finditer(r'\n\s*"(\d{3,9})"\s*\n?\s*\{', t[m_apps.start():m_apps.start() + 350000]):
                        app_ids.add(am.group(1))
            except Exception:
                pass

    # Detect active local SteamID64 from loginusers.vdf for easy 1-click profile sync
    lu = root / "config" / "loginusers.vdf"
    if lu.is_file():
        try:
            t = lu.read_text(encoding="utf-8", errors="ignore")
            m_sid = re.search(r'"(7656\d{13})"', t)
            if m_sid:
                detected_sid = m_sid.group(1)
        except Exception:
            pass

    return (app_ids, titles, detected_sid)


def _scan_local_epic_library() -> set[str]:
    """Scan local Epic Games Launcher manifests for installed/owned Epic titles."""
    titles: set[str] = set()
    man_dir = Path(r"C:\ProgramData\Epic\EpicGamesLauncher\Data\Manifests")
    if man_dir.is_dir():
        for it in man_dir.glob("*.item"):
            try:
                d = json.loads(it.read_text(encoding="utf-8", errors="ignore"))
                dn = str(d.get("DisplayName") or "").strip()
                if dn:
                    titles.add(_norm_title(dn))
            except Exception:
                pass
    return titles


def _fetch_steam_public_profile_games(profile_input: str) -> tuple[bool, str, set[str], set[str]]:
    """Fetch ALL owned Steam games from a public Steam Community profile XML (zero API key!)."""
    raw = (profile_input or "").strip().rstrip("/")
    if not raw:
        return (False, "Steam profil linki veya SteamID64 gir.", set(), set())

    m_prof = re.search(r"steamcommunity\.com/profiles/(\d{17})", raw)
    m_van = re.search(r"steamcommunity\.com/id/([^/?#]+)", raw)
    if m_prof:
        url = f"https://steamcommunity.com/profiles/{m_prof.group(1)}/games?tab=all&xml=1"
    elif m_van:
        url = f"https://steamcommunity.com/id/{urllib.parse.quote(m_van.group(1))}/games?tab=all&xml=1"
    elif re.fullmatch(r"\d{17}", raw):
        url = f"https://steamcommunity.com/profiles/{raw}/games?tab=all&xml=1"
    else:
        url = f"https://steamcommunity.com/id/{urllib.parse.quote(raw)}/games?tab=all&xml=1"

    try:
        import xml.etree.ElementTree as ET
        req = urllib.request.Request(url, headers=UA_HEADERS)
        xml_bytes = urllib.request.urlopen(req, timeout=11.0).read()
        root = ET.fromstring(xml_bytes)
        err = (root.findtext("error") or "").strip()
        if err:
            return (False, f"Steam profili okunamadı ({err}). Steam → Profil Düzenle → Gizlilik → 'Oyun Detayları: Herkese Açık' olmalı.", set(), set())
        app_ids: set[str] = set()
        titles: set[str] = set()
        for g in root.findall(".//game"):
            aid = (g.findtext("appID") or "").strip()
            nm = (g.findtext("name") or "").strip()
            if aid:
                app_ids.add(aid)
            if nm:
                titles.add(_norm_title(nm))
        if not app_ids and not titles:
            return (False, "Oyun listesi boş görünüyor. Steam Gizlilik ayarlarından 'Oyun Detayları'nı Herkese Açık yapıp tekrar dene.", set(), set())
        return (True, f"Steam hesabından {len(app_ids)} oyun başarıyla bağlandı!", app_ids, titles)
    except Exception as exc:
        return (False, f"Steam bağlantısı başarısız: {exc}", set(), set())


def _norm_title(title: str) -> str:
    s = (title or "").lower()
    s = re.sub(r"[™®©:–—\-_'\".,!?()\[\]]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _http_json(url: str, timeout: float = 9.0) -> Any:
    req = urllib.request.Request(url, headers=UA_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _fmt_price(val: float, currency: str = "USD") -> str:
    if val <= 0.001:
        return "ÜCRETSİZ"
    cur = (currency or "USD").upper()
    if cur == "TRY":
        return f"{val:,.2f} ₺".replace(",", ".")
    if cur == "EUR":
        return f"€{val:.2f}"
    return f"${val:.2f}"


def _compute_special_sales_calendar() -> list[dict[str, Any]]:
    """Compute live active & upcoming Steam / Epic Games major seasonal sales with exact countdowns."""
    today = datetime.date.today()
    y = today.year

    # Major recurring annual Steam & Epic Games seasonal sale windows (month, day)
    templates = [
        {
            "id": "steam-winter",
            "title": "❄️ Steam Kış İndirimleri (Winter Sale)",
            "store": "steam",
            "storeLabel": "Steam",
            "desc": "Yılın en büyük Steam indirimi — binlerce AAA & bağımsız oyunda rekor indirimler.",
            "start": (12, 18), "end": (1, 5), "crossYear": True,
            "url": "https://store.steampowered.com/specials/",
        },
        {
            "id": "epic-holiday",
            "title": "🎄 Epic Games Yılbaşı İndirimi & Gizemli Bedava Oyunlar",
            "store": "epic",
            "storeLabel": "Epic Games",
            "desc": "Her gün ücretsiz gizemli oyun + dev yılbaşı indirimleri ve %10 Epic Ödülleri.",
            "start": (12, 12), "end": (1, 9), "crossYear": True,
            "url": "https://store.epicgames.com/tr/free-games",
        },
        {
            "id": "steam-spring",
            "title": "🌸 Steam Bahar İndirimleri (Spring Sale)",
            "store": "steam",
            "storeLabel": "Steam",
            "desc": "Büyük mevsimsel bahar kampanyası — geniş katalogda derin indirimler.",
            "start": (3, 13), "end": (3, 21), "crossYear": False,
            "url": "https://store.steampowered.com/specials/",
        },
        {
            "id": "epic-mega",
            "title": "⚡ Epic Games MEGA İndirimleri",
            "store": "epic",
            "storeLabel": "Epic Games",
            "desc": "Epic'in yıl ortası dev kampanyası — haftalık AAA bedava gizemli oyunlar & mega indirimler.",
            "start": (5, 15), "end": (6, 13), "crossYear": False,
            "url": "https://store.epicgames.com/tr/free-games",
        },
        {
            "id": "steam-summer",
            "title": "☀️ Steam Yaz İndirimleri (Summer Sale)",
            "store": "steam",
            "storeLabel": "Steam",
            "desc": "Yazın en büyük oyun şöleni — tüm popüler oyunlarda %50–%95 arası fırsatlar.",
            "start": (6, 26), "end": (7, 10), "crossYear": False,
            "url": "https://store.steampowered.com/specials/",
        },
        {
            "id": "steam-halloween",
            "title": "🎃 Steam Çığlık & Cadılar Bayramı İndirimi",
            "store": "steam",
            "storeLabel": "Steam",
            "desc": "Korku, hayatta kalma ve gerilim oyunlarında özel Cadılar Bayramı fırsatları.",
            "start": (10, 26), "end": (11, 3), "crossYear": False,
            "url": "https://store.steampowered.com/specials/",
        },
        {
            "id": "steam-autumn",
            "title": "🍂 Steam Sonbahar / Black Friday İndirimleri",
            "store": "steam",
            "storeLabel": "Steam",
            "desc": "Black Friday haftası + Steam Ödülleri adaylığı ile dev sonbahar indirimleri.",
            "start": (11, 24), "end": (12, 2), "crossYear": False,
            "url": "https://store.steampowered.com/specials/",
        },
    ]

    events: list[dict[str, Any]] = []
    for t in templates:
        sm, sd = t["start"]
        em, ed = t["end"]
        is_active = False
        days_left = 0
        days_until = 999
        date_range = ""

        if t["crossYear"]:
            # Check window spanning (y-1 -> y) and (y -> y+1)
            for sy in (y - 1, y):
                s_dt = datetime.date(sy, sm, sd)
                e_dt = datetime.date(sy + 1, em, ed)
                if s_dt <= today <= e_dt:
                    is_active = True
                    days_left = (e_dt - today).days
                    date_range = f"{s_dt.strftime('%d.%m')} – {e_dt.strftime('%d.%m')}"
                    break
                if s_dt > today:
                    du = (s_dt - today).days
                    if du < days_until:
                        days_until = du
                        date_range = f"{s_dt.strftime('%d.%m.%Y')} – {e_dt.strftime('%d.%m.%Y')}"
        else:
            s_dt = datetime.date(y, sm, sd)
            e_dt = datetime.date(y, em, ed)
            if s_dt <= today <= e_dt:
                is_active = True
                days_left = (e_dt - today).days
                date_range = f"{s_dt.strftime('%d.%m')} – {e_dt.strftime('%d.%m')}"
            else:
                if s_dt < today:
                    s_dt = datetime.date(y + 1, sm, sd)
                    e_dt = datetime.date(y + 1, em, ed)
                days_until = (s_dt - today).days
                date_range = f"{s_dt.strftime('%d.%m.%Y')} – {e_dt.strftime('%d.%m.%Y')}"

        events.append({
            "id": t["id"],
            "title": t["title"],
            "store": t["store"],
            "storeLabel": t["storeLabel"],
            "desc": t["desc"],
            "url": t["url"],
            "active": is_active,
            "dateRange": date_range,
            "statusText": f"🔥 ŞU AN AKTİF · Bitimine {days_left} gün" if is_active else f"⏳ {days_until} gün kaldı",
            "sortDays": -1000 + days_left if is_active else days_until,
        })

    events.sort(key=lambda e: e["sortDays"])
    return events


def _fetch_steam_official() -> list[dict[str, Any]]:
    deals: list[dict[str, Any]] = []
    try:
        data = _http_json("https://store.steampowered.com/api/featuredcategories?cc=tr&l=turkish", timeout=9.0)
        for cat in ("specials", "top_sellers", "featured_win"):
            items = (data.get(cat) or {}).get("items") or []
            for it in items:
                disc = int(it.get("discount_percent") or 0)
                if disc <= 0:
                    continue
                app_id = str(it.get("id") or "")
                name = str(it.get("name") or "").strip()
                if not name or not app_id:
                    continue
                cur = str(it.get("currency") or "USD")
                orig = round(float(it.get("original_price") or 0) / 100.0, 2)
                final = round(float(it.get("final_price") or 0) / 100.0, 2)
                thumb = str(it.get("header_image") or it.get("large_capsule_image") or f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{app_id}/header.jpg")
                deals.append({
                    "id": f"steam_{app_id}",
                    "store": "steam",
                    "storeLabel": "Steam",
                    "title": name,
                    "normTitle": _norm_title(name),
                    "discount": disc,
                    "salePrice": final,
                    "normalPrice": orig,
                    "salePriceText": _fmt_try(_to_try(final, cur, get_live_usd_try_rate())),
                    "normalPriceText": _fmt_try(_to_try(orig, cur, get_live_usd_try_rate())),
                    "currency": cur,
                    "trVerified": True,
                    "thumbnail": thumb,
                    "url": f"https://store.steampowered.com/app/{app_id}/",
                    "isFree": final <= 0.001 or disc >= 100,
                    "isFeatured": True,
                    "metacritic": 0,
                    "steamAppId": app_id,
                })
    except Exception:
        pass
    return deals


def _fetch_epic_free_and_promos() -> list[dict[str, Any]]:
    deals: list[dict[str, Any]] = []
    try:
        url = "https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions?locale=tr&country=TR&allowCountries=TR"
        data = _http_json(url, timeout=9.0)
        elems = (((data.get("data") or {}).get("Catalog") or {}).get("searchStore") or {}).get("elements") or []
        for el in elems:
            title = str(el.get("title") or "").strip()
            if not title:
                continue
            price_obj = (el.get("price") or {}).get("totalPrice") or {}
            orig_raw = float(price_obj.get("originalPrice") or 0)
            disc_raw = float(price_obj.get("discountPrice") or 0)
            fmt_p = (price_obj.get("fmtPrice") or {})
            cur = str(price_obj.get("currencyCode") or "TRY")
            # Epic prices are in minor units (kuruş/cents)
            orig = round(orig_raw / 100.0, 2)
            final = round(disc_raw / 100.0, 2)

            # Check active free promotion
            promos = el.get("promotions") or {}
            cur_promos = promos.get("promotionalOffers") or []
            is_active_free = False
            for grp in cur_promos:
                for offer in (grp.get("promotionalOffers") or []):
                    ds = offer.get("discountSetting") or {}
                    if int(ds.get("discountPercentage", 100)) == 0:
                        is_active_free = True

            if orig > 0 and final < orig:
                disc = int(round((1.0 - (final / orig)) * 100.0))
            elif is_active_free:
                disc = 100
                final = 0.0
            else:
                continue

            if disc <= 0:
                continue

            # Pick landscape thumbnail
            thumb = ""
            for img in (el.get("keyImages") or []):
                itype = str(img.get("type") or "")
                if itype in ("OfferImageWide", "DieselStoreFrontWide", "Thumbnail"):
                    thumb = str(img.get("url") or "")
                    break
            if not thumb and (el.get("keyImages") or []):
                thumb = str(el["keyImages"][0].get("url") or "")

            slug = ""
            mappings = (el.get("catalogNs") or {}).get("mappings") or []
            if mappings:
                slug = str(mappings[0].get("pageSlug") or "")
            if not slug:
                slug = str(el.get("productSlug") or el.get("urlSlug") or "").split("/")[0]
            store_url = f"https://store.epicgames.com/tr/p/{slug}" if slug else "https://store.epicgames.com/tr/free-games"

            eid = str(el.get("id") or _norm_title(title).replace(" ", "_"))
            deals.append({
                "id": f"epic_{eid}",
                "store": "epic",
                "storeLabel": "Epic Games",
                "title": title,
                "normTitle": _norm_title(title),
                "discount": min(100, max(1, disc)),
                "salePrice": final,
                "normalPrice": orig,
                "salePriceText": "ÜCRETSİZ 🎁" if (final <= 0.001 or disc >= 100) else (fmt_p.get("discountPrice") or _fmt_price(final, cur)),
                "normalPriceText": fmt_p.get("originalPrice") or _fmt_price(orig, cur),
                "currency": cur,
                "thumbnail": thumb,
                "url": store_url,
                "isFree": final <= 0.001 or disc >= 100,
                "metacritic": 0,
                "steamAppId": "",
            })
    except Exception:
        pass
    return deals


def _fetch_cheapshark_store(store_id: int, store_key: str, store_label: str, sort_by: str = "DealRating", page_size: int = 45) -> list[dict[str, Any]]:
    deals: list[dict[str, Any]] = []
    try:
        url = f"https://www.cheapshark.com/api/1.0/deals?storeID={store_id}&onSale=1&sortBy={sort_by}&pageSize={page_size}"
        rows = _http_json(url, timeout=9.0)
        if not isinstance(rows, list):
            return deals
        for it in rows:
            title = str(it.get("title") or "").strip()
            disc = int(round(float(it.get("savings") or 0)))
            if not title or disc <= 0:
                continue
            sale_p = round(float(it.get("salePrice") or 0), 2)
            norm_p = round(float(it.get("normalPrice") or 0), 2)
            steam_id = str(it.get("steamAppID") or "").strip()
            deal_id = str(it.get("dealID") or "")
            game_id = str(it.get("gameID") or deal_id)
            thumb = str(it.get("thumb") or "")
            if store_key == "steam" and steam_id:
                thumb = f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{steam_id}/header.jpg"
                link = f"https://store.steampowered.com/app/{steam_id}/"
                uid = f"steam_{steam_id}"
            elif store_key == "epic":
                safe_did = deal_id if "%" in deal_id else urllib.parse.quote(deal_id)
                link = f"https://www.cheapshark.com/redirect?dealID={safe_did}" if deal_id else "https://store.epicgames.com/tr/browse"
                uid = f"epic_cs_{game_id}"
            else:
                link = f"https://www.cheapshark.com/redirect?dealID={urllib.parse.quote(deal_id)}"
                uid = f"{store_key}_{game_id}"
            deals.append({
                "id": uid,
                "store": store_key,
                "storeLabel": store_label,
                "title": title,
                "normTitle": _norm_title(title),
                "discount": min(100, max(1, disc)),
                "salePrice": sale_p,
                "normalPrice": norm_p,
                "salePriceText": "ÜCRETSİZ 🎁" if sale_p <= 0.001 else _fmt_price(sale_p, "USD"),
                "normalPriceText": _fmt_price(norm_p, "USD"),
                "currency": "USD",
                "thumbnail": thumb,
                "url": link,
                "isFree": sale_p <= 0.001 or disc >= 100,
                "metacritic": int(it.get("metacriticScore") or 0),
                "steamAppId": steam_id,
            })
    except Exception:
        pass
    return deals


def search_store_games(query: str) -> list[dict[str, Any]]:
    """Live search Steam Store so user can favorite ANY game (even before it goes on sale!)."""
    q = (query or "").strip()
    if len(q) < 2:
        return []
    out: list[dict[str, Any]] = []
    try:
        usd_try = get_live_usd_try_rate()
        url = f"https://store.steampowered.com/api/storesearch/?term={urllib.parse.quote(q)}&cc=tr&l=turkish"
        data = _http_json(url, timeout=7.0)
        for it in (data.get("items") or [])[:12]:
            aid = str(it.get("id") or "")
            name = str(it.get("name") or "").strip()
            if not aid or not name:
                continue
            p = it.get("price") or {}
            orig = round(float(p.get("initial") or 0) / 100.0, 2)
            final = round(float(p.get("final") or 0) / 100.0, 2)
            disc = int(round((1.0 - final / orig) * 100)) if (orig > 0 and final < orig) else 0
            cur = str(p.get("currency") or "USD")
            final_try = _to_try(final, cur, usd_try)
            orig_try = _to_try(orig, cur, usd_try)
            out.append({
                "id": f"steam_{aid}",
                "store": "steam",
                "storeLabel": "Steam",
                "title": name,
                "normTitle": _norm_title(name),
                "discount": disc,
                "salePrice": final,
                "normalPrice": orig,
                "salePriceText": _fmt_try(final_try) if (orig > 0 or final > 0) else "Fiyatı Gör",
                "normalPriceText": _fmt_try(orig_try) if orig > 0 else "",
                "thumbnail": str(it.get("tiny_image") or f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{aid}/header.jpg"),
                "url": f"https://store.steampowered.com/app/{aid}/",
                "steamAppId": aid,
            })
    except Exception:
        pass
    return out


class GameDealsTracker:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._favs_path = _favs_path()
        self._seen_path = _seen_path()
        self._owned_path = _owned_path()
        self._favorites: list[dict[str, Any]] = self._load_favs()
        self._notified: dict[str, int] = self._load_notified()
        self._owned_cfg: dict[str, Any] = self._load_owned()
        self._local_steam_ids: set[str] = set()
        self._local_titles: set[str] = set()
        self._detected_steam_id: str = ""
        self._deals: list[dict[str, Any]] = []
        self._last_updated: str = ""
        self._refreshing: bool = False
        self._on_notify: Callable[[str, str, str, str], None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11GameDeals", daemon=True)
        self.scan_local_libraries()

    def _load_owned(self) -> dict[str, Any]:
        default = {
            "hideOwned": True,
            "steamProfile": "",
            "steamConnected": False,
            "cloudSteamIds": [],
            "cloudTitles": [],
            "manualOwned": [],  # list of {id, title, normTitle}
        }
        try:
            if self._owned_path.is_file():
                d = json.loads(self._owned_path.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    return {**default, **d}
        except Exception:
            pass
        return default

    def _save_owned(self) -> None:
        with self._lock:
            payload = json.dumps(self._owned_cfg, ensure_ascii=False, indent=2)
        try:
            self._owned_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def scan_local_libraries(self) -> dict[str, Any]:
        s_ids, s_titles, det_sid = _scan_local_steam_library()
        e_titles = _scan_local_epic_library()
        with self._lock:
            self._local_steam_ids = s_ids
            self._local_titles = s_titles | e_titles
            if det_sid:
                self._detected_steam_id = det_sid
        return {"ok": True, "localCount": len(s_ids | s_titles | e_titles), **self.get_snapshot()}

    def connect_steam_profile(self, profile_input: str) -> dict[str, Any]:
        target = (profile_input or "").strip() or self._detected_steam_id
        ok, msg, aids, titles = _fetch_steam_public_profile_games(target)
        if not ok:
            return {"ok": False, "error": msg, **self.get_snapshot()}
        with self._lock:
            self._owned_cfg["steamProfile"] = target
            self._owned_cfg["steamConnected"] = True
            self._owned_cfg["cloudSteamIds"] = sorted(aids)
            self._owned_cfg["cloudTitles"] = sorted(titles)
        self._save_owned()
        return {"ok": True, "message": msg, **self.get_snapshot()}

    def disconnect_steam_profile(self) -> dict[str, Any]:
        with self._lock:
            self._owned_cfg["steamProfile"] = ""
            self._owned_cfg["steamConnected"] = False
            self._owned_cfg["cloudSteamIds"] = []
            self._owned_cfg["cloudTitles"] = []
        self._save_owned()
        return {"ok": True, "message": "Steam profil bağlantısı kaldırıldı.", **self.get_snapshot()}

    def set_hide_owned(self, hide: bool) -> dict[str, Any]:
        with self._lock:
            self._owned_cfg["hideOwned"] = bool(hide)
        self._save_owned()
        return {"ok": True, **self.get_snapshot()}

    def toggle_manual_owned(self, game: dict[str, Any]) -> dict[str, Any]:
        title = str(game.get("title") or "").strip()
        gid = str(game.get("id") or "").strip()
        nt = _norm_title(title)
        if not title and not gid:
            return {"ok": False, "error": "Oyun bilgisi eksik.", **self.get_snapshot()}
        with self._lock:
            arr = list(self._owned_cfg.get("manualOwned") or [])
            idx = next((i for i, x in enumerate(arr) if (gid and x.get("id") == gid) or (nt and x.get("normTitle") == nt)), -1)
            if idx >= 0:
                rm = arr.pop(idx)
                msg = f"{rm.get('title', title)} 'Bende Var' listesinden çıkarıldı."
                marked = False
            else:
                arr.insert(0, {"id": gid, "title": title, "normTitle": nt})
                msg = f"{title} 'Bende Var' olarak işaretlendi ve gizlendi ✓"
                marked = True
            self._owned_cfg["manualOwned"] = arr
        self._save_owned()
        return {"ok": True, "owned": marked, "message": msg, **self.get_snapshot()}

    def _is_owned_unlocked(self, deal: dict[str, Any]) -> bool:
        aid = str(deal.get("steamAppId") or "").strip()
        nt = str(deal.get("normTitle") or _norm_title(deal.get("title", "")))
        did = str(deal.get("id") or "")
        if aid and (aid in self._local_steam_ids or aid in self._owned_cfg.get("cloudSteamIds", [])):
            return True
        if nt and (nt in self._local_titles or nt in self._owned_cfg.get("cloudTitles", [])):
            return True
        for m in (self._owned_cfg.get("manualOwned") or []):
            if (did and m.get("id") == did) or (nt and m.get("normTitle") == nt):
                return True
        return False

    def _load_favs(self) -> list[dict[str, Any]]:
        try:
            if self._favs_path.is_file():
                d = json.loads(self._favs_path.read_text(encoding="utf-8"))
                if isinstance(d, list):
                    return d
        except Exception:
            pass
        return []

    def _save_favs(self) -> None:
        with self._lock:
            payload = json.dumps(self._favorites, ensure_ascii=False, indent=2)
        try:
            self._favs_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _load_notified(self) -> dict[str, int]:
        try:
            if self._seen_path.is_file():
                d = json.loads(self._seen_path.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    return {str(k): int(v) for k, v in d.items()}
        except Exception:
            pass
        return {}

    def _save_notified(self) -> None:
        with self._lock:
            items = list(self._notified.items())[-600:]
            payload = json.dumps(dict(items), ensure_ascii=False, indent=2)
        try:
            self._seen_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def start(self, on_notify: Callable[[str, str, str, str], None] | None = None) -> None:
        self._on_notify = on_notify
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _is_favorite_unlocked(self, deal: dict[str, Any]) -> bool:
        did = str(deal.get("id") or "")
        nt = str(deal.get("normTitle") or _norm_title(deal.get("title", "")))
        for f in self._favorites:
            if (did and f.get("id") == did) or (nt and f.get("normTitle") == nt):
                return True
        return False

    def toggle_favorite(self, game: dict[str, Any]) -> dict[str, Any]:
        title = str(game.get("title") or "").strip()
        gid = str(game.get("id") or "").strip()
        nt = _norm_title(title)
        if not title and not gid:
            return {"ok": False, "error": "Oyun bilgisi eksik.", **self.get_snapshot()}

        added = False
        with self._lock:
            idx = -1
            for i, f in enumerate(self._favorites):
                if (gid and f.get("id") == gid) or (nt and f.get("normTitle") == nt):
                    idx = i
                    break
            if idx >= 0:
                removed_name = self._favorites[idx].get("title", title)
                self._favorites.pop(idx)
                msg = f"{removed_name} favorilerden çıkarıldı."
            else:
                self._favorites.insert(0, {
                    "id": gid or f"fav_{nt.replace(' ', '_')}",
                    "title": title,
                    "normTitle": nt,
                    "store": str(game.get("store") or "steam"),
                    "storeLabel": str(game.get("storeLabel") or "Steam"),
                    "thumbnail": str(game.get("thumbnail") or ""),
                    "url": str(game.get("url") or ""),
                    "steamAppId": str(game.get("steamAppId") or ""),
                })
                added = True
                msg = f"{title} favorilere eklendi ★ (indirime girince bildirim alacaksın!)"
        self._save_favs()
        return {"ok": True, "favorite": added, "message": msg, **self.get_snapshot()}

    def refresh_all(self, notify: bool = True) -> dict[str, Any]:
        already_running = False
        with self._lock:
            if self._refreshing:
                already_running = True
            else:
                self._refreshing = True
        if already_running:
            return self.get_snapshot()

        try:
            self.scan_local_libraries()
            # Fetch broad mix of ALL discount tiers (popular AAA 20-75% + 80%+ mega deals + Epic Free!)
            buckets: list[list[dict[str, Any]]] = [[], [], [], [], [], []]

            def _run(i: int, fn: Callable[[], list[dict[str, Any]]]) -> None:
                try:
                    buckets[i] = fn()
                except Exception:
                    buckets[i] = []

            threads = [
                threading.Thread(target=_run, args=(0, _fetch_steam_official), daemon=True),
                threading.Thread(target=_run, args=(1, _fetch_epic_free_and_promos), daemon=True),
                threading.Thread(target=_run, args=(2, lambda: _fetch_cheapshark_store(1, "steam", "Steam", "Metacritic", 50)), daemon=True),
                threading.Thread(target=_run, args=(3, lambda: _fetch_cheapshark_store(1, "steam", "Steam", "DealRating", 45)), daemon=True),
                threading.Thread(target=_run, args=(4, lambda: _fetch_cheapshark_store(1, "steam", "Steam", "Savings", 25)), daemon=True),
                threading.Thread(target=_run, args=(5, lambda: _fetch_cheapshark_store(25, "epic", "Epic Games", "DealRating", 55)), daemon=True),
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=11.0)

            # Merge & deduplicate by (store, normTitle), preferring official Steam/Epic entries first!
            merged: dict[tuple[str, str], dict[str, Any]] = {}
            for bucket in buckets:
                for d in bucket:
                    key = (d["store"], d["normTitle"])
                    if key not in merged:
                        merged[key] = d
                    else:
                        # Keep higher discount if same store/game
                        if d["discount"] > merged[key]["discount"]:
                            merged[key]["discount"] = d["discount"]
                            merged[key]["salePrice"] = d["salePrice"]
                            merged[key]["salePriceText"] = d["salePriceText"]
                            merged[key]["isFree"] = d["isFree"]

            # Also check any favorite Steam games directly via Steam store API if not already in the deals feed!
            with self._lock:
                favs_copy = list(self._favorites)
            for fv in favs_copy:
                aid = str(fv.get("steamAppId") or "")
                nt = str(fv.get("normTitle") or "")
                if aid and ("steam", nt) not in merged:
                    try:
                        info = _http_json(f"https://store.steampowered.com/api/appdetails?appids={aid}&cc=tr&l=turkish&filters=price_overview,basic", timeout=6.0)
                        ad = (info.get(aid) or {}).get("data") or {}
                        po = ad.get("price_overview") or {}
                        disc = int(po.get("discount_percent") or 0)
                        if disc > 0:
                            cur = str(po.get("currency") or "USD")
                            orig = round(float(po.get("initial") or 0) / 100.0, 2)
                            final = round(float(po.get("final") or 0) / 100.0, 2)
                            merged[("steam", nt)] = {
                                "id": f"steam_{aid}",
                                "store": "steam",
                                "storeLabel": "Steam",
                                "title": fv.get("title") or ad.get("name") or f"App {aid}",
                                "normTitle": nt,
                                "discount": disc,
                                "salePrice": final,
                                "normalPrice": orig,
                                "salePriceText": po.get("final_formatted") or _fmt_price(final, cur),
                                "normalPriceText": po.get("initial_formatted") or _fmt_price(orig, cur),
                                "currency": cur,
                                "thumbnail": fv.get("thumbnail") or f"https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{aid}/header.jpg",
                                "url": f"https://store.steampowered.com/app/{aid}/",
                                "isFree": final <= 0.001 or disc >= 100,
                                "metacritic": 0,
                                "steamAppId": aid,
                            }
                    except Exception:
                        pass

            all_deals = list(merged.values())
            usd_try = get_live_usd_try_rate()
            _enrich_steam_turkey_prices(all_deals, usd_try)
            first_run_empty = False
            notifs_to_send: list[tuple[str, str, str, str]] = []
            dirty_seen = False

            with self._lock:
                first_run_empty = len(self._notified) == 0
                self._deals = all_deals
                self._last_updated = datetime.datetime.now().strftime("%H:%M:%S")
                mega_sent = 0

                for d in all_deals:
                    if self._owned_cfg.get("hideOwned", True) and self._is_owned_unlocked(d):
                        continue
                    is_fav = self._is_favorite_unlocked(d)
                    disc = int(d.get("discount") or 0)
                    did = d["id"]
                    prev_disc = self._notified.get(did, 0)

                    # ONLY notify if: (1) Favorite game on sale, OR (2) Discount >= 80% (or 100% Free)!
                    should_notify = (is_fav and disc > 0) or (disc >= MEGA_DISCOUNT_THRESHOLD)
                    if not should_notify:
                        continue
                    if disc <= prev_disc:
                        continue

                    self._notified[did] = disc
                    dirty_seen = True

                    if notify and self._on_notify:
                        # On very first startup with empty history, cap non-favorite mega popups to top 2 so we don't spam 15 toasts at once
                        if is_fav:
                            notifs_to_send.append((
                                f"★ Favori Oyun İndirimde (-%{disc})!",
                                f"{d['title']} ({d['storeLabel']}): {d['normalPriceText']} → {d['salePriceText']}",
                                "warn",
                                d["url"],
                            ))
                        elif (not first_run_empty) or mega_sent < 2:
                            mega_sent += 1
                            tag = "🎁 ÜCRETSİZ OYUN" if d["isFree"] else f"🔥 %{disc} Süper İndirim"
                            notifs_to_send.append((
                                f"{tag}: {d['title']}",
                                f"{d['storeLabel']} · {d['normalPriceText']} → {d['salePriceText']}",
                                "info",
                                d["url"],
                            ))

            if dirty_seen:
                self._save_notified()

            for t, m, lvl, link in notifs_to_send:
                try:
                    if self._on_notify:
                        self._on_notify(t, m, lvl, link)
                except Exception:
                    pass
        finally:
            with self._lock:
                self._refreshing = False
        return self.get_snapshot()

    def _loop(self) -> None:
        time.sleep(5.0)
        self.refresh_all(notify=True)
        while not self._stop.is_set():
            # Refresh live Steam & Epic Games deals every 10 minutes
            for _ in range(600):
                if self._stop.is_set():
                    return
                time.sleep(1.0)
            self.refresh_all(notify=True)

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            hide_owned = bool(self._owned_cfg.get("hideOwned", True))
            grouped: dict[str, dict[str, Any]] = {}
            hidden_owned_count = 0
            matched_fav_norms: set[str] = set()

            for d in self._deals:
                owned = self._is_owned_unlocked(d)
                if owned and hide_owned:
                    hidden_owned_count += 1
                    continue
                is_fav = self._is_favorite_unlocked(d)
                nt = str(d.get("normTitle") or _norm_title(d.get("title", "")))
                if is_fav:
                    matched_fav_norms.add(nt)

                offer = {
                    "store": d["store"],
                    "storeLabel": d["storeLabel"],
                    "discount": int(d.get("discount") or 0),
                    "salePrice": d.get("salePrice", 0),
                    "normalPrice": d.get("normalPrice", 0),
                    "salePriceTry": float(d.get("salePriceTry") or 0),
                    "normalPriceTry": float(d.get("normalPriceTry") or 0),
                    "salePriceText": d.get("salePriceText") or "",
                    "normalPriceText": d.get("normalPriceText") or "",
                    "isFree": bool(d.get("isFree")),
                    "url": d.get("url") or "",
                    "steamAppId": d.get("steamAppId") or "",
                }

                if nt not in grouped:
                    grouped[nt] = {
                        **d,
                        "favorite": is_fav,
                        "owned": owned,
                        "isMega": int(d.get("discount") or 0) >= MEGA_DISCOUNT_THRESHOLD,
                        "stores": [d["store"]],
                        "offers": [offer],
                    }
                else:
                    cur = grouped[nt]
                    # Avoid duplicate same-store offer; keep better discount for same store
                    existing_idx = next((i for i, o in enumerate(cur["offers"]) if o["store"] == offer["store"]), -1)
                    if existing_idx >= 0:
                        if offer["discount"] > cur["offers"][existing_idx]["discount"]:
                            cur["offers"][existing_idx] = offer
                    else:
                        cur["offers"].append(offer)
                        cur["stores"].append(offer["store"])
                    # Prefer Steam wide header thumbnail if Epic thumb is missing
                    if (not cur.get("thumbnail") or d["store"] == "steam") and d.get("thumbnail"):
                        cur["thumbnail"] = d["thumbnail"]
                    if d.get("steamAppId") and not cur.get("steamAppId"):
                        cur["steamAppId"] = d["steamAppId"]
                    cur["favorite"] = cur["favorite"] or is_fav
                    cur["isFeatured"] = bool(cur.get("isFeatured") or d.get("isFeatured"))
                    cur["metacritic"] = max(int(cur.get("metacritic") or 0), int(d.get("metacritic") or 0))

            out_deals: list[dict[str, Any]] = []
            for item in grouped.values():
                # Sort store offers by cheapest TL price first (free first, then lowest salePriceTry, then highest discount)
                item["offers"].sort(key=lambda o: (0 if o["isFree"] else 1, o["salePriceTry"], -o["discount"]))
                best = item["offers"][0]
                item["store"] = best["store"]
                item["storeLabel"] = best["storeLabel"]
                item["discount"] = max(o["discount"] for o in item["offers"])
                item["isFree"] = any(o["isFree"] for o in item["offers"])
                item["isMega"] = item["discount"] >= MEGA_DISCOUNT_THRESHOLD
                item["salePrice"] = best["salePrice"]
                item["normalPrice"] = best["normalPrice"]
                item["salePriceTry"] = best["salePriceTry"]
                item["normalPriceTry"] = best["normalPriceTry"]
                item["salePriceText"] = best["salePriceText"]
                item["normalPriceText"] = best["normalPriceText"]
                item["url"] = best["url"]
                item["multiStore"] = len(item["offers"]) > 1
                out_deals.append(item)

            # Sort: 1) Favorites ALWAYS FIRST -> 2) Free Games -> 3) >=80% Mega prioritized -> 4) Popular/Featured & ALL other discounts (75%..10%) shown right below!
            out_deals.sort(key=lambda x: (
                0 if x["favorite"] else 1,
                0 if x.get("isFree") else 1,
                0 if x["isMega"] else 1,
                0 if x.get("isFeatured") else 1,
                -int(x.get("metacritic") or 0),
                -int(x.get("discount") or 0),
                (x.get("title") or "").lower(),
            ))

            steam_cnt = sum(1 for x in out_deals if "steam" in x["stores"])
            epic_cnt = sum(1 for x in out_deals if "epic" in x["stores"])
            mega_cnt = sum(1 for x in out_deals if x["isMega"])
            free_cnt = sum(1 for x in out_deals if x["isFree"])
            favs_out = [
                {**f, "onSaleNow": f.get("normTitle", "") in matched_fav_norms}
                for f in self._favorites
            ]
            total_owned_known = len(
                self._local_steam_ids
                | set(self._owned_cfg.get("cloudSteamIds", []))
                | self._local_titles
                | set(self._owned_cfg.get("cloudTitles", []))
                | {str(x.get("normTitle") or "") for x in (self._owned_cfg.get("manualOwned") or [])}
            )

            special_events = _compute_special_sales_calendar()
            active_event_count = sum(1 for e in special_events if e["active"])
            # Include ALL seasonal/store deals (not only 80%+!) — prioritize Favorites -> Free -> Featured -> 80%+ -> High Metacritic -> All other discounts!
            special_deals = list(out_deals)
            special_deals.sort(key=lambda x: (
                0 if x["favorite"] else 1,
                0 if x.get("isFree") else 1,
                0 if x.get("isFeatured") else 1,
                0 if x["isMega"] else 1,
                -int(x.get("metacritic") or 0),
                -int(x.get("discount") or 0),
            ))

            return {
                "refreshing": self._refreshing,
                "lastUpdated": self._last_updated or "--",
                "usdTryRate": float(_USD_TRY_CACHE["rate"]),
                "totalCount": len(out_deals),
                "steamCount": steam_cnt,
                "epicCount": epic_cnt,
                "megaCount": mega_cnt,
                "freeCount": free_cnt,
                "favoriteCount": len(favs_out),
                "favorites": favs_out,
                "hideOwned": hide_owned,
                "hiddenOwnedCount": hidden_owned_count,
                "ownedLibraryCount": total_owned_known,
                "steamConnected": bool(self._owned_cfg.get("steamConnected", False)),
                "steamProfile": str(self._owned_cfg.get("steamProfile") or ""),
                "detectedSteamId": self._detected_steam_id,
                "manualOwned": list(self._owned_cfg.get("manualOwned") or []),
                "specialEvents": special_events,
                "activeEventCount": active_event_count,
                "specialDeals": special_deals[:90],
                "deals": out_deals,
            }


def _has_url_protocol(proto: str) -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, proto):
            return True
    except Exception:
        return False


_EPIC_SLUG_CACHE: dict[str, str] = {}


def _resolve_epic_product_slug(title: str, raw_url: str = "") -> str:
    """Resolve the exact Epic Games Store /p/<slug> so Epic Games Launcher opens the exact game page!"""
    m_url = re.search(r"store\.epicgames\.com/(?:[a-zA-Z\-]+/)?(p|bundles)/([a-zA-Z0-9_\-]+)", raw_url or "")
    if m_url:
        return f"{m_url.group(1)}/{m_url.group(2)}"

    nt = _norm_title(title)
    if not nt:
        return ""
    if nt in _EPIC_SLUG_CACHE:
        return _EPIC_SLUG_CACHE[nt]

    slug_words = set(re.findall(r"[a-z0-9]+", nt))
    best_path = ""
    best_score = -1.0
    try:
        q = urllib.parse.quote(f"site:store.epicgames.com/p/ {title}")
        ddg_headers = {
            "User-Agent": UA_HEADERS["User-Agent"],
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,tr;q=0.8",
        }
        req = urllib.request.Request(f"https://html.duckduckgo.com/html/?q={q}", headers=ddg_headers)
        html = urllib.request.urlopen(req, timeout=6.0).read().decode("utf-8", errors="ignore")
        # Decode URL-encoded uddg= links as well as plain URLs
        decoded = urllib.parse.unquote(html)
        candidates = re.findall(r"store\.epicgames\.com/(?:[a-zA-Z\-]+/)?(p|bundles)/([a-z0-9\-]{2,90})", decoded, re.IGNORECASE)
        seen: set[str] = set()
        for kind, slug in candidates:
            sl_low = slug.lower()
            path = f"{kind.lower()}/{sl_low}"
            if path in seen:
                continue
            seen.add(path)
            s_toks = set(re.findall(r"[a-z0-9]+", sl_low))
            # Strip trailing Epic random hex suffix (e.g. -fa5116) when scoring
            s_clean = {w for w in s_toks if not (len(w) == 6 and re.fullmatch(r"[0-9a-f]{6}", w))}
            inter = len(slug_words & s_clean)
            if inter == 0:
                continue
            union = max(1, len(slug_words | s_clean))
            score = (inter / union) + (0.25 if inter == len(slug_words) else 0.0)
            if score > best_score:
                best_score = score
                best_path = path
    except Exception:
        pass

    if not best_path:
        # Strip trailing edition qualifiers so base Epic product page (e.g. "battlefield-2042") resolves cleanly
        base_t = re.sub(
            r"\b(elite|deluxe|ultimate|gold|complete|definitive|standard|goty|game of the year|remastered|collectors?)\s+edition\b",
            "",
            nt,
            flags=re.IGNORECASE,
        ).strip()
        fallback = re.sub(r"[^a-z0-9]+", "-", (base_t or nt)).strip("-")
        if fallback:
            best_path = f"p/{fallback}"

    if best_path:
        _EPIC_SLUG_CACHE[nt] = best_path
    return best_path


def open_deal_in_client(store: str, url: str = "", steam_app_id: str = "", title: str = "") -> dict[str, Any]:
    """Open a deal directly inside the installed Steam or Epic Games Launcher desktop app (fallback: Opera)."""
    from win32_system import open_url_in_opera

    st = (store or "").strip().lower()
    aid = (steam_app_id or "").strip()
    raw_url = (url or "").strip()
    name = (title or "").strip()

    if not aid and "store.steampowered.com/app/" in raw_url:
        m = re.search(r"/app/(\d+)", raw_url)
        if m:
            aid = m.group(1)

    try:
        if st == "steam" and (_has_url_protocol("steam") or _find_steam_root() is not None):
            uri = f"steam://store/{aid}" if aid else f"steam://openurl/{raw_url or 'https://store.steampowered.com/specials/'}"
            os.startfile(uri)  # type: ignore[attr-defined]
            return {"ok": True, "client": "Steam", "message": f"Steam uygulamasında açıldı: {name or aid}"}

        if st == "epic" and _has_url_protocol("com.epicgames.launcher"):
            slug_path = _resolve_epic_product_slug(name, raw_url)
            if slug_path:
                # Universal Epic Games Launcher deep-link directly to the exact game store page!
                uri = f"com.epicgames.launcher://store/{slug_path}"
            elif "free-games" in raw_url:
                uri = "com.epicgames.launcher://store/free-games"
            else:
                uri = "com.epicgames.launcher://store/browse"
            os.startfile(uri)  # type: ignore[attr-defined]
            return {"ok": True, "client": "Epic Games", "uri": uri, "message": f"Epic Games'te oyun sayfası açıldı: {name or slug_path}"}
    except Exception:
        pass

    # Fallback to Opera GX / default browser if launcher isn't installed
    if raw_url:
        res = open_url_in_opera(raw_url)
        return {"ok": bool(res.get("ok", True)), "client": res.get("browser", "Tarayıcı"), "message": f"Tarayıcıda açıldı: {name or raw_url}"}
    return {"ok": False, "message": "Mağaza adresi bulunamadı."}


GAME_DEALS = GameDealsTracker()
