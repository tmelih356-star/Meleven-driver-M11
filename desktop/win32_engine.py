"""Unified Win32 message-pump engine:
- Real-time Plug & Play hotplug (WM_DEVICECHANGE)
- Real-time Raw Input mouse polling rate (WM_INPUT, 125Hz-8000Hz)
- Global Mouse Macro Engine (WH_MOUSE_LL + SendInput)
- Hold-to-Rapid-Fire for BOTH Left Click and Right Click (F8 hotkey)
- Global Keyboard Remap & Macro Engine + Gaming Lock (Win/Alt+Tab/Alt+F4)
- Keyboard Hold-to-Turbo (rapid key spam while holding a chosen key)
- Global Microphone Mute Toggle (F7 hotkey via CoreAudio)
"""
from __future__ import annotations

from collections import deque
import ctypes
from ctypes import wintypes
import os
import threading
import time
from typing import Any

from win32_audio import get_default_mic_muted, toggle_default_mic_mute
from win32_blic_t60 import BLIC_T60_RGB

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t

WM_INPUT = 0x00FF
WM_DEVICECHANGE = 0x0219
WM_USER_SYNC_HOOKS = 0x0400 + 42
WM_QUIT = 0x0012

DBT_DEVICEARRIVAL = 0x8000
DBT_DEVICEREMOVECOMPLETE = 0x8004
DBT_DEVNODES_CHANGED = 0x0007
DBT_DEVTYP_DEVICEINTERFACE = 0x00000005
DEVICE_NOTIFY_WINDOW_HANDLE = 0x00000000
DEVICE_NOTIFY_ALL_INTERFACE_CLASSES = 0x00000004

RID_INPUT = 0x10000003
RIDEV_INPUTSINK = 0x00000100
RIM_TYPEMOUSE = 0
HID_USAGE_PAGE_GENERIC = 0x01
HID_USAGE_GENERIC_MOUSE = 0x02

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105

WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_MBUTTONDOWN = 0x0207
WM_XBUTTONDOWN = 0x020B
XBUTTON1 = 0x0001
XBUTTON2 = 0x0002

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
INJECTED_SIGNATURE = 0x4D313144  # "M11D"

VK_TAB = 0x09
VK_F4 = 0x73
VK_F7 = 0x76
VK_F8 = 0x77
VK_LWIN = 0x5B
VK_RWIN = 0x5C
LLKHF_ALTDOWN = 0x20

WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON), ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HICON),
    ]


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8),
    ]


class DEV_BROADCAST_DEVICEINTERFACE(ctypes.Structure):
    _fields_ = [
        ("dbcc_size", wintypes.DWORD), ("dbcc_devicetype", wintypes.DWORD),
        ("dbcc_reserved", wintypes.DWORD), ("dbcc_classguid", GUID), ("dbcc_name", wintypes.WCHAR * 1),
    ]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [
        ("usUsagePage", wintypes.USHORT), ("usUsage", wintypes.USHORT),
        ("dwFlags", wintypes.DWORD), ("hwndTarget", wintypes.HWND),
    ]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [
        ("dwType", wintypes.DWORD), ("dwSize", wintypes.DWORD),
        ("hDevice", wintypes.HANDLE), ("wParam", wintypes.WPARAM),
    ]


class RAWMOUSE_BUTTONS(ctypes.Structure):
    _fields_ = [("usButtonFlags", wintypes.USHORT), ("usButtonData", wintypes.USHORT)]


class RAWMOUSE_UNION(ctypes.Union):
    _fields_ = [("ulButtons", wintypes.ULONG), ("buttons", RAWMOUSE_BUTTONS)]


class RAWMOUSE(ctypes.Structure):
    _fields_ = [
        ("usFlags", wintypes.USHORT), ("_pad", wintypes.USHORT), ("u", RAWMOUSE_UNION),
        ("ulRawButtons", wintypes.ULONG), ("lLastX", wintypes.LONG),
        ("lLastY", wintypes.LONG), ("ulExtraInformation", wintypes.ULONG),
    ]


class RAWINPUT_MOUSE(ctypes.Structure):
    _fields_ = [("header", RAWINPUTHEADER), ("mouse", RAWMOUSE)]


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]


kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = wintypes.ATOM
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL
user32.RegisterDeviceNotificationW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
user32.RegisterDeviceNotificationW.restype = wintypes.HANDLE
user32.UnregisterDeviceNotification.argtypes = [wintypes.HANDLE]
user32.UnregisterDeviceNotification.restype = wintypes.BOOL
user32.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RAWINPUTDEVICE), wintypes.UINT, wintypes.UINT]
user32.RegisterRawInputDevices.restype = wintypes.BOOL
user32.GetRawInputData.argtypes = [wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT]
user32.GetRawInputData.restype = wintypes.UINT
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostThreadMessageW.restype = wintypes.BOOL


VK_MAP: dict[str, int] = {
    "CTRL": 0x11, "CONTROL": 0x11,
    "ALT": 0x12,
    "SHIFT": 0x10,
    "WIN": 0x5B, "LWIN": 0x5B,
    "CAPSLOCK": 0x14, "CAPS": 0x14,
    "TAB": 0x09,
    "ENTER": 0x0D, "RETURN": 0x0D,
    "ESC": 0x1B, "ESCAPE": 0x1B,
    "SPACE": 0x20,
    "BACKSPACE": 0x08,
    "DELETE": 0x2E, "DEL": 0x2E,
    "INSERT": 0x2D, "INS": 0x2D,
    "HOME": 0x24, "END": 0x23,
    "PAGEUP": 0x21, "PGUP": 0x21,
    "PAGEDOWN": 0x22, "PGDN": 0x22,
    "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27,
    "PRINTSCREEN": 0x2C, "PRTSC": 0x2C,
    "PAUSE": 0x13, "SCROLLLOCK": 0x91,
    **{f"F{i}": 0x6F + i for i in range(1, 13)},
    **{f"NUMPAD{i}": 0x60 + i for i in range(0, 10)},
}

MEDIA_VK: dict[str, int] = {
    "playpause": 0xB3, "play": 0xB3, "pause": 0xB3,
    "next": 0xB0,
    "prev": 0xB1, "previous": 0xB1,
    "volup": 0xAF, "volumeup": 0xAF,
    "voldown": 0xAE, "volumedown": 0xAE,
    "mute": 0xAD,
}


def resolve_vk(token: str) -> int:
    tok = token.strip().upper()
    if tok in VK_MAP:
        return VK_MAP[tok]
    if len(tok) == 1 and ("A" <= tok <= "Z" or "0" <= tok <= "9"):
        return ord(tok)
    return 0


def _send_inputs(items: list[INPUT]) -> None:
    if not items:
        return
    arr = (INPUT * len(items))(*items)
    user32.SendInput(len(items), arr, ctypes.sizeof(INPUT))


def _make_key(vk: int, up: bool = False, extended: bool = False) -> INPUT:
    flags = (KEYEVENTF_EXTENDEDKEY if extended else 0) | (KEYEVENTF_KEYUP if up else 0)
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.u.ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=INJECTED_SIGNATURE)
    return inp


def _make_mouse_flag(dw_flags: int) -> INPUT:
    inp = INPUT(type=INPUT_MOUSE)
    inp.u.mi = MOUSEINPUT(dwFlags=dw_flags, dwExtraInfo=INJECTED_SIGNATURE)
    return inp


