"""Unified Game Auto-Accept Match Finder (League of Legends + Counter-Strike 2) for Meleven driver (M11):
- League of Legends: Official local LCU loopback API (https://127.0.0.1:<port>/lol-matchmaking/v1/ready-check/accept).
  Zero game memory access, zero Vanguard interference.
- Counter-Strike 2: 100% VAC-safe pure desktop GDI pixel detection on the centered green ACCEPT/KABUL ET banner
  ONLY while cs2.exe is the active foreground window AND the OS cursor is visible (menu-only guard -> never clicks mid-round!).
  Zero cs2.exe memory reading, zero DLL injection, zero game file modification.
- Shared master toggle + optional per-game toggles (LoL / CS2) + configurable 0-3s delay.
- Completely silent (no bottom-right notification popup spam; updates live UI status & session counters only).
"""
from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
import datetime
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import threading
import time
from typing import Any, Callable
import urllib.error
import urllib.request

_SSL_CTX = ssl._create_unverified_context()

_PHASE_LABELS_TR = {
    "Offline": "LoL Kapalı",
    "None": "LoL: Ana Menü",
    "Lobby": "LoL: Lobide",
    "Matchmaking": "LoL: Maç Aranıyor...",
    "CheckedIntoTournament": "LoL: Turnuva Lobisi",
    "ReadyCheck": "LoL: Maç Bulundu!",
    "ChampSelect": "LoL: Şampiyon Seçimi",
    "GameStart": "LoL: Oyun Başlıyor",
    "InProgress": "LoL: Oyunda",
    "Reconnect": "LoL: Yeniden Bağlan",
    "WaitingForStats": "LoL: Maç Sonu",
    "PreEndOfGame": "LoL: Maç Sonu",
    "EndOfGame": "LoL: Maç Sonu",
}

_DEFAULT_LOCKFILES = [
    Path(r"C:\Riot Games\League of Legends\lockfile"),
    Path(r"D:\Riot Games\League of Legends\lockfile"),
    Path(r"E:\Riot Games\League of Legends\lockfile"),
    Path(r"C:\Program Files\Riot Games\League of Legends\lockfile"),
]

# --- Win32 Lightweight Helpers for VAC-Safe CS2 Foreground/Menu/Accept-Banner Check ---
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_CURSOR_SHOWING = 0x00000001
_SRCCOPY = 0x00CC0020
_DIB_RGB_COLORS = 0
_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004


class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", wintypes.HANDLE),
        ("ptScreenPos", _POINT),
    ]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def _get_foreground_exe_and_rect() -> tuple[str, tuple[int, int, int, int] | None]:
    """Return (basename_lower, (left, top, right, bottom)) of the foreground window using safe metadata APIs only."""
    try:
        hwnd = _user32.GetForegroundWindow()
        if not hwnd:
            return ("", None)
        pid = wintypes.DWORD(0)
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ("", None)
        hproc = _kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not hproc:
            return ("", None)
        try:
            buf = ctypes.create_unicode_buffer(512)
            size = wintypes.DWORD(512)
            ok = _kernel32.QueryFullProcessImageNameW(hproc, 0, buf, ctypes.byref(size))
            exe = Path(buf.value).name.lower() if ok and buf.value else ""
        finally:
            _kernel32.CloseHandle(hproc)
        rc = _RECT()
        if _user32.GetWindowRect(hwnd, ctypes.byref(rc)):
            return (exe, (rc.left, rc.top, rc.right, rc.bottom))
        return (exe, None)
    except Exception:
        return ("", None)


def _is_cursor_visible() -> bool:
    """In CS2, the OS mouse cursor is visible in menus & Accept popup, and hidden during active FPS gameplay."""
    try:
        ci = _CURSORINFO()
        ci.cbSize = ctypes.sizeof(_CURSORINFO)
        if _user32.GetCursorInfo(ctypes.byref(ci)):
            return bool(ci.flags & _CURSOR_SHOWING)
    except Exception:
        pass
    return False


def _is_cs2_accept_green(r: int, g: int, b: int) -> bool:
    """Match CS2's signature bright green ACCEPT / KABUL ET button fill (normal & hover shades)."""
    return g >= 132 and r <= 130 and b <= 135 and (g - r) >= 42 and (g - b) >= 36


