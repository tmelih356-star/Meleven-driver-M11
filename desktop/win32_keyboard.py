"""Direct Windows keyboard configuration + safe LED indicator effects via user32.dll."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import threading
import time
from typing import Any

user32 = ctypes.WinDLL("user32", use_last_error=True)

SPI_GETKEYBOARDDELAY = 0x0016
SPI_SETKEYBOARDDELAY = 0x0017
SPI_GETKEYBOARDSPEED = 0x000A
SPI_SETKEYBOARDSPEED = 0x000B
SPI_GETSTICKYKEYS = 0x003A
SPI_SETSTICKYKEYS = 0x003B
SPI_GETFILTERKEYS = 0x0032
SPI_SETFILTERKEYS = 0x0033

SPIF_UPDATEINIFILE = 0x0001
SPIF_SENDCHANGE = 0x0002

SKF_STICKYKEYSON = 0x00000001
SKF_HOTKEYACTIVE = 0x00000004
FKF_FILTERKEYSON = 0x00000001
FKF_HOTKEYACTIVE = 0x00000004

VK_NUMLOCK = 0x90
VK_CAPITAL = 0x14
VK_SCROLL = 0x91

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
INJECTED_SIGNATURE = 0x4D313144


class STICKYKEYS(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwFlags", wintypes.DWORD)]


class FILTERKEYS(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("dwFlags", wintypes.DWORD),
        ("iWaitMSec", wintypes.DWORD),
        ("iDelayMSec", wintypes.DWORD),
        ("iRepeatMSec", wintypes.DWORD),
        ("iBounceMSec", wintypes.DWORD),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]


user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
user32.SystemParametersInfoW.restype = wintypes.BOOL
user32.GetCaretBlinkTime.argtypes = []
user32.GetCaretBlinkTime.restype = wintypes.UINT
user32.SetCaretBlinkTime.argtypes = [wintypes.UINT]
user32.SetCaretBlinkTime.restype = wintypes.BOOL
user32.GetKeyState.argtypes = [ctypes.c_int]
user32.GetKeyState.restype = ctypes.c_short
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT


def get_keyboard_settings() -> dict[str, Any]:
    delay = ctypes.c_int(1)
    user32.SystemParametersInfoW(SPI_GETKEYBOARDDELAY, 0, ctypes.byref(delay), 0)

    speed = ctypes.c_uint(31)
    user32.SystemParametersInfoW(SPI_GETKEYBOARDSPEED, 0, ctypes.byref(speed), 0)

    blink = int(user32.GetCaretBlinkTime() or 530)

    sk = STICKYKEYS(cbSize=ctypes.sizeof(STICKYKEYS))
    user32.SystemParametersInfoW(SPI_GETSTICKYKEYS, sk.cbSize, ctypes.byref(sk), 0)
    sticky_hotkey = bool(sk.dwFlags & (SKF_HOTKEYACTIVE | SKF_STICKYKEYSON))

    fk = FILTERKEYS(cbSize=ctypes.sizeof(FILTERKEYS))
    user32.SystemParametersInfoW(SPI_GETFILTERKEYS, fk.cbSize, ctypes.byref(fk), 0)
    filter_hotkey = bool(fk.dwFlags & (FKF_HOTKEYACTIVE | FKF_FILTERKEYSON))

    return {
        "repeatDelay": max(0, min(3, delay.value)),
        "repeatSpeed": max(0, min(31, speed.value)),
        "caretBlinkMs": max(200, min(1200, blink)),
        "stickyKeysHotkey": sticky_hotkey,
        "filterKeysHotkey": filter_hotkey,
    }


def apply_keyboard_settings(data: dict[str, Any]) -> dict[str, Any]:
    flags = SPIF_UPDATEINIFILE | SPIF_SENDCHANGE

    if "repeatDelay" in data:
        val = max(0, min(3, int(data["repeatDelay"])))
        user32.SystemParametersInfoW(SPI_SETKEYBOARDDELAY, val, None, flags)

    if "repeatSpeed" in data:
        val = max(0, min(31, int(data["repeatSpeed"])))
        user32.SystemParametersInfoW(SPI_SETKEYBOARDSPEED, val, None, flags)

    if "caretBlinkMs" in data:
        ms = max(200, min(1200, int(data["caretBlinkMs"])))
        user32.SetCaretBlinkTime(ms)

    if "stickyKeysHotkey" in data:
        enable = bool(data["stickyKeysHotkey"])
        sk = STICKYKEYS(cbSize=ctypes.sizeof(STICKYKEYS))
        user32.SystemParametersInfoW(SPI_GETSTICKYKEYS, sk.cbSize, ctypes.byref(sk), 0)
        if enable:
            sk.dwFlags |= SKF_HOTKEYACTIVE
        else:
            sk.dwFlags &= ~(SKF_HOTKEYACTIVE | SKF_STICKYKEYSON)
        user32.SystemParametersInfoW(SPI_SETSTICKYKEYS, sk.cbSize, ctypes.byref(sk), flags)

    if "filterKeysHotkey" in data:
        enable = bool(data["filterKeysHotkey"])
        fk = FILTERKEYS(cbSize=ctypes.sizeof(FILTERKEYS))
        user32.SystemParametersInfoW(SPI_GETFILTERKEYS, fk.cbSize, ctypes.byref(fk), 0)
        if enable:
            fk.dwFlags |= FKF_HOTKEYACTIVE
        else:
            fk.dwFlags &= ~(FKF_HOTKEYACTIVE | FKF_FILTERKEYSON)
        user32.SystemParametersInfoW(SPI_SETFILTERKEYS, fk.cbSize, ctypes.byref(fk), flags)

    return get_keyboard_settings()


# --- Safe Standard Keyboard Indicator LEDs (NumLock / CapsLock / ScrollLock) ---
def _is_led_on(vk: int) -> bool:
    return bool(user32.GetKeyState(vk) & 0x0001)


def _set_led_state(vk: int, want_on: bool) -> None:
    if _is_led_on(vk) == want_on:
        return
    down = INPUT(type=INPUT_KEYBOARD)
    down.u.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_EXTENDEDKEY, dwExtraInfo=INJECTED_SIGNATURE)
    up = INPUT(type=INPUT_KEYBOARD)
    up.u.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, dwExtraInfo=INJECTED_SIGNATURE)
    arr = (INPUT * 2)(down, up)
    user32.SendInput(2, arr, ctypes.sizeof(INPUT))


def get_led_states() -> dict[str, bool]:
    return {
        "numLock": _is_led_on(VK_NUMLOCK),
        "capsLock": _is_led_on(VK_CAPITAL),
        "scrollLock": _is_led_on(VK_SCROLL),
    }


def open_windows_dynamic_lighting() -> bool:
    try:
        os.startfile("ms-settings:personalization-lighting")  # type: ignore[attr-defined]
        return True
    except Exception:
        return False


class KeyboardLedEffectRunner:
    """Runs safe visual patterns on standard keyboard indicator LEDs (Num/Caps/Scroll)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._mode = "off"  # off | wave | pulse | alternate
        self._speed_ms = 240
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._saved_state: tuple[bool, bool, bool] | None = None

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "mode": self._mode,
                "speedMs": self._speed_ms,
                "leds": get_led_states(),
            }

    def toggle_single_led(self, name: str, on: bool) -> dict[str, Any]:
        self.set_effect("off")
        vk_map = {"numLock": VK_NUMLOCK, "capsLock": VK_CAPITAL, "scrollLock": VK_SCROLL}
        vk = vk_map.get(name)
        if vk:
            _set_led_state(vk, on)
        return self.get_status()

    def set_effect(self, mode: str, speed_ms: int | None = None) -> dict[str, Any]:
        mode = mode if mode in ("off", "wave", "pulse", "alternate") else "off"
        with self._lock:
            if speed_ms is not None:
                self._speed_ms = max(120, min(800, int(speed_ms)))
            prev_mode = self._mode
            self._mode = mode

        if mode == "off":
            self._stop.set()
            if prev_mode != "off" and self._saved_state is not None:
                n, c, s = self._saved_state
                _set_led_state(VK_NUMLOCK, n)
                _set_led_state(VK_CAPITAL, c)
                _set_led_state(VK_SCROLL, s)
                self._saved_state = None
        else:
            if prev_mode == "off":
                self._saved_state = (_is_led_on(VK_NUMLOCK), _is_led_on(VK_CAPITAL), _is_led_on(VK_SCROLL))
            self._stop.clear()
            if not self._thread or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._loop, name="M11LedFx", daemon=True)
                self._thread.start()

        return self.get_status()

    def stop(self) -> None:
        self.set_effect("off")

    def _loop(self) -> None:
        step = 0
        wave_frames = [
            (True, False, False),
            (False, True, False),
            (False, False, True),
            (False, True, False),
        ]
        pulse_frames = [(True, True, True), (False, False, False)]
        alt_frames = [(True, False, True), (False, True, False)]

        while not self._stop.is_set():
            with self._lock:
                mode = self._mode
                delay_s = self._speed_ms / 1000.0
            if mode == "off":
                break
            frames = wave_frames if mode == "wave" else (pulse_frames if mode == "pulse" else alt_frames)
            n, c, s = frames[step % len(frames)]
            _set_led_state(VK_NUMLOCK, n)
            _set_led_state(VK_CAPITAL, c)
            _set_led_state(VK_SCROLL, s)
            step += 1
            self._stop.wait(delay_s)
