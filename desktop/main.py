"""M11.driver Local Server & Edge Desktop App Launcher (v1.2)."""
from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import zipfile
from typing import Any

from creator_studio import CREATOR_STUDIO
from custom_drivers import CUSTOM_DRIVERS
from custom_timers import CUSTOM_TIMERS
from device_model_fetcher import DEVICE_MODEL_FETCHER
from daily_planner import DAILY_PLANNER
from game_deals import GAME_DEALS, open_deal_in_client, search_store_games
from goodbyedpi_ctrl import GOODBYEDPI
from google_account import GOOGLE_ACCOUNT
from kick_tracker import KICK_TRACKER
from lol_auto_accept import LOL_AUTO_ACCEPT
from mail_client import MAIL_MANAGER
from media_downloader import MEDIA_DOWNLOADER
from notes_sync import NOTES_SYNC
from remote_access import REMOTE_ACCESS
from smartwatch_manager import SMARTWATCH
from sports_tracker import SPORTS_TRACKER
from spotify_desktop_widget import DESKTOP_SPOTIFY_WIDGET
from subscriptions_tracker import SUBSCRIPTIONS
from transit_cards import TRANSIT_CARDS
from notifications import NOTIFICATION_CENTER
from phone_remote import PHONE_REMOTE
from series_tracker import SERIES_TRACKER
from study_helper import STUDY_HELPER
from youtube_channels import YOUTUBE_CHANNELS
from storage import (
    load_keyboard_macros,
    load_profiles,
    load_rapid_fire_config,
    save_keyboard_macros,
    save_profiles,
    save_rapid_fire_config,
)
from weather import WEATHER_SERVICE
from win32_apps import close_running_app, launch_app, list_launchable_apps, list_running_apps
from win32_audio import (
    get_audio_device_state,
    set_audio_device_state,
    set_default_audio_endpoint,
    sync_saved_software_balances,
    toggle_default_mic_mute,
)
from win32_blic_t60 import BLIC_T60_RGB
from win32_devices import scan_connected_devices
from win32_engine import Win32Engine
from win32_keyboard import (
    KeyboardLedEffectRunner,
    apply_keyboard_settings,
    get_keyboard_settings,
    open_windows_dynamic_lighting,
)
from win32_monster import (
    apply_fan_mode,
    apply_monster_power_preset,
    get_live_mirror_snapshot,
    get_monster_snapshot,
    launch_monster_control_center,
    relaunch_as_admin,
    set_battery_mode,
    set_cpu_max_percent,
    set_display_color_profile,
    set_display_refresh_rate,
    set_fast_brightness,
    set_laptop_keyboard_rgb,
    setup_silent_admin_task,
    turn_off_display_screen,
)
from win32_mouse import apply_mouse_settings, get_mouse_settings
from win32_spotify import control_spotify, get_spotify_state, set_spotify_volume, stop_spotify_bridge
from win32_remote_screen import REMOTE_SCREEN
from win32_system import (
    LOCK_TIMER,
    change_lock_password,
    create_desktop_shortcut,
    disconnect_wifi,
    get_network_speed,
    get_speedtest_status,
    get_system_tray_snapshot,
    load_app_settings,
    open_url_in_opera,
    run_power_action,
    run_quick_action,
    save_app_settings,
    set_brightness,
    set_power_plan,
    start_speedtest,
)
from win32_touchpad import (
    apply_touchpad_settings,
    get_touchpad_settings,
    open_windows_touchpad_settings,
)
from win32_usage import USAGE_TRACKER

WEB_DIR = Path(__file__).parent / "web"
BASE_DIR = Path(__file__).resolve().parent
APP_VERSION = "17.1.0"
_PC_UPD_LOCK = threading.Lock()
_PC_UPD_CACHE: tuple[float, dict[str, Any]] | None = None
_PC_OTA_MANIFEST_URL = "https://raw.githubusercontent.com/tmelih356-star/Meleven-driver-M11/main/desktop/web/ota.json"
_PC_REPO_ZIP_URL = "https://github.com/tmelih356-star/Meleven-driver-M11/archive/refs/heads/main.zip"


def _ver_tuple(v: str) -> tuple[int, ...]:
    parts: list[int] = []
    for tok in str(v or "").strip().lstrip("vV").split("."):
        try:
            parts.append(int("".join(ch for ch in tok if ch.isdigit()) or "0"))
        except Exception:
            parts.append(0)
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts or [0])