def _detect_cs2_accept_button(win_rect: tuple[int, int, int, int]) -> tuple[int, int] | None:
    """Safely inspect ONLY the centered Accept-banner ROI on desktop DC. Returns screen (x, y) center or None."""
    left, top, right, bottom = win_rect
    w = right - left
    h = bottom - top
    if w < 640 or h < 480:
        return None

    # CS2 Accept button sits centered horizontally (~36%..64%) and slightly above center vertically (~32%..58%)
    rx = left + int(w * 0.35)
    ry = top + int(h * 0.32)
    rw = max(120, int(w * 0.30))
    rh = max(80, int(h * 0.26))

    hdc_scr = _user32.GetDC(0)
    if not hdc_scr:
        return None
    hdc_mem = 0
    hbmp = 0
    old_obj = 0
    try:
        hdc_mem = _gdi32.CreateCompatibleDC(hdc_scr)
        if not hdc_mem:
            return None
        hbmp = _gdi32.CreateCompatibleBitmap(hdc_scr, rw, rh)
        if not hbmp:
            return None
        old_obj = _gdi32.SelectObject(hdc_mem, hbmp)
        if not _gdi32.BitBlt(hdc_mem, 0, 0, rw, rh, hdc_scr, rx, ry, _SRCCOPY):
            return None

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = rw
        bmi.bmiHeader.biHeight = -rh  # Top-down DIB
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0  # BI_RGB

        buf = (ctypes.c_ubyte * (rw * rh * 4))()
        lines = _gdi32.GetDIBits(hdc_mem, hbmp, 0, rh, buf, ctypes.byref(bmi), _DIB_RGB_COLORS)
        if lines <= 0:
            return None
        raw = bytes(buf)
    except Exception:
        return None
    finally:
        if old_obj and hdc_mem:
            _gdi32.SelectObject(hdc_mem, old_obj)
        if hbmp:
            _gdi32.DeleteObject(hbmp)
        if hdc_mem:
            _gdi32.DeleteDC(hdc_mem)
        _user32.ReleaseDC(0, hdc_scr)

    # Scan with 4px stride to find a wide, horizontally-centered, solid green UI button rectangle!
    step = 4
    min_run_px = max(90, int(rw * 0.24))
    stride = rw * 4
    hit_rows: list[tuple[int, int, int, list[int]]] = []

    for y in range(0, rh, step):
        row_off = y * stride
        best_s = -1
        best_e = -1
        cur_s = -1
        greens_in_run: list[int] = []
        best_greens: list[int] = []

        for x in range(0, rw, step):
            idx = row_off + x * 4
            b = raw[idx]
            g = raw[idx + 1]
            r = raw[idx + 2]
            if _is_cs2_accept_green(r, g, b):
                if cur_s < 0:
                    cur_s = x
                    greens_in_run = [g]
                else:
                    greens_in_run.append(g)
            else:
                if cur_s >= 0:
                    run_w = x - cur_s
                    if run_w > (best_e - best_s):
                        best_s, best_e = cur_s, x
                        best_greens = greens_in_run
                    cur_s = -1
        if cur_s >= 0:
            run_w = rw - cur_s
            if run_w > (best_e - best_s):
                best_s, best_e = cur_s, rw
                best_greens = greens_in_run

        if best_s >= 0 and (best_e - best_s) >= min_run_px:
            # Verify the button run is roughly centered inside the CS2 window
            mid_x = (best_s + best_e) / 2.0
            if abs(mid_x - (rw / 2.0)) <= rw * 0.22:
                hit_rows.append((y, best_s, best_e, best_greens))

    # Require a contiguous vertical band at least ~20px tall (5 sampled rows at step=4)
    if len(hit_rows) < 5:
        return None

    # Find longest contiguous vertical band
    best_band: list[tuple[int, int, int, list[int]]] = []
    cur_band: list[tuple[int, int, int, list[int]]] = [hit_rows[0]]
    for prev, nxt in zip(hit_rows, hit_rows[1:]):
        if nxt[0] - prev[0] <= step * 2:
            cur_band.append(nxt)
        else:
            if len(cur_band) > len(best_band):
                best_band = cur_band
            cur_band = [nxt]
    if len(cur_band) > len(best_band):
        best_band = cur_band

    if len(best_band) < 5:
        return None

    # Uniformity check: solid UI button has narrow green channel spread (rejects noisy grass/foliage!)
    sample_g = [gv for row in best_band for gv in row[3]]
    if not sample_g:
        return None
    sample_g.sort()
    p10 = sample_g[int(len(sample_g) * 0.1)]
    p90 = sample_g[int(len(sample_g) * 0.9)]
    if (p90 - p10) > 48:
        return None

    avg_cx = int(sum((r[1] + r[2]) / 2.0 for r in best_band) / len(best_band))
    avg_cy = int((best_band[0][0] + best_band[-1][0]) / 2.0)
    return (rx + avg_cx, ry + avg_cy)


def _click_screen_point(x: int, y: int) -> None:
    _user32.SetCursorPos(int(x), int(y))
    time.sleep(0.03)
    _user32.mouse_event(_MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.045)
    _user32.mouse_event(_MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


# --- LoL LCU Helpers ---
def _cfg_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "game_auto_accept.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "game_auto_accept.json"


def _read_lockfile_creds(path: Path) -> tuple[int, str] | None:
    try:
        if not path.is_file():
            return None
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            raw = f.read().strip()
        parts = raw.split(":")
        if len(parts) >= 4:
            port = int(parts[2])
            token = parts[3].strip()
            if 1 <= port <= 65535 and token:
                return (port, token)
    except Exception:
        pass
    return None


def _discover_lcu_from_process() -> tuple[int, str] | None:
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = subprocess.check_output(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "(Get-CimInstance Win32_Process -Filter \"Name='LeagueClientUx.exe'\" | Select-Object -First 1 -ExpandProperty CommandLine)",
            ],
            stderr=subprocess.DEVNULL,
            timeout=3.0,
            creationflags=flags,
        ).decode("utf-8", errors="ignore")
        if not out:
            return None
        m_port = re.search(r"--app-port=(\d+)", out)
        m_tok = re.search(r"--remoting-auth-token=([\w\-]+)", out)
        if m_port and m_tok:
            return (int(m_port.group(1)), m_tok.group(1))
    except Exception:
        pass
    return None


