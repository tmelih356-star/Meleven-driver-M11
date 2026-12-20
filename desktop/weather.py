"""Live Weather Service for Meleven driver (M11) — powered by Open-Meteo (zero API key, zero deps):
- Auto-detects user's city via IP geolocation on first run (falls back to İstanbul)
- Supports searching and saving ANY city worldwide (Open-Meteo Geocoding API)
- Provides current temperature, feels-like, humidity, wind km/h, Turkish condition & icon type,
  plus a 5-day Min/Max forecast cached cleanly for 10 minutes.
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import threading
import time
from typing import Any
import urllib.parse
import urllib.request

DAYS_TR = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]

WMO_MAP: dict[int, tuple[str, str]] = {
    0: ("Açık / Güneşli", "sun"),
    1: ("Az Bulutlu", "partly"),
    2: ("Parçalı Bulutlu", "partly"),
    3: ("Çok Bulutlu", "cloud"),
    45: ("Sisli", "fog"),
    48: ("Kırağılı Sis", "fog"),
    51: ("Hafif Çiseleme", "rain"),
    53: ("Çiseleme", "rain"),
    55: ("Yoğun Çiseleme", "rain"),
    61: ("Hafif Yağmur", "rain"),
    63: ("Yağmurlu", "rain"),
    65: ("Şiddetli Yağmur", "rain"),
    71: ("Hafif Kar", "snow"),
    73: ("Kar Yağışlı", "snow"),
    75: ("Yoğun Kar", "snow"),
    80: ("Sağanak Yağış", "rain"),
    81: ("Kuvvetli Sağanak", "rain"),
    82: ("Şiddetli Sağanak", "storm"),
    85: ("Kar Sağanağı", "snow"),
    86: ("Yoğun Kar Sağanağı", "snow"),
    95: ("Gök Gürültülü Fırtına", "storm"),
    96: ("Dolu & Fırtına", "storm"),
    99: ("Şiddetli Dolu Fırtınası", "storm"),
}


def _storage_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "weather.json"
    except Exception:
        fallback = Path(__file__).parent / ".data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback / "weather.json"


def _wmo_info(code: int) -> tuple[str, str]:
    return WMO_MAP.get(int(code), ("Parçalı Bulutlu", "partly"))


class WeatherService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._city: dict[str, Any] = self._load_city()
        self._cache: dict[str, Any] | None = None
        self._cache_ts: float = 0.0

    def _load_city(self) -> dict[str, Any]:
        try:
            p = _storage_path()
            if p.exists():
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict) and "lat" in raw and "lon" in raw:
                    return raw
        except Exception:
            pass
        return {"name": "İstanbul", "country": "Türkiye", "lat": 41.0082, "lon": 28.9784, "auto": True}

    def _save_city(self) -> None:
        with self._lock:
            payload = json.dumps(self._city, ensure_ascii=False, indent=2)
        try:
            _storage_path().write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _try_auto_detect_city(self) -> None:
        with self._lock:
            if not self._city.get("auto"):
                return
        try:
            req = urllib.request.Request("http://ip-api.com/json/?fields=status,city,country,lat,lon&lang=tr", headers={"User-Agent": "MelevenDriver/5.0"})
            data = json.loads(urllib.request.urlopen(req, timeout=3.5).read().decode("utf-8", errors="ignore"))
            if data.get("status") == "success" and data.get("city"):
                with self._lock:
                    self._city = {
                        "name": str(data["city"]),
                        "country": str(data.get("country", "")),
                        "lat": float(data["lat"]),
                        "lon": float(data["lon"]),
                        "auto": False,
                    }
                self._save_city()
        except Exception:
            pass

    def set_city_by_name(self, query: str) -> dict[str, Any]:
        q = (query or "").strip()
        if not q:
            return self.get_weather(force=True)
        try:
            url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(q)}&count=1&language=tr&format=json"
            req = urllib.request.Request(url, headers={"User-Agent": "MelevenDriver/5.0"})
            data = json.loads(urllib.request.urlopen(req, timeout=6.0).read().decode("utf-8", errors="ignore"))
            results = data.get("results") or []
            if not results:
                return {"ok": False, "error": f'"{q}" şehri bulunamadı.', "weather": self.get_weather(force=False)}
            r = results[0]
            with self._lock:
                self._city = {
                    "name": str(r.get("name", q)),
                    "country": str(r.get("country", "")),
                    "lat": float(r["latitude"]),
                    "lon": float(r["longitude"]),
                    "auto": False,
                }
                self._cache = None
            self._save_city()
            return {"ok": True, "weather": self.get_weather(force=True)}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "weather": self.get_weather(force=False)}

    def get_weather(self, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            if not force and self._cache and (now - self._cache_ts) < 600.0:
                return dict(self._cache)
            auto_needed = bool(self._city.get("auto"))

        if auto_needed:
            self._try_auto_detect_city()

        with self._lock:
            city = dict(self._city)

        try:
            url = (
                f"https://api.open-meteo.com/v1/forecast?latitude={city['lat']}&longitude={city['lon']}"
                "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day"
                "&daily=weather_code,temperature_2m_max,temperature_2m_min"
                "&timezone=auto&forecast_days=5"
            )
            req = urllib.request.Request(url, headers={"User-Agent": "MelevenDriver/5.0"})
            raw = json.loads(urllib.request.urlopen(req, timeout=6.0).read().decode("utf-8", errors="ignore"))
            cur = raw.get("current") or {}
            daily = raw.get("daily") or {}
            cond, icon = _wmo_info(int(cur.get("weather_code", 1)))

            days: list[dict[str, Any]] = []
            dates = daily.get("time") or []
            codes = daily.get("weather_code") or []
            maxs = daily.get("temperature_2m_max") or []
            mins = daily.get("temperature_2m_min") or []
            for i in range(min(5, len(dates))):
                try:
                    dt = datetime.date.fromisoformat(dates[i])
                    day_lbl = "Bugün" if i == 0 else DAYS_TR[dt.weekday()]
                except Exception:
                    day_lbl = dates[i]
                dc, di = _wmo_info(int(codes[i]) if i < len(codes) else 1)
                days.append({
                    "day": day_lbl,
                    "condition": dc,
                    "icon": di,
                    "maxC": round(float(maxs[i])) if i < len(maxs) else 0,
                    "minC": round(float(mins[i])) if i < len(mins) else 0,
                })

            snap = {
                "ok": True,
                "city": city["name"],
                "country": city.get("country", ""),
                "tempC": round(float(cur.get("temperature_2m", 0)), 1),
                "feelsLikeC": round(float(cur.get("apparent_temperature", 0)), 1),
                "humidity": int(cur.get("relative_humidity_2m", 0)),
                "windKmh": round(float(cur.get("wind_speed_10m", 0)), 1),
                "isDay": bool(cur.get("is_day", 1)),
                "condition": cond,
                "icon": icon,
                "todayMinC": days[0]["minC"] if days else 0,
                "todayMaxC": days[0]["maxC"] if days else 0,
                "forecast": days,
                "updatedAt": datetime.datetime.now().strftime("%H:%M"),
            }
            with self._lock:
                self._cache = snap
                self._cache_ts = now
            return dict(snap)
        except Exception as exc:
            with self._lock:
                if self._cache:
                    return dict(self._cache)
            return {
                "ok": False,
                "city": city["name"],
                "country": city.get("country", ""),
                "tempC": None,
                "feelsLikeC": None,
                "humidity": 0,
                "windKmh": 0,
                "condition": "Bağlantı bekleniyor",
                "icon": "cloud",
                "forecast": [],
                "error": str(exc),
            }


WEATHER_SERVICE = WeatherService()