def check_pc_app_update(force: bool = False) -> dict[str, Any]:
    global _PC_UPD_CACHE
    now = time.monotonic()
    with _PC_UPD_LOCK:
        if not force and _PC_UPD_CACHE and (now - _PC_UPD_CACHE[0]) < 600.0:
            return dict(_PC_UPD_CACHE[1])
    result: dict[str, Any] = {
        "ok": False,
        "currentVersion": APP_VERSION,
        "latestVersion": APP_VERSION,
        "updateAvailable": False,
        "notes": "",
    }
    try:
        url = f"{_PC_OTA_MANIFEST_URL}?t={int(time.time())}"
        req = urllib.request.Request(url, headers={"User-Agent": f"MelevenM11/{APP_VERSION}", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        latest = str(data.get("uiVersion") or "").strip() or APP_VERSION
        result = {
            "ok": True,
            "currentVersion": APP_VERSION,
            "latestVersion": latest,
            "updateAvailable": _ver_tuple(latest) > _ver_tuple(APP_VERSION),
            "notes": str(data.get("notes") or "").strip(),
        }
    except Exception as exc:
        result["error"] = str(exc)
    with _PC_UPD_LOCK:
        _PC_UPD_CACHE = (now, dict(result))
    return result


def _relaunch_self() -> None:
    try:
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        subprocess.Popen([sys.executable, str(Path(__file__).resolve())], cwd=str(BASE_DIR), creationflags=flags)
    except Exception:
        pass
    os._exit(0)


def perform_pc_self_update() -> dict[str, Any]:
    repo_root = BASE_DIR.parent
    updated_via_git = False
    # Fast path: clean git checkout can fast-forward directly
    if (repo_root / ".git").exists():
        try:
            st = subprocess.run(
                ["git", "-C", str(repo_root), "status", "--porcelain"],
                capture_output=True, text=True, timeout=6.0,
            )
            if st.returncode == 0 and not (st.stdout or "").strip():
                pr = subprocess.run(
                    ["git", "-C", str(repo_root), "pull", "--ff-only", "origin", "main"],
                    capture_output=True, text=True, timeout=30.0,
                )
                if pr.returncode == 0:
                    updated_via_git = True
        except Exception:
            pass

    if not updated_via_git:
        try:
            with tempfile.TemporaryDirectory() as td:
                td_path = Path(td)
                zip_path = td_path / "update.zip"
                req = urllib.request.Request(_PC_REPO_ZIP_URL, headers={"User-Agent": f"MelevenM11/{APP_VERSION}"})
                with urllib.request.urlopen(req, timeout=45.0) as resp:
                    zip_path.write_bytes(resp.read())
                with zipfile.ZipFile(zip_path, "r") as zf:
                    zf.extractall(td_path / "ext")
                desktop_src = next((td_path / "ext").glob("*/desktop"), None)
                if not desktop_src or not (desktop_src / "main.py").is_file():
                    return {"ok": False, "error": "Güncelleme paketi doğrulanamadı."}
                for src_item in desktop_src.rglob("*"):
                    rel = src_item.relative_to(desktop_src)
                    if any(part in (".data", "__pycache__") for part in rel.parts):
                        continue
                    dst_item = BASE_DIR / rel
                    if src_item.is_dir():
                        dst_item.mkdir(parents=True, exist_ok=True)
                    else:
                        dst_item.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_item, dst_item)
        except Exception as exc:
            return {"ok": False, "error": f"Güncelleme indirilemedi: {exc}"}

    if not (BASE_DIR / "main.py").is_file():
        return {"ok": False, "error": "main.py bulunamadı, yeniden başlatma iptal edildi."}

    threading.Timer(1.2, _relaunch_self).start()
    return {
        "ok": True,
        "restarting": True,
        "message": "Yeni sürüm yüklendi — Meleven driver yeniden başlatılıyor...",
    }
ENGINE = Win32Engine()
LED_RUNNER = KeyboardLedEffectRunner()
STATE_LOCK = threading.Lock()
API_CACHE_LOCK = threading.Lock()
API_TTL_CACHE: dict[str, tuple[float, Any]] = {}


def _cached_api(key: str, ttl_sec: float, fn: Any) -> Any:
    now = time.monotonic()
    with API_CACHE_LOCK:
        hit = API_TTL_CACHE.get(key)
        if hit and (now - hit[0]) < ttl_sec:
            return hit[1]
    val = fn()
    with API_CACHE_LOCK:
        API_TTL_CACHE[key] = (time.monotonic(), val)
    return val
PROFILES_CACHE: list[dict[str, Any]] = []
KBD_MACROS_CACHE: list[dict[str, Any]] = []
ACTIVE_SERVER: ThreadingHTTPServer | None = None
ACTIVE_PORT: int = 47110


def init_state() -> None:
    global PROFILES_CACHE, KBD_MACROS_CACHE
    PROFILES_CACHE = load_profiles()
    KBD_MACROS_CACHE = load_keyboard_macros()
    rf_cfg = load_rapid_fire_config()

    if PROFILES_CACHE:
        ENGINE.update_macros(PROFILES_CACHE[0].get("macros", []))
    ENGINE.update_keyboard_macros(KBD_MACROS_CACHE)
    ENGINE.update_rapid_fire(rf_cfg)


class M11RequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _is_remote_tunnel_req(self) -> bool:
        if self.headers.get("CF-Connecting-IP") or self.headers.get("X-Forwarded-For"):
            return True
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        if not host or host in ("127.0.0.1", "localhost"):
            return False
        if host.startswith(("192.168.", "10.", "172.", "100.")):
            return False
        return True

    def _extract_remote_key(self, qs: dict[str, list[str]]) -> tuple[str, bool]:
        qkey = (qs.get("rkey") or [""])[0].strip()
        if qkey:
            return qkey, True
        hkey = (self.headers.get("X-M11-RKey") or "").strip()
        if hkey:
            return hkey, False
        raw_cookie = self.headers.get("Cookie") or ""
        for part in raw_cookie.split(";"):
            part = part.strip()
            if part.startswith("m11_rkey="):
                return part.split("=", 1)[1].strip(), False
        return "", False

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        rkey, rkey_from_qs = self._extract_remote_key(qs)
        if self._is_remote_tunnel_req() and path not in ("/api/health", "/icon-192.png", "/monster-logo.svg", "/manifest.json"):
            if not REMOTE_ACCESS.verify_remote_key(rkey):
                self._send_json({"ok": False, "error": "Yetkisiz uzaktan erişim — eşleştirilmiş cihaz anahtarı gerekli."}, status=403)
                return
        self._set_rkey_cookie = rkey if (rkey_from_qs and REMOTE_ACCESS.verify_remote_key(rkey)) else ""

        if path == "/api/health":
            self._send_json({"ok": True, "app": "Meleven driver (M11)", "version": "5.1"})
            return

        if path == "/api/devices":
            self._send_json({"version": ENGINE.device_version, "devices": scan_connected_devices()})
            return

        if path == "/api/devices/version":
            self._send_json({"version": ENGINE.device_version})
            return

        # Mouse endpoints
        if path == "/api/mouse/settings":
            self._send_json(get_mouse_settings())
            return

        if path == "/api/mouse/polling":
            self._send_json(ENGINE.get_polling_snapshot())
            return

        if path == "/api/mouse/rapidfire":
            self._send_json(ENGINE.get_rapid_fire())
            return

        if path == "/api/mouse/macros/status":
            self._send_json(ENGINE.get_macro_status())
            return

        if path == "/api/profiles":
            with STATE_LOCK:
                self._send_json({"profiles": PROFILES_CACHE})
            return

        # Keyboard endpoints
        if path == "/api/keyboard/settings":
            self._send_json(get_keyboard_settings())
            return

        if path == "/api/keyboard/macros":
            with STATE_LOCK:
                status = ENGINE.get_keyboard_macro_status()
                self._send_json({"macros": KBD_MACROS_CACHE, **status})
            return

        if path == "/api/keyboard/macros/status":
            self._send_json(ENGINE.get_keyboard_macro_status())
            return

        if path == "/api/keyboard/leds":
            self._send_json(LED_RUNNER.get_status())
            return

        if path == "/api/keyboard/blic-rgb":
            self._send_json(BLIC_T60_RGB.get_status())
            return

        # Audio / Headset endpoints (supports unified Output + Input pair!)
        if path == "/api/audio/state":
            inst = (qs.get("id") or [""])[0]
            self._send_json(get_audio_device_state(inst))
            return

        if path == "/api/audio/pair":
            out_id = (qs.get("out") or [""])[0]
            in_id = (qs.get("in") or [""])[0]
            sync_saved_software_balances()
            self._send_json({
                "output": get_audio_device_state(out_id) if out_id else None,
                "input": get_audio_device_state(in_id) if in_id else None,
            })
            return

        # Touchpad endpoints (separated from Mouse)
        if path == "/api/touchpad/settings":
            self._send_json(get_touchpad_settings())
            return

        # Windows System Tray & Quick Settings (TTL-cached to keep PC CPU ultra-low!)
        if path == "/api/system/tray":
            full = (qs.get("full") or ["0"])[0] == "1"
            if full:
                snap = get_system_tray_snapshot(include_slow=True)
                snap["masterAudio"] = get_audio_device_state("")
            else:
                def _build_tray() -> dict[str, Any]:
                    s = get_system_tray_snapshot(include_slow=False)
                    s["masterAudio"] = get_audio_device_state("")
                    return s
                snap = _cached_api("sys_tray_fast", 2.0, _build_tray)
            # Also expose clean flat telemetry fields alongside nested objects!
            mem = snap.get("memory") or {}
            bat = snap.get("battery") or {}
            wf = snap.get("wifi") or {}
            aud = snap.get("masterAudio") or {}
            snap["cpuPercent"] = snap.get("cpu", 0)
            snap["ramPercent"] = mem.get("percent", 0)
            snap["ramUsedGb"] = mem.get("usedGb", 0.0)
            snap["ramTotalGb"] = mem.get("totalGb", 0.0)
            snap["batteryPercent"] = bat.get("percent", 100)
            snap["batteryPlugged"] = bool(bat.get("pluggedIn", True))
            snap["batteryText"] = bat.get("remainingText", "")
            snap["wifiName"] = wf.get("ssid", "")
            snap["wifiSignal"] = wf.get("signal", 0)
            snap["ip"] = wf.get("ip", "")
            snap["volume"] = aud.get("volume", 50)
            snap["muted"] = bool(aud.get("muted", False))
            self._send_json(snap)
            return

        if path == "/api/system/live-mirror":
            self._send_json(get_live_mirror_snapshot())
            return

        if path == "/api/system/hardware-profile":
            self._send_json(DEVICE_MODEL_FETCHER.get_hardware_profile())
            return

        if path.startswith("/api/model-tex/"):
            segs = [s for s in path[len("/api/model-tex/"):].split("/") if s]
            if len(segs) == 2:
                found = DEVICE_MODEL_FETCHER.get_cached_texture_bytes(segs[0], segs[1].split(".")[0])
                if found:
                    raw, mime = found
                    self.send_response(200)
                    self.send_header("Content-Type", mime)
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("Cache-Control", "public, max-age=3600")
                    self.end_headers()
                    self.wfile.write(raw)
                    return
            self.send_error(404)
            return

        if path == "/api/system/net-speed":
            self._send_json(get_network_speed())
            return

        if path == "/api/system/speedtest":
            self._send_json(get_speedtest_status())
            return

        if path == "/api/system/lock-timer":
            self._send_json(LOCK_TIMER.get_status())
            return

        # Spotify corner mini-controller (TTL-cached to prevent CPU spikes)
        if path == "/api/spotify/state":
            self._send_json(_cached_api("spotify_state", 2.5, get_spotify_state))
            return

        # Application screen time / usage tracker (day | week | month)
        if path == "/api/usage":
            period = (qs.get("period") or ["day"])[0]
            self._send_json(USAGE_TRACKER.get_snapshot(period=period))
            return

        # Watched TV series live tracker
        if path == "/api/series":
            self._send_json(SERIES_TRACKER.get_snapshot())
            return

        # Followed YouTube Channels live tracker
        if path == "/api/youtube/channels":
            self._send_json(YOUTUBE_CHANNELS.get_snapshot())
            return

        # Private Mail Inbox
        if path == "/api/mail":
            self._send_json(MAIL_MANAGER.get_snapshot())
            return

        # Google Account OAuth status & callback
        if path == "/api/google/status":
            self._send_json(GOOGLE_ACCOUNT.get_status(ACTIVE_PORT))
            return

        if path == "/api/google/callback":
            code = (qs.get("code") or [""])[0]
            st_param = (qs.get("state") or [""])[0]
            err = (qs.get("error") or [""])[0]
            ok, msg = GOOGLE_ACCOUNT.handle_oauth_callback(code, st_param, err)
            if ok:
                # Automatically sync Gmail & YouTube Subscriptions right after login!
                def _post_login_sync() -> None:
                    try:
                        MAIL_MANAGER.sync_inbox(notify=False)
                    except Exception:
                        pass
                    try:
                        subs = GOOGLE_ACCOUNT.fetch_youtube_subscriptions(limit=50)
                        if subs:
                            YOUTUBE_CHANNELS.import_channels(subs)
                    except Exception:
                        pass
                threading.Thread(target=_post_login_sync, daemon=True).start()
            html_out = (
                "<!DOCTYPE html><html lang='tr'><head><meta charset='UTF-8'><title>Meleven driver — Google</title></head>"
                "<body style='background:#050806;color:#f3f7f5;font-family:Segoe UI,sans-serif;display:grid;place-items:center;height:100vh;text-align:center;'>"
                f"<div style='background:#0c140f;border:1px solid #00e664;border-radius:16px;padding:28px 34px;max-width:440px;'>"
                f"<h2 style='color:{'#00e664' if ok else '#ff4d6d'};margin-bottom:10px;'>{'✓ Google Hesabı Bağlandı!' if ok else 'Bağlantı Başarısız'}</h2>"
                f"<p style='font-size:14px;color:#b2c4ba;margin-bottom:16px;'>{msg}</p>"
                f"<p style='font-size:12px;color:#748a7d;'>Maillerin ve takip ettiğin YouTube kanalları otomatik aktarılıyor. Bu sekmeyi kapatıp Meleven driver uygulamasına dönebilirsin.</p>"
                "</div></body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html_out)))
            self.end_headers()
            self.wfile.write(html_out)
            return

        if path in ("/api/lol/auto-accept", "/api/game/auto-accept"):
            self._send_json(LOL_AUTO_ACCEPT.get_status())
            return

        if path == "/api/lol/champ-select":
            self._send_json(LOL_AUTO_ACCEPT.get_champ_select_state())
            return

        if path == "/api/lol/champions":
            self._send_json(LOL_AUTO_ACCEPT.get_champions())
            return

        if path == "/api/remote/info":
            self._send_json(REMOTE_SCREEN.get_info())
            return

        if path == "/api/custom-timers":
            self._send_json(CUSTOM_TIMERS.get_snapshot())
            return

        if path == "/api/notes":
            self._send_json(NOTES_SYNC.get_snapshot())
            return

        if path == "/api/media/status":
            self._send_json(MEDIA_DOWNLOADER.get_status())
            return

        if path == "/api/media/file":
            dl_id = (qs.get("id") or [""])[0]
            fp = MEDIA_DOWNLOADER.get_file_path(dl_id)
            if not fp:
                self.send_error(404)
                return
            ctype, _ = mimetypes.guess_type(str(fp))
            ctype = ctype or "application/octet-stream"
            blob = fp.read_bytes()
            safe_disp = urllib.parse.quote(fp.name)
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{safe_disp}")
            self.send_header("Content-Length", str(len(blob)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(blob)
            return

        if path == "/api/goodbyedpi":
            self._send_json(GOODBYEDPI.get_status())
            return

        if path == "/api/spotify/desktop-widget":
            self._send_json(DESKTOP_SPOTIFY_WIDGET.get_status())
            return

        if path == "/api/planner":
            self._send_json(DAILY_PLANNER.get_snapshot())
            return

        if path == "/api/kick":
            self._send_json(KICK_TRACKER.get_snapshot())
            return

        if path == "/api/subscriptions":
            self._send_json(SUBSCRIPTIONS.get_snapshot())
            return

        if path == "/api/creator":
            per = (qs.get("period") or ["month"])[0]
            self._send_json(CREATOR_STUDIO.get_snapshot(period=per))
            return

        if path == "/api/app/update-check":
            force_upd = (qs.get("force") or ["0"])[0] == "1"
            self._send_json(check_pc_app_update(force=force_upd))
            return

        if path == "/api/transit":
            self._send_json(TRANSIT_CARDS.get_snapshot())
            return

        if path == "/api/smartwatch":
            do_scan = (qs.get("scan") or ["0"])[0] == "1"
            self._send_json(SMARTWATCH.get_snapshot(scan=do_scan))
            return

        if path == "/api/custom-drivers":
            self._send_json(CUSTOM_DRIVERS.get_snapshot())
            return

        # Live Sports & Esports Center (Mackolik / SofaScore style)
        if path == "/api/sports":
            cat = (qs.get("cat") or ["all"])[0]
            force = (qs.get("force") or ["0"])[0] == "1"
            self._send_json(SPORTS_TRACKER.get_scoreboard(category=cat, force=force))
            return

        if path == "/api/sports/detail":
            sp = (qs.get("sport") or [""])[0]
            lg = (qs.get("league") or [""])[0]
            ev = (qs.get("eventId") or [""])[0]
            self._send_json(SPORTS_TRACKER.get_match_detail(sp, lg, ev))
            return

        # Internet Remote Access & Saved Device Discovery
        if path == "/api/remote-access":
            self._send_json(REMOTE_ACCESS.get_status(ACTIVE_PORT))
            return

        if path == "/api/remote/frame.jpg":
            try:
                w = int((qs.get("w") or ["960"])[0])
                q = int((qs.get("q") or ["60"])[0])
            except Exception:
                w, q = 960, 60
            blob = REMOTE_SCREEN.capture_jpeg(target_width=w, quality=q)
            if not blob:
                self.send_error(503)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(blob)))
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.end_headers()
            self.wfile.write(blob)
            return

        if path == "/api/remote/stream":
            try:
                w = int((qs.get("w") or ["960"])[0])
                q = int((qs.get("q") or ["60"])[0])
                fps = max(4, min(25, int((qs.get("fps") or ["15"])[0])))
            except Exception:
                w, q, fps = 960, 60, 15
            frame_interval = 1.0 / float(fps)
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=m11frame")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()
            try:
                while True:
                    t0 = time.monotonic()
                    blob = REMOTE_SCREEN.capture_jpeg(target_width=w, quality=q)
                    if blob:
                        part = (
                            b"--m11frame\r\n"
                            b"Content-Type: image/jpeg\r\n"
                            + f"Content-Length: {len(blob)}\r\n\r\n".encode("ascii")
                            + blob
                            + b"\r\n"
                        )
                        self.wfile.write(part)
                        self.wfile.flush()
                    spent = time.monotonic() - t0
                    rem = frame_interval - spent
                    if rem > 0.005:
                        time.sleep(rem)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            return

        if path.startswith("/api/lol/champ-icon/"):
            raw_id = path.rsplit("/", 1)[-1].split(".")[0]
            try:
                cid = int(raw_id)
            except Exception:
                cid = 0
            blob = LOL_AUTO_ACCEPT.get_champion_icon(cid) if cid > 0 else None
            if not blob:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(blob)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(blob)
            return

        if path == "/api/study":
            self._send_json(STUDY_HELPER.get_snapshot())
            return

        if path == "/api/study/download-merged":
            eid = (qs.get("id") or [""])[0]
            pdf_path = STUDY_HELPER.get_merged_pdf_path(eid)
            if not pdf_path:
                self.send_error(404)
                return
            blob = pdf_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'attachment; filename="Meleven-Birlestirilmis-{eid}.pdf"')
            self.send_header("Content-Length", str(len(blob)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(blob)
            return

        if path == "/api/deals":
            self._send_json(GAME_DEALS.get_snapshot())
            return

        if path == "/api/deals/search":
            q = (qs.get("q") or [""])[0]
            self._send_json({"results": search_store_games(q)})
            return

        # Notification Center & Battery Alert settings
        if path == "/api/notifications":
            self._send_json(NOTIFICATION_CENTER.get_snapshot())
            return

        # Monster Abra A5 V20.4 Control & GPU Telemetry (TTL-cached to avoid nvidia-smi CPU spikes!)
        if path == "/api/monster/status":
            full = (qs.get("full") or ["0"])[0] == "1"
            if full:
                self._send_json(get_monster_snapshot(include_drivers=True))
            else:
                self._send_json(_cached_api("monster_fast", 5.0, lambda: get_monster_snapshot(include_drivers=False)))
            return

        # Phone Remote Control info & Direct Mobile App Auto-Download
        if path == "/api/phone/info":
            self._send_json(PHONE_REMOTE.get_connection_info(ACTIVE_PORT))
            return

        if path == "/api/phone-ctrl/state":
            self._send_json(PHONE_REMOTE.get_phone_control_state(ACTIVE_PORT))
            return

        if path == "/api/phone-ctrl/screen.jpg":
            jpeg, sw, sh = PHONE_REMOTE.get_phone_screen_frame()
            if not jpeg:
                self.send_response(204)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(len(jpeg)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Screen-W", str(sw))
            self.send_header("X-Screen-H", str(sh))
            self.end_headers()
            try:
                self.wfile.write(jpeg)
            except Exception:
                pass
            return

        if path == "/api/phone-ctrl/stream.mjpg":
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=m11frame")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.end_headers()
            last_seq = -1
            try:
                while True:
                    jpeg, seq = PHONE_REMOTE.wait_next_screen_frame(last_seq, timeout=1.2)
                    if not jpeg:
                        continue
                    last_seq = seq
                    hdr = (
                        b"--m11frame\r\n"
                        b"Content-Type: image/jpeg\r\n"
                        + f"Content-Length: {len(jpeg)}\r\n\r\n".encode("ascii")
                    )
                    self.wfile.write(hdr)
                    self.wfile.write(jpeg)
                    self.wfile.write(b"\r\n")
                    self.wfile.flush()
            except Exception:
                pass
            return

        if path == "/api/transfer/list":
            self._send_json(PHONE_REMOTE.list_transfer_files())
            return

        if path.startswith("/api/transfer/file/"):
            fid = urllib.parse.unquote(path[len("/api/transfer/file/"):]).strip()
            fpath, fname = PHONE_REMOTE.get_transfer_file(fid)
            if not fpath:
                self.send_error(404)
                return
            try:
                raw = fpath.read_bytes()
                ctype = mimetypes.guess_type(fname)[0] or "application/octet-stream"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Content-Disposition", f'attachment; filename="{urllib.parse.quote(fname)}"')
                self.end_headers()
                self.wfile.write(raw)
            except Exception:
                self.send_error(500)
            return

        if path == "/api/mobile/download-app":
            import base64 as _b64
            import uuid as _uuid
            info = PHONE_REMOTE.get_connection_info(ACTIVE_PORT)
            mob_url = info.get("mobileUrl") or info.get("url") or f"http://127.0.0.1:{ACTIVE_PORT}/mobile"
            plat = (qs.get("platform") or ["auto"])[0].lower()
            ua = (self.headers.get("User-Agent") or "").lower()
            is_ios = plat == "ios" or (plat == "auto" and any(k in ua for k in ("iphone", "ipad", "ipod")))
            icon_path = WEB_DIR / "icon-192.png"
            icon_b64 = _b64.b64encode(icon_path.read_bytes()).decode("ascii") if icon_path.is_file() else ""
            if is_ios:
                payload = (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    '<plist version="1.0"><dict>\n'
                    '<key>PayloadContent</key><array><dict>\n'
                    '<key>FullScreen</key><true/>\n'
                    f'<key>Icon</key><data>{icon_b64}</data>\n'
                    '<key>IsRemovable</key><true/>\n'
                    '<key>Label</key><string>Meleven M11</string>\n'
                    '<key>PayloadDescription</key><string>Meleven driver (M11) Mobil Uygulaması</string>\n'
                    '<key>PayloadDisplayName</key><string>Meleven M11</string>\n'
                    '<key>PayloadIdentifier</key><string>com.meleven.m11.webclip</string>\n'
                    '<key>PayloadType</key><string>com.apple.webClip.managed</string>\n'
                    f'<key>PayloadUUID</key><string>{_uuid.uuid4()}</string>\n'
                    '<key>PayloadVersion</key><integer>1</integer>\n'
                    '<key>Precomposed</key><true/>\n'
                    f'<key>URL</key><string>{mob_url}</string>\n'
                    '</dict></array>\n'
                    '<key>PayloadDisplayName</key><string>Meleven driver (M11)</string>\n'
                    '<key>PayloadIdentifier</key><string>com.meleven.m11.profile</string>\n'
                    '<key>PayloadType</key><string>Configuration</string>\n'
                    f'<key>PayloadUUID</key><string>{_uuid.uuid4()}</string>\n'
                    '<key>PayloadVersion</key><integer>1</integer>\n'
                    '</dict></plist>\n'
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/x-apple-aspen-config")
                self.send_header("Content-Disposition", 'attachment; filename="Meleven-M11.mobileconfig"')
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(payload)
                return

            launcher_html = (
                "<!DOCTYPE html><html lang='tr'><head><meta charset='UTF-8'>"
                "<meta name='viewport' content='width=device-width,initial-scale=1,viewport-fit=cover'>"
                "<meta name='theme-color' content='#050806'>"
                f"<link rel='icon' href='data:image/png;base64,{icon_b64}'>"
                "<title>Meleven driver (M11)</title>"
                f"<meta http-equiv='refresh' content='0;url={mob_url}'>"
                "<style>body{margin:0;min-height:100vh;background:#050806;color:#f3f7f5;font-family:Segoe UI,system-ui,sans-serif;display:grid;place-items:center;text-align:center;padding:24px}.card{background:#0b130e;border:1px solid #00e664;border-radius:18px;padding:26px;max-width:340px}img{width:64px;height:64px;border-radius:16px;margin-bottom:12px}a{display:inline-block;margin-top:14px;background:#00e664;color:#04130a;text-decoration:none;font-weight:800;padding:11px 22px;border-radius:11px}</style>"
                "</head><body><div class='card'>"
                f"<img src='data:image/png;base64,{icon_b64}' alt='M11'/>"
                "<h2 style='margin:0 0 6px;color:#00e664;'>Meleven driver (M11)</h2>"
                "<p style='margin:0;font-size:13px;color:#8fa698;'>Bilgisayarına bağlanılıyor...</p>"
                f"<a href='{mob_url}'>Uygulamayı Aç ▶</a>"
                f"<script>location.replace({json.dumps(mob_url)});</script>"
                "</div></body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", 'attachment; filename="Meleven-M11-App.html"')
            self.send_header("Content-Length", str(len(launcher_html)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(launcher_html)
            return

        # Live Weather (Open-Meteo)
        if path == "/api/weather":
            force = (qs.get("force") or ["0"])[0] == "1"
            self._send_json(WEATHER_SERVICE.get_weather(force=force))
            return

        # Open / Running Applications Manager & Installed App Search (also used by Mobile Remote!)
        if path == "/api/apps":
            self._send_json({"apps": list_running_apps()})
            return

        if path == "/api/apps/installed":
            q = (qs.get("q") or [""])[0]
            lim = int((qs.get("limit") or ["250"])[0] or 250)
            self._send_json({"apps": list_launchable_apps(q, limit=min(500, max(10, lim)))})
            return

        # App Settings & Version (instant 0ms check — includes isAdmin!)
        if path == "/api/version":
            try:
                import ctypes as _ct
                adm = bool(_ct.windll.shell32.IsUserAnAdmin())
            except Exception:
                adm = False
            self._send_json({"version": APP_VERSION, "pid": os.getpid(), "isAdmin": adm})
            return

        if path == "/api/settings":
            self._send_json(load_app_settings())
            return

        # Static web assets (+ /mobile remote app!)
        if path in ("/mobile", "/mobile/"):
            rel = "mobile.html"
        elif path in ("/", ""):
            rel = "index.html"
        else:
            rel = path.lstrip("/")
        file_path = (WEB_DIR / rel).resolve()
        if not str(file_path).startswith(str(WEB_DIR.resolve())) or not file_path.is_file():
            self.send_error(404)
            return

        ext = file_path.suffix.lower()
        explicit_mimes = {
            ".ico": "image/x-icon",
            ".svg": "image/svg+xml; charset=utf-8",
            ".png": "image/png",
            ".json": "application/manifest+json; charset=utf-8" if file_path.name.endswith("manifest.json") else "application/json; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".html": "text/html; charset=utf-8",
        }
        mime_hdr = explicit_mimes.get(ext)
        if not mime_hdr:
            mime, _ = mimetypes.guess_type(str(file_path))
            mime_hdr = mime or "application/octet-stream"
        content = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime_hdr)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        if getattr(self, "_set_rkey_cookie", ""):
            self.send_header("Set-Cookie", f"m11_rkey={self._set_rkey_cookie}; Path=/; SameSite=Lax; HttpOnly")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if self._is_remote_tunnel_req():
            rkey, _ = self._extract_remote_key(qs)
            if not REMOTE_ACCESS.verify_remote_key(rkey):
                self._send_json({"ok": False, "error": "Yetkisiz uzaktan erişim."}, status=403)
                return
        # Binary live phone screen upload (JPEG) — read before JSON parser!
        if path == "/api/phone-ctrl/screen-frame":
            try:
                clen = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(min(clen, 4_000_000)) if clen > 0 else b""
                sw = int(self.headers.get("X-Screen-W") or "440")
                sh = int(self.headers.get("X-Screen-H") or "950")
                self._send_json(PHONE_REMOTE.update_phone_screen_frame(raw, sw, sh))
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        # Binary PC <-> Phone file transfer upload (up to 100 MB)
        if path == "/api/transfer/upload":
            try:
                clen = int(self.headers.get("Content-Length") or "0")
                if clen <= 0 or clen > 100 * 1024 * 1024:
                    self._send_json({"ok": False, "error": "Dosya boyutu geçersiz (maks 100 MB)."}, status=400)
                    return
                raw = self.rfile.read(clen)
                fname = urllib.parse.unquote(self.headers.get("X-File-Name") or (qs.get("name") or ["dosya.bin"])[0])
                sender = (self.headers.get("X-File-Sender") or (qs.get("sender") or ["pc"])[0]).lower()
                self._send_json(PHONE_REMOTE.add_transfer_file(fname, raw, sender=sender))
            except Exception as exc:
                self._send_json({"ok": False, "error": str(exc)}, status=400)
            return

        data = self._read_json()

        # Mouse
        if path == "/api/mouse/settings":
            self._send_json(apply_mouse_settings(data))
            return

        if path == "/api/mouse/reset":
            defaults = {
                "pointerSpeed": 10,
                "enhancePointerPrecision": False,
                "scrollLines": 3,
                "doubleClickTimeMs": 500,
                "swapPrimaryButtons": False,
            }
            self._send_json(apply_mouse_settings(defaults))
            return

        if path == "/api/mouse/rapidfire":
            updated = ENGINE.update_rapid_fire(data)
            save_rapid_fire_config(updated)
            self._send_json(updated)
            return

        if path == "/api/mouse/polling/toggle":
            ENGINE.set_polling_active(bool(data.get("active", False)))
            self._send_json(ENGINE.get_polling_snapshot())
            return

        if path == "/api/mouse/polling/reset":
            ENGINE.reset_polling()
            self._send_json(ENGINE.get_polling_snapshot())
            return

        if path == "/api/mouse/macros/toggle":
            ENGINE.set_macro_engine_active(bool(data.get("active", False)))
            self._send_json(ENGINE.get_macro_status())
            return

        if path == "/api/mouse/macros/sync":
            macros = data.get("macros", [])
            if isinstance(macros, list):
                ENGINE.update_macros(macros)
            self._send_json({"ok": True})
            return

        if path == "/api/mouse/macros/clear-logs":
            ENGINE.clear_macro_logs()
            self._send_json({"ok": True})
            return

        if path == "/api/profiles/save":
            profiles = data.get("profiles")
            if isinstance(profiles, list):
                with STATE_LOCK:
                    PROFILES_CACHE[:] = profiles
                    save_profiles(PROFILES_CACHE)
                active_macros = data.get("activeMacros")
                if isinstance(active_macros, list):
                    ENGINE.update_macros(active_macros)
                self._send_json({"ok": True})
                return
            self._send_json({"ok": False}, status=400)
            return

        # Keyboard
        if path == "/api/keyboard/settings":
            self._send_json(apply_keyboard_settings(data))
            return

        if path == "/api/keyboard/reset":
            defaults = {
                "repeatDelay": 1,
                "repeatSpeed": 31,
                "caretBlinkMs": 530,
                "stickyKeysHotkey": False,
                "filterKeysHotkey": False,
            }
            self._send_json(apply_keyboard_settings(defaults))
            return

        if path == "/api/keyboard/gaming-lock":
            self._send_json(ENGINE.update_gaming_lock(data))
            return

        if path == "/api/keyboard/turbo":
            self._send_json(ENGINE.update_kbd_turbo(data))
            return

        if path == "/api/keyboard/leds/effect":
            mode = str(data.get("mode", "off"))
            speed = data.get("speedMs")
            self._send_json(LED_RUNNER.set_effect(mode, speed))
            return

        if path == "/api/keyboard/leds/toggle":
            name = str(data.get("name", ""))
            on = bool(data.get("on", False))
            self._send_json(LED_RUNNER.toggle_single_led(name, on))
            return

        if path == "/api/keyboard/dynamic-lighting":
            self._send_json({"ok": open_windows_dynamic_lighting()})
            return

        if path == "/api/keyboard/blic-rgb":
            self._send_json(BLIC_T60_RGB.apply(data))
            return

        if path == "/api/keyboard/blic-rgb/reset":
            self._send_json(BLIC_T60_RGB.factory_reset())
            return

        if path == "/api/keyboard/macros":
            macros = data.get("macros")
            if isinstance(macros, list):
                with STATE_LOCK:
                    KBD_MACROS_CACHE[:] = macros
                    save_keyboard_macros(KBD_MACROS_CACHE)
                ENGINE.update_keyboard_macros(macros)
                self._send_json({"ok": True})
                return
            self._send_json({"ok": False}, status=400)
            return

        if path == "/api/keyboard/macros/toggle":
            ENGINE.set_keyboard_macro_active(bool(data.get("active", False)))
            self._send_json(ENGINE.get_keyboard_macro_status())
            return

        if path == "/api/keyboard/macros/clear-logs":
            ENGINE.clear_keyboard_logs()
            self._send_json({"ok": True})
            return

        # Audio / Headset
        if path == "/api/audio/state":
            inst = str(data.get("id", ""))
            self._send_json(set_audio_device_state(inst, data))
            return

        if path == "/api/audio/set-default":
            inst = str(data.get("id", ""))
            ok = set_default_audio_endpoint(inst)
            state = get_audio_device_state(inst)
            state["defaultChanged"] = ok
            self._send_json(state)
            return

        if path == "/api/audio/mic-hotkey":
            enabled = ENGINE.set_mic_hotkey_enabled(bool(data.get("enabled", True)))
            self._send_json({"enabled": enabled})
            return

        if path == "/api/audio/mic-toggle":
            self._send_json(toggle_default_mic_mute())
            return

        # Touchpad
        if path == "/api/touchpad/settings":
            self._send_json(apply_touchpad_settings(data))
            return

        if path == "/api/touchpad/open-windows":
            self._send_json({"ok": open_windows_touchpad_settings()})
            return

        # Windows System Tray & Quick Settings
        if path == "/api/system/brightness":
            self._send_json(set_fast_brightness(int(data.get("brightness", 70))))
            return

        if path == "/api/system/power-action":
            self._send_json(run_power_action(str(data.get("action", "")), int(data.get("delaySec", 3) or 3)))
            return

        if path == "/api/system/power-plan":
            plans = set_power_plan(str(data.get("guid", "")))
            self._send_json({"powerPlans": plans})
            return

        if path == "/api/system/action":
            res = run_quick_action(str(data.get("action", "")), str(data.get("mode", "settings")))
            self._send_json(res)
            return

        if path == "/api/system/open-url":
            self._send_json(open_url_in_opera(str(data.get("url", ""))))
            return

        if path == "/api/weather/city":
            self._send_json(WEATHER_SERVICE.set_city_by_name(str(data.get("city", ""))))
            return

        if path == "/api/apps/close":
            res = close_running_app(int(data.get("pid", 0)), int(data.get("hwnd", 0)), bool(data.get("force", False)))
            res["apps"] = list_running_apps()
            self._send_json(res)
            return

        if path == "/api/apps/launch":
            self._send_json(launch_app(str(data.get("target", ""))))
            return

        if path == "/api/settings":
            self._send_json(save_app_settings(data))
            return

        if path == "/api/system/fetch-3d-assets":
            self._send_json(
                DEVICE_MODEL_FETCHER.start_auto_fetch(
                    custom_model=str(data.get("model") or ""),
                    force=bool(data.get("force", False)),
                )
            )
            return

        if path == "/api/settings/password":
            self._send_json(change_lock_password(str(data.get("oldPassword", "")), str(data.get("newPassword", ""))))
            return

        if path == "/api/settings/shortcut":
            admin_flag = data.get("adminMode", data.get("admin", False))
            self._send_json(create_desktop_shortcut(bool(admin_flag)))
            return

        if path == "/api/system/speedtest":
            self._send_json(start_speedtest())
            return

        if path == "/api/system/wifi-disconnect":
            self._send_json({"ok": disconnect_wifi()})
            return

        if path == "/api/system/lock-timer/start":
            sec = int(data.get("seconds", 300))
            act = str(data.get("action", "lock"))
            pwd = str(data.get("password", ""))
            self._send_json(LOCK_TIMER.start(sec, action=act, password=pwd))
            return

        if path == "/api/system/lock-timer/cancel":
            pwd = str(data.get("password", ""))
            self._send_json(LOCK_TIMER.cancel(pwd))
            return

        # Spotify controls
        if path == "/api/spotify/control":
            self._send_json(control_spotify(str(data.get("action", ""))))
            return

        if path == "/api/spotify/volume":
            vol = data.get("volume")
            muted = data.get("muted")
            self._send_json(set_spotify_volume(
                volume=int(vol) if vol is not None else None,
                muted=bool(muted) if muted is not None else None,
            ))
            return

        # App Usage reset
        if path == "/api/usage/reset":
            self._send_json(USAGE_TRACKER.reset_today())
            return

        # TV Series actions
        if path == "/api/series/refresh":
            self._send_json(SERIES_TRACKER.refresh_all(notify_fragmans=True))
            return

        if path == "/api/series/episode":
            self._send_json(SERIES_TRACKER.set_episode(str(data.get("id", "")), int(data.get("episode", 1))))
            return

        if path == "/api/series/add":
            dow = data.get("dayOfWeek")
            self._send_json(SERIES_TRACKER.add_series(
                str(data.get("title", "")),
                str(data.get("channel", "")),
                int(dow) if dow not in (None, "") else None,
                int(data.get("episode", 1) or 1),
            ))
            return

        if path == "/api/series/remove":
            self._send_json(SERIES_TRACKER.remove_series(str(data.get("id", ""))))
            return

        # YouTube Followed Channels actions
        if path == "/api/youtube/channels/add":
            self._send_json(YOUTUBE_CHANNELS.add_channel(str(data.get("query", ""))))
            return

        if path == "/api/youtube/channels/remove":
            self._send_json(YOUTUBE_CHANNELS.remove_channel(str(data.get("channelId", ""))))
            return

        if path == "/api/youtube/channels/favorite":
            fav_arg = data.get("favorite") if "favorite" in data else None
            self._send_json(YOUTUBE_CHANNELS.toggle_favorite(str(data.get("channelId", "")), fav_arg))
            return

        if path == "/api/youtube/channels/refresh":
            self._send_json(YOUTUBE_CHANNELS.refresh_all(notify=True))
            return

        # Mail Inbox actions
        if path == "/api/mail/connect":
            self._send_json(MAIL_MANAGER.connect_account(
                str(data.get("email", "")),
                str(data.get("password", "")),
                str(data.get("provider", "gmail")),
                str(data.get("host", "")),
                int(data.get("port", 993) or 993),
            ))
            return

        if path == "/api/mail/disconnect":
            self._send_json(MAIL_MANAGER.disconnect_account())
            return

        if path == "/api/mail/sync":
            self._send_json(MAIL_MANAGER.sync_inbox(notify=True))
            return

        # Google Account OAuth actions
        if path == "/api/google/config":
            self._send_json(GOOGLE_ACCOUNT.save_oauth_client(str(data.get("clientId", "")), str(data.get("clientSecret", ""))))
            return

        if path == "/api/google/login":
            res = GOOGLE_ACCOUNT.start_auth_flow(ACTIVE_PORT)
            if res.get("ok") and res.get("authUrl"):
                open_url_in_opera(res["authUrl"])
            self._send_json(res)
            return

        if path == "/api/google/sync":
            mail_res = MAIL_MANAGER.sync_inbox(notify=True)
            yt_added = 0
            yt_err = ""
            try:
                subs = GOOGLE_ACCOUNT.fetch_youtube_subscriptions(limit=50)
                if subs:
                    r = YOUTUBE_CHANNELS.import_channels(subs)
                    yt_added = int(r.get("added", 0))
            except Exception as exc:
                yt_err = str(exc)
            self._send_json({"ok": True, "mail": mail_res, "ytAdded": yt_added, "ytError": yt_err, "google": GOOGLE_ACCOUNT.get_status(ACTIVE_PORT)})
            return

        if path == "/api/google/disconnect":
            res = GOOGLE_ACCOUNT.disconnect()
            MAIL_MANAGER.disconnect_account()
            self._send_json(res)
            return

        if path in ("/api/lol/auto-accept", "/api/game/auto-accept"):
            en = data.get("enabled") if "enabled" in data else None
            dl = data.get("delaySec") if "delaySec" in data else None
            lol_en = data.get("lolEnabled") if "lolEnabled" in data else None
            cs2_en = data.get("cs2Enabled") if "cs2Enabled" in data else None
            snipe = data.get("aramAutoSnipe") if "aramAutoSnipe" in data else None
            self._send_json(LOL_AUTO_ACCEPT.configure(enabled=en, delay_sec=dl, lol_enabled=lol_en, cs2_enabled=cs2_en, aram_auto_snipe=snipe))
            return

        if path == "/api/lol/champ-select/action":
            self._send_json(LOL_AUTO_ACCEPT.champ_select_action(
                champion_id=int(data.get("championId") or 0),
                mode=str(data.get("mode") or "hover"),
            ))
            return

        if path == "/api/lol/champ-select/spells":
            s1 = data.get("spell1Id")
            s2 = data.get("spell2Id")
            self._send_json(LOL_AUTO_ACCEPT.set_summoner_spells(
                spell1_id=int(s1) if s1 is not None else None,
                spell2_id=int(s2) if s2 is not None else None,
            ))
            return

        if path == "/api/lol/champ-select/bench":
            self._send_json(LOL_AUTO_ACCEPT.aram_bench_action(
                champion_id=int(data.get("championId") or 0) if data.get("championId") is not None else None,
                reroll=bool(data.get("reroll")),
            ))
            return

        if path == "/api/lol/champ-select/trade":
            self._send_json(LOL_AUTO_ACCEPT.trade_action(
                trade_id=int(data.get("tradeId") if data.get("tradeId") is not None else -1),
                action=str(data.get("action") or "request"),
            ))
            return

        if path == "/api/lol/favorites":
            self._send_json(LOL_AUTO_ACCEPT.toggle_favorite_champion(int(data.get("championId") or 0)))
            return

        if path == "/api/remote/mouse":
            self._send_json(REMOTE_SCREEN.handle_mouse(data))
            return

        if path == "/api/custom-timers/save":
            self._send_json(CUSTOM_TIMERS.save_timer(data))
            return

        if path == "/api/custom-timers/control":
            self._send_json(CUSTOM_TIMERS.control_timer(
                timer_id=str(data.get("id", "")),
                action=str(data.get("action", "")),
            ))
            return

        if path == "/api/notes/sync":
            self._send_json(NOTES_SYNC.sync_merge(
                client_notebooks=data.get("notebooks") if isinstance(data.get("notebooks"), list) else None,
                client_missing=data.get("missingItems") if isinstance(data.get("missingItems"), list) else None,
            ))
            return

        if path == "/api/media/inspect":
            self._send_json(MEDIA_DOWNLOADER.inspect_url(str(data.get("url", ""))))
            return

        if path == "/api/media/resolve-direct":
            self._send_json(MEDIA_DOWNLOADER.resolve_direct_url(
                url=str(data.get("url", "")),
                fmt=str(data.get("format", "mp4_best")),
            ))
            return

        if path == "/api/media/download":
            self._send_json(MEDIA_DOWNLOADER.start_download(
                url=str(data.get("url", "")),
                fmt=str(data.get("format", "mp4_best")),
            ))
            return

        if path == "/api/media/open-folder":
            self._send_json(MEDIA_DOWNLOADER.open_downloads_folder(str(data.get("id", ""))))
            return

        if path == "/api/goodbyedpi/toggle":
            self._send_json(GOODBYEDPI.toggle(bool(data.get("enabled"))))
            return

        if path == "/api/goodbyedpi/path":
            self._send_json(GOODBYEDPI.set_custom_path(str(data.get("path", ""))))
            return

        if path == "/api/spotify/desktop-widget":
            if data.get("open", True):
                self._send_json(DESKTOP_SPOTIFY_WIDGET.launch(port=ACTIVE_PORT))
            else:
                self._send_json(DESKTOP_SPOTIFY_WIDGET.close())
            return

        if path == "/api/planner/save":
            self._send_json(DAILY_PLANNER.save_item(data))
            return

        if path == "/api/planner/toggle":
            self._send_json(DAILY_PLANNER.toggle_done(str(data.get("id", ""))))
            return

        if path == "/api/planner/delete":
            self._send_json(DAILY_PLANNER.delete_item(str(data.get("id", ""))))
            return

        # Kick Live Stream Tracker (#22)
        if path == "/api/kick/connect":
            self._send_json(KICK_TRACKER.connect_account(str(data.get("username", ""))))
            return

        if path == "/api/kick/add":
            self._send_json(KICK_TRACKER.add_channel(str(data.get("slug", "")), favorite=bool(data.get("favorite"))))
            return

        if path == "/api/kick/favorite":
            self._send_json(KICK_TRACKER.toggle_favorite(str(data.get("slug", ""))))
            return

        if path == "/api/kick/remove":
            self._send_json(KICK_TRACKER.remove_channel(str(data.get("slug", ""))))
            return

        if path == "/api/kick/prefs":
            self._send_json(KICK_TRACKER.set_notify_prefs(bool(data.get("onlyFavoritesNotify", True))))
            return

        if path == "/api/kick/refresh":
            self._send_json(KICK_TRACKER.refresh_all(notify=True))
            return

        # Automatic Google Play & Kick Subscription Tracker (#23)
        if path == "/api/subscriptions/scan":
            self._send_json(SUBSCRIPTIONS.scan_from_google())
            return

        if path == "/api/subscriptions/dismiss":
            self._send_json(SUBSCRIPTIONS.dismiss(str(data.get("id", ""))))
            return

        if path == "/api/subscriptions/connect-kick":
            self._send_json(SUBSCRIPTIONS.connect_kick_account(str(data.get("username", ""))))
            return

        # Creator Studio & Multi-Platform Analytics (#17)
        if path == "/api/creator/save":
            self._send_json(CREATOR_STUDIO.add_or_update_account(data))
            return

        if path == "/api/creator/refresh":
            self._send_json(CREATOR_STUDIO.refresh_account(str(data.get("id", "")), period=str(data.get("period", "month"))))
            return

        if path == "/api/creator/refresh-all":
            self._send_json(CREATOR_STUDIO.refresh_all(period=str(data.get("period", "month"))))
            return

        if path == "/api/creator/activity":
            self._send_json(CREATOR_STUDIO.add_activity_note(data))
            return

        if path == "/api/creator/delete":
            self._send_json(CREATOR_STUDIO.delete_account(str(data.get("id", ""))))
            return

        if path == "/api/creator/dismiss-report":
            self._send_json(CREATOR_STUDIO.dismiss_reconnect_report())
            return

        if path == "/api/planner/sync":
            self._send_json(DAILY_PLANNER.sync_merge(data.get("items"), data.get("deletedIds")))
            return

        if path == "/api/app/self-update":
            self._send_json(perform_pc_self_update())
            return

        # Turkish City Transit Cards (#5 — Tokart, Istanbulkart, etc.)
        if path == "/api/transit/save":
            self._send_json(TRANSIT_CARDS.save_card(data))
            return

        if path == "/api/transit/adjust":
            self._send_json(TRANSIT_CARDS.adjust_balance(str(data.get("id", "")), float(data.get("delta", 0))))
            return

        if path == "/api/transit/delete":
            self._send_json(TRANSIT_CARDS.delete_card(str(data.get("id", ""))))
            return

        # Smartwatch Bluetooth & Manual Models (#8)
        if path == "/api/smartwatch/add":
            self._send_json(SMARTWATCH.add_watch(
                brand=str(data.get("brand", "")),
                model=str(data.get("model", "")),
                app_name=str(data.get("appName", "")),
            ))
            return

        if path == "/api/smartwatch/delete":
            self._send_json(SMARTWATCH.delete_watch(str(data.get("id", ""))))
            return

        if path == "/api/smartwatch/open-bt":
            self._send_json(SMARTWATCH.open_windows_bluetooth())
            return

        # Manual User-Added Device & Drivers (#11)
        if path == "/api/custom-drivers/add":
            self._send_json(CUSTOM_DRIVERS.add_driver(data))
            return

        if path == "/api/custom-drivers/launch":
            self._send_json(CUSTOM_DRIVERS.launch_driver(str(data.get("id", ""))))
            return

        if path == "/api/custom-drivers/settings":
            self._send_json(CUSTOM_DRIVERS.update_settings(str(data.get("id", "")), data.get("settings") or data))
            return

        if path == "/api/custom-drivers/delete":
            self._send_json(CUSTOM_DRIVERS.delete_driver(str(data.get("id", ""))))
            return

        if path == "/api/study/summarize":
            self._send_json(STUDY_HELPER.summarize_payload(
                filename=str(data.get("filename", "")),
                pdf_base64=str(data.get("pdfBase64", "")),
                raw_text=str(data.get("rawText", "")),
                files=data.get("files") if isinstance(data.get("files"), list) else None,
                sort_mode=str(data.get("sortMode", "manual")),
                ai_prompt=str(data.get("aiPrompt", "")),
            ))
            return

        if path == "/api/study/ask":
            self._send_json(STUDY_HELPER.ask_entry(
                str(data.get("id", "")),
                str(data.get("prompt", "")),
            ))
            return

        if path == "/api/study/delete":
            self._send_json(STUDY_HELPER.delete_entry(str(data.get("id", ""))))
            return

        if path == "/api/study/ai-key":
            self._send_json(STUDY_HELPER.set_ai_key(str(data.get("apiKey", ""))))
            return

        if path == "/api/deals/refresh":
            self._send_json(GAME_DEALS.refresh_all(notify=True))
            return

        if path == "/api/deals/favorite":
            self._send_json(GAME_DEALS.toggle_favorite(data))
            return

        if path == "/api/deals/owned/toggle":
            self._send_json(GAME_DEALS.toggle_manual_owned(data))
            return

        if path == "/api/deals/owned/hide":
            self._send_json(GAME_DEALS.set_hide_owned(bool(data.get("hide", True))))
            return

        if path == "/api/deals/library/scan":
            self._send_json(GAME_DEALS.scan_local_libraries())
            return

        if path == "/api/deals/steam/connect":
            self._send_json(GAME_DEALS.connect_steam_profile(str(data.get("profile", ""))))
            return

        if path == "/api/deals/steam/disconnect":
            self._send_json(GAME_DEALS.disconnect_steam_profile())
            return

        if path == "/api/deals/open":
            self._send_json(open_deal_in_client(
                store=str(data.get("store", "")),
                url=str(data.get("url", "")),
                steam_app_id=str(data.get("steamAppId", "")),
                title=str(data.get("title", "")),
            ))
            return

        # Notification Center actions
        if path == "/api/notifications/read-all":
            self._send_json(NOTIFICATION_CENTER.mark_all_read())
            return

        if path == "/api/notifications/clear":
            self._send_json(NOTIFICATION_CENTER.clear_all())
            return

        if path == "/api/notifications/config":
            self._send_json(NOTIFICATION_CENTER.set_config(
                threshold=data.get("threshold"),
                windows_toasts=data.get("windowsToasts"),
            ))
            return

        if path == "/api/notifications/push":
            item = NOTIFICATION_CENTER.push(
                title=str(data.get("title", "Bildirim")),
                message=str(data.get("message", "")),
                category=str(data.get("category", "system")),
                level=str(data.get("level", "info")),
                battery_pct=data.get("batteryPercent"),
                show_popup=bool(data.get("showPopup", True)),
                windows_balloon=bool(data.get("windowsBalloon", False)),
            )
            self._send_json({"item": item, **NOTIFICATION_CENTER.get_snapshot()})
            return

        if path == "/api/notifications/test-battery":
            item = NOTIFICATION_CENTER.push(
                title="Şarj Azalıyor: Test Cihazı",
                message="Bağlı cihazın şarjı %15 seviyesine düştü. Şarja takmayı unutma!",
                category="battery",
                level="warn",
                battery_pct=15,
                show_popup=True,
                windows_balloon=True,
            )
            self._send_json({"item": item, **NOTIFICATION_CENTER.get_snapshot()})
            return

        # Monster Control Center actions
        if path == "/api/monster/open-cc":
            self._send_json(launch_monster_control_center())
            return

        if path == "/api/monster/preset":
            self._send_json(apply_monster_power_preset(str(data.get("preset", "gaming"))))
            return

        if path == "/api/monster/fan-mode":
            self._send_json(apply_fan_mode(str(data.get("mode", "auto"))))
            return

        if path == "/api/monster/cpu-max":
            self._send_json(set_cpu_max_percent(int(data.get("percent", 100))))
            return

        if path == "/api/monster/battery-mode":
            self._send_json(set_battery_mode(str(data.get("mode", "balanced"))))
            return

        if path == "/api/monster/display/hz":
            self._send_json(set_display_refresh_rate(int(data.get("hz", 144))))
            return

        if path == "/api/monster/display/profile":
            self._send_json(set_display_color_profile(str(data.get("profile", "standard"))))
            return

        if path == "/api/monster/display/off":
            self._send_json(turn_off_display_screen())
            return

        if path == "/api/monster/laptop-kbd":
            self._send_json(set_laptop_keyboard_rgb(data))
            return

        if path == "/api/system/handoff":
            self._send_json({"ok": True})
            def _die() -> None:
                time.sleep(0.25)
                try:
                    if ACTIVE_SERVER:
                        ACTIVE_SERVER.server_close()
                except Exception:
                    pass
                os._exit(0)
            threading.Thread(target=_die, daemon=True).start()
            return

        if path == "/api/monster/elevate":
            def _handoff_exit() -> None:
                def _die() -> None:
                    time.sleep(0.35)
                    try:
                        if ACTIVE_SERVER:
                            ACTIVE_SERVER.server_close()
                    except Exception:
                        pass
                    os._exit(0)
                threading.Thread(target=_die, daemon=True).start()
            self._send_json(relaunch_as_admin(on_elevated_spawned=_handoff_exit))
            return

        if path == "/api/monster/setup-auto-admin":
            def _handoff_exit2() -> None:
                def _die2() -> None:
                    time.sleep(0.6)
                    try:
                        if ACTIVE_SERVER:
                            ACTIVE_SERVER.server_close()
                    except Exception:
                        pass
                    os._exit(0)
                threading.Thread(target=_die2, daemon=True).start()
            self._send_json(setup_silent_admin_task(on_elevated_spawned=_handoff_exit2))
            return

        # Phone Remote Control & Biometric Unlock endpoints
        if path == "/api/phone/heartbeat":
            ua = self.headers.get("User-Agent", "")
            hb = PHONE_REMOTE.phone_heartbeat(ua, str(data.get("token", "")))
            hb["lol"] = LOL_AUTO_ACCEPT.get_status()
            hb["plannerAlerts"] = DAILY_PLANNER.pop_mobile_alerts()
            hb["remoteBundle"] = REMOTE_ACCESS.get_pairing_bundle(ACTIVE_PORT)
            self._send_json(hb)
            return

        # Live Sports & Esports Actions
        if path == "/api/sports/toggle-league":
            self._send_json(SPORTS_TRACKER.toggle_league(str(data.get("key", ""))))
            return

        if path == "/api/sports/favorite-match":
            self._send_json(SPORTS_TRACKER.toggle_favorite_match(str(data.get("id", ""))))
            return

        if path == "/api/sports/favorite-team":
            act = str(data.get("action", "add"))
            if act == "remove":
                self._send_json(SPORTS_TRACKER.remove_favorite_team(str(data.get("team", ""))))
            else:
                self._send_json(SPORTS_TRACKER.add_favorite_team(str(data.get("team", ""))))
            return

        if path == "/api/sports/custom-match":
            self._send_json(SPORTS_TRACKER.add_custom_match(data))
            return

        if path == "/api/sports/delete-custom":
            self._send_json(SPORTS_TRACKER.delete_custom_match(str(data.get("id", ""))))
            return

        # Internet Remote Access Controls
        if path == "/api/remote-access/start":
            self._send_json(REMOTE_ACCESS.start_tunnel(ACTIVE_PORT))
            return

        if path == "/api/remote-access/stop":
            self._send_json(REMOTE_ACCESS.stop_tunnel())
            return

        if path == "/api/remote-access/prefs":
            self._send_json(REMOTE_ACCESS.save_prefs(data))
            return

        if path == "/api/phone/pair":
            self._send_json(PHONE_REMOTE.pair_phone(str(data.get("pin", "")), bool(data.get("biometricEnrolled", False))))
            return

        if path == "/api/phone/request-unlock":
            self._send_json(PHONE_REMOTE.request_unlock_from_pc(str(data.get("reason", "Ekran Kilidini İptal Et"))))
            return

        if path == "/api/phone/approve-unlock":
            self._send_json(PHONE_REMOTE.approve_unlock_from_phone(
                str(data.get("token", "")),
                str(data.get("challengeId", "")),
                str(data.get("method", "biometric")),
            ))
            return

        # PC -> Mobile live control endpoints (uses the SAME existing connection!)
        if path == "/api/phone-ctrl/command":
            self._send_json(PHONE_REMOTE.queue_phone_command(
                str(data.get("action", "")),
                data.get("payload") if isinstance(data.get("payload"), dict) else {},
            ))
            return

        if path == "/api/phone-ctrl/sync":
            ua = self.headers.get("User-Agent", "")
            self._send_json(PHONE_REMOTE.phone_sync_control(
                telemetry=data.get("telemetry") if isinstance(data.get("telemetry"), dict) else None,
                apps=data.get("apps") if isinstance(data.get("apps"), list) else None,
                results=data.get("results") if isinstance(data.get("results"), list) else None,
                user_agent=ua,
            ))
            return

        if path == "/api/phone-ctrl/wait-cmd":
            self._send_json(PHONE_REMOTE.wait_for_phone_commands(timeout=18.0))
            return

        if path == "/api/transfer/delete":
            self._send_json(PHONE_REMOTE.delete_transfer_file(str(data.get("id", ""))))
            return

        if path == "/api/transfer/open-folder":
            self._send_json(PHONE_REMOTE.open_transfer_folder())
            return

        if path == "/api/planner/reset-all":
            self._send_json(DAILY_PLANNER.reset_all())
            return

        self.send_error(404)


def find_edge_executable() -> str | None:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    return None


def _apply_window_icon_async() -> None:
    """Apply meleven.ico directly to the Edge --app window (titlebar + taskbar) via Win32 WM_SETICON."""
    ico_path = str((Path(__file__).parent.parent / "meleven.ico").resolve())
    if not os.path.isfile(ico_path):
        return
    try:
        import ctypes
        from ctypes import wintypes

        u32 = ctypes.WinDLL("user32", use_last_error=True)
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010

        u32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u32.LoadImageW.restype = wintypes.HANDLE
        h_small = u32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        h_big = u32.LoadImageW(None, ico_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        if not h_small and not h_big:
            return

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _scan() -> bool:
            found = False

            def cb(hwnd: int, _lp: int) -> bool:
                nonlocal found
                if not u32.IsWindowVisible(hwnd):
                    return True
                buf = ctypes.create_unicode_buffer(256)
                if u32.GetWindowTextW(hwnd, buf, 256) > 0 and "meleven driver" in buf.value.lower():
                    if h_small:
                        u32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h_small)
                    if h_big:
                        u32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, h_big)
                    found = True
                return True

            u32.EnumWindows(WNDENUMPROC(cb), 0)
            return found

        for _ in range(18):
            time.sleep(0.35)
            if _scan():
                # Re-apply once more after Edge finishes loading title/favicon
                time.sleep(1.2)
                _scan()
                break
    except Exception:
        pass


def launch_desktop_window(url: str) -> None:
    browser = find_edge_executable()
    if browser:
        subprocess.Popen(
            [browser, f"--app={url}", "--window-size=1280,830", "--disable-features=msEdgeSidebarV2"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        threading.Thread(target=_apply_window_icon_async, daemon=True).start()
    else:
        webbrowser.open(url)


class ReusableHTTPServer(ThreadingHTTPServer):
    # On Windows, SO_REUSEADDR allows multiple processes to silently bind the same port while
    # the oldest process steals all traffic! Keep False so only ONE single M11 server owns port 47110.
    allow_reuse_address = False


def _stop_older_m11_processes(port: int = 47110) -> None:
    """Find every exact PID listening on our local port via netstat -ano and terminate it cleanly."""
    import ctypes as _ct
    import re as _re
    my_pid = os.getpid()
    pids: set[int] = set()
    try:
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
            timeout=4.0,
        ).decode("utf-8", errors="ignore")
        pat = _re.compile(rf":{port}\s+\S+\s+LISTENING\s+(\d+)", _re.IGNORECASE)
        for line in out.splitlines():
            m = pat.search(line)
            if m:
                pid = int(m.group(1))
                if pid > 4 and pid != my_pid:
                    pids.add(pid)
    except Exception:
        pass

    if not pids:
        return

    k32 = _ct.WinDLL("kernel32", use_last_error=True)
    for pid in pids:
        killed = False
        try:
            hp = k32.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
            if hp:
                try:
                    killed = bool(k32.TerminateProcess(hp, 0))
                finally:
                    k32.CloseHandle(hp)
        except Exception:
            pass
        if not killed:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/PID", str(pid)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                    timeout=3.0,
                )
            except Exception:
                pass


def _check_existing_instance(port: int, am_admin: bool) -> bool:
    """Return True if an up-to-date equal/higher-privilege server is already running (just open UI).
    If an older version (e.g. v5.1) or lower-privilege server is running, replace it cleanly!
    """
    import urllib.request
    # Fast TCP check first (10ms)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.25)
    port_in_use = s.connect_ex(("127.0.0.1", port)) == 0
    s.close()
    if not port_in_use:
        return False

    base = f"http://127.0.0.1:{port}"
    running_ver = ""
    existing_admin = False
    try:
        with urllib.request.urlopen(f"{base}/api/version", timeout=1.0) as vresp:
            vdata = json.loads(vresp.read().decode("utf-8", errors="ignore"))
            running_ver = str(vdata.get("version", ""))
            existing_admin = bool(vdata.get("isAdmin", False))
    except Exception:
        running_ver = "old"

    if running_ver == APP_VERSION and (existing_admin or not am_admin):
        return True

    # Older version or lower privilege detected on port -> try polite handoff, then kill exact listening PIDs!
    try:
        req = urllib.request.Request(f"{base}/api/system/handoff", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
        urllib.request.urlopen(req, timeout=0.6)
        time.sleep(0.4)
    except Exception:
        pass

    _stop_older_m11_processes(port)
    for _ in range(16):
        s2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s2.settimeout(0.2)
        still_up = s2.connect_ex(("127.0.0.1", port)) == 0
        s2.close()
        if not still_up:
            break
        time.sleep(0.2)
    return False


def main() -> None:
    global ACTIVE_SERVER, ACTIVE_PORT
    parser = argparse.ArgumentParser(description="Meleven driver (M11) Desktop Hub")
    parser.add_argument("--port", type=int, default=47110)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--wait-port", action="store_true")
    args = parser.parse_args()
    ACTIVE_PORT = args.port

    url = f"http://127.0.0.1:{args.port}/"
    try:
        import ctypes as _ct
        am_admin = bool(_ct.windll.shell32.IsUserAnAdmin())
    except Exception:
        am_admin = False

    if _check_existing_instance(args.port, am_admin):
        if not args.no_browser:
            launch_desktop_window(url)
        return

    init_state()
    ENGINE.start()
    BLIC_T60_RGB.start()
    USAGE_TRACKER.start()
    NOTIFICATION_CENTER.start()
    CUSTOM_TIMERS.start_service(
        on_finish=lambda nm, act: NOTIFICATION_CENTER.push(
            title=f"⏱️ Sayaç Bitti: {nm}",
            message="PC kapatılıyor..." if act == "shutdown" else ("Ekran kilitlendi." if act == "lock" else f"'{nm}' sayacı tamamlandı!"),
            category="timer",
            level="warn",
            show_popup=True,
            windows_balloon=False,
        )
    )
    DAILY_PLANNER.start(
        on_pc_notify=lambda title, tm: NOTIFICATION_CENTER.push(
            title=f"📅 Günlük Plan ({tm})",
            message=title,
            category="planner",
            level="info",
            show_popup=True,
            windows_balloon=True,
        )
    )
    if REMOTE_ACCESS.get_status(ACTIVE_PORT).get("autoStart"):
        REMOTE_ACCESS.start_tunnel(ACTIVE_PORT)
    KICK_TRACKER.start(
        on_live=lambda title, msg, link="": NOTIFICATION_CENTER.push(
            title=title,
            message=msg,
            category="kick",
            level="info",
            show_popup=True,
            windows_balloon=True,
            link=link,
        )
    )
    CREATOR_STUDIO.start()
    SERIES_TRACKER.start(
        on_new_item=lambda t, m, lvl="warn", link="": NOTIFICATION_CENTER.push(
            title=t, message=m, category="series", level=lvl, show_popup=True, windows_balloon=True, link=link
        )
    )
    YOUTUBE_CHANNELS.start(
        on_new_video=lambda t, m, lvl="info", link="", is_fav=False: (
            NOTIFICATION_CENTER.push(
                title=t, message=m, category="youtube", level=lvl, show_popup=True, windows_balloon=True, link=link
            )
            if is_fav
            else None
        )
    )
    MAIL_MANAGER.start(
        on_new_mail=lambda t, m, lvl="info", link="": NOTIFICATION_CENTER.push(
            title=t, message=m, category="mail", level=lvl, show_popup=False, windows_balloon=False, link=link
        )
    )
    # LoL/CS2 Auto-Accept moved to standalone Meleven GameAssist app!
    # LOL_AUTO_ACCEPT.start(on_accepted=None)
    GAME_DEALS.start(
        on_notify=lambda t, m, lvl="info", link="": NOTIFICATION_CENTER.push(
            title=t, message=m, category="deals", level=lvl, show_popup=True, windows_balloon=False, link=link
        )
    )

    server: ThreadingHTTPServer | None = None
    attempts = 20 if args.wait_port else 3
    for _ in range(attempts):
        try:
            server = ReusableHTTPServer(("0.0.0.0", args.port), M11RequestHandler)
            break
        except OSError:
            time.sleep(0.25)
    if server is None:
        server = ReusableHTTPServer(("0.0.0.0", args.port), M11RequestHandler)
    ACTIVE_SERVER = server

    url = f"http://127.0.0.1:{args.port}/"
    print(f"Meleven driver (M11) v5.1 running at {url}", flush=True)

    if not args.no_browser:
        threading.Timer(0.25, launch_desktop_window, args=(url,)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_spotify_bridge()
        BLIC_T60_RGB.stop()
        MAIL_MANAGER.stop()
        YOUTUBE_CHANNELS.stop()
        SERIES_TRACKER.stop()
        NOTIFICATION_CENTER.stop()
        USAGE_TRACKER.stop()
        LED_RUNNER.stop()
        ENGINE.stop()
        server.server_close()


if __name__ == "__main__":
    main()
