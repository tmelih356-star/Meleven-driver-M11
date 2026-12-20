"""Direct Windows mouse configuration via user32.dll (ctypes)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Any

user32 = ctypes.WinDLL("user32", use_last_error=True)

SPI_GETMOUSE = 0x0003
SPI_SETMOUSE = 0x0004
SPI_GETWHEELSCROLLLINES = 0x0068
SPI_SETWHEELSCROLLLINES = 0x0069
SPI_GETMOUSESPEED = 0x0070
SPI_SETMOUSESPEED = 0x0071
SPIF_UPDATEINIFILE = 0x0001
SPIF_SENDCHANGE = 0x0002
SM_SWAPBUTTON = 23

user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
user32.SystemParametersInfoW.restype = wintypes.BOOL
user32.GetDoubleClickTime.argtypes = []
user32.GetDoubleClickTime.restype = wintypes.UINT
user32.SetDoubleClickTime.argtypes = [wintypes.UINT]
user32.SetDoubleClickTime.restype = wintypes.BOOL
user32.SwapMouseButton.argtypes = [wintypes.BOOL]
user32.SwapMouseButton.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int


def get_mouse_settings() -> dict[str, Any]:
    speed = ctypes.c_int(10)
    user32.SystemParametersInfoW(SPI_GETMOUSESPEED, 0, ctypes.byref(speed), 0)

    mouse_params = (ctypes.c_int * 3)()
    user32.SystemParametersInfoW(SPI_GETMOUSE, 0, mouse_params, 0)

    scroll = ctypes.c_int(3)
    user32.SystemParametersInfoW(SPI_GETWHEELSCROLLLINES, 0, ctypes.byref(scroll), 0)
    scroll_val = 20 if scroll.value == -1 else max(1, min(20, scroll.value))

    dbl = int(user32.GetDoubleClickTime() or 500)
    swapped = bool(user32.GetSystemMetrics(SM_SWAPBUTTON))

    return {
        "pointerSpeed": max(1, min(20, speed.value)),
        "enhancePointerPrecision": bool(mouse_params[2]),
        "scrollLines": scroll_val,
        "doubleClickTimeMs": max(200, min(900, dbl)),
        "swapPrimaryButtons": swapped,
    }


def apply_mouse_settings(data: dict[str, Any]) -> dict[str, Any]:
    flags = SPIF_UPDATEINIFILE | SPIF_SENDCHANGE

    if "pointerSpeed" in data:
        speed = max(1, min(20, int(data["pointerSpeed"])))
        user32.SystemParametersInfoW(SPI_SETMOUSESPEED, 0, ctypes.c_void_p(speed), flags)

    if "enhancePointerPrecision" in data:
        accel = bool(data["enhancePointerPrecision"])
        params = (ctypes.c_int * 3)(6, 10, 1) if accel else (ctypes.c_int * 3)(0, 0, 0)
        user32.SystemParametersInfoW(SPI_SETMOUSE, 0, params, flags)

    if "scrollLines" in data:
        lines = max(1, min(20, int(data["scrollLines"])))
        user32.SystemParametersInfoW(SPI_SETWHEELSCROLLLINES, lines, None, flags)

    if "doubleClickTimeMs" in data:
        ms = max(200, min(900, int(data["doubleClickTimeMs"])))
        user32.SetDoubleClickTime(ms)

    if "swapPrimaryButtons" in data:
        user32.SwapMouseButton(bool(data["swapPrimaryButtons"]))

    return get_mouse_settings()
