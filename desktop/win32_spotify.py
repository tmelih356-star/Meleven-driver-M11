"""Native Windows Spotify Mini Controller (100% stdlib/Win32, zero external packages):
- Detects live Spotify desktop window via EnumWindows + QueryFullProcessImageNameW
- Parses real-time Artist & Song Title from Spotify's window title
- Controls Play/Pause, Next Track, Previous Track via WM_APPCOMMAND directly to Spotify
- Controls SPOTIFY'S OWN IN-APP VOLUME SLIDER directly via a fast persistent Windows
  UI Automation (RangeValuePattern) worker, with automatic WASAPI Spotify.exe fallback!
- Launches or focuses Spotify with 1 click
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess
import threading
import time
from typing import Any

from win32_audio import get_app_audio_volume, set_app_audio_volume

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
WM_APPCOMMAND = 0x0319
APPCOMMAND_MEDIA_NEXTTRACK = 11 << 16
APPCOMMAND_MEDIA_PREVIOUSTRACK = 12 << 16
APPCOMMAND_MEDIA_PLAY_PAUSE = 14 << 16

VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_PLAY_PAUSE = 0xB3
KEYEVENTF_KEYUP = 0x0002

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = wintypes.INT
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.SendMessageTimeoutW.argtypes = [
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t),
]
user32.SendMessageTimeoutW.restype = ctypes.c_size_t
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]

kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

# Persistent Windows UI Automation bridge that directly controls Spotify's OWN in-app volume slider!
_UIA_PS_SCRIPT = r"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$cachedHwnd = 0
$cachedSlider = $null

function Get-SpotifyVolumeSlider([long]$hwndVal) {
  if ($hwndVal -le 0) { return $null }
  if ($cachedHwnd -eq $hwndVal -and $null -ne $cachedSlider) {
    try {
      $null = $cachedSlider.Current.Name
      return $cachedSlider
    } catch {
      $script:cachedSlider = $null
    }
  }
  try {
    $root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$hwndVal)
    if ($null -eq $root) { return $null }
    $cond = New-Object System.Windows.Automation.PropertyCondition(
      [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
      [System.Windows.Automation.ControlType]::Slider
    )
    $sliders = $root.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
    $fallback = $null
    foreach ($s in $sliders) {
      try {
        $rv = $s.GetCurrentPattern([System.Windows.Automation.RangeValuePattern]::Pattern)
        if ($null -eq $rv) { continue }
        $nm = ($s.Current.Name + '').ToLowerInvariant()
        $maxV = [double]$rv.Current.Maximum
        if ($nm -match 'ses|volume|mute|sessiz') {
          $script:cachedHwnd = $hwndVal
          $script:cachedSlider = $s
          return $s
        }
        if ($maxV -gt 0 -and $maxV -le 100 -and $nm -notmatch 'progress|konum|ilerle|süre|time|seek') {
          $fallback = $s
        }
      } catch {}
    }
    if ($null -ne $fallback) {
      $script:cachedHwnd = $hwndVal
      $script:cachedSlider = $fallback
      return $fallback
    }
  } catch {}
  return $null
}

while ($null -ne ($line = [Console]::In.ReadLine())) {
  $parts = $line.Trim().Split(' ')
  if ($parts.Length -lt 2) { [Console]::Out.WriteLine('MISS'); [Console]::Out.Flush(); continue }
  $cmd = $parts[0]
  $hwndVal = [long]$parts[1]
  $slider = Get-SpotifyVolumeSlider $hwndVal
  if ($null -eq $slider) {
    [Console]::Out.WriteLine('MISS')
    [Console]::Out.Flush()
    continue
  }
  try {
    $rv = $slider.GetCurrentPattern([System.Windows.Automation.RangeValuePattern]::Pattern)
    $minV = [double]$rv.Current.Minimum
    $maxV = [double]$rv.Current.Maximum
    if ($maxV -le $minV) { [Console]::Out.WriteLine('MISS'); [Console]::Out.Flush(); continue }
    if ($cmd -eq 'SET' -and $parts.Length -ge 3) {
      $pct = [Math]::Max(0.0, [Math]::Min(100.0, [double]$parts[2]))
      $target = $minV + (($maxV - $minV) * ($pct / 100.0))
      $rv.SetValue($target)
      [Console]::Out.WriteLine("OK $([int][Math]::Round($pct))")
    } elseif ($cmd -eq 'GET') {
      $cur = [double]$rv.Current.Value
      $pct = (($cur - $minV) / ($maxV - $minV)) * 100.0
      [Console]::Out.WriteLine("OK $([int][Math]::Round($pct))")
    } else {
      [Console]::Out.WriteLine('MISS')
    }
  } catch {
    $cachedSlider = $null
    [Console]::Out.WriteLine('MISS')
  }
  [Console]::Out.Flush()
}
"""


