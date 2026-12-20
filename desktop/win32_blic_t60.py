"""Native Hardware RGB Controller for Blic T60 / Hyrax HCK61 (VID_258A · PID_0049).
Full feature set extracted from official Hyrax HCK61 OemDrv.exe + Cfg.ini:
- Safe volatile RAM direct streaming (col08 · UsagePage 0xFF00 · Report ID 0x08 · 382 bytes)
- 18 Effects including Music Audio-Reactive Spectrum (driven by live CoreAudio VU meter!)
- Effect Direction (Left <-> Right), Brightness (10..100%), Speed (1..10)
- 5 Official Game Key Lighting Presets (FPS, COD, LOL, MOBA, WASD) from Cfg.ini GaoshouKey1..5
- Per-Key Custom Painting (click any key -> lights up that exact physical LED!)
- Live Sync counter so changes from physical shortcuts / Phone Remote mirror instantly in UI!
"""
from __future__ import annotations

import colorsys
import ctypes
from ctypes import wintypes
import json
import math
import os
from pathlib import Path
import random
import threading
import time
from typing import Any

from win32_audio import get_audio_device_state

hid = ctypes.WinDLL("hid", use_last_error=True)
setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_RW = 0x3
OPEN_EXISTING = 3
INVALID_HANDLE = ctypes.c_void_p(-1).value
DIGCF_PRESENT_DEVICEINTERFACE = 0x12


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("InterfaceClassGuid", GUID), ("Flags", wintypes.DWORD), ("Reserved", ctypes.c_size_t)]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wintypes.USHORT), ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT), ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT), ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.USHORT), ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT), ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT), ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT), ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT), ("NumberFeatureDataIndices", wintypes.USHORT),
    ]


hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_GetPreparsedData.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
hid.HidD_GetPreparsedData.restype = wintypes.BOOL
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidP_GetCaps.restype = ctypes.c_long
hid.HidD_SetFeature.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.ULONG]
hid.HidD_SetFeature.restype = wintypes.BOOL

setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wintypes.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]

kernel32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

# Exact LED matrix slot indices (0..125) from official Hyrax HCK61 Cfg.ini (61/63 keys)
UI_KEY_TO_LED_SLOTS: list[list[int]] = [
    [21], [22], [23], [24], [25], [26], [27], [28], [29], [30], [31], [32], [33], [34],
    [42], [43], [44], [45], [46], [47], [48], [49], [50], [51], [52], [53], [54], [55],
    [63], [64], [65], [66], [67], [68], [69], [70], [71], [72], [73], [74], [75, 76],
    [84, 85], [86], [87], [88], [89], [90], [91], [92], [93], [94], [95, 96], [97],
    [105], [106], [107], [108, 109, 110, 111, 112], [113], [118], [114], [115],
]

# Official Hyrax HCK61 Game Mode Key Groups (mapped to our UI key indices 0..60!)
GAME_KEY_PRESETS: dict[str, dict[str, Any]] = {
    "fps": {
        "name": "FPS / Valorant / CS2",
        "keys": {0: "#ff2e55", 1: "#00e664", 2: "#00e664", 3: "#00e664", 4: "#00e664", 15: "#ffd000", 16: "#00e664", 17: "#ffd000", 18: "#00b4ff", 29: "#00e664", 30: "#00e664", 31: "#00e664", 32: "#ffd000", 33: "#ff2e55", 41: "#00b4ff", 53: "#00b4ff", 56: "#ffffff"},
    },
    "lol": {
        "name": "LOL / MOBA (QWER + DF)",
        "keys": {0: "#ff2e55", 1: "#00b4ff", 2: "#00b4ff", 3: "#00b4ff", 4: "#00b4ff", 5: "#00b4ff", 6: "#00b4ff", 15: "#00e664", 16: "#00e664", 17: "#00e664", 18: "#ff2e55", 31: "#ffd000", 32: "#ffd000", 46: "#a855f7", 56: "#ffffff"},
    },
    "wasd": {
        "name": "Sadece WASD + Ok/Oyun",
        "keys": {0: "#ff2e55", 16: "#00e664", 29: "#00e664", 30: "#00e664", 31: "#00e664", 41: "#00ffd5", 53: "#00ffd5", 56: "#00e664"},
    },
    "cod": {
        "name": "COD / Battle Royale",
        "keys": {1: "#ffd000", 2: "#ffd000", 3: "#ffd000", 4: "#ffd000", 14: "#00b4ff", 15: "#00b4ff", 16: "#00e664", 17: "#00b4ff", 18: "#ff7a00", 29: "#00e664", 30: "#00e664", 31: "#00e664", 32: "#ff7a00", 33: "#ff2e55", 41: "#00ffd5", 43: "#a855f7", 53: "#00ffd5", 56: "#ffffff"},
    },
    "m11": {
        "name": "Meleven (M11) Özel",
        "keys": {i: ("#00e664" if i in (16, 29, 30, 31, 56) else "#0a3b20") for i in range(61)},
    },
}