def _lcu_request(
    port: int,
    token: str,
    method: str,
    endpoint: str,
    payload: Any = None,
    timeout: float = 1.5,
) -> tuple[int, Any]:
    url = f"https://127.0.0.1:{port}{endpoint}"
    auth = base64.b64encode(f"riot:{token}".encode("utf-8")).decode("ascii")
    if payload is not None:
        raw_data: bytes | None = json.dumps(payload).encode("utf-8")
    elif method in ("POST", "PUT", "PATCH"):
        raw_data = b""
    else:
        raw_data = None
    req = urllib.request.Request(
        url,
        data=raw_data,
        method=method,
        headers={
            "Authorization": f"Basic {auth}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, context=_SSL_CTX, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="ignore").strip()
            try:
                parsed = json.loads(body) if body else None
            except Exception:
                parsed = body
            return (resp.status, parsed)
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8", errors="ignore").strip()
            parsed_err = json.loads(err_body) if err_body else None
        except Exception:
            parsed_err = None
        return (e.code, parsed_err)
    except Exception:
        return (0, None)


def _lcu_request_bytes(port: int, token: str, endpoint: str, timeout: float = 2.0) -> tuple[int, bytes]:
    url = f"https://127.0.0.1:{port}{endpoint}"
    auth = base64.b64encode(f"riot:{token}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        url,
        method="GET",
        headers={"Authorization": f"Basic {auth}"},
    )
    try:
        with urllib.request.urlopen(req, context=_SSL_CTX, timeout=timeout) as resp:
            return (resp.status, resp.read())
    except Exception:
        return (0, b"")


_POSITION_LABELS_TR = {
    "top": "🛡️ Üst",
    "jungle": "🌲 Orman",
    "middle": "🔮 Orta",
    "bottom": "🏹 Alt (ADC)",
    "utility": "💚 Destek",
}

_SUMMONER_SPELLS = [
    {"id": 4, "name": "Sıçra", "icon": "⚡"},
    {"id": 14, "name": "Tutuştur", "icon": "🔥"},
    {"id": 12, "name": "Işınlan", "icon": "🌀"},
    {"id": 11, "name": "Çarp", "icon": "❄️"},
    {"id": 7, "name": "Şifa", "icon": "💚"},
    {"id": 21, "name": "Bariyer", "icon": "🛡️"},
    {"id": 6, "name": "Hayalet", "icon": "💨"},
    {"id": 3, "name": "Bitkinlik", "icon": "✨"},
    {"id": 1, "name": "Arındır", "icon": "💧"},
    {"id": 32, "name": "Kartopu", "icon": "⛄"},
]

_TR_NORM_TABLE = str.maketrans({
    "ç": "c", "Ç": "c", "ğ": "g", "Ğ": "g", "ı": "i", "İ": "i",
    "ö": "o", "Ö": "o", "ş": "s", "Ş": "s", "ü": "u", "Ü": "u",
})


def _norm_champ_search(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (text or "").translate(_TR_NORM_TABLE).lower())


class GameAutoAcceptService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _cfg_path()
        self._enabled: bool = False
        self._lol_enabled: bool = True
        self._cs2_enabled: bool = True
        self._aram_auto_snipe: bool = False
        self._delay_sec: float = 1.0

        # LoL state
        self._lol_running: bool = False
        self._lol_phase: str = "Offline"
        self._lol_creds: tuple[int, str] | None = None
        self._lol_accepted: int = 0
        self._last_proc_probe: float = 0.0
        self._last_lol_accept_ts: float = 0.0
        self._last_aram_snipe_ts: float = 0.0

        # CS2 state
        self._cs2_active: bool = False
        self._cs2_state: str = "Kapalı"
        self._cs2_accepted: int = 0
        self._last_cs2_accept_ts: float = 0.0

        # Shared stats
        self._last_accepted_at: str = ""
        self._last_accepted_game: str = ""
        self._on_accepted: Callable[[str, str], None] | None = None

        # LoL Champion Select catalog, favorites & caches
        self._fav_champs_path = self._path.parent / "lol_champ_favs.json"
        self._champ_favs: list[int] = self._load_champ_favs()
        self._champ_map: dict[int, dict[str, Any]] = {}
        self._champ_list: list[dict[str, Any]] = []
        self._champ_source: str = ""
        self._ddragon_ver: str = ""
        self._icon_cache: dict[int, bytes] = {}
        self._pickable_cache: tuple[float, list[int]] = (0.0, [])
        self._bannable_cache: tuple[float, list[int]] = (0.0, [])

        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11GameAutoAccept", daemon=True)
        self._load_cfg()

    def _load_cfg(self) -> None:
        # Migrate from legacy lol_auto_accept.json if present
        old_path = self._path.parent / "lol_auto_accept.json"
        src = self._path if self._path.is_file() else (old_path if old_path.is_file() else None)
        if not src:
            return
        try:
            d = json.loads(src.read_text(encoding="utf-8"))
            self._enabled = bool(d.get("enabled", False))
            self._lol_enabled = bool(d.get("lolEnabled", True))
            self._cs2_enabled = bool(d.get("cs2Enabled", True))
            self._aram_auto_snipe = bool(d.get("aramAutoSnipe", False))
            self._delay_sec = max(0.0, min(5.0, float(d.get("delaySec", 1.0))))
        except Exception:
            pass

    def _save_cfg(self) -> None:
        with self._lock:
            payload = json.dumps(
                {
                    "enabled": self._enabled,
                    "lolEnabled": self._lol_enabled,
                    "cs2Enabled": self._cs2_enabled,
                    "aramAutoSnipe": self._aram_auto_snipe,
                    "delaySec": self._delay_sec,
                },
                indent=2,
            )
        try:
            self._path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def start(self, on_accepted: Callable[[str, str], None] | None = None) -> None:
        self._on_accepted = on_accepted
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def configure(
        self,
        enabled: bool | None = None,
        delay_sec: float | None = None,
        lol_enabled: bool | None = None,
        cs2_enabled: bool | None = None,
        aram_auto_snipe: bool | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            if enabled is not None:
                self._enabled = bool(enabled)
            if lol_enabled is not None:
                self._lol_enabled = bool(lol_enabled)
            if cs2_enabled is not None:
                self._cs2_enabled = bool(cs2_enabled)
            if aram_auto_snipe is not None:
                self._aram_auto_snipe = bool(aram_auto_snipe)
            if delay_sec is not None:
                self._delay_sec = max(0.0, min(5.0, round(float(delay_sec), 1)))
        self._save_cfg()
        return {"ok": True, **self.get_status()}

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            lol_phase = self._lol_phase if self._lol_running else "Offline"
            any_running = self._lol_running or self._cs2_active
            parts = []
            if self._cs2_active:
                parts.append(f"CS2: {self._cs2_state}")
            if self._lol_running:
                parts.append(_PHASE_LABELS_TR.get(lol_phase, f"LoL: {lol_phase}"))
            combined_label = " · ".join(parts) if parts else "LoL & CS2 Beklemede"
            total_acc = self._lol_accepted + self._cs2_accepted
            return {
                "enabled": self._enabled,
                "lolEnabled": self._lol_enabled,
                "cs2Enabled": self._cs2_enabled,
                "aramAutoSnipe": self._aram_auto_snipe,
                "delaySec": self._delay_sec,
                "clientRunning": any_running,
                "lolRunning": self._lol_running,
                "cs2Active": self._cs2_active,
                "phase": lol_phase,
                "phaseLabel": combined_label,
                "inChampSelect": self._lol_running and lol_phase == "ChampSelect",
                "acceptedCount": total_acc,
                "lolAccepted": self._lol_accepted,
                "cs2Accepted": self._cs2_accepted,
                "lastAcceptedAt": self._last_accepted_at or "--",
                "lastAcceptedGame": self._last_accepted_game or "",
            }

    def _resolve_lol_creds(self) -> tuple[int, str] | None:
        for p in _DEFAULT_LOCKFILES:
            creds = _read_lockfile_creds(p)
            if creds:
                return creds
        now = time.monotonic()
        if now - self._last_proc_probe >= 12.0:
            self._last_proc_probe = now
            return _discover_lcu_from_process()
        return None

    def _tick_lol(self, enabled: bool, delay_sec: float) -> bool:
        """Returns True if LoL is actively in Matchmaking/ReadyCheck (needs faster polling)."""
        with self._lock:
            creds = self._lol_creds
        if not creds:
            creds = self._resolve_lol_creds()
            with self._lock:
                self._lol_creds = creds
        if not creds:
            with self._lock:
                self._lol_running = False
                self._lol_phase = "Offline"
            return False

        port, token = creds
        status, phase_val = _lcu_request(port, token, "GET", "/lol-gameflow/v1/gameflow-phase", timeout=1.1)
        if status == 0 or status in (401, 403):
            with self._lock:
                self._lol_creds = None
                self._lol_running = False
                self._lol_phase = "Offline"
            return False

        phase = str(phase_val or "None")
        with self._lock:
            self._lol_running = True
            self._lol_phase = phase

        if enabled and phase == "ReadyCheck":
            rc_code, rc_data = _lcu_request(port, token, "GET", "/lol-matchmaking/v1/ready-check", timeout=1.0)
            if rc_code == 200 and isinstance(rc_data, dict):
                rc_state = str(rc_data.get("state", ""))
                player_resp = str(rc_data.get("playerResponse", "None"))
                if rc_state == "InProgress" and player_resp == "None" and (time.monotonic() - self._last_lol_accept_ts) > 2.5:
                    if delay_sec > 0:
                        end_t = time.monotonic() + delay_sec
                        while time.monotonic() < end_t and not self._stop.is_set():
                            with self._lock:
                                if not (self._enabled and self._lol_enabled):
                                    break
                            time.sleep(0.1)
                    with self._lock:
                        still_on = self._enabled and self._lol_enabled
                    if still_on:
                        ac_code, _ = _lcu_request(port, token, "POST", "/lol-matchmaking/v1/ready-check/accept", timeout=1.2)
                        if 200 <= ac_code < 300:
                            self._last_lol_accept_ts = time.monotonic()
                            now_s = datetime.datetime.now().strftime("%H:%M:%S")
                            with self._lock:
                                self._lol_accepted += 1
                                self._last_accepted_at = now_s
                                self._last_accepted_game = "LoL"

        # Optional ARAM Auto-Snipe: if a ★ Favorite champion lands on the ARAM bench, grab it automatically!
        with self._lock:
            snipe_on = self._aram_auto_snipe
            fav_ids = list(self._champ_favs)
        if phase == "ChampSelect" and snipe_on and fav_ids and (time.monotonic() - self._last_aram_snipe_ts) > 2.5:
            sc_s, sess = _lcu_request(port, token, "GET", "/lol-champ-select/v1/session", timeout=1.0)
            if sc_s == 200 and isinstance(sess, dict) and sess.get("benchEnabled"):
                local_cell = int(sess.get("localPlayerCellId", -1))
                my_cid = 0
                for m in (sess.get("myTeam") or []):
                    if isinstance(m, dict) and int(m.get("cellId", -1)) == local_cell:
                        my_cid = int(m.get("championId") or 0)
                        break
                # Only snipe if we don't already hold a higher-priority favorite
                my_rank = fav_ids.index(my_cid) if my_cid in fav_ids else 999999
                bench_ids = []
                for b in (sess.get("benchChampions") or []):
                    try:
                        bcid = int(b.get("championId") if isinstance(b, dict) else b)
                        if bcid > 0:
                            bench_ids.append(bcid)
                    except Exception:
                        pass
                best_target = 0
                best_rank = my_rank
                for bcid in bench_ids:
                    if bcid in fav_ids:
                        rk = fav_ids.index(bcid)
                        if rk < best_rank:
                            best_rank = rk
                            best_target = bcid
                if best_target > 0:
                    sw_code, _ = _lcu_request(port, token, "POST", f"/lol-champ-select/v1/session/bench/swap/{best_target}", timeout=1.2)
                    if 200 <= sw_code < 300:
                        self._last_aram_snipe_ts = time.monotonic()

        return phase in ("Matchmaking", "ReadyCheck", "ChampSelect")

    # ==================== LOL CHAMPION SELECT REMOTE ====================
    def _load_champ_favs(self) -> list[int]:
        try:
            if self._fav_champs_path.is_file():
                raw = json.loads(self._fav_champs_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return [int(x) for x in raw if str(x).isdigit() and int(x) > 0]
        except Exception:
            pass
        return []

    def _save_champ_favs(self) -> None:
        with self._lock:
            payload = json.dumps(self._champ_favs, indent=2)
        try:
            self._fav_champs_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _get_live_creds(self) -> tuple[int, str] | None:
        with self._lock:
            creds = self._lol_creds
        if creds:
            return creds
        creds = self._resolve_lol_creds()
        if creds:
            with self._lock:
                self._lol_creds = creds
        return creds

    def _ensure_champions_loaded(self, force_lcu: bool = False) -> list[dict[str, Any]]:
        with self._lock:
            if self._champ_list and (self._champ_source == "lcu" or not force_lcu):
                return list(self._champ_list)

        # 1) Prefer live LCU local game data (works 100% offline + instant!)
        creds = self._get_live_creds()
        if creds:
            port, token = creds
            code, data = _lcu_request(port, token, "GET", "/lol-game-data/assets/v1/champion-summary.json", timeout=2.2)
            if code == 200 and isinstance(data, list) and len(data) > 20:
                cmap: dict[int, dict[str, Any]] = {}
                clist: list[dict[str, Any]] = []
                for item in data:
                    try:
                        cid = int(item.get("id", -1))
                    except Exception:
                        continue
                    if cid <= 0:
                        continue
                    name = str(item.get("name") or "").strip()
                    alias = str(item.get("alias") or name).strip()
                    if not name:
                        continue
                    entry = {
                        "id": cid,
                        "name": name,
                        "alias": alias,
                        "searchKey": _norm_champ_search(f"{name} {alias}"),
                    }
                    cmap[cid] = entry
                    clist.append(entry)
                if clist:
                    clist.sort(key=lambda x: x["name"].lower())
                    with self._lock:
                        self._champ_map = cmap
                        self._champ_list = clist
                        self._champ_source = "lcu"
                    return list(clist)

        # 2) Fallback: Riot Data Dragon public JSON (so user can browse/star mains even when LoL is closed!)
        with self._lock:
            if self._champ_list:
                return list(self._champ_list)
        try:
            ver_req = urllib.request.Request(
                "https://ddragon.leagueoflegends.com/api/versions.json",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(ver_req, timeout=3.5) as resp:
                vers = json.loads(resp.read().decode("utf-8", errors="ignore"))
            dd_ver = str(vers[0]) if isinstance(vers, list) and vers else "15.1.1"
            c_req = urllib.request.Request(
                f"https://ddragon.leagueoflegends.com/cdn/{dd_ver}/data/tr_TR/champion.json",
                headers={"User-Agent": "Mozilla/5.0"},
            )
            with urllib.request.urlopen(c_req, timeout=4.5) as resp:
                cdata = json.loads(resp.read().decode("utf-8", errors="ignore"))
            raw_map = cdata.get("data") if isinstance(cdata, dict) else {}
            if isinstance(raw_map, dict) and raw_map:
                cmap = {}
                clist = []
                for alias, info in raw_map.items():
                    try:
                        cid = int(info.get("key", 0))
                    except Exception:
                        continue
                    if cid <= 0:
                        continue
                    name = str(info.get("name") or alias).strip()
                    entry = {
                        "id": cid,
                        "name": name,
                        "alias": str(info.get("id") or alias).strip(),
                        "searchKey": _norm_champ_search(f"{name} {alias}"),
                    }
                    cmap[cid] = entry
                    clist.append(entry)
                if clist:
                    clist.sort(key=lambda x: x["name"].lower())
                    with self._lock:
                        self._champ_map = cmap
                        self._champ_list = clist
                        self._champ_source = "ddragon"
                        self._ddragon_ver = dd_ver
                    return list(clist)
        except Exception:
            pass
        with self._lock:
            return list(self._champ_list)

    def _champ_name(self, cid: int) -> str:
        if not cid or cid <= 0:
            return ""
        with self._lock:
            info = self._champ_map.get(cid)
        if info:
            return str(info.get("name", ""))
        return f"#{cid}"

    def get_champions(self) -> dict[str, Any]:
        clist = self._ensure_champions_loaded()
        with self._lock:
            favs = list(self._champ_favs)
            src = self._champ_source
        return {
            "ok": True,
            "champions": clist,
            "favoriteIds": favs,
            "spells": _SUMMONER_SPELLS,
            "source": src,
        }

    def get_champion_icon(self, champ_id: int) -> bytes | None:
        if champ_id <= 0:
            return None
        with self._lock:
            cached = self._icon_cache.get(champ_id)
        if cached:
            return cached

        # 1) Try LCU local asset (instant, works offline)
        creds = self._get_live_creds()
        if creds:
            port, token = creds
            code, blob = _lcu_request_bytes(port, token, f"/lol-game-data/assets/v1/champion-icons/{champ_id}.png", timeout=2.0)
            if code == 200 and len(blob) > 100:
                with self._lock:
                    self._icon_cache[champ_id] = blob
                return blob

        # 2) Fallback: Data Dragon square icon
        self._ensure_champions_loaded()
        with self._lock:
            info = self._champ_map.get(champ_id)
            dd_ver = self._ddragon_ver or "15.1.1"
        alias = str((info or {}).get("alias") or "").strip()
        if alias:
            try:
                req = urllib.request.Request(
                    f"https://ddragon.leagueoflegends.com/cdn/{dd_ver}/img/champion/{alias}.png",
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                with urllib.request.urlopen(req, timeout=3.0) as resp:
                    blob = resp.read()
                if len(blob) > 100:
                    with self._lock:
                        self._icon_cache[champ_id] = blob
                    return blob
            except Exception:
                pass
        return None

    def toggle_favorite_champion(self, champ_id: int) -> dict[str, Any]:
        cid = int(champ_id or 0)
        if cid <= 0:
            return {"ok": False, "error": "Geçersiz şampiyon."}
        with self._lock:
            if cid in self._champ_favs:
                self._champ_favs.remove(cid)
                added = False
            else:
                self._champ_favs.insert(0, cid)
                added = True
            favs = list(self._champ_favs)
        self._save_champ_favs()
        cname = self._champ_name(cid)
        return {
            "ok": True,
            "favorite": added,
            "favoriteIds": favs,
            "message": f"{cname} favorilere {'eklendi ★' if added else 'çıkarıldı'}.",
        }

    def _parse_champ_select_session(
        self,
        session: dict[str, Any],
        pickable_ids: list[int],
        bannable_ids: list[int],
    ) -> dict[str, Any]:
        local_cell = int(session.get("localPlayerCellId", -1))
        timer = session.get("timer") if isinstance(session.get("timer"), dict) else {}
        timer_phase = str(timer.get("phase") or "")
        time_left_ms = int(timer.get("adjustedTimeLeftInPhase") or timer.get("timeLeftInPhase") or 0)
        time_left_sec = max(0, int(round(time_left_ms / 1000.0)))

        raw_actions = session.get("actions") if isinstance(session.get("actions"), list) else []
        flat_actions: list[dict[str, Any]] = []
        for grp in raw_actions:
            if isinstance(grp, list):
                for act in grp:
                    if isinstance(act, dict):
                        flat_actions.append(act)

        banned_ids: list[int] = []
        picked_ids: list[int] = []
        bans_obj = session.get("bans") if isinstance(session.get("bans"), dict) else {}
        for bk in ("myTeamBans", "theirTeamBans"):
            for cid in (bans_obj.get(bk) or []):
                try:
                    c = int(cid)
                    if c > 0 and c not in banned_ids:
                        banned_ids.append(c)
                except Exception:
                    pass

        active_action: dict[str, Any] | None = None
        upcoming_pick: dict[str, Any] | None = None
        upcoming_ban: dict[str, Any] | None = None
        my_pick_completed = False
        my_locked_cid = 0

        for act in flat_actions:
            atype = str(act.get("type") or "")
            actor = int(act.get("actorCellId", -999))
            cid = int(act.get("championId") or 0)
            completed = bool(act.get("completed"))
            in_prog = bool(act.get("isInProgress"))

            if completed and cid > 0:
                if atype == "ban" and cid not in banned_ids:
                    banned_ids.append(cid)
                elif atype == "pick" and cid not in picked_ids:
                    picked_ids.append(cid)

            if actor == local_cell:
                if not completed and in_prog and atype in ("pick", "ban"):
                    active_action = act
                if atype == "pick":
                    if completed:
                        my_pick_completed = True
                        if cid > 0:
                            my_locked_cid = cid
                    elif upcoming_pick is None:
                        upcoming_pick = act
                elif atype == "ban" and not completed and upcoming_ban is None:
                    upcoming_ban = act

        assigned_pos = ""
        my_spell1 = 4
        my_spell2 = 14
        my_hover_cid = 0
        my_intent_cid = 0

        def _fmt_team(raw_list: Any) -> list[dict[str, Any]]:
            nonlocal assigned_pos, my_spell1, my_spell2, my_hover_cid, my_intent_cid
            out: list[dict[str, Any]] = []
            if not isinstance(raw_list, list):
                return out
            for m in raw_list:
                if not isinstance(m, dict):
                    continue
                cell = int(m.get("cellId", -1))
                cid = int(m.get("championId") or 0)
                intent = int(m.get("championPickIntent") or 0)
                pos = str(m.get("assignedPosition") or "").lower()
                is_local = cell == local_cell
                if cid > 0 and cid not in picked_ids:
                    picked_ids.append(cid)
                if is_local:
                    assigned_pos = pos
                    my_spell1 = int(m.get("spell1Id") or 4)
                    my_spell2 = int(m.get("spell2Id") or 14)
                    if cid > 0:
                        my_hover_cid = cid
                    if intent > 0:
                        my_intent_cid = intent
                out.append({
                    "cellId": cell,
                    "isLocal": is_local,
                    "championId": cid,
                    "championName": self._champ_name(cid),
                    "intentId": intent,
                    "intentName": self._champ_name(intent),
                    "position": pos,
                    "positionLabel": _POSITION_LABELS_TR.get(pos, ""),
                    "spell1Id": int(m.get("spell1Id") or 0),
                    "spell2Id": int(m.get("spell2Id") or 0),
                })
            return out

        my_team = _fmt_team(session.get("myTeam"))
        their_team = _fmt_team(session.get("theirTeam"))

        # Parse Champion Trades (ARAM & Draft teammate swaps!)
        trades_by_cell: dict[int, dict[str, Any]] = {}
        incoming_trade: dict[str, Any] | None = None
        for tr in (session.get("trades") or []):
            if not isinstance(tr, dict):
                continue
            tid = int(tr.get("id", -1))
            tcell = int(tr.get("cellId", -1))
            tstate = str(tr.get("state") or "")
            if tcell >= 0 and tid >= 0:
                trades_by_cell[tcell] = {"id": tid, "state": tstate}
        for m in my_team:
            tr = trades_by_cell.get(m["cellId"])
            m["tradeId"] = tr["id"] if tr else None
            m["tradeState"] = tr["state"] if tr else ""
            if tr and tr["state"] == "RECEIVED":
                incoming_trade = {
                    "id": tr["id"],
                    "cellId": m["cellId"],
                    "championId": m["championId"],
                    "championName": m["championName"],
                }

        if active_action:
            act_type = str(active_action.get("type") or "pick")
            act_cid = int(active_action.get("championId") or 0)
            turn_mode = act_type  # "ban" or "pick"
            is_my_turn = True
            turn_label = "🚫 BANLAMA SIRASI SENDE!" if act_type == "ban" else "⚔️ ŞAMPİYON SEÇİM SIRASI SENDE!"
            cur_cid = act_cid or (my_hover_cid if act_type == "pick" else 0)
        elif my_pick_completed or timer_phase in ("FINALIZATION", "GAME_STARTING"):
            turn_mode = "locked"
            is_my_turn = False
            turn_label = "✅ Şampiyonun Kilitli · Oyun Başlıyor"
            cur_cid = my_locked_cid or my_hover_cid
        elif upcoming_pick is not None:
            turn_mode = "intent"
            is_my_turn = False
            if timer_phase == "PLANNING":
                turn_label = "👀 Ön Seçim (Takımına Şampiyonunu Göster)"
            else:
                turn_label = "⏳ Sıranı Bekliyorsun (Ön Seçim Yapabilirsin)"
            cur_cid = int(upcoming_pick.get("championId") or 0) or my_intent_cid or my_hover_cid
        else:
            turn_mode = "waiting"
            is_my_turn = False
            turn_label = "⏳ Seçim Ekranı Devam Ediyor"
            cur_cid = my_hover_cid or my_intent_cid

        # ARAM bench support
        bench_enabled = bool(session.get("benchEnabled"))
        rerolls_rem = int(session.get("rerollsRemaining") or 0)
        is_aram = bench_enabled or rerolls_rem > 0 or (not flat_actions and my_hover_cid > 0)
        bench_champs: list[dict[str, Any]] = []
        if bench_enabled:
            for b in (session.get("benchChampions") or []):
                try:
                    bcid = int(b.get("championId") if isinstance(b, dict) else b)
                    if bcid > 0:
                        bench_champs.append({"id": bcid, "name": self._champ_name(bcid)})
                except Exception:
                    pass

        if is_aram:
            turn_mode = "aram"
            is_my_turn = False
            turn_label = "❄️ ARAM Şampiyon Değiştirme & Takas"

        with self._lock:
            favs = list(self._champ_favs)
            total_champs = len(self._champ_list)
            aram_snipe = self._aram_auto_snipe

        return {
            "ok": True,
            "lolRunning": True,
            "phase": "ChampSelect",
            "phaseLabel": "LoL: ARAM Seçimi" if is_aram else "LoL: Şampiyon Seçimi",
            "inChampSelect": True,
            "isAram": is_aram,
            "aramAutoSnipe": aram_snipe,
            "timerPhase": timer_phase,
            "timeLeftSec": time_left_sec,
            "assignedPosition": assigned_pos,
            "assignedPositionLabel": "❄️ ARAM" if is_aram else _POSITION_LABELS_TR.get(assigned_pos, "⚔️ Esnek"),
            "isMyTurn": is_my_turn,
            "turnMode": turn_mode,
            "turnLabel": turn_label,
            "myAction": {
                "id": int(active_action.get("id", -1)),
                "type": str(active_action.get("type", "")),
                "championId": int(active_action.get("championId") or 0),
                "isInProgress": True,
                "completed": False,
            } if active_action else None,
            "canIntent": upcoming_pick is not None and not is_my_turn and not my_pick_completed,
            "myHoveredChampionId": cur_cid,
            "myHoveredChampionName": self._champ_name(cur_cid),
            "mySpell1Id": my_spell1,
            "mySpell2Id": my_spell2,
            "myTeam": my_team,
            "theirTeam": their_team,
            "incomingTrade": incoming_trade,
            "bannedIds": banned_ids,
            "bans": [{"id": c, "name": self._champ_name(c)} for c in banned_ids],
            "pickedIds": picked_ids,
            "pickableIds": pickable_ids,
            "bannableIds": bannable_ids,
            "benchEnabled": bench_enabled,
            "benchChampions": bench_champs,
            "rerollsRemaining": rerolls_rem,
            "favoriteIds": favs,
            "championsCount": total_champs,
        }

    def get_champ_select_state(self) -> dict[str, Any]:
        creds = self._get_live_creds()
        with self._lock:
            favs = list(self._champ_favs)
            phase = self._lol_phase if self._lol_running else "Offline"
        if not creds:
            return {
                "ok": True,
                "lolRunning": False,
                "phase": "Offline",
                "phaseLabel": "LoL Kapalı",
                "inChampSelect": False,
                "favoriteIds": favs,
            }

        port, token = creds
        code, session = _lcu_request(port, token, "GET", "/lol-champ-select/v1/session", timeout=1.3)
        if code != 200 or not isinstance(session, dict):
            return {
                "ok": True,
                "lolRunning": True,
                "phase": phase,
                "phaseLabel": _PHASE_LABELS_TR.get(phase, f"LoL: {phase}"),
                "inChampSelect": False,
                "favoriteIds": favs,
            }

        self._ensure_champions_loaded(force_lcu=True)
        now = time.monotonic()
        if now - self._pickable_cache[0] > 4.5 or not self._pickable_cache[1]:
            pc, pdata = _lcu_request(port, token, "GET", "/lol-champ-select/v1/pickable-champion-ids", timeout=1.2)
            if pc == 200 and isinstance(pdata, list):
                self._pickable_cache = (now, [int(x) for x in pdata if str(x).isdigit()])
        if now - self._bannable_cache[0] > 8.0 or not self._bannable_cache[1]:
            bc, bdata = _lcu_request(port, token, "GET", "/lol-champ-select/v1/bannable-champion-ids", timeout=1.2)
            if bc == 200 and isinstance(bdata, list):
                self._bannable_cache = (now, [int(x) for x in bdata if str(x).isdigit()])

        return self._parse_champ_select_session(session, self._pickable_cache[1], self._bannable_cache[1])

    def champ_select_action(self, champion_id: int, mode: str = "hover") -> dict[str, Any]:
        cid = int(champion_id or 0)
        if cid <= 0:
            return {"ok": False, "error": "Önce bir şampiyon seç."}
        creds = self._get_live_creds()
        if not creds:
            return {"ok": False, "error": "LoL istemcisi açık değil."}

        port, token = creds
        code, session = _lcu_request(port, token, "GET", "/lol-champ-select/v1/session", timeout=1.3)
        if code != 200 or not isinstance(session, dict):
            return {"ok": False, "error": "Şu an şampiyon seçim ekranında değilsin."}

        local_cell = int(session.get("localPlayerCellId", -1))
        raw_actions = session.get("actions") if isinstance(session.get("actions"), list) else []
        active_act: dict[str, Any] | None = None
        upcoming_pick: dict[str, Any] | None = None

        for grp in raw_actions:
            if not isinstance(grp, list):
                continue
            for act in grp:
                if not isinstance(act, dict):
                    continue
                if int(act.get("actorCellId", -999)) != local_cell:
                    continue
                if bool(act.get("completed")):
                    continue
                atype = str(act.get("type") or "")
                if bool(act.get("isInProgress")) and atype in ("pick", "ban"):
                    active_act = act
                if atype == "pick" and upcoming_pick is None:
                    upcoming_pick = act

        cname = self._champ_name(cid)
        m = (mode or "hover").lower()

        if m == "lock":
            if not active_act:
                return {"ok": False, "error": "Şu an kilitleme/banlama sırası sende değil!"}
            aid = int(active_act.get("id", -1))
            atype = str(active_act.get("type") or "pick")
            sc, err = _lcu_request(
                port,
                token,
                "PATCH",
                f"/lol-champ-select/v1/session/actions/{aid}",
                payload={"championId": cid, "completed": True},
                timeout=1.6,
            )
            if not (200 <= sc < 300):
                # Fallback two-step: select champion first, then complete action
                sc1, _ = _lcu_request(
                    port,
                    token,
                    "PATCH",
                    f"/lol-champ-select/v1/session/actions/{aid}",
                    payload={"championId": cid},
                    timeout=1.4,
                )
                sc2, err = _lcu_request(
                    port,
                    token,
                    "POST",
                    f"/lol-champ-select/v1/session/actions/{aid}/complete",
                    timeout=1.4,
                )
                sc = sc2 if (200 <= sc1 < 300) else sc1
            if 200 <= sc < 300:
                verb = "banlandı 🚫" if atype == "ban" else "kilitlendi 🔒"
                return {"ok": True, "message": f"{cname} {verb}", "state": self.get_champ_select_state()}
            err_msg = (err.get("message") if isinstance(err, dict) else "") or "Seçilemedi (banlı veya alınmış olabilir)."
            return {"ok": False, "error": f"{cname}: {err_msg}", "state": self.get_champ_select_state()}

        # Hover or Intent
        target_act = active_act if (active_act and m != "intent") else upcoming_pick
        if not target_act:
            return {"ok": False, "error": "Şu an ön seçim veya hover yapılamıyor."}
        aid = int(target_act.get("id", -1))
        sc, err = _lcu_request(
            port,
            token,
            "PATCH",
            f"/lol-champ-select/v1/session/actions/{aid}",
            payload={"championId": cid, "completed": False},
            timeout=1.4,
        )
        if 200 <= sc < 300:
            lbl = "gösterildi 👁️" if active_act else "ön seçim yapıldı 👁️"
            return {"ok": True, "message": f"{cname} {lbl}", "state": self.get_champ_select_state()}
        err_msg = (err.get("message") if isinstance(err, dict) else "") or "Seçilemedi."
        return {"ok": False, "error": f"{cname}: {err_msg}", "state": self.get_champ_select_state()}

    def set_summoner_spells(self, spell1_id: int | None = None, spell2_id: int | None = None) -> dict[str, Any]:
        creds = self._get_live_creds()
        if not creds:
            return {"ok": False, "error": "LoL istemcisi açık değil."}
        body: dict[str, int] = {}
        if spell1_id is not None and int(spell1_id) > 0:
            body["spell1Id"] = int(spell1_id)
        if spell2_id is not None and int(spell2_id) > 0:
            body["spell2Id"] = int(spell2_id)
        if not body:
            return {"ok": False, "error": "Büyü seçilmedi."}
        sc, _ = _lcu_request(creds[0], creds[1], "PATCH", "/lol-champ-select/v1/session/my-selection", payload=body, timeout=1.4)
        if 200 <= sc < 300:
            return {"ok": True, "message": "Sihirdar büyüleri güncellendi ✨", "state": self.get_champ_select_state()}
        return {"ok": False, "error": "Büyüler değiştirilemedi (seçim ekranında olmalısın)."}

    def aram_bench_action(self, champion_id: int | None = None, reroll: bool = False) -> dict[str, Any]:
        creds = self._get_live_creds()
        if not creds:
            return {"ok": False, "error": "LoL istemcisi açık değil."}
        port, token = creds
        if reroll:
            sc, _ = _lcu_request(port, token, "POST", "/lol-champ-select/v1/session/reroll", timeout=1.5)
            if 200 <= sc < 300:
                return {"ok": True, "message": "🎲 Zar atıldı!", "state": self.get_champ_select_state()}
            return {"ok": False, "error": "Zar atılamadı."}
        cid = int(champion_id or 0)
        if cid <= 0:
            return {"ok": False, "error": "Geçersiz şampiyon."}
        sc, _ = _lcu_request(port, token, "POST", f"/lol-champ-select/v1/session/bench/swap/{cid}", timeout=1.5)
        if 200 <= sc < 300:
            return {"ok": True, "message": f"🔄 {self._champ_name(cid)} alındı!", "state": self.get_champ_select_state()}
        return {"ok": False, "error": "Yedekten alınamadı."}

    def trade_action(self, trade_id: int, action: str = "request") -> dict[str, Any]:
        tid = int(trade_id or -1)
        act = str(action or "request").lower()
        if tid < 0 or act not in ("request", "accept", "decline", "cancel"):
            return {"ok": False, "error": "Geçersiz takas isteği."}
        creds = self._get_live_creds()
        if not creds:
            return {"ok": False, "error": "LoL istemcisi açık değil."}
        sc, _ = _lcu_request(
            creds[0],
            creds[1],
            "POST",
            f"/lol-champ-select/v1/session/trades/{tid}/{act}",
            timeout=1.5,
        )
        labels = {
            "request": "🔄 Takas isteği gönderildi!",
            "accept": "✅ Takas kabul edildi!",
            "decline": "✕ Takas reddedildi.",
            "cancel": "Takas isteği iptal edildi.",
        }
        if 200 <= sc < 300:
            return {"ok": True, "message": labels[act], "state": self.get_champ_select_state()}
        return {"ok": False, "error": "Takas işlemi uygulanamadı.", "state": self.get_champ_select_state()}

    def _tick_cs2(self, enabled: bool, delay_sec: float) -> bool:
        """Returns True if CS2 is in foreground menu (needs snappy polling for ACCEPT banner)."""
        exe, rect = _get_foreground_exe_and_rect()
        if exe != "cs2.exe" or not rect:
            with self._lock:
                self._cs2_active = False
                self._cs2_state = "Kapalı"
            return False

        cursor_vis = _is_cursor_visible()
        with self._lock:
            self._cs2_active = True
            self._cs2_state = "Menüde (Hazır)" if cursor_vis else "Oyunda"

        # NEVER scan or click while OS cursor is hidden (active gameplay) or cooldown hasn't elapsed
        if not enabled or not cursor_vis:
            return False
        if (time.monotonic() - self._last_cs2_accept_ts) < 8.0:
            return True

        pt = _detect_cs2_accept_button(rect)
        if pt:
            with self._lock:
                self._cs2_state = "Maç Bulundu!"
            if delay_sec > 0:
                end_t = time.monotonic() + delay_sec
                while time.monotonic() < end_t and not self._stop.is_set():
                    with self._lock:
                        if not (self._enabled and self._cs2_enabled):
                            return True
                    time.sleep(0.1)
            # Re-verify CS2 is still foreground, cursor still visible, and green Accept button still there
            exe2, rect2 = _get_foreground_exe_and_rect()
            if exe2 == "cs2.exe" and rect2 and _is_cursor_visible():
                pt2 = _detect_cs2_accept_button(rect2)
                if pt2:
                    _click_screen_point(pt2[0], pt2[1])
                    self._last_cs2_accept_ts = time.monotonic()
                    now_s = datetime.datetime.now().strftime("%H:%M:%S")
                    with self._lock:
                        self._cs2_accepted += 1
                        self._last_accepted_at = now_s
                        self._last_accepted_game = "CS2"
                        self._cs2_state = "Maç Kabul Edildi!"
        return True

    def _loop(self) -> None:
        time.sleep(2.0)
        while not self._stop.is_set():
            with self._lock:
                master_on = self._enabled
                lol_on = master_on and self._lol_enabled
                cs2_on = master_on and self._cs2_enabled
                delay_sec = self._delay_sec

            fast_lol = self._tick_lol(lol_on, delay_sec)
            fast_cs2 = self._tick_cs2(cs2_on, delay_sec)

            if fast_lol or fast_cs2:
                wait_s = 0.65
            elif master_on:
                wait_s = 1.6
            else:
                wait_s = 3.5
            self._stop.wait(wait_s)


GAME_AUTO_ACCEPT = GameAutoAcceptService()
LOL_AUTO_ACCEPT = GAME_AUTO_ACCEPT  # Backward-compatible alias
