"""Universal PC Auto-Detector & 360° Multi-Angle Product Image Fetcher for Meleven Driver.

When ANY user installs Meleven Driver on ANY Windows PC (Monster, ASUS, Lenovo, MSI, HP, Dell, Acer, custom desktop):
1. Detects exact manufacturer, model name, form factor (laptop/desktop), CPU, GPU, RAM, and display specs.
2. If the PC is Monster Abra A5 V20.4, instantly maps our built-in rectified HD 7-surface texture pack.
3. For ANY other PC model, automatically searches the web for official multi-angle product photographs
   (front/screen, top keyboard deck, back lid/logo, underside cooling vents, rear/side ports),
   downloads & caches them locally in %AppData%\\M11.driver\\model_cache\\<slug>\\,
   and serves them cleanly to the 360° 3D viewer!
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import threading
import time
import urllib.parse
import urllib.request
from typing import Any
import winreg

from win32_monster import get_display_info, get_nvidia_gpu_telemetry, get_pc_hardware_identity
from win32_system import get_battery_info, get_memory_info

FACES = ("screen", "deck", "lid", "bottom", "rear", "left", "right")
BUILTIN_ABRA_TEX = {
    "screen": "/abra_tex_screen.png",
    "deck":   "/abra_tex_deck.png",
    "lid":    "/abra_tex_lid.png",
    "bottom": "/abra_tex_bottom.png",
    "rear":   "/abra_tex_rear.png",
    "left":   "/abra_tex_left.png",
    "right":  "/abra_tex_right.png",
}

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", (text or "pc").lower()).strip("_")
    return s[:48] or "generic_pc"


def _cache_root() -> Path:
    base = Path(os.environ.get("APPDATA") or str(Path.home())) / "M11.driver" / "model_cache"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _detect_gpu_name_fallback() -> str:
    nv = get_nvidia_gpu_telemetry(force=False)
    if nv.get("available") and nv.get("name"):
        return str(nv["name"])
    # Fallback: read Windows Display adapter description from Registry (works for AMD / Intel / NVIDIA!)
    try:
        base_key = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_key) as root:
            best = ""
            for i in range(8):
                try:
                    sub = f"{i:04d}"
                    with winreg.OpenKey(root, sub) as k:
                        desc = str(winreg.QueryValueEx(k, "DriverDesc")[0]).strip()
                        if desc:
                            if any(w in desc.lower() for w in ("rtx", "gtx", "radeon rx", "arc")):
                                return desc
                            if not best:
                                best = desc
                except Exception:
                    continue
            if best:
                return best
    except Exception:
        pass
    return "Dahili Ekran Kartı"


def _detect_brand_accent(full_name: str) -> str:
    low = full_name.lower()
    if any(w in low for w in ("monster", "razer", "abra", "tulpar", "semruk", "huma")):
        return "#00e664"
    if any(w in low for w in ("rog", "asus", "msi", "omen", "predator", "nitro")):
        return "#ff4d6d"
    if any(w in low for w in ("legion", "lenovo", "dell", "alienware", "victus", "hp")):
        return "#38bdf8"
    return "#00e664"


def _bing_image_urls(query: str, limit: int = 6) -> list[str]:
    """Fetch clean product image candidate URLs from Bing Images (no API key required)."""
    try:
        q = urllib.parse.quote_plus(query)
        url = f"https://www.bing.com/images/search?q={q}&qft=+filterui:imagesize-large&form=IRFLTR"
        req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept-Language": "en-US,en;q=0.9"})
        with urllib.request.urlopen(req, timeout=7.0) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        # Extract murl (media URL) fields embedded in Bing result metadata
        raw_urls = re.findall(r'murl&quot;:&quot;(https?://[^&]+?)&quot;', html)
        if not raw_urls:
            raw_urls = re.findall(r'"murl":"(https?://[^"]+)"', html)
        out: list[str] = []
        seen: set[str] = set()
        for u in raw_urls:
            clean = u.replace("\\/", "/").strip()
            low = clean.lower()
            if clean in seen:
                continue
            if any(bad in low for bad in ("youtube", "tiktok", "watermark", "shutterstock", "alamy", ".svg", ".gif")):
                continue
            seen.add(clean)
            out.append(clean)
            if len(out) >= limit:
                break
        return out
    except Exception:
        return []


def _download_valid_image(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _UA})
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            ctype = str(resp.headers.get("Content-Type") or "").lower()
            if "image" not in ctype and not url.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                return False
            data = resp.read(3_500_000)
            if len(data) < 6000:
                return False
            dest.write_bytes(data)
            return True
    except Exception:
        return False


class DeviceModelFetcher:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._fetching = False
        self._status_msg = ""
        self._progress = 0
        self._custom_override_model = ""

    def get_hardware_profile(self) -> dict[str, Any]:
        hw = get_pc_hardware_identity()
        bat = get_battery_info()
        mem = get_memory_info()
        disp = get_display_info()
        gpu_name = _detect_gpu_name_fallback()

        mfg = str(hw.get("manufacturer") or "PC").strip()
        model = str(hw.get("model") or "Windows PC").strip()
        low = f"{mfg} {model}".lower()
        generic_names = ("system product name", "to be filled by o.e.m.", "default string", "pc")
        if model.lower() in generic_names:
            display_name = f"{mfg} PC".strip()
        elif mfg and mfg.lower() in model.lower():
            display_name = model
        else:
            display_name = f"{mfg} {model}".strip()

        if self._custom_override_model:
            display_name = self._custom_override_model

        is_abra_v204 = ("abra" in low and "v20" in low) and not self._custom_override_model
        is_monster = any(w in low for w in ("monster", "abra", "tulpar", "semruk", "huma", "tongfang", "uniwill"))
        form_factor = "laptop" if bat.get("hasBattery") or is_monster else "desktop"
        slug = _slugify(display_name)
        cache_dir = _cache_root() / slug

        textures: dict[str, str] = {}
        cached_count = 0
        if is_abra_v204:
            textures = dict(BUILTIN_ABRA_TEX)
            source = "builtin-hd"
            cached_count = 7
        else:
            for face in FACES:
                f_path = cache_dir / f"{face}.img"
                if f_path.is_file() and f_path.stat().st_size > 4000:
                    textures[face] = f"/api/model-tex/{slug}/{face}?t={int(f_path.stat().st_mtime)}"
                    cached_count += 1
            source = "web-cached" if cached_count >= 2 else "adaptive-3d"

        return {
            "manufacturer": mfg,
            "model": model,
            "displayName": display_name,
            "slug": slug,
            "formFactor": form_factor,
            "isMonster": is_monster,
            "isBuiltInAbra": is_abra_v204,
            "brandAccent": _detect_brand_accent(display_name),
            "cpuName": hw.get("cpuName") or "İşlemci",
            "cpuCores": hw.get("cpuCores") or 0,
            "gpuName": gpu_name,
            "ramTotalGb": mem.get("totalGb") or 0,
            "screenText": f"{disp.get('width', 1920)}x{disp.get('height', 1080)} · {disp.get('refreshHz', 60)}Hz",
            "osDisplay": hw.get("osDisplay") or "Windows",
            "modelSource": source,
            "cachedFaces": cached_count,
            "textures": textures,
            "fetching": self._fetching,
            "fetchStatus": self._status_msg,
            "fetchProgress": self._progress,
        }

    def get_cached_texture_bytes(self, slug: str, face: str) -> tuple[bytes, str] | None:
        safe_slug = _slugify(slug)
        if face not in FACES:
            return None
        p = _cache_root() / safe_slug / f"{face}.img"
        if not p.is_file():
            return None
        raw = p.read_bytes()
        if raw.startswith(b"\x89PNG"):
            mime = "image/png"
        elif raw.startswith(b"RIFF") and b"WEBP" in raw[:16]:
            mime = "image/webp"
        else:
            mime = "image/jpeg"
        return raw, mime

    def start_auto_fetch(self, custom_model: str = "", force: bool = False) -> dict[str, Any]:
        with self._lock:
            if custom_model.strip():
                self._custom_override_model = custom_model.strip()[:64]
            elif custom_model == "__AUTO__":
                self._custom_override_model = ""
            if self._fetching:
                return {"ok": True, "fetching": True, "message": "Model görselleri zaten indiriliyor..."}

        prof = self.get_hardware_profile()
        if prof["isBuiltInAbra"] and not force:
            return {
                "ok": True,
                "fetching": False,
                "message": "Monster Abra A5 V20.4 için yerleşik 7 yüzeyli HD paket zaten aktif!",
                "profile": prof,
            }

        target_name = prof["displayName"]
        slug = prof["slug"]
        cache_dir = _cache_root() / slug
        cache_dir.mkdir(parents=True, exist_ok=True)

        def _worker() -> None:
            with self._lock:
                self._fetching = True
                self._progress = 5
                self._status_msg = f"'{target_name}' için 360° çok açılı görseller aranıyor..."
            try:
                queries = {
                    "screen": f'"{target_name}" laptop front display screen official product',
                    "deck":   f'"{target_name}" keyboard top view touchpad',
                    "lid":    f'"{target_name}" back lid logo cover',
                    "bottom": f'"{target_name}" bottom cover cooling vents underside',
                    "rear":   f'"{target_name}" rear ports hdmi back side',
                    "left":   f'"{target_name}" left side ports usb',
                    "right":  f'"{target_name}" right side ports',
                }
                done = 0
                found_any = 0
                for face, q in queries.items():
                    dest = cache_dir / f"{face}.img"
                    if not force and dest.is_file() and dest.stat().st_size > 4000:
                        done += 1
                        found_any += 1
                        self._progress = int((done / len(queries)) * 100)
                        continue
                    self._status_msg = f"'{target_name}' — {face} açısı aranıyor..."
                    cands = _bing_image_urls(q, limit=5)
                    for u in cands:
                        if _download_valid_image(u, dest):
                            found_any += 1
                            break
                    done += 1
                    self._progress = int((done / len(queries)) * 100)

                meta = {"displayName": target_name, "fetchedAt": int(time.time()), "found": found_any}
                (cache_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
                self._status_msg = (
                    f"✓ '{target_name}' için {found_any}/7 gerçek açı indirildi ve 3D modele giydirildi!"
                    if found_any > 0
                    else f"'{target_name}' için uyarlanabilir 3D kasa hazır."
                )
            except Exception as exc:
                self._status_msg = f"Model arama uyarısı: {exc}"
            finally:
                with self._lock:
                    self._fetching = False
                    self._progress = 100

        threading.Thread(target=_worker, name="M11ModelFetcher", daemon=True).start()
        return {
            "ok": True,
            "fetching": True,
            "message": f"'{target_name}' için internetten 360° çok açılı görseller taranıyor...",
            "profile": prof,
        }


DEVICE_MODEL_FETCHER = DeviceModelFetcher()