EFFECT_CYCLE_ORDER = [
    "static", "emerald_wave", "rainbow", "breathe", "music",
    "neon_stream", "raindrops", "stars", "windmill", "waterfall",
    "sine_wave", "storm", "collision", "snake", "strobe", "off",
]
COLOR_CYCLE_ORDER = ["#00e664", "#ff2e55", "#00b4ff", "#a855f7", "#ff7a00", "#ffd000", "#00ffd5", "#ffffff"]


def _storage_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "blic_t60_rgb.json"
    except Exception:
        fallback = Path(__file__).parent / ".data"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback / "blic_t60_rgb.json"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    s = (hex_color or "#00e664").strip().lstrip("#")
    if len(s) != 6:
        return (0, 230, 100)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return (0, 230, 100)


def find_blic_t60_rgb_path() -> str | None:
    hid_guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(hid_guid))
    dev_info = setupapi.SetupDiGetClassDevsW(ctypes.byref(hid_guid), None, None, DIGCF_PRESENT_DEVICEINTERFACE)
    if not dev_info or dev_info == INVALID_HANDLE:
        return None
    try:
        ifd = SP_DEVICE_INTERFACE_DATA(cbSize=ctypes.sizeof(SP_DEVICE_INTERFACE_DATA))
        idx = 0
        cb_detail = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
        while setupapi.SetupDiEnumDeviceInterfaces(dev_info, None, ctypes.byref(hid_guid), idx, ctypes.byref(ifd)):
            idx += 1
            req = wintypes.DWORD(0)
            setupapi.SetupDiGetDeviceInterfaceDetailW(dev_info, ctypes.byref(ifd), None, 0, ctypes.byref(req), None)
            if req.value == 0:
                continue
            buf = ctypes.create_string_buffer(req.value)
            ctypes.cast(buf, ctypes.POINTER(wintypes.DWORD))[0] = cb_detail
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(dev_info, ctypes.byref(ifd), buf, req.value, ctypes.byref(req), None):
                continue
            path = buf.raw[4:].decode("utf-16-le", errors="ignore").rstrip("\x00")
            low = path.lower()
            if "vid_258a" not in low or "pid_0049" not in low:
                continue
            h = kernel32.CreateFileW(path, 0, FILE_SHARE_RW, None, OPEN_EXISTING, 0, None)
            if not h or h == INVALID_HANDLE:
                continue
            try:
                pp = ctypes.c_void_p(0)
                if hid.HidD_GetPreparsedData(h, ctypes.byref(pp)):
                    try:
                        caps = HIDP_CAPS()
                        hid.HidP_GetCaps(pp, ctypes.byref(caps))
                        if caps.UsagePage == 0xFF00 and caps.FeatureReportByteLength == 382:
                            return path
                    finally:
                        hid.HidD_FreePreparsedData(pp)
            finally:
                kernel32.CloseHandle(h)
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(dev_info)
    return None


