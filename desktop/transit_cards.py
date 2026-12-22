"""Turkish City Transit Cards Center (#5 — Tokart, İstanbulkart, AnkaraKart, İzmirim Kart, KentKart, Custom)
for Meleven driver (M11):
- Built-in templates for Tokart (Tokat) + major Turkish city transit cards + custom city card support.
- Tracks card balance (₺), quick '-1 Biniş' fare deduction, '+ Bakiye Yükle', low-balance warning (<40 ₺),
  card number note, and 1-click official online top-up URL!
- Synced between PC & Mobile via %AppData%\\M11.driver\\transit_cards.json (and cached offline on Mobile!).
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import secrets
import threading
import time
from typing import Any


def _transit_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "transit_cards.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "transit_cards.json"


TRANSIT_TEMPLATES: list[dict[str, Any]] = [
    {"key": "tokart", "name": "Tokart (Tokat)", "city": "Tokat", "color": "#00e664", "fare": 16.0, "topupUrl": "https://www.tokart.com.tr/", "appPackage": "com.kentkart.tokat", "appName": "Tokart Mobil"},
    {"key": "istanbulkart", "name": "İstanbulkart", "city": "İstanbul", "color": "#0ea5e9", "fare": 20.0, "topupUrl": "https://www.istanbulkart.istanbul/", "appPackage": "com.belbim.istanbulkart", "appName": "İstanbulkart Mobil"},
    {"key": "ankarakart", "name": "AnkaraKart (EGO)", "city": "Ankara", "color": "#ef4444", "fare": 21.0, "topupUrl": "https://www.ankarakart.com.tr/", "appPackage": "com.ego.android.egocepte", "appName": "EGO Cep'te"},
    {"key": "izmirim", "name": "İzmirim Kart", "city": "İzmir", "color": "#f97316", "fare": 20.0, "topupUrl": "https://www.izmirimkart.com.tr/", "appPackage": "tr.gov.izmir.izmirimkart", "appName": "İzmirim Kart"},
    {"key": "kentkart", "name": "KentKart", "city": "Türkiye Geneli", "color": "#a855f7", "fare": 18.0, "topupUrl": "https://www.kentkart.com/", "appPackage": "com.kentkart.mobile", "appName": "KentKart Mobil"},
    {"key": "bursakart", "name": "BursaKart", "city": "Bursa", "color": "#22c55e", "fare": 20.0, "topupUrl": "https://www.bursakart.com.tr/", "appPackage": "com.burulas.bursakart", "appName": "BursaKart"},
    {"key": "antalyakart", "name": "AntalyaKart", "city": "Antalya", "color": "#eab308", "fare": 20.0, "topupUrl": "https://www.antalyakart.com.tr/", "appPackage": "com.kentkart.antalya", "appName": "AntalyaKart"},
    {"key": "custom", "name": "Özel Ulaşım Kartı", "city": "Diğer Şehir", "color": "#38bdf8", "fare": 18.0, "topupUrl": "", "appPackage": "", "appName": "Resmi Uygulama"},
]


class TransitCardsManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _transit_path()
        self._cards: list[dict[str, Any]] = self._load()

    def _load(self) -> list[dict[str, Any]]:
        try:
            if self._path.is_file():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return [x for x in raw if isinstance(x, dict) and x.get("id")]
        except Exception:
            pass
        # Start with a ready-to-use Tokart card template (users can edit/delete or add Istanbulkart etc.)
        return [{
            "id": "tc_tokart_default",
            "templateKey": "tokart",
            "name": "Tokart (Tokat)",
            "city": "Tokat",
            "cardNo": "",
            "balance": 0.0,
            "fare": 16.0,
            "color": "#00e664",
            "topupUrl": "https://www.tokart.com.tr/",
            "updatedAt": time.strftime("%d.%m %H:%M"),
        }]

    def _save_unlocked(self) -> None:
        try:
            self._path.write_text(json.dumps(self._cards, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            out = []
            for c in self._cards:
                row = dict(c)
                bal = float(row.get("balance") or 0.0)
                fare = max(0.5, float(row.get("fare") or 16.0))
                row["ridesLeft"] = int(bal // fare)
                row["lowBalance"] = bal < (fare * 2.5)
                tpl = next((t for t in TRANSIT_TEMPLATES if t["key"] == row.get("templateKey")), TRANSIT_TEMPLATES[-1])
                row.setdefault("appPackage", tpl.get("appPackage", ""))
                row.setdefault("appName", tpl.get("appName", "Resmi Uygulama"))
                out.append(row)
        return {"ok": True, "cards": out, "templates": TRANSIT_TEMPLATES}

    def save_card(self, data: dict[str, Any]) -> dict[str, Any]:
        tkey = str(data.get("templateKey") or "tokart").lower()
        tpl = next((t for t in TRANSIT_TEMPLATES if t["key"] == tkey), TRANSIT_TEMPLATES[-1])
        name = str(data.get("name") or tpl["name"]).strip()[:60] or tpl["name"]
        city = str(data.get("city") or tpl["city"]).strip()[:40]
        card_no = str(data.get("cardNo") or "").strip()[:32]
        balance = max(0.0, round(float(data.get("balance") or 0.0), 2))
        fare = max(0.5, round(float(data.get("fare") or tpl["fare"]), 2))
        color = str(data.get("color") or tpl["color"]).strip()
        topup_url = str(data.get("topupUrl") or tpl["topupUrl"]).strip()
        cid = str(data.get("id") or "").strip()

        with self._lock:
            existing = next((c for c in self._cards if c.get("id") == cid), None) if cid else None
            if existing:
                existing.update({
                    "templateKey": tkey, "name": name, "city": city, "cardNo": card_no,
                    "balance": balance, "fare": fare, "color": color, "topupUrl": topup_url,
                    "updatedAt": time.strftime("%d.%m %H:%M"),
                })
                msg = f"🚌 '{name}' güncellendi."
            else:
                self._cards.insert(0, {
                    "id": f"tc_{secrets.token_hex(4)}",
                    "templateKey": tkey,
                    "name": name,
                    "city": city,
                    "cardNo": card_no,
                    "balance": balance,
                    "fare": fare,
                    "color": color,
                    "topupUrl": topup_url,
                    "updatedAt": time.strftime("%d.%m %H:%M"),
                })
                msg = f"🚌 '{name}' ulaşım kartlarına eklendi!"
            self._save_unlocked()
        return {"ok": True, "message": msg, **self.get_snapshot()}

    def adjust_balance(self, card_id: str, delta: float) -> dict[str, Any]:
        with self._lock:
            c = next((x for x in self._cards if x.get("id") == card_id), None)
            if not c:
                return {"ok": False, "error": "Kart bulunamadı."}
            cur = float(c.get("balance") or 0.0)
            nxt = max(0.0, round(cur + float(delta), 2))
            c["balance"] = nxt
            c["updatedAt"] = time.strftime("%d.%m %H:%M")
            nm = c.get("name") or "Kart"
            self._save_unlocked()
        sign = "+" if delta >= 0 else ""
        return {"ok": True, "message": f"{nm}: {sign}{delta:.2f} ₺ → Güncel: {nxt:.2f} ₺", **self.get_snapshot()}

    def delete_card(self, card_id: str) -> dict[str, Any]:
        with self._lock:
            self._cards = [x for x in self._cards if x.get("id") != card_id]
            self._save_unlocked()
        return {"ok": True, "message": "Kart silindi.", **self.get_snapshot()}


TRANSIT_CARDS = TransitCardsManager()
