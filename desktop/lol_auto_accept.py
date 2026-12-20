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


def _lcu_request(port: int, token: str, method: str, endpoint: str, timeout: float = 1.5) -> tuple[int, Any]:
    url = f"https://127.0.0.1:{port}{endpoint}"
    auth = base64.b64encode(f"riot:{token}".encode("utf-8")).decode("ascii")
    req = urllib.request.Request(
        url,
        data=b"" if method == "POST" else None,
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
        return (e.code, None)
    except Exception:
        return (0, None)


class GameAutoAcceptService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _cfg_path()
        self._enabled: bool = False
        self._lol_enabled: bool = True
        self._cs2_enabled: bool = True
        self._delay_sec: float = 1.0

        # LoL state
        self._lol_running: bool = False
        self._lol_phase: str = "Offline"
        self._lol_creds: tuple[int, str] | None = None
        self._lol_accepted: int = 0
        self._last_proc_probe: float = 0.0
        self._last_lol_accept_ts: float = 0.0

        # CS2 state
        self._cs2_active: bool = False
        self._cs2_state: str = "Kapalı"
        self._cs2_accepted: int = 0
        self._last_cs2_accept_ts: float = 0.0

        # Shared stats
        self._last_accepted_at: str = ""
        self._last_accepted_game: str = ""
        self._on_accepted: Callable[[str, str], None] | None = None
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
    ) -> dict[str, Any]:
        with self._lock:
            if enabled is not None:
                self._enabled = bool(enabled)
            if lol_enabled is not None:
                self._lol_enabled = bool(lol_enabled)
            if cs2_enabled is not None:
                self._cs2_enabled = bool(cs2_enabled)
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
                "delaySec": self._delay_sec,
                "clientRunning": any_running,
                "lolRunning": self._lol_running,
                "cs2Active": self._cs2_active,
                "phase": lol_phase,
                "phaseLabel": combined_label,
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
        return phase in ("Matchmaking", "ReadyCheck")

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