class BlicT60RgbController:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._io_lock = threading.Lock()
        self._stop = threading.Event()
        self._handle: int = 0
        self._device_path: str | None = None
        self._connected: bool = False
        self._last_error: str = ""
        self._version: int = 1
        self._drops: list[float] = [random.random() for _ in range(126)]
        self._state: dict[str, Any] = {
            "active": False,
            "mode": "static",
            "color": "#00e664",
            "brightness": 100,
            "speed": 5,
            "direction": "right",  # right | left
            "perKeyColors": {},
        }
        self._load()
        self._dirty = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="M11BlicT60RGB", daemon=True)

    def start(self) -> None:
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._dirty.set()
        self._close_handle()

    def _load(self) -> None:
        try:
            p = _storage_path()
            if p.exists():
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for k in ("active", "mode", "color", "brightness", "speed", "direction", "perKeyColors"):
                        if k in raw:
                            self._state[k] = raw[k]
        except Exception:
            pass

    def _save(self) -> None:
        with self._lock:
            payload = json.dumps(self._state, ensure_ascii=False, indent=2)
        try:
            _storage_path().write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _close_handle(self) -> None:
        if self._handle:
            try:
                kernel32.CloseHandle(self._handle)
            except Exception:
                pass
            self._handle = 0

    def _ensure_handle(self) -> int:
        if self._handle:
            return self._handle
        path = find_blic_t60_rgb_path()
        self._device_path = path
        if not path:
            self._connected = False
            self._last_error = "Blic T60 (VID_258A · PID_0049) RGB arayüzü bulunamadı."
            return 0
        h = kernel32.CreateFileW(path, GENERIC_READ | GENERIC_WRITE, FILE_SHARE_RW, None, OPEN_EXISTING, 0, None)
        if not h or h == INVALID_HANDLE:
            self._connected = False
            self._last_error = f"HID açma hatası (Kod: {ctypes.get_last_error()})"
            return 0
        self._handle = int(h)
        self._connected = True
        self._last_error = ""
        return self._handle

    def _send_rgb_frame(self, leds_rgb: list[tuple[int, int, int]]) -> bool:
        with self._io_lock:
            h = self._ensure_handle()
            if not h:
                return False
            pkt = (ctypes.c_ubyte * 382)()
            pkt[0], pkt[1], pkt[2], pkt[3] = 0x08, 0x0A, 0x7A, 0x01
            for i in range(min(126, len(leds_rgb))):
                r, g, b = leds_rgb[i]
                base = 4 + i * 3
                pkt[base] = max(0, min(255, int(r)))
                pkt[base + 1] = max(0, min(255, int(g)))
                pkt[base + 2] = max(0, min(255, int(b)))
            ok = bool(hid.HidD_SetFeature(h, pkt, 382))
            if not ok:
                self._last_error = f"HidD_SetFeature hatası ({ctypes.get_last_error()})"
                self._close_handle()
                self._connected = False
                return False
            self._connected = True
            self._last_error = ""
            return True

    def _exit_ram_stream(self) -> None:
        """Cleanly tell Blic T60 firmware to exit volatile RAM stream and return to onboard Fn lighting."""
        with self._io_lock:
            h = self._ensure_handle()
            if h:
                pkt = (ctypes.c_ubyte * 382)()
                pkt[0], pkt[1], pkt[2], pkt[3] = 0x08, 0x0A, 0x7A, 0x00
                try:
                    hid.HidD_SetFeature(h, pkt, 382)
                except Exception:
                    pass
            self._close_handle()

    def _render_frame(self, st: dict[str, Any], phase: float) -> list[tuple[int, int, int]]:
        mode = st.get("mode", "static")
        bright = max(0.0, min(1.0, float(st.get("brightness", 100)) / 100.0))
        sign = 1.0 if st.get("direction", "right") == "right" else -1.0
        r0, g0, b0 = _hex_to_rgb(st.get("color", "#00e664"))

        if mode == "off":
            return [(0, 0, 0)] * 126

        if mode == "static":
            c = (int(r0 * bright), int(g0 * bright), int(b0 * bright))
            return [c] * 126

        if mode == "breathe":
            wave = 0.08 + 0.92 * (0.5 + 0.5 * math.sin(phase * 2.2))
            sc = bright * wave
            return [(int(r0 * sc), int(g0 * sc), int(b0 * sc))] * 126

        if mode == "rainbow":
            frame = []
            for idx in range(126):
                col = idx % 21
                hue = (col / 15.0 - sign * phase * 0.25) % 1.0
                rr, gg, bb = colorsys.hsv_to_rgb(hue, 1.0, bright)
                frame.append((int(rr * 255), int(gg * 255), int(bb * 255)))
            return frame

        if mode == "emerald_wave":
            frame = []
            for idx in range(126):
                col, row = idx % 21, idx // 21
                w = 0.5 + 0.5 * math.sin(col * 0.55 - sign * phase * 3.0 + row * 0.35)
                sc = bright * (0.12 + 0.88 * w)
                frame.append((0, int(238 * sc), int((55 + 150 * w) * sc)))
            return frame

        if mode == "neon_stream":
            frame = []
            for idx in range(126):
                col, row = idx % 21, idx // 21
                hue = ((col + row * 2) / 18.0 - sign * phase * 0.35) % 1.0
                pulse = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(col * 0.8 - sign * phase * 4.0))
                rr, gg, bb = colorsys.hsv_to_rgb(hue, 1.0, bright * pulse)
                frame.append((int(rr * 255), int(gg * 255), int(bb * 255)))
            return frame

        if mode == "waterfall":
            frame = []
            for idx in range(126):
                row = idx // 21
                hue = (row / 6.0 - sign * phase * 0.4) % 1.0
                rr, gg, bb = colorsys.hsv_to_rgb(hue, 1.0, bright)
                frame.append((int(rr * 255), int(gg * 255), int(bb * 255)))
            return frame

        if mode == "windmill":
            frame = []
            for idx in range(126):
                col, row = (idx % 21) - 7.0, (idx // 21) - 3.0
                ang = (math.atan2(row, col) / (2 * math.pi) + 0.5 - sign * phase * 0.35) % 1.0
                rr, gg, bb = colorsys.hsv_to_rgb(ang, 1.0, bright)
                frame.append((int(rr * 255), int(gg * 255), int(bb * 255)))
            return frame

        if mode == "storm":
            frame = []
            for idx in range(126):
                col, row = (idx % 21) - 7.0, (idx // 21) - 3.0
                dist = math.hypot(col, row)
                ang = math.atan2(row, col)
                hue = ((ang / (2 * math.pi)) + dist * 0.08 - sign * phase * 0.45) % 1.0
                rr, gg, bb = colorsys.hsv_to_rgb(hue, 1.0, bright)
                frame.append((int(rr * 255), int(gg * 255), int(bb * 255)))
            return frame

        if mode == "sine_wave":
            frame = []
            for idx in range(126):
                col, row = idx % 21, idx // 21
                target_row = 3.0 + 2.0 * math.sin(col * 0.55 - sign * phase * 3.2)
                dist = abs(row - target_row)
                glow = max(0.05, 1.0 - dist * 0.55) * bright
                frame.append((int(r0 * glow), int(g0 * glow), int(b0 * glow)))
            return frame

        if mode == "collision":
            p1 = (phase * 4.5) % 15.0
            p2 = 14.0 - p1
            frame = []
            for idx in range(126):
                col = idx % 21
                d1, d2 = abs(col - p1), abs(col - p2)
                g1 = max(0.0, 1.0 - d1 * 0.45) * bright
                g2 = max(0.0, 1.0 - d2 * 0.45) * bright
                frame.append((min(255, int(255 * g1 + r0 * 0.2 * g2)), min(255, int(230 * g2 + 40 * g1)), min(255, int(255 * g2))))
            return frame

        if mode == "snake":
            head = int(phase * 10.0) % 61
            frame = [(0, 0, 0)] * 126
            for tail in range(12):
                ui_idx = (head - tail) % 61 if sign > 0 else (head + tail) % 61
                sc = bright * max(0.1, 1.0 - tail / 12.0)
                c = (int(r0 * sc), int(g0 * sc), int(b0 * sc))
                for slot in UI_KEY_TO_LED_SLOTS[ui_idx]:
                    frame[slot] = c
            return frame

        if mode in ("raindrops", "stars"):
            frame = []
            for idx in range(126):
                v = (math.sin(phase * (2.5 if mode == "stars" else 4.0) + self._drops[idx] * 25.0) + 1.0) * 0.5
                sc = bright * (v ** 3)
                if mode == "raindrops":
                    frame.append((int(r0 * sc), int(g0 * sc), int(b0 * sc)))
                else:
                    hue = (self._drops[idx] + phase * 0.08) % 1.0
                    rr, gg, bb = colorsys.hsv_to_rgb(hue, 0.75, sc)
                    frame.append((int(rr * 255), int(gg * 255), int(bb * 255)))
            return frame

        if mode == "strobe":
            left_on = int(phase * 4.5) % 2 == 0
            frame = []
            for idx in range(126):
                col = idx % 21
                if col < 7:
                    c = (int(255 * bright), 0, 0) if left_on else (0, 0, 0)
                else:
                    c = (0, int(100 * bright), int(255 * bright)) if not left_on else (0, 0, 0)
                frame.append(c)
            return frame

        if mode == "music":
            # Real-time Audio Visualizer driven by live CoreAudio master output peak!
            peak = 0
            try:
                audio = get_audio_device_state("")
                peak = int(audio.get("peak", 0) or 0)
            except Exception:
                peak = 0
            level = min(1.0, (peak / 75.0))
            lit_rows = int(round(level * 5.2))  # 0..5 rows from bottom up!
            frame = []
            for idx in range(126):
                col, row = idx % 21, idx // 21
                row_from_bottom = 5 - row  # row 5 is bottom (0), row 1 is top (4)
                wave_mod = 0.8 + 0.4 * math.sin(col * 0.7 + phase * 5.0)
                active_row = row_from_bottom < (lit_rows * wave_mod)
                if active_row:
                    # Bottom green -> middle emerald/cyan -> top crimson peak!
                    if row_from_bottom >= 4:
                        c = (int(255 * bright), int(45 * bright), int(85 * bright))
                    elif row_from_bottom >= 2:
                        c = (int(0 * bright), int(235 * bright), int(180 * bright))
                    else:
                        c = (int(r0 * bright), int(g0 * bright), int(b0 * bright))
                else:
                    c = (int(r0 * 0.06 * bright), int(g0 * 0.06 * bright), int(b0 * 0.06 * bright))
                frame.append(c)
            return frame

        if mode == "custom":
            base_c = (int(r0 * 0.08 * bright), int(g0 * 0.08 * bright), int(b0 * 0.08 * bright))
            per_key = st.get("perKeyColors") or {}
            if not per_key:
                base_c = (int(r0 * bright), int(g0 * bright), int(b0 * bright))
            frame = [base_c] * 126
            for ui_idx_str, hex_c in per_key.items():
                try:
                    ui_idx = int(ui_idx_str)
                except ValueError:
                    continue
                if 0 <= ui_idx < len(UI_KEY_TO_LED_SLOTS):
                    kr, kg, kb = _hex_to_rgb(hex_c)
                    scaled = (int(kr * bright), int(kg * bright), int(kb * bright))
                    for slot in UI_KEY_TO_LED_SLOTS[ui_idx]:
                        if 0 <= slot < 126:
                            frame[slot] = scaled
            return frame

        return [(int(r0 * bright), int(g0 * bright), int(b0 * bright))] * 126

    def _loop(self) -> None:
        phase = 0.0
        last_ts = time.monotonic()
        last_static_send = 0.0
        animated_modes = {
            "rainbow", "breathe", "emerald_wave", "strobe", "music",
            "neon_stream", "waterfall", "windmill", "storm", "sine_wave",
            "collision", "snake", "raindrops", "stars",
        }
        while not self._stop.is_set():
            with self._lock:
                st = {**self._state, "perKeyColors": dict(self._state.get("perKeyColors") or {})}
            active = bool(st.get("active")) and st.get("mode") != "hardware"
            if not active:
                self._dirty.wait(timeout=0.5)
                self._dirty.clear()
                last_ts = time.monotonic()
                continue

            now = time.monotonic()
            dt = max(0.01, min(0.25, now - last_ts))
            last_ts = now

            mode = st.get("mode", "static")
            speed = max(1, min(10, int(st.get("speed", 5))))
            if mode in animated_modes:
                phase += dt * (0.45 + speed * 0.22)
                self._send_rgb_frame(self._render_frame(st, phase))
                self._dirty.wait(timeout=0.045)
                self._dirty.clear()
            else:
                # Keepalive every 0.35s (well under the ~1.0s Blic T60 RAM-stream watchdog so LEDs NEVER blink!)
                if self._dirty.is_set() or (now - last_static_send) >= 0.35:
                    self._dirty.clear()
                    self._send_rgb_frame(self._render_frame(st, phase))
                    last_static_send = now
                self._dirty.wait(timeout=0.12)

    def apply(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            preset_id = patch.get("gamePreset")
            if preset_id and preset_id in GAME_KEY_PRESETS:
                self._state["mode"] = "custom"
                self._state["perKeyColors"] = {str(k): v for k, v in GAME_KEY_PRESETS[preset_id]["keys"].items()}
                self._state["active"] = True
            else:
                mode = patch.get("mode", self._state["mode"])
                if mode == "hardware":
                    self._state["mode"] = "hardware"
                    self._state["active"] = False
                else:
                    if "mode" in patch:
                        self._state["mode"] = str(patch["mode"])
                    if "color" in patch:
                        self._state["color"] = str(patch["color"])
                    if "brightness" in patch:
                        self._state["brightness"] = max(10, min(100, int(patch["brightness"])))
                    if "speed" in patch:
                        self._state["speed"] = max(1, min(10, int(patch["speed"])))
                    if "direction" in patch:
                        self._state["direction"] = "left" if patch["direction"] == "left" else "right"
                    if "perKeyColors" in patch and isinstance(patch["perKeyColors"], dict):
                        self._state["perKeyColors"] = dict(patch["perKeyColors"])
                    self._state["active"] = bool(patch.get("active", True))
            self._version += 1
            st_copy = {**self._state, "perKeyColors": dict(self._state.get("perKeyColors") or {})}

        self._save()
        if st_copy["active"] and st_copy["mode"] != "hardware":
            self._send_rgb_frame(self._render_frame(st_copy, 0.0))
        else:
            self._exit_ram_stream()
        self._dirty.set()
        return self.get_status()

    def factory_reset(self) -> dict[str, Any]:
        """Reset Blic T60 RGB controller to clean factory defaults & release keyboard to onboard hardware mode."""
        with self._lock:
            self._state = {
                "active": False,
                "mode": "hardware",
                "color": "#00e664",
                "brightness": 100,
                "speed": 5,
                "direction": "right",
                "perKeyColors": {},
            }
            self._version += 1
        self._save()
        self._exit_ram_stream()
        self._dirty.set()
        res = self.get_status()
        res["message"] = "Blic T60 fabrika ayarlarına döndürüldü (klavyenin dahili Fn ışık modu aktif)!"
        return res

    def handle_hotkey_sync(self, action: str) -> dict[str, Any]:
        """Called when user changes RGB directly from keyboard hotkeys (Alt+F9..F12 / cycle)
        so both the physical keyboard AND Meleven UI stay 100% synchronized!
        """
        with self._lock:
            cur_mode = self._state.get("mode", "static")
            cur_color = self._state.get("color", "#00e664").lower()
            cur_bright = int(self._state.get("brightness", 100))
        if action == "next_mode":
            idx = EFFECT_CYCLE_ORDER.index(cur_mode) if cur_mode in EFFECT_CYCLE_ORDER else -1
            return self.apply({"mode": EFFECT_CYCLE_ORDER[(idx + 1) % len(EFFECT_CYCLE_ORDER)], "active": True})
        if action == "next_color":
            idx = COLOR_CYCLE_ORDER.index(cur_color) if cur_color in COLOR_CYCLE_ORDER else -1
            return self.apply({"color": COLOR_CYCLE_ORDER[(idx + 1) % len(COLOR_CYCLE_ORDER)], "mode": "static", "active": True})
        if action == "bright_up":
            return self.apply({"brightness": min(100, cur_bright + 15), "active": True})
        if action == "bright_down":
            return self.apply({"brightness": max(10, cur_bright - 15), "active": True})
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        if not self._connected and not self._handle:
            self._connected = bool(find_blic_t60_rgb_path())
        with self._lock:
            return {
                **self._state,
                "version": self._version,
                "connected": self._connected,
                "error": self._last_error,
            }


BLIC_T60_RGB = BlicT60RgbController()