class _SpotifyUiaBridge:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._cached_vol: int | None = None
        self._last_get_ts: float = 0.0
        self._uia_active: bool = False

    def _ensure_proc(self) -> subprocess.Popen[str] | None:
        if self._proc and self._proc.poll() is None:
            return self._proc
        try:
            self._proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", _UIA_PS_SCRIPT],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="ignore",
                creationflags=NO_WINDOW,
            )
            return self._proc
        except Exception:
            self._proc = None
            return None

    def _send(self, cmd: str) -> int | None:
        with self._lock:
            proc = self._ensure_proc()
            if not proc or not proc.stdin or not proc.stdout:
                return None
            try:
                proc.stdin.write(cmd + "\n")
                proc.stdin.flush()
                line = proc.stdout.readline().strip()
                if line.startswith("OK "):
                    val = int(line.split(" ", 1)[1])
                    self._cached_vol = max(0, min(100, val))
                    self._uia_active = True
                    return self._cached_vol
                self._uia_active = False
                return None
            except Exception:
                self.close()
                return None

    def set_volume(self, hwnd: int, pct: int) -> int | None:
        if not hwnd:
            return None
        res = self._send(f"SET {hwnd} {max(0, min(100, int(pct)))}")
        if res is not None:
            self._last_get_ts = time.monotonic()
        return res

    def get_volume(self, hwnd: int) -> int | None:
        if not hwnd:
            return None
        now = time.monotonic()
        if self._cached_vol is not None and (now - self._last_get_ts) < 2.5:
            return self._cached_vol
        self._last_get_ts = now
        return self._send(f"GET {hwnd}")

    def close(self) -> None:
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None


_UIA = _SpotifyUiaBridge()
_LAST_NONZERO_VOL = 60


def _find_spotify_window() -> tuple[int, str]:
    """Find Spotify.exe main window (hwnd, title)."""
    found: list[tuple[int, str]] = []

    def _cb(hwnd: int, _lparam: int) -> bool:
        buf = ctypes.create_unicode_buffer(256)
        length = user32.GetWindowTextW(hwnd, buf, 256)
        if length <= 0:
            return True
        title = buf.value.strip()
        if not title:
            return True

        pid = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return True

        hproc = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
        if not hproc:
            return True
        try:
            size = wintypes.DWORD(512)
            pbuf = ctypes.create_unicode_buffer(512)
            if kernel32.QueryFullProcessImageNameW(hproc, 0, pbuf, ctypes.byref(size)):
                if Path(pbuf.value).name.lower() == "spotify.exe":
                    if user32.IsWindowVisible(hwnd) or " - " in title or title.lower().startswith("spotify"):
                        found.append((int(hwnd), title))
        finally:
            kernel32.CloseHandle(hproc)
        return True

    cb = WNDENUMPROC(_cb)
    user32.EnumWindows(cb, 0)
    if not found:
        return (0, "")
    for hwnd, title in found:
        if " - " in title:
            return (hwnd, title)
    for hwnd, title in found:
        if title.lower().startswith("spotify"):
            return (hwnd, title)
    return found[0]