def _execute_macro_action(macro: dict[str, Any]) -> None:
    action = macro.get("actionType", "")
    payload = str(macro.get("payload", "") or "")
    try:
        if action == "KeyboardShortcut":
            keys = [vk for part in payload.split("+") if (vk := resolve_vk(part))]
            if keys:
                seq = [_make_key(k, False) for k in keys] + [_make_key(k, True) for k in reversed(keys)]
                _send_inputs(seq)
        elif action == "RapidFireLeftClick":
            count = max(1, min(20, int(macro.get("repeatCount", 3))))
            delay_s = max(10, min(1000, int(macro.get("delayMs", 40)))) / 1000.0
            for i in range(count):
                _send_inputs([_make_mouse_flag(MOUSEEVENTF_LEFTDOWN), _make_mouse_flag(MOUSEEVENTF_LEFTUP)])
                if i < count - 1:
                    time.sleep(delay_s)
        elif action == "TypeText":
            seq: list[INPUT] = []
            for ch in payload:
                code = ord(ch)
                d = INPUT(type=INPUT_KEYBOARD)
                d.u.ki = KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE, dwExtraInfo=INJECTED_SIGNATURE)
                u = INPUT(type=INPUT_KEYBOARD)
                u.u.ki = KEYBDINPUT(wVk=0, wScan=code, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, dwExtraInfo=INJECTED_SIGNATURE)
                seq.extend((d, u))
            _send_inputs(seq)
        elif action == "MediaControl":
            vk = MEDIA_VK.get(payload.strip().lower(), 0)
            if vk:
                _send_inputs([_make_key(vk, False, True), _make_key(vk, True, True)])
        elif action == "LaunchApplication":
            target = payload.strip()
            if target:
                os.startfile(target)  # type: ignore[attr-defined]
    except Exception:
        pass


