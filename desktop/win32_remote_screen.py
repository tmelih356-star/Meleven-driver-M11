"""Native Win32 Live Screen Capture (GDI + GDI+ in-memory JPEG) & Remote Mouse Control
for Meleven driver (M11):
- Zero third-party packages (pure ctypes: user32, gdi32, gdiplus, ole32, kernel32).
- Zero disk I/O (encodes JPEG directly into an in-memory COM IStream).
- Draws the live Windows cursor onto the captured frame via GetCursorInfo + DrawIconEx.
- Supports both absolute screen touch coordinates (0..1) and relative touchpad deltas,
  left/right/middle click, double-click, press/drag/release, and scroll wheel.
- Zero CPU when idle: only captures frames while a phone viewer actively requests them.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import threading
import time
from typing import Any

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
_gdiplus = ctypes.WinDLL("gdiplus", use_last_error=True)
_ole32 = ctypes.WinDLL("ole32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# Make process DPI aware if not already, so screen coordinates match real physical pixels
try:
    _user32.SetProcessDPIAware()
except Exception:
    pass

# Constants
_SM_CXSCREEN = 0
_SM_CYSCREEN = 1
_SRCCOPY = 0x00CC0020
_HALFTONE = 4
_CURSOR_SHOWING = 0x00000001
_DI_NORMAL = 0x0003

_MOUSEEVENTF_MOVE = 0x0001
_MOUSEEVENTF_LEFTDOWN = 0x0002
_MOUSEEVENTF_LEFTUP = 0x0004
_MOUSEEVENTF_RIGHTDOWN = 0x0008
_MOUSEEVENTF_RIGHTUP = 0x0010
_MOUSEEVENTF_MIDDLEDOWN = 0x0020
_MOUSEEVENTF_MIDDLEUP = 0x0040
_MOUSEEVENTF_WHEEL = 0x0800


class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class _POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", wintypes.HANDLE),
        ("ptScreenPos", _POINT),
    ]


class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


class _GdiplusStartupInput(ctypes.Structure):
    _fields_ = [
        ("GdiplusVersion", ctypes.c_uint32),
        ("DebugEventCallback", ctypes.c_void_p),
        ("SuppressBackgroundThread", wintypes.BOOL),
        ("SuppressExternalCodecs", wintypes.BOOL),
    ]


class _EncoderParameter(ctypes.Structure):
    _fields_ = [
        ("Guid", _GUID),
        ("NumberOfValues", ctypes.c_ulong),
        ("Type", ctypes.c_ulong),
        ("Value", ctypes.c_void_p),
    ]


class _EncoderParameters(ctypes.Structure):
    _fields_ = [
        ("Count", ctypes.c_uint),
        ("Parameter", _EncoderParameter * 1),
    ]


# GDI+ JPEG Codec CLSID: {557CF401-1A04-11D3-9A73-0000F81EF32E}
_CLSID_JPEG = _GUID(
    0x557CF401,
    0x1A04,
    0x11D3,
    (ctypes.c_ubyte * 8)(0x9A, 0x73, 0x00, 0x00, 0xF8, 0x1E, 0xF3, 0x2E),
)

# GDI+ EncoderQuality GUID: {1D5BE4B5-FA4A-452D-9CDD-5DB35105E7EB}
_GUID_ENCODER_QUALITY = _GUID(
    0x1D5BE4B5,
    0xFA4A,
    0x452D,
    (ctypes.c_ubyte * 8)(0x9C, 0xDD, 0x5D, 0xB3, 0x51, 0x05, 0xE7, 0xEB),
)

# Configure ctypes signatures for 64-bit pointer safety
_user32.GetDC.argtypes = [wintypes.HWND]
_user32.GetDC.restype = wintypes.HDC
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_user32.ReleaseDC.restype = ctypes.c_int
_user32.GetCursorInfo.argtypes = [ctypes.POINTER(_CURSORINFO)]
_user32.GetCursorInfo.restype = wintypes.BOOL
_user32.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ICONINFO)]
_user32.GetIconInfo.restype = wintypes.BOOL
_user32.DrawIconEx.argtypes = [
    wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HANDLE,
    ctypes.c_int, ctypes.c_int, ctypes.c_uint, wintypes.HBRUSH, ctypes.c_uint,
]
_user32.DrawIconEx.restype = wintypes.BOOL
_user32.GetCursorPos.argtypes = [ctypes.POINTER(_POINT)]
_user32.GetCursorPos.restype = wintypes.BOOL
_user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
_user32.SetCursorPos.restype = wintypes.BOOL

_gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
_gdi32.CreateCompatibleDC.restype = wintypes.HDC
_gdi32.DeleteDC.argtypes = [wintypes.HDC]
_gdi32.DeleteDC.restype = wintypes.BOOL
_gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
_gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
_gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
_gdi32.SelectObject.restype = wintypes.HGDIOBJ
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_gdi32.DeleteObject.restype = wintypes.BOOL
_gdi32.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
_gdi32.SetStretchBltMode.restype = ctypes.c_int
_gdi32.SetBrushOrgEx.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
_gdi32.SetBrushOrgEx.restype = wintypes.BOOL
_gdi32.BitBlt.argtypes = [
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
]
_gdi32.BitBlt.restype = wintypes.BOOL
_gdi32.StretchBlt.argtypes = [
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
]
_gdi32.StretchBlt.restype = wintypes.BOOL

_gdiplus.GdiplusStartup.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(_GdiplusStartupInput), ctypes.c_void_p]
_gdiplus.GdiplusStartup.restype = ctypes.c_int
_gdiplus.GdipCreateBitmapFromHBITMAP.argtypes = [wintypes.HBITMAP, wintypes.HPALETTE, ctypes.POINTER(ctypes.c_void_p)]
_gdiplus.GdipCreateBitmapFromHBITMAP.restype = ctypes.c_int
_gdiplus.GdipSaveImageToStream.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(_GUID), ctypes.POINTER(_EncoderParameters)]
_gdiplus.GdipSaveImageToStream.restype = ctypes.c_int
_gdiplus.GdipDisposeImage.argtypes = [ctypes.c_void_p]
_gdiplus.GdipDisposeImage.restype = ctypes.c_int

_ole32.CreateStreamOnHGlobal.argtypes = [wintypes.HGLOBAL, wintypes.BOOL, ctypes.POINTER(ctypes.c_void_p)]
_ole32.CreateStreamOnHGlobal.restype = ctypes.c_long
_ole32.GetHGlobalFromStream.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.HGLOBAL)]
_ole32.GetHGlobalFromStream.restype = ctypes.c_long

_kernel32.GlobalSize.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalSize.restype = ctypes.c_size_t
_kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalLock.restype = ctypes.c_void_p
_kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalUnlock.restype = wintypes.BOOL


def _release_com_stream(p_stream: ctypes.c_void_p) -> None:
    """Call IUnknown::Release() (vtable index 2) on a COM IStream pointer."""
    if not p_stream or not p_stream.value:
        return
    try:
        vtable = ctypes.cast(p_stream, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        release_fn = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
        release_fn(p_stream)
    except Exception:
        pass


def get_screen_size() -> tuple[int, int]:
    w = int(_user32.GetSystemMetrics(_SM_CXSCREEN)) or 1920
    h = int(_user32.GetSystemMetrics(_SM_CYSCREEN)) or 1080
    return (w, h)


class RemoteScreenController:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._gdip_token = ctypes.c_void_p(0)
        self._gdip_ready = False
        self._last_frame_ts = 0.0
        self._last_frame_key = (0, 0)
        self._last_frame_bytes = b""

    def _ensure_gdip(self) -> bool:
        if self._gdip_ready:
            return True
        inp = _GdiplusStartupInput(1, None, False, False)
        status = _gdiplus.GdiplusStartup(ctypes.byref(self._gdip_token), ctypes.byref(inp), None)
        if status == 0:
            self._gdip_ready = True
        return self._gdip_ready

    def capture_jpeg(self, target_width: int = 960, quality: int = 60) -> bytes:
        """Capture primary screen with live mouse cursor and return JPEG bytes directly from RAM."""
        tw = max(420, min(1600, int(target_width)))
        q = max(30, min(90, int(quality)))
        now = time.monotonic()
        with self._lock:
            if (now - self._last_frame_ts) < 0.032 and self._last_frame_key == (tw, q) and self._last_frame_bytes:
                return self._last_frame_bytes

            if not self._ensure_gdip():
                return b""

            sw, sh = get_screen_size()
            if tw >= sw:
                dw, dh = sw, sh
            else:
                dw = tw
                dh = max(240, int(round(sh * (tw / float(sw)))))

            hdc_scr = _user32.GetDC(0)
            if not hdc_scr:
                return b""

            hdc_full = None
            hbmp_full = None
            old_full = None
            hdc_dst = None
            hbmp_dst = None
            old_dst = None
            gp_img = ctypes.c_void_p(0)
            p_stream = ctypes.c_void_p(0)

            try:
                # Step 1: Capture full screen into memory DC so we can overlay the real cursor cleanly
                hdc_full = _gdi32.CreateCompatibleDC(hdc_scr)
                hbmp_full = _gdi32.CreateCompatibleBitmap(hdc_scr, sw, sh)
                if not hdc_full or not hbmp_full:
                    return b""
                old_full = _gdi32.SelectObject(hdc_full, hbmp_full)
                if not _gdi32.BitBlt(hdc_full, 0, 0, sw, sh, hdc_scr, 0, 0, _SRCCOPY):
                    return b""

                # Overlay live Windows cursor at exact hotspot
                ci = _CURSORINFO()
                ci.cbSize = ctypes.sizeof(_CURSORINFO)
                if _user32.GetCursorInfo(ctypes.byref(ci)) and (ci.flags & _CURSOR_SHOWING) and ci.hCursor:
                    hx, hy = 0, 0
                    ii = _ICONINFO()
                    if _user32.GetIconInfo(ci.hCursor, ctypes.byref(ii)):
                        hx, hy = int(ii.xHotspot), int(ii.yHotspot)
                        if ii.hbmMask:
                            _gdi32.DeleteObject(ii.hbmMask)
                        if ii.hbmColor:
                            _gdi32.DeleteObject(ii.hbmColor)
                    _user32.DrawIconEx(
                        hdc_full,
                        int(ci.ptScreenPos.x) - hx,
                        int(ci.ptScreenPos.y) - hy,
                        ci.hCursor,
                        0,
                        0,
                        0,
                        None,
                        _DI_NORMAL,
                    )

                # Step 2: Downscale cleanly if target width < screen width
                final_hbmp = hbmp_full
                if dw != sw or dh != sh:
                    hdc_dst = _gdi32.CreateCompatibleDC(hdc_scr)
                    hbmp_dst = _gdi32.CreateCompatibleBitmap(hdc_scr, dw, dh)
                    if hdc_dst and hbmp_dst:
                        old_dst = _gdi32.SelectObject(hdc_dst, hbmp_dst)
                        _gdi32.SetStretchBltMode(hdc_dst, _HALFTONE)
                        _gdi32.SetBrushOrgEx(hdc_dst, 0, 0, None)
                        _gdi32.StretchBlt(hdc_dst, 0, 0, dw, dh, hdc_full, 0, 0, sw, sh, _SRCCOPY)
                        # Deselect before handing HBITMAP to GDI+
                        _gdi32.SelectObject(hdc_dst, old_dst)
                        old_dst = None
                        final_hbmp = hbmp_dst
                else:
                    _gdi32.SelectObject(hdc_full, old_full)
                    old_full = None

                # Step 3: Encode HBITMAP -> JPEG inside in-memory COM IStream
                if _gdiplus.GdipCreateBitmapFromHBITMAP(final_hbmp, None, ctypes.byref(gp_img)) != 0 or not gp_img.value:
                    return b""

                if _ole32.CreateStreamOnHGlobal(None, True, ctypes.byref(p_stream)) != 0 or not p_stream.value:
                    return b""

                q_val = ctypes.c_ulong(q)
                enc_params = _EncoderParameters()
                enc_params.Count = 1
                enc_params.Parameter[0].Guid = _GUID_ENCODER_QUALITY
                enc_params.Parameter[0].NumberOfValues = 1
                enc_params.Parameter[0].Type = 4  # EncoderParameterValueTypeLong
                enc_params.Parameter[0].Value = ctypes.addressof(q_val)

                if _gdiplus.GdipSaveImageToStream(gp_img, p_stream, ctypes.byref(_CLSID_JPEG), ctypes.byref(enc_params)) != 0:
                    return b""

                hglob = wintypes.HGLOBAL(0)
                if _ole32.GetHGlobalFromStream(p_stream, ctypes.byref(hglob)) != 0 or not hglob:
                    return b""
                sz = int(_kernel32.GlobalSize(hglob))
                if sz <= 0:
                    return b""
                ptr = _kernel32.GlobalLock(hglob)
                if not ptr:
                    return b""
                try:
                    jpeg_bytes = ctypes.string_at(ptr, sz)
                finally:
                    _kernel32.GlobalUnlock(hglob)

                self._last_frame_ts = time.monotonic()
                self._last_frame_key = (tw, q)
                self._last_frame_bytes = jpeg_bytes
                return jpeg_bytes
            finally:
                if gp_img.value:
                    _gdiplus.GdipDisposeImage(gp_img)
                if p_stream.value:
                    _release_com_stream(p_stream)
                if old_dst and hdc_dst:
                    _gdi32.SelectObject(hdc_dst, old_dst)
                if hbmp_dst:
                    _gdi32.DeleteObject(hbmp_dst)
                if hdc_dst:
                    _gdi32.DeleteDC(hdc_dst)
                if old_full and hdc_full:
                    _gdi32.SelectObject(hdc_full, old_full)
                if hbmp_full:
                    _gdi32.DeleteObject(hbmp_full)
                if hdc_full:
                    _gdi32.DeleteDC(hdc_full)
                _user32.ReleaseDC(0, hdc_scr)

    def handle_mouse(self, data: dict[str, Any]) -> dict[str, Any]:
        action = str(data.get("action") or "move_abs").lower()
        sw, sh = get_screen_size()

        def _move_to_norm() -> tuple[int, int] | None:
            if "nx" in data and "ny" in data:
                nx = max(0.0, min(1.0, float(data["nx"])))
                ny = max(0.0, min(1.0, float(data["ny"])))
                px = int(round(nx * (sw - 1)))
                py = int(round(ny * (sh - 1)))
                _user32.SetCursorPos(px, py)
                return (px, py)
            return None

        if action == "move_abs":
            pos = _move_to_norm()
            return {"ok": True, "pos": pos, "screen": [sw, sh]}

        if action == "move_rel":
            dx = float(data.get("dx") or 0.0)
            dy = float(data.get("dy") or 0.0)
            pt = _POINT()
            _user32.GetCursorPos(ctypes.byref(pt))
            nx = max(0, min(sw - 1, int(round(pt.x + dx))))
            ny = max(0, min(sh - 1, int(round(pt.y + dy))))
            _user32.SetCursorPos(nx, ny)
            return {"ok": True, "pos": [nx, ny]}

        if action == "click":
            _move_to_norm()
            btn = str(data.get("button") or "left").lower()
            dbl = bool(data.get("double"))
            dn, up = {
                "left": (_MOUSEEVENTF_LEFTDOWN, _MOUSEEVENTF_LEFTUP),
                "right": (_MOUSEEVENTF_RIGHTDOWN, _MOUSEEVENTF_RIGHTUP),
                "middle": (_MOUSEEVENTF_MIDDLEDOWN, _MOUSEEVENTF_MIDDLEUP),
            }.get(btn, (_MOUSEEVENTF_LEFTDOWN, _MOUSEEVENTF_LEFTUP))
            times = 2 if dbl else 1
            for i in range(times):
                _user32.mouse_event(dn, 0, 0, 0, 0)
                time.sleep(0.02)
                _user32.mouse_event(up, 0, 0, 0, 0)
                if i + 1 < times:
                    time.sleep(0.045)
            return {"ok": True, "button": btn, "double": dbl}

        if action == "down":
            _move_to_norm()
            btn = str(data.get("button") or "left").lower()
            flag = _MOUSEEVENTF_RIGHTDOWN if btn == "right" else (_MOUSEEVENTF_MIDDLEDOWN if btn == "middle" else _MOUSEEVENTF_LEFTDOWN)
            _user32.mouse_event(flag, 0, 0, 0, 0)
            return {"ok": True}

        if action == "up":
            _move_to_norm()
            btn = str(data.get("button") or "left").lower()
            flag = _MOUSEEVENTF_RIGHTUP if btn == "right" else (_MOUSEEVENTF_MIDDLEUP if btn == "middle" else _MOUSEEVENTF_LEFTUP)
            _user32.mouse_event(flag, 0, 0, 0, 0)
            return {"ok": True}

        if action == "scroll":
            delta = int(data.get("delta") or 0)
            if delta != 0:
                _user32.mouse_event(_MOUSEEVENTF_WHEEL, 0, 0, ctypes.c_uint32(delta).value, 0)
            return {"ok": True, "delta": delta}

        return {"ok": False, "error": f"Bilinmeyen fare komutu: {action}"}

    def get_info(self) -> dict[str, Any]:
        sw, sh = get_screen_size()
        return {"ok": True, "width": sw, "height": sh}


REMOTE_SCREEN = RemoteScreenController()