def get_spotify_state() -> dict[str, Any]:
    hwnd, title = _find_spotify_window()
    vol_info = get_app_audio_volume("spotify.exe")
    uia_vol = _UIA.get_volume(hwnd) if hwnd else None

    effective_vol = uia_vol if uia_vol is not None else vol_info.get("volume", 100)
    effective_muted = (uia_vol == 0) if uia_vol is not None else vol_info.get("muted", False)

    if not hwnd:
        return {
            "running": False,
            "playing": False,
            "artist": "",
            "track": "Spotify Kapalı",
            "rawTitle": "",
            "volume": effective_vol,
            "muted": effective_muted,
            "internalSync": False,
        }

    low = title.lower()
    if low in ("spotify", "spotify free", "spotify premium", "spotify desktop") or " - " not in title:
        return {
            "running": True,
            "playing": False,
            "artist": "Spotify",
            "track": "Duraklatıldı",
            "rawTitle": title,
            "volume": effective_vol,
            "muted": effective_muted,
            "internalSync": uia_vol is not None,
        }

    artist, track = title.split(" - ", 1)
    return {
        "running": True,
        "playing": True,
        "artist": artist.strip(),
        "track": track.strip(),
        "rawTitle": title,
        "volume": effective_vol,
        "muted": effective_muted,
        "internalSync": uia_vol is not None,
    }


def _send_media_vk(vk: int) -> None:
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.02)
    user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)


def control_spotify(action: str) -> dict[str, Any]:
    global _LAST_NONZERO_VOL
    hwnd, _ = _find_spotify_window()
    if action == "open":
        if hwnd:
            user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)
        else:
            try:
                os.startfile("spotify:")  # type: ignore[attr-defined]
            except Exception:
                try:
                    os.startfile("https://open.spotify.com")  # type: ignore[attr-defined]
                except Exception:
                    pass
        time.sleep(0.15)
        return get_spotify_state()

    app_cmds = {
        "play_pause": (APPCOMMAND_MEDIA_PLAY_PAUSE, VK_MEDIA_PLAY_PAUSE),
        "next": (APPCOMMAND_MEDIA_NEXTTRACK, VK_MEDIA_NEXT_TRACK),
        "prev": (APPCOMMAND_MEDIA_PREVIOUSTRACK, VK_MEDIA_PREV_TRACK),
    }
    if action in app_cmds:
        appcmd, vk = app_cmds[action]
        if hwnd:
            res = ctypes.c_size_t(0)
            user32.SendMessageTimeoutW(hwnd, WM_APPCOMMAND, 0, appcmd, 0x0002, 400, ctypes.byref(res))
        else:
            _send_media_vk(vk)
        time.sleep(0.18)
        return get_spotify_state()

    if action == "toggle_mute":
        cur_state = get_spotify_state()
        if cur_state["muted"] or cur_state["volume"] == 0:
            return set_spotify_volume(volume=max(20, _LAST_NONZERO_VOL), muted=False)
        _LAST_NONZERO_VOL = max(20, int(cur_state["volume"]))
        return set_spotify_volume(volume=0, muted=True)

    return get_spotify_state()


def set_spotify_volume(volume: int | None = None, muted: bool | None = None) -> dict[str, Any]:
    global _LAST_NONZERO_VOL
    hwnd, _ = _find_spotify_window()
    target_pct = 0 if muted else (max(0, min(100, int(volume))) if volume is not None else None)
    if target_pct is not None and target_pct > 0:
        _LAST_NONZERO_VOL = target_pct

    # 1. Drive Spotify's OWN in-app volume slider via Windows UI Automation!
    uia_res = _UIA.set_volume(hwnd, target_pct) if (hwnd and target_pct is not None) else None
    if uia_res is not None:
        # Keep Windows mixer at 100% unmuted so Spotify's internal slider is the exact 0-100% level
        set_app_audio_volume("spotify.exe", volume=100, muted=False)
    else:
        # Fallback if Spotify is minimized/web: adjust Spotify.exe WASAPI volume directly
        set_app_audio_volume("spotify.exe", volume=target_pct, muted=muted)

    return get_spotify_state()


def stop_spotify_bridge() -> None:
    _UIA.close()
