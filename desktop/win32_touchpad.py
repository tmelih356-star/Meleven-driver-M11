"""Windows Precision Touchpad control module (separate from Mouse)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from typing import Any
import winreg

user32 = ctypes.WinDLL("user32", use_last_error=True)

HWND_BROADCAST = 0xFFFF
WM_SETTINGCHANGE = 0x001A
SMTO_ABORTIFHUNG = 0x0002

REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\PrecisionTouchPad"

user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPCWSTR,
    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
]
user32.SendMessageTimeoutW.restype = ctypes.c_ssize_t


def _read_reg_dword(key: Any, name: str, default: int) -> int:
    try:
        val, _ = winreg.QueryValueEx(key, name)
        return int(val)
    except OSError:
        return default


def get_touchpad_settings() -> dict[str, Any]:
    defaults = {
        "tapToClick": True,
        "twoFingerRightClick": True,
        "naturalScroll": True,
        "pinchZoom": True,
        "leaveOnWithMouse": True,
        "palmRejection": 2,  # 0=Off/Most Sensitive, 1=Low, 2=Medium, 3=High
        "touchpadSpeed": 10,
        "writable": True,
    }
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_READ) as k:
            defaults["tapToClick"] = _read_reg_dword(k, "TapsEnabled", 1) != 0
            defaults["twoFingerRightClick"] = _read_reg_dword(k, "TwoFingerTapEnabled", 1) != 0
            defaults["naturalScroll"] = _read_reg_dword(k, "ScrollDirection", 0) == 0
            defaults["pinchZoom"] = _read_reg_dword(k, "ZoomEnabled", 1) != 0
            defaults["leaveOnWithMouse"] = _read_reg_dword(k, "LeaveOnWithMouse", 1) != 0
            defaults["palmRejection"] = max(0, min(3, _read_reg_dword(k, "AAPThreshold", 2)))
            defaults["touchpadSpeed"] = max(1, min(20, _read_reg_dword(k, "CursorSpeed", 10)))
    except OSError:
        defaults["writable"] = False
    return defaults


def apply_touchpad_settings(patch: dict[str, Any]) -> dict[str, Any]:
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE) as k:
            if "tapToClick" in patch:
                winreg.SetValueEx(k, "TapsEnabled", 0, winreg.REG_DWORD, 1 if patch["tapToClick"] else 0)
            if "twoFingerRightClick" in patch:
                winreg.SetValueEx(k, "TwoFingerTapEnabled", 0, winreg.REG_DWORD, 1 if patch["twoFingerRightClick"] else 0)
            if "naturalScroll" in patch:
                winreg.SetValueEx(k, "ScrollDirection", 0, winreg.REG_DWORD, 0 if patch["naturalScroll"] else 1)
            if "pinchZoom" in patch:
                winreg.SetValueEx(k, "ZoomEnabled", 0, winreg.REG_DWORD, 1 if patch["pinchZoom"] else 0)
            if "leaveOnWithMouse" in patch:
                winreg.SetValueEx(k, "LeaveOnWithMouse", 0, winreg.REG_DWORD, 1 if patch["leaveOnWithMouse"] else 0)
            if "palmRejection" in patch:
                winreg.SetValueEx(k, "AAPThreshold", 0, winreg.REG_DWORD, max(0, min(3, int(patch["palmRejection"]))))
            if "touchpadSpeed" in patch:
                winreg.SetValueEx(k, "CursorSpeed", 0, winreg.REG_DWORD, max(1, min(20, int(patch["touchpadSpeed"]))))

        res = ctypes.c_size_t(0)
        user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SETTINGCHANGE, 0, "PrecisionTouchPad", SMTO_ABORTIFHUNG, 500, ctypes.byref(res))
    except OSError:
        pass
    return get_touchpad_settings()


def open_windows_touchpad_settings() -> bool:
    try:
        os.startfile("ms-settings:devices-touchpad")  # type: ignore[attr-defined]
        return True
    except Exception:
        return False
