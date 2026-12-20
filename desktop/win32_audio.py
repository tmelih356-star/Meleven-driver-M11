"""Native Windows CoreAudio / WASAPI controller via ctypes COM (zero external packages).
Supports:
- Per-device master volume (0-100%) and Mute
- TRUE independent Left / Right channel volume:
  * Uses hardware IAudioEndpointVolume::SetChannelVolumeLevelScalar on wired/DAC devices (Realtek)
  * Automatically falls back to WASAPI IAudioSessionManager2 -> IChannelAudioVolume per-session
    software balance on Bluetooth AVRCP headsets (like QCY H3S) where hardware gangs L+R!
- Live Peak VU meter (IAudioMeterInformation)
- Default audio endpoint switching (IPolicyConfig)
- Global default microphone mute toggle (F7)
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path
import re
import threading
import time
from typing import Any

ole32 = ctypes.WinDLL("ole32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

COINIT_MULTITHREADED = 0x0
CLSCTX_ALL = 23

eRender = 0
eCapture = 1
eConsole = 0
eMultimedia = 1
eCommunications = 2

ENDPOINT_ID_RE = re.compile(r"(\{0\.0\.[01]\.00000000\}\.\{[0-9A-Fa-f\-]+\})")


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_str(cls, text: str) -> "GUID":
        g = cls()
        ole32.CLSIDFromString(text, ctypes.byref(g))
        return g


ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
ole32.CoInitializeEx.restype = ctypes.c_long
ole32.CoCreateInstance.argtypes = [
    ctypes.POINTER(GUID), ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)
]
ole32.CoCreateInstance.restype = ctypes.c_long
ole32.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(GUID)]
ole32.CLSIDFromString.restype = ctypes.c_long
ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
ole32.CoTaskMemFree.restype = None

CLSID_MMDeviceEnumerator = GUID.from_str("{BCDE0395-E52F-467C-8E3D-C4579291692E}")
IID_IMMDeviceEnumerator = GUID.from_str("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
IID_IAudioEndpointVolume = GUID.from_str("{5CDF2C82-841E-4546-9722-0CF74078229A}")
IID_IAudioMeterInformation = GUID.from_str("{C02216F6-8C67-4B5B-9D00-D008E73E0064}")
IID_IAudioSessionManager2 = GUID.from_str("{77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F}")
IID_IAudioSessionControl2 = GUID.from_str("{BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D}")
IID_ISimpleAudioVolume = GUID.from_str("{87CE5498-68D6-44E5-9215-6DA47EF883D8}")
IID_IChannelAudioVolume = GUID.from_str("{1C158861-B533-4B30-B1CF-E853E51C59B8}")

CLSID_PolicyConfigClient = GUID.from_str("{870AF99C-171D-4F9E-AF0D-E63DF40C2BC9}")
IID_IPolicyConfig = GUID.from_str("{F8679F50-850A-41CF-9C72-430F290290C8}")

# Remember software L/R balance overrides & Bluetooth AVRCP ganged endpoints
_SW_BALANCE_LOCK = threading.Lock()
_SW_BALANCE: dict[str, tuple[int, int]] = {}  # endpoint_id_lower -> (left_pct, right_pct)
_GANGED_ENDPOINTS: set[str] = set()


def _com_call(obj_ptr: int, vtable_index: int, restype: Any, argtypes: list[Any], *args: Any) -> Any:
    vtable = ctypes.cast(obj_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn_ptr = vtable[vtable_index]
    proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return proto(fn_ptr)(obj_ptr, *args)


def _com_qi(obj_ptr: int, iid: GUID) -> int:
    out = ctypes.c_void_p(0)
    hr = _com_call(obj_ptr, 0, ctypes.c_long, [ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(iid), ctypes.byref(out))
    return int(out.value or 0) if hr == 0 else 0


def _com_release(obj_ptr: int) -> None:
    if obj_ptr:
        _com_call(obj_ptr, 2, wintypes.ULONG, [])


def _ensure_com() -> None:
    ole32.CoInitializeEx(None, COINIT_MULTITHREADED)


def extract_endpoint_id(instance_id: str) -> str | None:
    if not instance_id:
        return None
    m = ENDPOINT_ID_RE.search(instance_id)
    return m.group(1) if m else None


def _get_enumerator() -> int:
    _ensure_com()
    enum_ptr = ctypes.c_void_p(0)
    hr = ole32.CoCreateInstance(
        ctypes.byref(CLSID_MMDeviceEnumerator), None, CLSCTX_ALL,
        ctypes.byref(IID_IMMDeviceEnumerator), ctypes.byref(enum_ptr),
    )
    return int(enum_ptr.value or 0) if hr == 0 else 0


def _get_device_by_id(enum_ptr: int, endpoint_id: str) -> int:
    dev_ptr = ctypes.c_void_p(0)
    hr = _com_call(enum_ptr, 5, ctypes.c_long, [wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p)], endpoint_id, ctypes.byref(dev_ptr))
    return int(dev_ptr.value or 0) if hr == 0 else 0


def _get_default_device(enum_ptr: int, data_flow: int, role: int = eConsole) -> int:
    dev_ptr = ctypes.c_void_p(0)
    hr = _com_call(enum_ptr, 4, ctypes.c_long, [ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)], data_flow, role, ctypes.byref(dev_ptr))
    return int(dev_ptr.value or 0) if hr == 0 else 0


def _get_device_id(dev_ptr: int) -> str:
    id_ptr = ctypes.c_void_p(0)
    hr = _com_call(dev_ptr, 5, ctypes.c_long, [ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(id_ptr))
    if hr != 0 or not id_ptr.value:
        return ""
    try:
        return ctypes.wstring_at(id_ptr.value)
    finally:
        ole32.CoTaskMemFree(id_ptr)


def _activate(dev_ptr: int, iid: GUID) -> int:
    iface = ctypes.c_void_p(0)
    hr = _com_call(
        dev_ptr, 3, ctypes.c_long,
        [ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)],
        ctypes.byref(iid), CLSCTX_ALL, None, ctypes.byref(iface),
    )
    return int(iface.value or 0) if hr == 0 else 0


def _apply_session_channel_balance(dev_ptr: int, left_ratio: float, right_ratio: float) -> int:
    """Apply independent Left/Right software channel gain (0.0..1.0) to ALL active WASAPI sessions."""
    applied = 0
    mgr_ptr = _activate(dev_ptr, IID_IAudioSessionManager2)
    if not mgr_ptr:
        return 0
    try:
        # IAudioSessionManager2::GetSessionEnumerator = vtable index 5
        enum_ptr = ctypes.c_void_p(0)
        if _com_call(mgr_ptr, 5, ctypes.c_long, [ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(enum_ptr)) != 0 or not enum_ptr.value:
            return 0
        try:
            # IAudioSessionEnumerator: 3=GetCount, 4=GetSession
            count = ctypes.c_int(0)
            if _com_call(enum_ptr.value, 3, ctypes.c_long, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(count)) != 0:
                return 0
            for i in range(count.value):
                sess_ptr = ctypes.c_void_p(0)
                if _com_call(enum_ptr.value, 4, ctypes.c_long, [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)], i, ctypes.byref(sess_ptr)) != 0 or not sess_ptr.value:
                    continue
                try:
                    ch_vol = _com_qi(sess_ptr.value, IID_IChannelAudioVolume)
                    if not ch_vol:
                        continue
                    try:
                        # IChannelAudioVolume: 3=GetChannelCount, 4=SetChannelVolume, 5=GetChannelVolume, 6=SetAllVolumes
                        ch_cnt = wintypes.UINT(0)
                        if _com_call(ch_vol, 3, ctypes.c_long, [ctypes.POINTER(wintypes.UINT)], ctypes.byref(ch_cnt)) == 0 and ch_cnt.value >= 2:
                            vols = (ctypes.c_float * ch_cnt.value)()
                            vols[0] = max(0.0, min(1.0, left_ratio))
                            vols[1] = max(0.0, min(1.0, right_ratio))
                            for c in range(2, ch_cnt.value):
                                vols[c] = max(vols[0], vols[1])
                            if _com_call(ch_vol, 6, ctypes.c_long, [wintypes.UINT, ctypes.POINTER(ctypes.c_float), ctypes.c_void_p], ch_cnt.value, vols, None) == 0:
                                applied += 1
                    finally:
                        _com_release(ch_vol)
                finally:
                    _com_release(int(sess_ptr.value))
        finally:
            _com_release(int(enum_ptr.value))
    finally:
        _com_release(mgr_ptr)
    return applied


def sync_saved_software_balances() -> None:
    """Keep newly opened apps/games synced to saved Bluetooth L/R balance."""
    with _SW_BALANCE_LOCK:
        items = list(_SW_BALANCE.items())
    if not items:
        return
    enum_ptr = _get_enumerator()
    if not enum_ptr:
        return
    try:
        for ep_id, (lv, rv) in items:
            dev_ptr = _get_device_by_id(enum_ptr, ep_id)
            if not dev_ptr:
                continue
            try:
                peak = max(lv, rv, 1)
                _apply_session_channel_balance(dev_ptr, lv / peak, rv / peak)
            finally:
                _com_release(dev_ptr)
    finally:
        _com_release(enum_ptr)


def _read_endpoint_state(enum_ptr: int, dev_ptr: int, endpoint_id: str) -> dict[str, Any]:
    is_capture = "{0.0.1." in endpoint_id
    flow = eCapture if is_capture else eRender

    def_dev = _get_default_device(enum_ptr, flow, eConsole)
    is_default = False
    if def_dev:
        try:
            is_default = _get_device_id(def_dev).lower() == endpoint_id.lower()
        finally:
            _com_release(def_dev)

    volume_pct = 50
    muted = False
    left_pct = 50
    right_pct = 50
    channels = 2
    peak_pct = 0

    vol_ptr = _activate(dev_ptr, IID_IAudioEndpointVolume)
    if vol_ptr:
        try:
            ch_count = wintypes.UINT(0)
            if _com_call(vol_ptr, 5, ctypes.c_long, [ctypes.POINTER(wintypes.UINT)], ctypes.byref(ch_count)) == 0:
                channels = max(1, int(ch_count.value))

            master = ctypes.c_float(0.0)
            if _com_call(vol_ptr, 9, ctypes.c_long, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(master)) == 0:
                volume_pct = max(0, min(100, round(master.value * 100)))

            is_muted = wintypes.BOOL(0)
            if _com_call(vol_ptr, 15, ctypes.c_long, [ctypes.POINTER(wintypes.BOOL)], ctypes.byref(is_muted)) == 0:
                muted = bool(is_muted.value)

            if channels >= 2:
                lv = ctypes.c_float(0.0)
                rv = ctypes.c_float(0.0)
                if _com_call(vol_ptr, 13, ctypes.c_long, [wintypes.UINT, ctypes.POINTER(ctypes.c_float)], 0, ctypes.byref(lv)) == 0:
                    left_pct = max(0, min(100, round(lv.value * 100)))
                if _com_call(vol_ptr, 13, ctypes.c_long, [wintypes.UINT, ctypes.POINTER(ctypes.c_float)], 1, ctypes.byref(rv)) == 0:
                    right_pct = max(0, min(100, round(rv.value * 100)))
            else:
                left_pct = right_pct = volume_pct
        finally:
            _com_release(vol_ptr)

    # Reflect active software L/R balance if set (Bluetooth AVRCP headsets)
    with _SW_BALANCE_LOCK:
        sw = _SW_BALANCE.get(endpoint_id.lower())
    if sw is not None and channels >= 2:
        left_pct, right_pct = sw

    meter_ptr = _activate(dev_ptr, IID_IAudioMeterInformation)
    if meter_ptr:
        try:
            peak = ctypes.c_float(0.0)
            if _com_call(meter_ptr, 3, ctypes.c_long, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(peak)) == 0:
                peak_pct = max(0, min(100, round(peak.value * 100)))
        finally:
            _com_release(meter_ptr)

    return {
        "endpointId": endpoint_id,
        "isCapture": is_capture,
        "isDefault": is_default,
        "volume": volume_pct,
        "muted": muted,
        "channels": channels,
        "leftVolume": left_pct,
        "rightVolume": right_pct,
        "peak": peak_pct,
        "softwareBalanceActive": sw is not None,
    }


def get_audio_device_state(instance_or_endpoint_id: str) -> dict[str, Any]:
    endpoint_id = extract_endpoint_id(instance_or_endpoint_id)
    enum_ptr = _get_enumerator()
    if not enum_ptr:
        return {"error": "CoreAudio enumerator unavailable"}
    try:
        dev_ptr = _get_device_by_id(enum_ptr, endpoint_id) if endpoint_id else _get_default_device(enum_ptr, eRender)
        if not dev_ptr:
            return {"error": "Audio endpoint not found", "endpointId": endpoint_id or ""}
        try:
            real_id = endpoint_id or _get_device_id(dev_ptr)
            return _read_endpoint_state(enum_ptr, dev_ptr, real_id)
        finally:
            _com_release(dev_ptr)
    finally:
        _com_release(enum_ptr)


def set_audio_device_state(instance_or_endpoint_id: str, patch: dict[str, Any]) -> dict[str, Any]:
    endpoint_id = extract_endpoint_id(instance_or_endpoint_id)
    enum_ptr = _get_enumerator()
    if not enum_ptr:
        return {"error": "CoreAudio enumerator unavailable"}

    try:
        dev_ptr = _get_device_by_id(enum_ptr, endpoint_id) if endpoint_id else _get_default_device(enum_ptr, eRender)
        if not dev_ptr:
            return {"error": "Audio endpoint not found"}
        try:
            real_id = endpoint_id or _get_device_id(dev_ptr)
            key = real_id.lower()
            cur = _read_endpoint_state(enum_ptr, dev_ptr, real_id)

            vol_ptr = _activate(dev_ptr, IID_IAudioEndpointVolume)
            if vol_ptr:
                try:
                    # 1. Master volume change -> resets L/R software skew proportionally or equal
                    if "volume" in patch and "leftVolume" not in patch and "rightVolume" not in patch:
                        val = max(0.0, min(1.0, float(patch["volume"]) / 100.0))
                        _com_call(vol_ptr, 7, ctypes.c_long, [ctypes.c_float, ctypes.c_void_p], val, None)
                        with _SW_BALANCE_LOCK:
                            if key in _SW_BALANCE:
                                old_l, old_r = _SW_BALANCE[key]
                                old_max = max(old_l, old_r, 1)
                                new_v = round(val * 100)
                                nl = round(new_v * (old_l / old_max))
                                nr = round(new_v * (old_r / old_max))
                                _SW_BALANCE[key] = (nl, nr)
                                _apply_session_channel_balance(dev_ptr, old_l / old_max, old_r / old_max)

                    # 2. Mute toggle
                    if "muted" in patch:
                        _com_call(vol_ptr, 14, ctypes.c_long, [wintypes.BOOL, ctypes.c_void_p], int(bool(patch["muted"])), None)

                    # 3. Independent Left / Right Channel Control!
                    if "leftVolume" in patch or "rightVolume" in patch:
                        target_l = max(0, min(100, int(patch.get("leftVolume", cur["leftVolume"]))))
                        target_r = max(0, min(100, int(patch.get("rightVolume", cur["rightVolume"]))))

                        if target_l == target_r:
                            # Equalized -> clear any software balance and set both cleanly
                            with _SW_BALANCE_LOCK:
                                _SW_BALANCE.pop(key, None)
                            _apply_session_channel_balance(dev_ptr, 1.0, 1.0)
                            val = target_l / 100.0
                            _com_call(vol_ptr, 11, ctypes.c_long, [wintypes.UINT, ctypes.c_float, ctypes.c_void_p], 0, val, None)
                            _com_call(vol_ptr, 11, ctypes.c_long, [wintypes.UINT, ctypes.c_float, ctypes.c_void_p], 1, val, None)
                        else:
                            with _SW_BALANCE_LOCK:
                                known_ganged = key in _GANGED_ENDPOINTS

                            if known_ganged:
                                # Already known Bluetooth AVRCP ganged endpoint -> instant software L/R balance!
                                master_max = max(target_l, target_r)
                                _com_call(vol_ptr, 7, ctypes.c_long, [ctypes.c_float, ctypes.c_void_p], master_max / 100.0, None)
                                peak = max(master_max, 1)
                                _apply_session_channel_balance(dev_ptr, target_l / peak, target_r / peak)
                                with _SW_BALANCE_LOCK:
                                    _SW_BALANCE[key] = (target_l, target_r)
                            else:
                                # Try hardware per-channel first
                                _com_call(vol_ptr, 11, ctypes.c_long, [wintypes.UINT, ctypes.c_float, ctypes.c_void_p], 0, target_l / 100.0, None)
                                _com_call(vol_ptr, 11, ctypes.c_long, [wintypes.UINT, ctypes.c_float, ctypes.c_void_p], 1, target_r / 100.0, None)
                                time.sleep(0.05)  # Allow Bluetooth AVRCP echo to settle if ganged

                                lv_chk = ctypes.c_float(0.0)
                                rv_chk = ctypes.c_float(0.0)
                                _com_call(vol_ptr, 13, ctypes.c_long, [wintypes.UINT, ctypes.POINTER(ctypes.c_float)], 0, ctypes.byref(lv_chk))
                                _com_call(vol_ptr, 13, ctypes.c_long, [wintypes.UINT, ctypes.POINTER(ctypes.c_float)], 1, ctypes.byref(rv_chk))
                                hw_l = round(lv_chk.value * 100)
                                hw_r = round(rv_chk.value * 100)

                                if abs(hw_l - target_l) > 3 or abs(hw_r - target_r) > 3:
                                    master_max = max(target_l, target_r)
                                    _com_call(vol_ptr, 7, ctypes.c_long, [ctypes.c_float, ctypes.c_void_p], master_max / 100.0, None)
                                    peak = max(master_max, 1)
                                    _apply_session_channel_balance(dev_ptr, target_l / peak, target_r / peak)
                                    with _SW_BALANCE_LOCK:
                                        _GANGED_ENDPOINTS.add(key)
                                        _SW_BALANCE[key] = (target_l, target_r)
                                else:
                                    with _SW_BALANCE_LOCK:
                                        _SW_BALANCE.pop(key, None)
                                    _apply_session_channel_balance(dev_ptr, 1.0, 1.0)
                finally:
                    _com_release(vol_ptr)

            return _read_endpoint_state(enum_ptr, dev_ptr, real_id)
        finally:
            _com_release(dev_ptr)
    finally:
        _com_release(enum_ptr)


def set_default_audio_endpoint(instance_or_endpoint_id: str) -> bool:
    endpoint_id = extract_endpoint_id(instance_or_endpoint_id)
    if not endpoint_id:
        return False
    _ensure_com()
    cfg_ptr = ctypes.c_void_p(0)
    hr = ole32.CoCreateInstance(
        ctypes.byref(CLSID_PolicyConfigClient), None, CLSCTX_ALL,
        ctypes.byref(IID_IPolicyConfig), ctypes.byref(cfg_ptr),
    )
    if hr != 0 or not cfg_ptr.value:
        return False
    try:
        ok = True
        for role in (eConsole, eMultimedia, eCommunications):
            if _com_call(cfg_ptr.value, 13, ctypes.c_long, [wintypes.LPCWSTR, ctypes.c_int], endpoint_id, role) != 0:
                ok = False
        return ok
    finally:
        _com_release(int(cfg_ptr.value))


def toggle_default_mic_mute() -> dict[str, Any]:
    enum_ptr = _get_enumerator()
    if not enum_ptr:
        return {"ok": False, "muted": False}
    try:
        dev_ptr = _get_default_device(enum_ptr, eCapture, eCommunications) or _get_default_device(enum_ptr, eCapture, eConsole)
        if not dev_ptr:
            return {"ok": False, "muted": False}
        try:
            vol_ptr = _activate(dev_ptr, IID_IAudioEndpointVolume)
            if not vol_ptr:
                return {"ok": False, "muted": False}
            try:
                cur = wintypes.BOOL(0)
                _com_call(vol_ptr, 15, ctypes.c_long, [ctypes.POINTER(wintypes.BOOL)], ctypes.byref(cur))
                new_state = not bool(cur.value)
                _com_call(vol_ptr, 14, ctypes.c_long, [wintypes.BOOL, ctypes.c_void_p], int(new_state), None)
                return {"ok": True, "muted": new_state}
            finally:
                _com_release(vol_ptr)
        finally:
            _com_release(dev_ptr)
    finally:
        _com_release(enum_ptr)


def get_default_mic_muted() -> bool:
    enum_ptr = _get_enumerator()
    if not enum_ptr:
        return False
    try:
        dev_ptr = _get_default_device(enum_ptr, eCapture, eCommunications) or _get_default_device(enum_ptr, eCapture, eConsole)
        if not dev_ptr:
            return False
        try:
            vol_ptr = _activate(dev_ptr, IID_IAudioEndpointVolume)
            if not vol_ptr:
                return False
            try:
                cur = wintypes.BOOL(0)
                _com_call(vol_ptr, 15, ctypes.c_long, [ctypes.POINTER(wintypes.BOOL)], ctypes.byref(cur))
                return bool(cur.value)
            finally:
                _com_release(vol_ptr)
        finally:
            _com_release(dev_ptr)
    finally:
        _com_release(enum_ptr)


def _pid_to_exe_lower(pid: int) -> str:
    if not pid:
        return ""
    hp = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not hp:
        return ""
    try:
        sz = wintypes.DWORD(512)
        buf = ctypes.create_unicode_buffer(512)
        if kernel32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(sz)):
            return Path(buf.value).name.lower()
    finally:
        kernel32.CloseHandle(hp)
    return ""


def _visit_app_sessions(exe_lower: str, set_vol: float | None = None, set_mute: bool | None = None) -> dict[str, Any]:
    """Read or update WASAPI ISimpleAudioVolume for all audio sessions belonging to exe_lower (e.g. 'spotify.exe')."""
    enum_ptr = _get_enumerator()
    if not enum_ptr:
        return {"found": False, "volume": 100, "muted": False}
    found = False
    vol_pct = 100
    is_muted = False
    try:
        dev_ptr = _get_default_device(enum_ptr, eRender, eMultimedia) or _get_default_device(enum_ptr, eRender, eConsole)
        if not dev_ptr:
            return {"found": False, "volume": 100, "muted": False}
        try:
            mgr_ptr = _activate(dev_ptr, IID_IAudioSessionManager2)
            if not mgr_ptr:
                return {"found": False, "volume": 100, "muted": False}
            try:
                senum = ctypes.c_void_p(0)
                if _com_call(mgr_ptr, 5, ctypes.c_long, [ctypes.POINTER(ctypes.c_void_p)], ctypes.byref(senum)) != 0 or not senum.value:
                    return {"found": False, "volume": 100, "muted": False}
                try:
                    cnt = ctypes.c_int(0)
                    _com_call(senum.value, 3, ctypes.c_long, [ctypes.POINTER(ctypes.c_int)], ctypes.byref(cnt))
                    for i in range(cnt.value):
                        sc = ctypes.c_void_p(0)
                        if _com_call(senum.value, 4, ctypes.c_long, [ctypes.c_int, ctypes.POINTER(ctypes.c_void_p)], i, ctypes.byref(sc)) != 0 or not sc.value:
                            continue
                        try:
                            sc2 = _com_qi(sc.value, IID_IAudioSessionControl2)
                            if not sc2:
                                continue
                            try:
                                pid = wintypes.DWORD(0)
                                # IAudioSessionControl2::GetProcessId = vtable index 14
                                _com_call(sc2, 14, ctypes.c_long, [ctypes.POINTER(wintypes.DWORD)], ctypes.byref(pid))
                                if _pid_to_exe_lower(pid.value) != exe_lower:
                                    continue
                                sav = _com_qi(sc.value, IID_ISimpleAudioVolume)
                                if not sav:
                                    continue
                                try:
                                    found = True
                                    if set_vol is not None:
                                        _com_call(sav, 3, ctypes.c_long, [ctypes.c_float, ctypes.c_void_p], max(0.0, min(1.0, set_vol)), None)
                                    if set_mute is not None:
                                        _com_call(sav, 5, ctypes.c_long, [wintypes.BOOL, ctypes.c_void_p], int(bool(set_mute)), None)
                                    v = ctypes.c_float(1.0)
                                    m = wintypes.BOOL(0)
                                    _com_call(sav, 4, ctypes.c_long, [ctypes.POINTER(ctypes.c_float)], ctypes.byref(v))
                                    _com_call(sav, 6, ctypes.c_long, [ctypes.POINTER(wintypes.BOOL)], ctypes.byref(m))
                                    vol_pct = max(0, min(100, round(v.value * 100)))
                                    is_muted = bool(m.value)
                                finally:
                                    _com_release(sav)
                            finally:
                                _com_release(sc2)
                        finally:
                            _com_release(sc.value)
                finally:
                    _com_release(senum.value)
            finally:
                _com_release(mgr_ptr)
        finally:
            _com_release(dev_ptr)
    finally:
        _com_release(enum_ptr)
    return {"found": found, "volume": vol_pct, "muted": is_muted}


def get_app_audio_volume(exe_name: str) -> dict[str, Any]:
    return _visit_app_sessions(exe_name.lower())


def set_app_audio_volume(exe_name: str, volume: int | None = None, muted: bool | None = None) -> dict[str, Any]:
    sv = (max(0, min(100, int(volume))) / 100.0) if volume is not None else None
    return _visit_app_sessions(exe_name.lower(), set_vol=sv, set_mute=muted)
