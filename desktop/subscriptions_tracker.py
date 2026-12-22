"""Automatic Subscription & Renewal Payment Tracker (#23) for Meleven driver (M11):
- Auto-discovers active subscriptions directly from the user's connected Google Account (Gmail)
  scanning receipts/renewal notices from Google Play Store, Kick, Spotify, YouTube Premium,
  Netflix, Disney+, Amazon Prime, Discord Nitro, Exxen, BluTV, Apple, Adobe, etc.
- Extracts service name, price (₺ / $ / €), billing cycle (monthly/yearly), and next renewal date.
- Flags upcoming renewals (<= 5 days) as priority warning alerts pinned at the top of the UI!
- Persists cleanly in %AppData%\\M11.driver\\subscriptions.json.
"""
from __future__ import annotations

import datetime
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any
import urllib.parse

from google_account import GOOGLE_ACCOUNT, _extract_gmail_body, _http_json


def _subs_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "subscriptions.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "subscriptions.json"


_GMAIL_SUB_QUERY = (
    '("Google Play" OR "googleplay" OR "kick.com" OR "Kick" OR "YouTube Premium" '
    'OR "Spotify" OR "Netflix" OR "Discord Nitro" OR "Exxen" OR "BluTV" OR "Disney+" OR "Amazon Prime") '
    '(abonelik OR subscription OR fatura OR receipt OR sipariş OR order OR yenilenecek OR renew OR ödeme OR billing) '
    'newer_than:180d'
)

_PRICE_RE = re.compile(
    r"(?:(?:₺|TL|TRY)\s*([0-9]{1,5}(?:[.,][0-9]{1,2})?))|"
    r"(?:([0-9]{1,5}(?:[.,][0-9]{1,2})?)\s*(?:₺|TL|TRY))|"
    r"(?:(?:\$|USD)\s*([0-9]{1,4}(?:[.,][0-9]{1,2})?))|"
    r"(?:(?:€|EUR)\s*([0-9]{1,4}(?:[.,][0-9]{1,2})?))",
    re.I,
)


def _extract_price(text: str) -> str:
    m = _PRICE_RE.search(text or "")
    if not m:
        return "Otomatik"
    if m.group(1):
        return f"{m.group(1)} ₺"
    if m.group(2):
        return f"{m.group(2)} ₺"
    if m.group(3):
        return f"${m.group(3)}"
    if m.group(4):
        return f"€{m.group(4)}"
    return "Otomatik"


def _classify_subscription(frm: str, subj: str, body: str) -> tuple[str, str, str] | None:
    """Return (platform, service_name, icon) or None if not a real subscription receipt."""
    low_all = f"{frm} {subj} {body[:1200]}".lower()
    if any(w in low_all for w in ("iptal edildi", "canceled", "cancelled", "has been canceled", "sona erdi")):
        # Still note canceled only if not a newer active receipt; skip canceled emails
        return None
    if not any(w in low_all for w in ("abonelik", "subscription", "yenile", "renew", "fatura", "receipt", "sipariş", "order", "ödeme", "plan", "üyelik", "member")):
        return None

    # 1) Google Play Store
    if "google play" in low_all or "googleplay" in frm.lower():
        # Try to extract exact app/subscription name from Turkish/English Google Play receipts
        svc = "Google Play Aboneliği"
        for pat in (
            r"(?:Abonelik|Subscription)\s*[:\-]\s*([^\n\r(]{3,55})",
            r"Google Play['’]den\s+([^\n\r]{3,50}?)\s+(?:sipariş|abonelik)",
            r"Your Google Play (?:Order|Subscription)[^:\n]*:\s*([^\n\r]{3,55})",
            r"([^\n\r]{3,45})\s*\((?:aylık|yıllık|monthly|yearly)\)",
        ):
            mm = re.search(pat, f"{subj}\n{body[:1500]}", re.I)
            if mm:
                cand = re.sub(r"\s+", " ", mm.group(1)).strip(" -•:")
                if len(cand) >= 3 and "google play" not in cand.lower():
                    svc = cand[:50]
                    break
        return ("Google Play", svc, "▶️")

    # 2) Kick
    if "kick.com" in low_all or ("kick" in frm.lower() and any(w in low_all for w in ("sub", "abone", "tier", "stripe", "receipt", "fatura"))):
        svc = "Kick Kanal Aboneliği"
        mm = re.search(r"(?:subscription to|abonelik|channel)\s+([a-zA-Z0-9_\-]{3,30})", f"{subj} {body[:800]}", re.I)
        if mm:
            svc = f"Kick · {mm.group(1)}"
        return ("Kick", svc, "🟢")

    # 3) Other major platforms
    known = [
        ("youtube premium", "YouTube", "YouTube Premium", "📺"),
        ("spotify", "Spotify", "Spotify Premium", "🎵"),
        ("netflix", "Netflix", "Netflix", "🎬"),
        ("discord", "Discord", "Discord Nitro", "💬"),
        ("amazon prime", "Amazon", "Amazon Prime", "📦"),
        ("disney+", "Disney+", "Disney+", "✨"),
        ("exxen", "Exxen", "Exxen", "🟡"),
        ("blutv", "BluTV", "BluTV", "🔵"),
        ("gain", "GAİN", "GAİN", "🔴"),
    ]
    for needle, plat, label, ico in known:
        if needle in low_all:
            return (plat, label, ico)
    return None


class SubscriptionsTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _subs_path()
        self._subs: list[dict[str, Any]] = []
        self._dismissed: set[str] = set()
        self._kick_username: str = ""
        self._last_scan_at: str = ""
        self._last_error: str = ""
        self._load()

    def _load(self) -> None:
        try:
            if self._path.is_file():
                d = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(d, dict):
                    self._subs = [s for s in (d.get("subs") or []) if isinstance(s, dict) and s.get("id")]
                    self._dismissed = set(str(x) for x in (d.get("dismissed") or []))
                    self._kick_username = str(d.get("kickUsername") or "")
                    self._last_scan_at = str(d.get("lastScanAt") or "")
        except Exception:
            pass

    def _save_unlocked(self) -> None:
        try:
            payload = {
                "subs": self._subs,
                "dismissed": list(self._dismissed),
                "kickUsername": self._kick_username,
                "lastScanAt": self._last_scan_at,
            }
            self._path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _compute_days_until(self, next_date_iso: str) -> int:
        try:
            nd = datetime.date.fromisoformat(next_date_iso[:10])
            today = datetime.date.today()
            while nd < today:
                nd += datetime.timedelta(days=30)
            return (nd - today).days
        except Exception:
            return 30

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            out: list[dict[str, Any]] = []
            for s in self._subs:
                if s.get("id") in self._dismissed:
                    continue
                item = dict(s)
                days_left = self._compute_days_until(str(item.get("nextRenewalDate") or ""))
                item["daysUntil"] = days_left
                item["dueSoon"] = days_left <= 5
                if days_left == 0:
                    item["dueText"] = "BUGÜN YENİLENİYOR!"
                elif days_left == 1:
                    item["dueText"] = "YARIN yenileniyor"
                else:
                    item["dueText"] = f"{days_left} gün kaldı"
                out.append(item)
            out.sort(key=lambda x: (0 if x["dueSoon"] else 1, x["daysUntil"], str(x.get("serviceName") or "")))
            warnings = [x for x in out if x["dueSoon"]]
            return {
                "ok": True,
                "googleConnected": GOOGLE_ACCOUNT.is_connected(),
                "googleEmail": GOOGLE_ACCOUNT.get_status().get("email", ""),
                "kickUsername": self._kick_username,
                "subscriptions": out,
                "warnings": warnings,
                "warningCount": len(warnings),
                "lastScanAt": self._last_scan_at or "--",
                "error": self._last_error,
            }

    def scan_from_google(self) -> dict[str, Any]:
        if not GOOGLE_ACCOUNT.is_connected():
            return {
                "ok": False,
                "error": "Otomatik abonelik taraması için önce Ayarlar / Mail sekmesinden Google hesabını bağla.",
                **self.get_snapshot(),
            }
        token = GOOGLE_ACCOUNT._get_valid_access_token()
        if not token:
            return {"ok": False, "error": "Google oturumu yenilenemedi.", **self.get_snapshot()}

        hdr = {"Authorization": f"Bearer {token}"}
        q_enc = urllib.parse.quote(_GMAIL_SUB_QUERY)
        try:
            lst = _http_json(f"https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults=40&q={q_enc}", headers=hdr)
        except Exception as e:
            with self._lock:
                self._last_error = str(e)
            return {"ok": False, "error": f"Gmail tarama hatası: {e}", **self.get_snapshot()}

        found_map: dict[str, dict[str, Any]] = {}
        for item in (lst.get("messages") or [])[:35]:
            mid = item.get("id")
            if not mid:
                continue
            try:
                full = _http_json(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{mid}?format=full", headers=hdr)
                payload = full.get("payload") or {}
                hmap = {h["name"].lower(): h["value"] for h in (payload.get("headers") or []) if "name" in h}
                frm = hmap.get("from", "")
                subj = hmap.get("subject", "")
                body = _extract_gmail_body(payload) or full.get("snippet", "")
                cls = _classify_subscription(frm, subj, body)
                if not cls:
                    continue
                plat, svc_name, ico = cls
                # Parse receipt date
                try:
                    dt = parsedate_to_datetime(hmap.get("date", ""))
                    rec_date = dt.date()
                except Exception:
                    rec_date = datetime.date.today()

                low_txt = f"{subj} {body[:1200]}".lower()
                is_yearly = any(w in low_txt for w in ("yıllık", "annual", "yearly", "/year", "12 ay"))
                cycle_days = 365 if is_yearly else 30
                next_dt = rec_date + datetime.timedelta(days=cycle_days)
                today = datetime.date.today()
                while next_dt < today:
                    next_dt += datetime.timedelta(days=cycle_days)

                key = f"{plat.lower()}:{re.sub(r'[^a-z0-9]', '', svc_name.lower())}"
                prev = found_map.get(key)
                if prev and prev["lastReceiptDate"] >= rec_date.isoformat():
                    continue
                found_map[key] = {
                    "id": key,
                    "platform": plat,
                    "serviceName": svc_name,
                    "icon": ico,
                    "priceText": _extract_price(f"{subj} {body[:1400]}"),
                    "cycle": "Yıllık" if is_yearly else "Aylık",
                    "lastReceiptDate": rec_date.isoformat(),
                    "nextRenewalDate": next_dt.isoformat(),
                    "source": "Google Hesabı (Otomatik)",
                }
            except Exception:
                continue

        with self._lock:
            self._subs = list(found_map.values())
            self._last_scan_at = datetime.datetime.now().strftime("%d.%m %H:%M")
            self._last_error = ""
            self._save_unlocked()

        snap = self.get_snapshot()
        cnt = len(snap["subscriptions"])
        snap["message"] = f"✓ Google hesabından {cnt} aktif abonelik otomatik bulundu!" if cnt else "Google hesabında son 6 ayda yeni abonelik faturası bulunamadı."
        return snap

    def connect_kick_account(self, username: str) -> dict[str, Any]:
        u = re.sub(r"[^a-zA-Z0-9_\-]", "", str(username or "").strip().lstrip("@"))
        if not u:
            return {"ok": False, "error": "Geçerli bir Kick kullanıcı adı gir."}
        with self._lock:
            self._kick_username = u
            self._save_unlocked()
        if GOOGLE_ACCOUNT.is_connected():
            res = self.scan_from_google()
            res["message"] = f"🟢 Kick (@{u}) bağlandı ve abonelikler tarandı!"
            return res
        return {"ok": True, "message": f"🟢 Kick (@{u}) abonelik takibine bağlandı! Google hesabını da bağlarsan Kick/Play Store faturaları otomatik düşer.", **self.get_snapshot()}

    def dismiss(self, sub_id: str) -> dict[str, Any]:
        with self._lock:
            self._dismissed.add(str(sub_id or ""))
            self._save_unlocked()
        return {"ok": True, "message": "Abonelik gizlendi.", **self.get_snapshot()}


SUBSCRIPTIONS = SubscriptionsTracker()