class Win32Engine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._rapid_thread: threading.Thread | None = None
        self._thread_id: int = 0
        self._hwnd: int = 0
        self._dev_notify: int = 0
        self._mouse_hook: int = 0
        self._kbd_hook: int = 0

        self._device_version = 1

        # Raw Input polling state
        self._polling_active = False
        self._timestamps: deque[int] = deque()
        self._last_ts = 0
        self._min_interval_ms = float("inf")
        self._peak_hz = 0
        self._hz_sum = 0
        self._hz_samples = 0
        self._total_reports = 0

        # Mouse macros
        self._mouse_macro_enabled = False
        self._mouse_macros: list[dict[str, Any]] = []
        self._macro_logs: deque[str] = deque(maxlen=40)

        # Mouse Hold-to-Rapid-Fire (LMB + RMB)
        self._rapid_fire: dict[str, Any] = {
            "enabled": False,
            "leftEnabled": True,
            "rightEnabled": True,
            "intervalMs": 55,
            "holdDelayMs": 130,
            "hotkeyEnabled": True,
        }
        self._left_held = False
        self._left_down_ts = 0.0
        self._right_held = False
        self._right_down_ts = 0.0

        # Keyboard macros, Gaming Lock & Keyboard Hold-to-Turbo
        self._kbd_macro_enabled = False
        self._kbd_macros: dict[int, dict[str, Any]] = {}
        self._kbd_logs: deque[str] = deque(maxlen=40)

        self._gaming_lock: dict[str, bool] = {
            "blockWinKey": False,
            "blockAltTab": False,
            "blockAltF4": False,
        }

        self._kbd_turbo: dict[str, Any] = {
            "enabled": False,
            "key": "Space",
            "vk": resolve_vk("Space"),
            "intervalMs": 45,
            "holdDelayMs": 120,
        }
        self._turbo_key_held = False
        self._turbo_down_ts = 0.0

        # Audio F7 Mic Mute Hotkey
        self._mic_hotkey_enabled = True

        # Keep ctypes callbacks alive
        self._wndproc_ref = WNDPROC(self._wnd_proc)
        self._mouse_hookproc_ref = HOOKPROC(self._mouse_hook_proc)
        self._kbd_hookproc_ref = HOOKPROC(self._kbd_hook_proc)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="M11Win32Engine", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=3.0)

        self._rapid_thread = threading.Thread(target=self._rapid_worker_loop, name="M11RapidWorker", daemon=True)
        self._rapid_thread.start()
        self._request_hook_sync()

    def stop(self) -> None:
        self._stop_event.set()
        with self._lock:
            self._left_held = False
            self._right_held = False
            self._turbo_key_held = False
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)

    @property
    def device_version(self) -> int:
        return self._device_version

    def _request_hook_sync(self) -> None:
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_USER_SYNC_HOOKS, 0, 0)

    # --- Polling Rate ---
    def set_polling_active(self, active: bool) -> None:
        with self._lock:
            if active:
                self._reset_polling_locked()
            self._polling_active = active

    def reset_polling(self) -> None:
        with self._lock:
            self._reset_polling_locked()

    def _reset_polling_locked(self) -> None:
        self._timestamps.clear()
        self._last_ts = 0
        self._min_interval_ms = float("inf")
        self._peak_hz = 0
        self._hz_sum = 0
        self._hz_samples = 0
        self._total_reports = 0

    def get_polling_snapshot(self) -> dict[str, Any]:
        now = time.perf_counter_ns()
        cutoff = now - 250_000_000
        with self._lock:
            while self._timestamps and self._timestamps[0] < cutoff:
                self._timestamps.popleft()
            current_hz = len(self._timestamps) * 4 if self._polling_active else 0
            if current_hz > self._peak_hz:
                self._peak_hz = current_hz
            if current_hz > 0:
                self._hz_sum += current_hz
                self._hz_samples += 1
            avg_hz = int(self._hz_sum / self._hz_samples) if self._hz_samples > 0 else 0
            min_ms = round(self._min_interval_ms, 2) if self._min_interval_ms < float("inf") else 0.0
            return {
                "active": self._polling_active,
                "currentHz": current_hz,
                "peakHz": self._peak_hz,
                "averageHz": avg_hz,
                "minIntervalMs": min_ms,
                "totalReports": self._total_reports,
            }

    # --- Mouse Rapid-Fire ---
    def get_rapid_fire(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._rapid_fire)

    def update_rapid_fire(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "enabled" in patch:
                self._rapid_fire["enabled"] = bool(patch["enabled"])
                if not self._rapid_fire["enabled"]:
                    self._left_held = False
                    self._right_held = False
            if "leftEnabled" in patch:
                self._rapid_fire["leftEnabled"] = bool(patch["leftEnabled"])
                if not self._rapid_fire["leftEnabled"]:
                    self._left_held = False
            if "rightEnabled" in patch:
                self._rapid_fire["rightEnabled"] = bool(patch["rightEnabled"])
                if not self._rapid_fire["rightEnabled"]:
                    self._right_held = False
            if "intervalMs" in patch:
                self._rapid_fire["intervalMs"] = max(20, min(300, int(patch["intervalMs"])))
            if "holdDelayMs" in patch:
                self._rapid_fire["holdDelayMs"] = max(60, min(400, int(patch["holdDelayMs"])))
            if "hotkeyEnabled" in patch:
                self._rapid_fire["hotkeyEnabled"] = bool(patch["hotkeyEnabled"])
            snap = dict(self._rapid_fire)
        self._request_hook_sync()
        return snap

    # --- Mouse Macros ---
    def update_macros(self, macros: list[dict[str, Any]]) -> None:
        with self._lock:
            self._mouse_macros = [m for m in macros if m.get("isEnabled")]

    def set_macro_engine_active(self, enabled: bool) -> bool:
        with self._lock:
            self._mouse_macro_enabled = enabled
        self._request_hook_sync()
        return True

    def get_macro_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active": self._mouse_macro_enabled,
                "rapidFire": dict(self._rapid_fire),
                "micHotkeyEnabled": self._mic_hotkey_enabled,
                "micMuted": get_default_mic_muted(),
                "logs": list(self._macro_logs),
            }

    def clear_macro_logs(self) -> None:
        with self._lock:
            self._macro_logs.clear()

    # --- Keyboard Deep Controls (Gaming Lock + Turbo + Macros) ---
    def get_gaming_lock(self) -> dict[str, bool]:
        with self._lock:
            return dict(self._gaming_lock)

    def update_gaming_lock(self, patch: dict[str, Any]) -> dict[str, bool]:
        with self._lock:
            for k in ("blockWinKey", "blockAltTab", "blockAltF4"):
                if k in patch:
                    self._gaming_lock[k] = bool(patch[k])
            snap = dict(self._gaming_lock)
        self._request_hook_sync()
        return snap

    def get_kbd_turbo(self) -> dict[str, Any]:
        with self._lock:
            return {k: v for k, v in self._kbd_turbo.items() if k != "vk"}

    def update_kbd_turbo(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "enabled" in patch:
                self._kbd_turbo["enabled"] = bool(patch["enabled"])
                if not self._kbd_turbo["enabled"]:
                    self._turbo_key_held = False
            if "key" in patch:
                key_name = str(patch["key"]).strip()
                vk = resolve_vk(key_name)
                if vk:
                    self._kbd_turbo["key"] = key_name
                    self._kbd_turbo["vk"] = vk
                    self._turbo_key_held = False
            if "intervalMs" in patch:
                self._kbd_turbo["intervalMs"] = max(25, min(300, int(patch["intervalMs"])))
            if "holdDelayMs" in patch:
                self._kbd_turbo["holdDelayMs"] = max(60, min(400, int(patch["holdDelayMs"])))
            snap = {k: v for k, v in self._kbd_turbo.items() if k != "vk"}
        self._request_hook_sync()
        return snap

    def set_mic_hotkey_enabled(self, enabled: bool) -> bool:
        with self._lock:
            self._mic_hotkey_enabled = bool(enabled)
        self._request_hook_sync()
        return self._mic_hotkey_enabled

    def update_keyboard_macros(self, macros: list[dict[str, Any]]) -> None:
        mapping: dict[int, dict[str, Any]] = {}
        for m in macros:
            if not m.get("isEnabled"):
                continue
            vk = resolve_vk(str(m.get("triggerKey", "")))
            if vk:
                mapping[vk] = dict(m)
        with self._lock:
            self._kbd_macros = mapping

    def set_keyboard_macro_active(self, enabled: bool) -> bool:
        with self._lock:
            self._kbd_macro_enabled = enabled
        self._request_hook_sync()
        return True

    def get_keyboard_macro_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "active": self._kbd_macro_enabled,
                "gamingLock": dict(self._gaming_lock),
                "turbo": {k: v for k, v in self._kbd_turbo.items() if k != "vk"},
                "logs": list(self._kbd_logs),
            }

    def clear_keyboard_logs(self) -> None:
        with self._lock:
            self._kbd_logs.clear()

    # --- Rapid-Fire + Keyboard Turbo Precision Worker ---
    def _rapid_worker_loop(self) -> None:
        last_left = 0.0
        last_right = 0.0
        last_turbo = 0.0

        while not self._stop_event.is_set():
            with self._lock:
                rf_on = self._rapid_fire["enabled"]
                l_on = rf_on and self._rapid_fire["leftEnabled"] and self._left_held
                r_on = rf_on and self._rapid_fire["rightEnabled"] and self._right_held
                l_ts = self._left_down_ts
                r_ts = self._right_down_ts
                rf_int = self._rapid_fire["intervalMs"] / 1000.0
                rf_hold = self._rapid_fire["holdDelayMs"] / 1000.0

                t_on = self._kbd_turbo["enabled"] and self._turbo_key_held
                t_vk = self._kbd_turbo["vk"]
                t_ts = self._turbo_down_ts
                t_int = self._kbd_turbo["intervalMs"] / 1000.0
                t_hold = self._kbd_turbo["holdDelayMs"] / 1000.0

            if not l_on and not r_on and not t_on:
                time.sleep(0.012)
                continue

            now = time.perf_counter()
            fired = False

            if l_on and (now - l_ts) >= rf_hold:
                if (now - l_ts) > 30.0:
                    with self._lock:
                        self._left_held = False
                elif (now - last_left) >= rf_int:
                    _send_inputs([_make_mouse_flag(MOUSEEVENTF_LEFTUP)])
                    time.sleep(0.005)
                    with self._lock:
                        still = self._left_held and self._rapid_fire["enabled"] and self._rapid_fire["leftEnabled"]
                    if still:
                        _send_inputs([_make_mouse_flag(MOUSEEVENTF_LEFTDOWN)])
                    last_left = time.perf_counter()
                    fired = True

            if r_on and (now - r_ts) >= rf_hold:
                if (now - r_ts) > 30.0:
                    with self._lock:
                        self._right_held = False
                elif (now - last_right) >= rf_int:
                    _send_inputs([_make_mouse_flag(MOUSEEVENTF_RIGHTUP)])
                    time.sleep(0.005)
                    with self._lock:
                        still = self._right_held and self._rapid_fire["enabled"] and self._rapid_fire["rightEnabled"]
                    if still:
                        _send_inputs([_make_mouse_flag(MOUSEEVENTF_RIGHTDOWN)])
                    last_right = time.perf_counter()
                    fired = True

            if t_on and t_vk and (now - t_ts) >= t_hold:
                if (now - t_ts) > 30.0:
                    with self._lock:
                        self._turbo_key_held = False
                elif (now - last_turbo) >= t_int:
                    _send_inputs([_make_key(t_vk, True), _make_key(t_vk, False)])
                    last_turbo = time.perf_counter()
                    fired = True

            if not fired:
                time.sleep(0.004)

    # --- Win32 Message Loop ---
    def _run_loop(self) -> None:
        self._thread_id = kernel32.GetCurrentThreadId()
        hinst = kernel32.GetModuleHandleW(None)
        class_name = f"M11DriverHiddenWindow_{self._thread_id}"

        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = class_name
        user32.RegisterClassExW(ctypes.byref(wc))

        self._hwnd = user32.CreateWindowExW(
            0, class_name, "M11.driver Engine", 0, 0, 0, 0, 0, None, None, hinst, None
        )

        if self._hwnd:
            flt = DEV_BROADCAST_DEVICEINTERFACE()
            flt.dbcc_size = ctypes.sizeof(DEV_BROADCAST_DEVICEINTERFACE)
            flt.dbcc_devicetype = DBT_DEVTYP_DEVICEINTERFACE
            self._dev_notify = user32.RegisterDeviceNotificationW(
                self._hwnd, ctypes.byref(flt),
                DEVICE_NOTIFY_WINDOW_HANDLE | DEVICE_NOTIFY_ALL_INTERFACE_CLASSES,
            )

            rid = (RAWINPUTDEVICE * 1)(
                RAWINPUTDEVICE(
                    usUsagePage=HID_USAGE_PAGE_GENERIC,
                    usUsage=HID_USAGE_GENERIC_MOUSE,
                    dwFlags=RIDEV_INPUTSINK,
                    hwndTarget=self._hwnd,
                )
            )
            user32.RegisterRawInputDevices(rid, 1, ctypes.sizeof(RAWINPUTDEVICE))

        self._ready.set()

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        if self._mouse_hook:
            user32.UnhookWindowsHookEx(self._mouse_hook)
            self._mouse_hook = 0
        if self._kbd_hook:
            user32.UnhookWindowsHookEx(self._kbd_hook)
            self._kbd_hook = 0
        if self._dev_notify:
            user32.UnregisterDeviceNotification(self._dev_notify)
            self._dev_notify = 0
        if self._hwnd:
            user32.DestroyWindow(self._hwnd)
            self._hwnd = 0

    def _sync_hooks_on_pump_thread(self) -> None:
        with self._lock:
            need_mouse = self._mouse_macro_enabled or self._rapid_fire["enabled"]
            need_kbd = (
                self._kbd_macro_enabled
                or self._rapid_fire["hotkeyEnabled"]
                or self._mic_hotkey_enabled
                or any(self._gaming_lock.values())
                or self._kbd_turbo["enabled"]
            )

        if need_mouse and not self._mouse_hook:
            self._mouse_hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._mouse_hookproc_ref, None, 0)
        elif not need_mouse and self._mouse_hook:
            user32.UnhookWindowsHookEx(self._mouse_hook)
            self._mouse_hook = 0

        if need_kbd and not self._kbd_hook:
            self._kbd_hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._kbd_hookproc_ref, None, 0)
        elif not need_kbd and self._kbd_hook:
            user32.UnhookWindowsHookEx(self._kbd_hook)
            self._kbd_hook = 0

    def _wnd_proc(self, hwnd: int, msg: int, wparam: int, lparam: int) -> int:
        if msg == WM_INPUT:
            self._handle_raw_input(lparam)
            return 0
        if msg == WM_DEVICECHANGE:
            if wparam in (DBT_DEVICEARRIVAL, DBT_DEVICEREMOVECOMPLETE, DBT_DEVNODES_CHANGED):
                self._device_version += 1
            return 1
        if msg == WM_USER_SYNC_HOOKS:
            self._sync_hooks_on_pump_thread()
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _handle_raw_input(self, lparam: int) -> None:
        if not self._polling_active:
            return
        size = wintypes.UINT(0)
        hdr_size = ctypes.sizeof(RAWINPUTHEADER)
        user32.GetRawInputData(lparam, RID_INPUT, None, ctypes.byref(size), hdr_size)
        if size.value == 0 or size.value > 256:
            return
        buf = ctypes.create_string_buffer(size.value)
        if user32.GetRawInputData(lparam, RID_INPUT, buf, ctypes.byref(size), hdr_size) != size.value:
            return
        raw = RAWINPUT_MOUSE.from_buffer_copy(buf.raw[: ctypes.sizeof(RAWINPUT_MOUSE)])
        if raw.header.dwType != RIM_TYPEMOUSE:
            return
        if raw.mouse.lLastX == 0 and raw.mouse.lLastY == 0 and raw.mouse.u.buttons.usButtonFlags == 0:
            return

        now = time.perf_counter_ns()
        cutoff = now - 250_000_000
        with self._lock:
            if self._last_ts > 0:
                dt_ms = (now - self._last_ts) / 1_000_000.0
                if 0.05 < dt_ms < self._min_interval_ms:
                    self._min_interval_ms = dt_ms
            self._last_ts = now
            self._total_reports += 1
            self._timestamps.append(now)
            while self._timestamps and self._timestamps[0] < cutoff:
                self._timestamps.popleft()

    def _mouse_hook_proc(self, ncode: int, wparam: int, lparam: int) -> int:
        if ncode >= 0:
            info = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
            if info.dwExtraInfo != INJECTED_SIGNATURE:
                if wparam == WM_LBUTTONDOWN:
                    with self._lock:
                        if self._rapid_fire["enabled"] and self._rapid_fire["leftEnabled"]:
                            self._left_held = True
                            self._left_down_ts = time.perf_counter()
                elif wparam == WM_LBUTTONUP:
                    with self._lock:
                        self._left_held = False
                elif wparam == WM_RBUTTONDOWN:
                    with self._lock:
                        if self._rapid_fire["enabled"] and self._rapid_fire["rightEnabled"]:
                            self._right_held = True
                            self._right_down_ts = time.perf_counter()
                elif wparam == WM_RBUTTONUP:
                    with self._lock:
                        self._right_held = False
                elif wparam in (WM_XBUTTONDOWN, WM_MBUTTONDOWN):
                    trigger: str | None = None
                    if wparam == WM_MBUTTONDOWN:
                        trigger = "MiddleButton"
                    elif wparam == WM_XBUTTONDOWN:
                        xbtn = (info.mouseData >> 16) & 0xFFFF
                        if xbtn == XBUTTON1:
                            trigger = "XButton1"
                        elif xbtn == XBUTTON2:
                            trigger = "XButton2"

                    if trigger:
                        matched: dict[str, Any] | None = None
                        with self._lock:
                            if self._mouse_macro_enabled:
                                for m in self._mouse_macros:
                                    if m.get("isEnabled") and m.get("triggerButton") == trigger:
                                        matched = dict(m)
                                        break
                        if matched:
                            threading.Thread(
                                target=self._run_mouse_macro_and_log, args=(matched,), daemon=True
                            ).start()
                            if matched.get("suppressOriginalClick", True):
                                return 1

        return user32.CallNextHookEx(self._mouse_hook, ncode, wparam, lparam)

    def _kbd_hook_proc(self, ncode: int, wparam: int, lparam: int) -> int:
        if ncode >= 0:
            info = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if info.dwExtraInfo != INJECTED_SIGNATURE:
                vk = int(info.vkCode)
                alt_down = bool(info.flags & LLKHF_ALTDOWN)

                # Track Keyboard Hold-to-Turbo release
                if wparam in (WM_KEYUP, WM_SYSKEYUP):
                    with self._lock:
                        if self._turbo_key_held and vk == self._kbd_turbo["vk"]:
                            self._turbo_key_held = False
                    return user32.CallNextHookEx(self._kbd_hook, ncode, wparam, lparam)

                if wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    # 1. Gaming Lock (Win key / Alt+Tab / Alt+F4)
                    with self._lock:
                        blk_win = self._gaming_lock["blockWinKey"]
                        blk_at = self._gaming_lock["blockAltTab"]
                        blk_af4 = self._gaming_lock["blockAltF4"]

                    if blk_win and vk in (VK_LWIN, VK_RWIN):
                        return 1
                    if blk_at and vk == VK_TAB and alt_down:
                        return 1
                    if blk_af4 and vk == VK_F4 and alt_down:
                        return 1

                    # 2. F8 -> Toggle Mouse Hold-to-Rapid-Fire
                    if vk == VK_F8:
                        toggled_to: bool | None = None
                        with self._lock:
                            if self._rapid_fire["hotkeyEnabled"]:
                                self._rapid_fire["enabled"] = not self._rapid_fire["enabled"]
                                toggled_to = self._rapid_fire["enabled"]
                                if not toggled_to:
                                    self._left_held = False
                                    self._right_held = False
                        if toggled_to is not None:
                            self._request_hook_sync()
                            txt = "AÇILDI (Sol & Sağ Seri Tıklama)" if toggled_to else "KAPATILDI"
                            with self._lock:
                                self._macro_logs.appendleft(f"[{time.strftime('%H:%M:%S')}]  F8 Kısayol  →  Seri Tıklama {txt}")
                            return 1

                    # 2b. Ctrl+Alt+F9..F12 -> 2-way synced Blic T60 Keyboard RGB Control (updates physical LEDs + UI!)
                    if alt_down and vk in (0x78, 0x79, 0x7A, 0x7B) and (user32.GetAsyncKeyState(0x11) & 0x8000):
                        act_map = {0x78: "next_mode", 0x79: "next_color", 0x7A: "bright_down", 0x7B: "bright_up"}
                        threading.Thread(target=BLIC_T60_RGB.handle_hotkey_sync, args=(act_map[vk],), daemon=True).start()
                        return 1

                    # 3. F7 -> Toggle Default Microphone Mute
                    if vk == VK_F7:
                        with self._lock:
                            mic_hk = self._mic_hotkey_enabled
                        if mic_hk:
                            threading.Thread(target=self._toggle_mic_and_log, daemon=True).start()
                            return 1

                    # 4. Keyboard Hold-to-Turbo
                    with self._lock:
                        if self._kbd_turbo["enabled"] and vk == self._kbd_turbo["vk"]:
                            if not self._turbo_key_held:
                                self._turbo_key_held = True
                                self._turbo_down_ts = time.perf_counter()

                    # 5. Custom Keyboard Remaps & Macros
                    matched_kbd: dict[str, Any] | None = None
                    with self._lock:
                        if self._kbd_macro_enabled and vk in self._kbd_macros:
                            matched_kbd = dict(self._kbd_macros[vk])
                    if matched_kbd:
                        threading.Thread(
                            target=self._run_kbd_macro_and_log, args=(matched_kbd,), daemon=True
                        ).start()
                        if matched_kbd.get("suppressOriginalKey", True):
                            return 1

        return user32.CallNextHookEx(self._kbd_hook, ncode, wparam, lparam)

    def _toggle_mic_and_log(self) -> None:
        res = toggle_default_mic_mute()
        if res.get("ok"):
            state_txt = "SUSTURULDU (MUTE)" if res.get("muted") else "AÇILDI (AKTİF)"
            with self._lock:
                self._kbd_logs.appendleft(f"[{time.strftime('%H:%M:%S')}]  F7 Kısayol  →  Mikrofon {state_txt}")

    def _run_mouse_macro_and_log(self, macro: dict[str, Any]) -> None:
        _execute_macro_action(macro)
        names = {"XButton1": "Yan Tuş 1", "XButton2": "Yan Tuş 2", "MiddleButton": "Orta Tuş"}
        trig = names.get(macro.get("triggerButton", ""), macro.get("triggerButton", ""))
        entry = f"[{time.strftime('%H:%M:%S')}]  {trig}  →  {macro.get('name', 'Makro')} ({macro.get('actionType')})"
        with self._lock:
            self._macro_logs.appendleft(entry)

    def _run_kbd_macro_and_log(self, macro: dict[str, Any]) -> None:
        _execute_macro_action(macro)
        entry = f"[{time.strftime('%H:%M:%S')}]  [{macro.get('triggerKey')}]  →  {macro.get('name', 'Klavye Makro')} ({macro.get('payload')})"
        with self._lock:
            self._kbd_logs.appendleft(entry)
