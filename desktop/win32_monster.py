"""Monster Notebook (Abra A5 V20.4) Full 6-Module Control Center for Meleven driver (M11):
1. Genel Ayarlar (Win Key Lock, Touchpad, Mic, Screen Off, dGPU live status)
2. Performans & Fan Modları (Ofis / Oyun / Turbo, Active/Passive Fan Cooling, CPU Max %,
   Turbo Boost, + Direct TongFang EC Fan Boost / RPM / Mode when running as Admin via UAC)
3. Aydınlatma Ayarları (Blic T60 RGB jump + Monster Built-in Keyboard Backlight EC control)
4. Pil (Real WMI Battery Voltage, Full Capacity Wh, Power Saver & Battery Protection modes)
5. Görüntü Ayarları (REAL 60Hz <-> 144Hz Refresh Rate via ChangeDisplaySettingsExW,
   REAL Gamma Display Color Profiles via SetDeviceGammaRamp: Standart/Canlı/Sinema/Düşük Mavi,
   WMI Brightness, Screen Off)
6. Cihaz Bilgileri (CPU, RTX 4050 live temp/clock/VRAM, BIOS, Disks, Core Drivers)
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Any
import winreg

from win32_system import (
    get_battery_info,
    get_brightness,
    get_cpu_percent,
    get_memory_info,
    get_power_plans,
    set_brightness,
    set_power_plan,
)

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

MONSTER_CC_DIR = Path(r"C:\Program Files\OEM\Control Center")
MONSTER_CC_EXE = MONSTER_CC_DIR / "GamingCenter" / "ControlCenterU.exe"
MONSTER_MAIN_OPT = MONSTER_CC_DIR / "UniwillService" / "MyControlCenter" / "UserPofiles" / "MainOption.json"

OP_MODE_LABELS = {
    0: "Ofis Modu (Sessiz)",
    1: "Oyun Modu (Gaming)",
    2: "Turbo Modu (Maks. Performans)",
    3: "Özel Profil (Custom)",
}

# Win32 Display structures (EnumDisplaySettingsW / ChangeDisplaySettingsExW)
ENUM_CURRENT_SETTINGS = -1
DM_DISPLAYFREQUENCY = 0x00400000
CDS_UPDATEREGISTRY = 0x00000001
DISP_CHANGE_SUCCESSFUL = 0
HWND_BROADCAST = 0xFFFF
WM_SYSCOMMAND = 0x0112
SC_MONITORPOWER = 0xF170


class DEVMODEW(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32), ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD), ("dmFields", wintypes.DWORD),
        ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG), ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD), ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short), ("dmCollate", ctypes.c_short),
        ("dmFormName", wintypes.WCHAR * 32), ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD), ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD), ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD), ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD), ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD),
    ]


user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(DEVMODEW)]
user32.EnumDisplaySettingsW.restype = wintypes.BOOL
user32.ChangeDisplaySettingsExW.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(DEVMODEW), wintypes.HWND, wintypes.DWORD, ctypes.c_void_p]
user32.ChangeDisplaySettingsExW.restype = wintypes.LONG
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
gdi32.SetDeviceGammaRamp.argtypes = [wintypes.HDC, ctypes.c_void_p]
gdi32.SetDeviceGammaRamp.restype = wintypes.BOOL

_cached_gpu: dict[str, Any] = {}
_cached_gpu_ts: float = 0.0
_cached_hw: dict[str, Any] | None = None
_cached_bat_ext: dict[str, Any] = {}
_cached_bat_ext_ts: float = 0.0

_current_display_profile: str = "standard"
_current_fan_mode: str = "auto"   # auto | quiet | gaming | turbo
_current_cpu_max_pct: int = 100
_current_battery_mode: str = "balanced"  # performance | balanced | healthy
_current_laptop_kbd: dict[str, Any] = {
    "power": True,
    "color": "#00e664",
    "brightness": 4,   # 0..4
    "mode": "static",  # static | breathe | rainbow | off
}


def is_running_as_admin() -> bool:
    try:
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def _read_reg_str(hive: int, subkey: str, value_name: str) -> str:
    try:
        with winreg.OpenKey(hive, subkey) as k:
            return str(winreg.QueryValueEx(k, value_name)[0]).strip()
    except Exception:
        return ""


def get_pc_hardware_identity() -> dict[str, Any]:
    global _cached_hw
    if _cached_hw is not None:
        return dict(_cached_hw)

    mfg = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS", "SystemManufacturer") or "Monster"
    model = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS", "SystemProductName") or "PC"
    bios_ver = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS", "BIOSVersion") or "-"
    bios_date = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS", "BIOSReleaseDate") or "-"
    cpu_name = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString") or "İşlemci"
    cpu_mhz = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "~MHz")
    os_name = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "ProductName") or "Windows"
    os_build = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber")
    display_ver = _read_reg_str(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "DisplayVersion")

    if os_build.isdigit() and int(os_build) >= 22000 and "10" in os_name:
        os_name = os_name.replace("10", "11")

    _cached_hw = {
        "manufacturer": mfg,
        "model": model,
        "fullName": f"{mfg} {model}".strip(),
        "biosVersion": bios_ver,
        "biosDate": bios_date,
        "cpuName": " ".join(cpu_name.split()),
        "cpuBaseMhz": int(cpu_mhz) if cpu_mhz.isdigit() else 0,
        "cpuCores": os.cpu_count() or 0,
        "osDisplay": f"{os_name} {display_ver} (Build {os_build})".strip(),
    }
    return dict(_cached_hw)


def get_disk_summary() -> list[dict[str, Any]]:
    disks: list[dict[str, Any]] = []
    for letter in ("C", "D", "E"):
        root = f"{letter}:\\"
        if os.path.exists(root):
            try:
                u = shutil.disk_usage(root)
                total_gb = round(u.total / (1024 ** 3), 1)
                used_gb = round(u.used / (1024 ** 3), 1)
                free_gb = round(u.free / (1024 ** 3), 1)
                pct = round((u.used / u.total) * 100) if u.total else 0
                disks.append({"drive": f"{letter}:", "totalGb": total_gb, "usedGb": used_gb, "freeGb": free_gb, "usedPct": pct})
            except Exception:
                pass
    return disks


def get_nvidia_gpu_telemetry(force: bool = False) -> dict[str, Any]:
    global _cached_gpu, _cached_gpu_ts
    now = time.monotonic()
    # Keep 30s TTL so nvidia-smi NEVER keeps the discrete RTX GPU awake & spinning fans!
    if not force and _cached_gpu and (now - _cached_gpu_ts) < 30.0:
        return dict(_cached_gpu)

    info: dict[str, Any] = {
        "available": False, "name": "NVIDIA GPU Algılanamadı", "tempC": 0,
        "utilPct": 0, "memUsedMb": 0, "memTotalMb": 0, "clockMhz": 0, "driverVersion": "-",
    }
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total,clocks.gr,driver_version",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=2.5,
        ).decode("utf-8", errors="ignore").strip()
        if out:
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            if len(parts) >= 7:
                info = {
                    "available": True,
                    "name": parts[0],
                    "tempC": int(float(parts[1])) if parts[1].replace(".", "").isdigit() else 0,
                    "utilPct": int(float(parts[2])) if parts[2].replace(".", "").isdigit() else 0,
                    "memUsedMb": int(float(parts[3])) if parts[3].replace(".", "").isdigit() else 0,
                    "memTotalMb": int(float(parts[4])) if parts[4].replace(".", "").isdigit() else 0,
                    "clockMhz": int(float(parts[5])) if parts[5].replace(".", "").isdigit() else 0,
                    "driverVersion": parts[6],
                }
    except Exception:
        pass

    _cached_gpu = info
    _cached_gpu_ts = now
    return dict(info)


def get_battery_extended(force: bool = False) -> dict[str, Any]:
    """Read real WMI BatteryFullChargedCapacity + BatteryStatus (Voltage, Wh, Charge/Discharge)."""
    global _cached_bat_ext, _cached_bat_ext_ts
    now = time.monotonic()
    if not force and _cached_bat_ext and (now - _cached_bat_ext_ts) < 45.0:
        return dict(_cached_bat_ext)

    ext: dict[str, Any] = {"fullWh": None, "remainingWh": None, "voltageV": None, "rateW": 0.0, "mode": _current_battery_mode}
    ps = (
        "$f = Get-CimInstance -Namespace root/WMI -ClassName BatteryFullChargedCapacity -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "$s = Get-CimInstance -Namespace root/WMI -ClassName BatteryStatus -ErrorAction SilentlyContinue | Select-Object -First 1; "
        "$fc = if ($f) { $f.FullChargedCapacity } else { 0 }; "
        "$rc = if ($s) { $s.RemainingCapacity } else { 0 }; "
        "$v  = if ($s) { $s.Voltage } else { 0 }; "
        "$dr = if ($s) { $s.DischargeRate } else { 0 }; "
        "$cr = if ($s) { $s.ChargeRate } else { 0 }; "
        "Write-Output \"$fc,$rc,$v,$dr,$cr\""
    )
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps],
            stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=3.5,
        ).decode("utf-8", errors="ignore").strip()
        parts = [int(x) if x.strip().isdigit() else 0 for x in out.split(",")]
        if len(parts) >= 5 and parts[0] > 0:
            ext["fullWh"] = round(parts[0] / 1000.0, 1)
            ext["remainingWh"] = round(parts[1] / 1000.0, 1)
            ext["voltageV"] = round(parts[2] / 1000.0, 2) if parts[2] > 0 else None
            rate_mw = parts[4] if parts[4] > 0 else parts[3]
            ext["rateW"] = round(rate_mw / 1000.0, 1)
    except Exception:
        pass

    _cached_bat_ext = ext
    _cached_bat_ext_ts = now
    return dict(ext)


# --- 5. DISPLAY SETTINGS (REAL 60Hz/144Hz + GAMMA COLOR PROFILES + SCREEN OFF) ---
def get_display_info(include_brightness: bool = True) -> dict[str, Any]:
    dm = DEVMODEW(dmSize=ctypes.sizeof(DEVMODEW))
    cur_w, cur_h, cur_hz = 1920, 1080, 60
    if user32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):
        cur_w = int(dm.dmPelsWidth)
        cur_h = int(dm.dmPelsHeight)
        cur_hz = int(dm.dmDisplayFrequency)

    rates: set[int] = set()
    idx = 0
    while user32.EnumDisplaySettingsW(None, idx, ctypes.byref(dm)):
        idx += 1
        if int(dm.dmPelsWidth) == cur_w and int(dm.dmPelsHeight) == cur_h and int(dm.dmBitsPerPel) == 32:
            rates.add(int(dm.dmDisplayFrequency))

    br = _mirror_bg_brightness if _mirror_bg_brightness is not None else (get_brightness() if include_brightness else 85)
    return {
        "width": cur_w,
        "height": cur_h,
        "refreshHz": cur_hz,
        "supportedHz": sorted(rates) if rates else [cur_hz],
        "colorProfile": _current_display_profile,
        "brightness": br,
    }


def set_display_refresh_rate(hz: int) -> dict[str, Any]:
    dm = DEVMODEW(dmSize=ctypes.sizeof(DEVMODEW))
    if not user32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS, ctypes.byref(dm)):
        return {"ok": False, "message": "Ekran modu okunamadı.", "display": get_display_info()}
    dm.dmDisplayFrequency = int(hz)
    dm.dmFields = DM_DISPLAYFREQUENCY
    res = user32.ChangeDisplaySettingsExW(None, ctypes.byref(dm), None, CDS_UPDATEREGISTRY, None)
    ok = res == DISP_CHANGE_SUCCESSFUL
    return {
        "ok": ok,
        "message": f"Ekran yenileme hızı {hz} Hz yapıldı!" if ok else f"{hz} Hz desteklenmedi (Kod: {res}).",
        "display": get_display_info(),
    }


def set_display_color_profile(profile: str) -> dict[str, Any]:
    """Apply real-time screen color profile via Win32 SetDeviceGammaRamp (0 admin required!)."""
    global _current_display_profile
    profiles: dict[str, tuple[float, float, float, float]] = {
        # (r_mul, g_mul, b_mul, gamma_exp)
        "standard": (1.00, 1.00, 1.00, 1.00),
        "vibrant":  (1.04, 1.03, 1.05, 0.90),
        "cinema":   (1.02, 0.98, 0.92, 0.94),
        "photo":    (1.00, 1.00, 0.99, 0.97),
        "lowblue":  (1.00, 0.87, 0.66, 1.02),
        "fps":      (1.05, 1.05, 1.05, 0.84),
    }
    r_m, g_m, b_m, g_exp = profiles.get(profile, (1.0, 1.0, 1.0, 1.0))
    ramp = (wintypes.WORD * (256 * 3))()
    for i in range(256):
        norm = i / 255.0
        curved = pow(norm, g_exp) if norm > 0 else 0.0
        ramp[i] = min(65535, max(0, int(curved * r_m * 65535)))
        ramp[256 + i] = min(65535, max(0, int(curved * g_m * 65535)))
        ramp[512 + i] = min(65535, max(0, int(curved * b_m * 65535)))

    hdc = user32.GetDC(None)
    ok = False
    if hdc:
        try:
            ok = bool(gdi32.SetDeviceGammaRamp(hdc, ctypes.byref(ramp)))
        finally:
            user32.ReleaseDC(None, hdc)
    if ok:
        _current_display_profile = profile
    labels = {
        "standard": "Standart", "vibrant": "Canlı Mod", "cinema": "Sinema Modu",
        "photo": "Fotoğraf Modu", "lowblue": "Düşük Mavi Işık", "fps": "Oyun / FPS Parlak",
    }
    return {"ok": ok, "profile": _current_display_profile, "message": f"Ekran profili: {labels.get(profile, profile)}"}


def turn_off_display_screen() -> dict[str, Any]:
    """Monster Control Center 'Ekranı Kapat' — turns off panel immediately; any key/mouse wakes it."""
    ok = bool(user32.PostMessageW(HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, 2))
    return {"ok": ok, "message": "Ekran kapatıldı (açmak için fareyi oynat)."}


# --- 2. PERSISTENT WARM WMI/EC WORKER (~15ms latency, <0.2% CPU, ZERO repeated powershell spawns!) ---
import threading as _threading

_wmi_proc_lock = _threading.Lock()
_wmi_proc: subprocess.Popen[str] | None = None
_last_app_kbd_write_ts: float = 0.0
_last_app_fan_write_ts: float = 0.0

_WARM_WMI_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Management
$ec = $null
try {
  $ecObj = New-Object System.Management.ManagementObject('root\WMI', "AcpiTest_MULong.InstanceName='ACPI\PNP0C14\1_1'", $null)
  $ecObj.Get()
  $ec = $ecObj
} catch {
  try {
    $srch = New-Object System.Management.ManagementObjectSearcher('root\WMI', 'SELECT * FROM AcpiTest_MULong')
    foreach ($obj in $srch.Get()) {
      $ec = $obj
      if ([string]$obj['InstanceName'] -like '*1_1') { break }
    }
  } catch {}
}

$brQuery = $null
$brMethod = $null
try {
  $s1 = New-Object System.Management.ManagementObjectSearcher('root\WMI', 'SELECT * FROM WmiMonitorBrightness')
  foreach ($o in $s1.Get()) { $brQuery = $o; break }
  $s2 = New-Object System.Management.ManagementObjectSearcher('root\WMI', 'SELECT * FROM WmiMonitorBrightnessMethods')
  foreach ($o in $s2.Get()) { $brMethod = $o; break }
} catch {}

$ssdTick = 0
$tzTick = 0
$lastTzOut = ''
$lastSsdOut = ''

function Read-EcByte([int]$addr) {
  if (-not $ec) { return -1 }
  try {
    $inP = $ec.GetMethodParameters('GetSetULong')
    $inP['Data'] = [uint64](0x10000000000L -bor ([int64]($addr -band 0xFFFF)))
    $outP = $ec.InvokeMethod('GetSetULong', $inP, $null)
    if ($null -eq $outP) { return -1 }
    return [int]([uint64]$outP['Return'] -band 0xFF)
  } catch { return -1 }
}

function Write-EcByte([int]$addr, [int]$val) {
  if (-not $ec) { return $false }
  try {
    $inP = $ec.GetMethodParameters('GetSetULong')
    $d = [uint64]((([uint64]($val -band 0xFF)) -shl 16) -bor ([uint64]($addr -band 0xFFFF)))
    $inP['Data'] = $d
    $outP = $ec.InvokeMethod('GetSetULong', $inP, $null)
    return ($null -ne $outP)
  } catch { return $false }
}

while ($line = [Console]::In.ReadLine()) {
  $line = $line.Trim()
  if ($line -eq 'POLL') {
    $b = -1
    try {
      if ($brQuery) { $brQuery.Get(); $b = [int]$brQuery['CurrentBrightness'] }
      else {
        $s1 = New-Object System.Management.ManagementObjectSearcher('root\WMI', 'SELECT * FROM WmiMonitorBrightness')
        foreach ($o in $s1.Get()) { $brQuery = $o; $b = [int]$o['CurrentBrightness']; break }
      }
    } catch {}
    $ecOut = ''
    if ($ec) {
      # Official Monster Abra A5 V20.4 EC addresses (verified from GCUService.exe):
      # 0x0751 FanMode/LED, 0x078C KbdPower+Bright, 0x0769..0x076B RGB(0..50), 0x0768 Status(WinLock),
      # 0x0464/0x0465 MainFanRPM, 0x046C/0x046B SecondFanRPM, 0x043E CpuTemp
      $addrs = @(0x0751, 0x078C, 0x0769, 0x076A, 0x076B, 0x0768, 0x0464, 0x0465, 0x046C, 0x046B, 0x043E)
      $vals = foreach ($a in $addrs) { Read-EcByte $a }
      $ecOut = ($vals -join ',')
    }
    if (($tzTick % 2) -eq 0) {
      try {
        $tzVals = @()
        $rows = Get-CimInstance -Namespace root\CIMV2 -ClassName Win32_PerfFormattedData_Counters_ThermalZoneInformation -ErrorAction SilentlyContinue
        foreach ($tz in $rows) {
          $hp = [double]$tz.HighPrecisionTemperature
          $tp = [double]$tz.Temperature
          $c = -1
          if ($hp -gt 2731 -and $hp -lt 4000) { $c = [math]::Round(($hp / 10.0) - 273.15, 1) }
          elseif ($tp -gt 273 -and $tp -lt 400) { $c = [math]::Round($tp - 273.15, 1) }
          if ($c -ge 15 -and $c -le 115) { $tzVals += $c.ToString([System.Globalization.CultureInfo]::InvariantCulture) }
        }
        if ($tzVals.Count -eq 0) {
          $arows = Get-CimInstance -Namespace root\WMI -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction SilentlyContinue
          foreach ($tz in $arows) {
            $ct = [double]$tz.CurrentTemperature
            if ($ct -gt 2731 -and $ct -lt 4000) {
              $c = [math]::Round(($ct / 10.0) - 273.15, 1)
              if ($c -ge 15 -and $c -le 115) { $tzVals += $c.ToString([System.Globalization.CultureInfo]::InvariantCulture) }
            }
          }
        }
        if ($tzVals.Count -gt 0) { $lastTzOut = ($tzVals -join ',') }
      } catch {}
    }
    $tzTick++
    if (($ssdTick % 12) -eq 0) {
      try {
        $srows = Get-PhysicalDisk -ErrorAction SilentlyContinue | ForEach-Object { $_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue }
        foreach ($o in $srows) {
          $st = [int]$o.Temperature
          if ($st -ge 10 -and $st -le 95) { $lastSsdOut = "$st"; break }
        }
      } catch {}
    }
    $ssdTick++
    [Console]::Out.WriteLine("$b|$ecOut|$lastTzOut|$lastSsdOut")
  }
  elseif ($line.StartsWith('BR ')) {
    $v = [int]$line.Substring(3).Trim()
    $okBr = $false
    try {
      if (-not $brMethod) {
        $s2 = New-Object System.Management.ManagementObjectSearcher('root\WMI', 'SELECT * FROM WmiMonitorBrightnessMethods')
        foreach ($o in $s2.Get()) { $brMethod = $o; break }
      }
      if ($brMethod) {
        $inB = $brMethod.GetMethodParameters('WmiSetBrightness')
        $inB['Timeout'] = [uint32]1
        $inB['Brightness'] = [byte]$v
        $null = $brMethod.InvokeMethod('WmiSetBrightness', $inB, $null)
        $okBr = $true
      }
    } catch {}
    [Console]::Out.WriteLine($(if ($okBr) { 'OK' } else { 'ERR' }))
  }
  elseif ($line.StartsWith('ECOPS ')) {
    if (-not $ec) {
      [Console]::Out.WriteLine('NOEC')
    } else {
      $okAll = $true
      foreach ($tok in $line.Substring(6).Split(',')) {
        $p = $tok.Split(':')
        if ($p.Length -eq 2) {
          if (-not (Write-EcByte ([int]$p[0]) ([int]$p[1]))) { $okAll = $false }
        } elseif ($p.Length -eq 3) {
          $a = [int]$p[0]; $andM = [int]$p[1]; $orM = [int]$p[2]
          $cur = Read-EcByte $a
          if ($cur -lt 0) { $cur = 0 }
          $nxt = (($cur -band $andM) -bor $orM) -band 0xFF
          if (-not (Write-EcByte $a $nxt)) { $okAll = $false }
        }
      }
      [Console]::Out.WriteLine($(if ($okAll) { 'OK' } else { 'ERR' }))
    }
  }
  elseif ($line.StartsWith('ECR ')) {
    if (-not $ec) {
      [Console]::Out.WriteLine('')
    } else {
      $vals = foreach ($tok in $line.Substring(4).Split(',')) { Read-EcByte ([int]$tok) }
      [Console]::Out.WriteLine(($vals -join ','))
    }
  }
  else {
    [Console]::Out.WriteLine('UNK')
  }
  [Console]::Out.Flush()
}
"""


def _wmi_exec(cmd_line: str) -> str:
    """Execute one line on the warm persistent WMI/EC PowerShell worker (~15ms, thread-safe)."""
    global _wmi_proc
    with _wmi_proc_lock:
        for _attempt in range(2):
            try:
                if _wmi_proc is None or _wmi_proc.poll() is not None:
                    _wmi_proc = subprocess.Popen(
                        ["powershell", "-NoProfile", "-Command", _WARM_WMI_PS],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        text=True,
                        encoding="utf-8",
                        errors="ignore",
                        creationflags=NO_WINDOW,
                    )
                assert _wmi_proc.stdin is not None and _wmi_proc.stdout is not None
                _wmi_proc.stdin.write(cmd_line.strip() + "\n")
                _wmi_proc.stdin.flush()
                return _wmi_proc.stdout.readline().strip()
            except Exception:
                if _wmi_proc is not None:
                    try:
                        _wmi_proc.kill()
                    except Exception:
                        pass
                    _wmi_proc = None
        return ""


def set_fast_brightness(percent: int) -> dict[str, Any]:
    """Instant (~20ms) laptop screen brightness setter using warm WMI worker (no cold powershell spawn!)."""
    global _mirror_bg_brightness
    val = max(5, min(100, int(percent)))
    res = _wmi_exec(f"BR {val}")
    ok = (res == "OK")
    if ok:
        _mirror_bg_brightness = val
    else:
        # Fallback to win32_system.set_brightness
        fb = set_brightness(val)
        ok = bool(fb.get("ok"))
        if ok:
            _mirror_bg_brightness = val
    return {"ok": ok, "brightness": val, "message": f"☀️ Ekran parlaklığı %{val}" if ok else "Ekran parlaklığı ayarlanamadı."}


def _read_ec_byte(addr: int) -> int | None:
    if not is_running_as_admin():
        return None
    out = _wmi_exec(f"ECR {addr & 0xFFFF}")
    return int(out) if out.isdigit() else None


def _write_ec_byte(addr: int, byte_val: int) -> bool:
    if not is_running_as_admin():
        return False
    return _wmi_exec(f"ECOPS {addr & 0xFFFF}:{byte_val & 0xFF}") == "OK"


def _write_ec_ops(ops: list[tuple[int, ...]]) -> bool:
    """Atomic batch EC writes & Read-Modify-Writes via warm WMI worker:
    - 2-tuple (addr, val): direct write
    - 3-tuple (addr, and_mask, or_mask): atomic read-modify-write
    """
    if not is_running_as_admin() or not ops:
        return False
    parts = [":".join(str(x) for x in op) for op in ops]
    return _wmi_exec("ECOPS " + ",".join(parts)) == "OK"


def get_ec_fan_telemetry() -> dict[str, Any]:
    """Return cached live CPU/GPU Fan RPM & CPU Temp from warm EC watcher (<0.1ms)."""
    with _mirror_lock:
        snap = dict(_mirror_bg_ec)
    if snap and (time.monotonic() - float(snap.get("ts", 0))) < 10.0:
        return {
            "ecAvailable": True,
            "cpuFanRpm": snap.get("cpuFanRpm"),
            "gpuFanRpm": snap.get("gpuFanRpm"),
            "cpuTempC": snap.get("cpuTempC"),
        }
    if not is_running_as_admin():
        return {"ecAvailable": False, "cpuFanRpm": None, "gpuFanRpm": None, "cpuTempC": None}
    out = _wmi_exec("ECR 1124,1125,1132,1131,1086")
    parts = [int(x) for x in out.split(",") if x.strip().isdigit()]
    if len(parts) == 5:
        rpm1 = (parts[0] << 8) | parts[1]
        rpm2 = (parts[2] << 8) | parts[3]
        ctemp = parts[4]
        return {
            "ecAvailable": True,
            "cpuFanRpm": rpm1 if 0 <= rpm1 < 12000 else None,
            "gpuFanRpm": rpm2 if 0 <= rpm2 < 12000 else None,
            "cpuTempC": ctemp if 15 < ctemp < 115 else None,
        }
    return {"ecAvailable": False, "cpuFanRpm": None, "gpuFanRpm": None, "cpuTempC": None}


def _powercfg_set(subgroup: str, setting: str, ac_val: int, dc_val: int | None = None) -> None:
    try:
        subprocess.run(["powercfg", "/setacvalueindex", "SCHEME_CURRENT", subgroup, setting, str(ac_val)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=2.5)
        if dc_val is not None:
            subprocess.run(["powercfg", "/setdcvalueindex", "SCHEME_CURRENT", subgroup, setting, str(dc_val)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=2.5)
        subprocess.run(["powercfg", "/setactive", "SCHEME_CURRENT"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=2.5)
    except Exception:
        pass


def _sync_monster_main_option(op_mode: int, fan_boost: int) -> None:
    """Keep Monster Control Center's MainOption.json & MyFan3 Registry in sync so GCUService never reverts EC!"""
    try:
        if MONSTER_MAIN_OPT.exists():
            raw = json.loads(MONSTER_MAIN_OPT.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(raw, dict):
                raw["OperatingMode"] = int(op_mode)
                raw["FanBoostEnable"] = int(fan_boost)
                MONSTER_MAIN_OPT.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    except Exception:
        pass
    try:
        # Define.ECSpec: FAN_GAMING_MODE=0, FAN_OFFICE_MODE=1, FAN_TURBO_MODE=2
        reg_fan_mode = 1 if op_mode == 0 else (2 if op_mode == 2 else 0)
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OEM\GamingCenter2\MyFan3", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "FanMode", 0, winreg.REG_DWORD, reg_fan_mode)
            winreg.SetValueEx(k, "FanEnhanced", 0, winreg.REG_DWORD, int(fan_boost))
    except Exception:
        pass


def _sync_monster_kbd_registry(hex_color: str, bright_0_4: int, power_on: bool, mode: str) -> None:
    """Keep Monster Control Center's RGBKeyboard Registry in sync with physical EC changes!"""
    try:
        base = r"SOFTWARE\OEM\GamingCenter2\RGBKeyboard"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "PowerSwitch", 0, winreg.REG_SZ, "1" if power_on else "0")
            winreg.SetValueEx(k, "ACLight", 0, winreg.REG_SZ, str(max(0, min(4, int(bright_0_4)))))
            winreg.SetValueEx(k, "DCLight", 0, winreg.REG_SZ, str(max(0, min(4, int(bright_0_4)))))
        s = (hex_color or "#00e664").strip().lstrip("#")
        r, g, b = (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)) if len(s) == 6 else (0, 230, 100)
        se_map = {"off": 0, "static": 1, "breathe": 2, "rainbow": 3}
        eff_raw = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, base + r"\SingleZone", "16_LastEffect", "")
        ej = json.loads(eff_raw) if isinstance(eff_raw, str) and eff_raw.strip().startswith("{") else {}
        ej["save_effect"] = se_map.get(mode, 1) if power_on else 0
        ej["UserDefineColor"] = {"isCircular": False, "ColorBlocks": 1, "ColorBuffer": [{"ID": 0, "R": r, "G": g, "B": b}]}
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base + r"\SingleZone", 0, winreg.KEY_SET_VALUE) as k2:
            winreg.SetValueEx(k2, "16_LastEffect", 0, winreg.REG_SZ, json.dumps(ej, separators=(",", ":")))
    except Exception:
        pass


def apply_fan_mode(mode: str) -> dict[str, Any]:
    """Apply EXACT Monster Abra A5 V20.4 Fan & Power-Button Mode LED ('office' | 'gaming' | 'turbo'):
    Verified directly from official Monster GCUService.exe MyFanManager_RamFan1p5.SetFanMode:
      - Ofis  (OperatingMode=0): 0x0751 = 0xA0 (User_Fan_HiMode / Silent + Mode LED: Ofis), 0x0726 &= 0x7F, 0x0727 &= 0xBF, 0x07A5 &= 0xEF
      - Oyun  (OperatingMode=1): 0x0751 = 0x00 (Normal_Mode / Gaming + Mode LED: Oyun),     0x0726 &= 0x7F, 0x0727 &= 0xBF, 0x07A5 &= 0xEF
      - Turbo (OperatingMode=2): 0x0751 = 0x50 (Turbo_Mode 0x10 | FanBoost 0x40 + LED: Turbo), 0x0726 &= 0x7F, 0x0727 &= 0xBF, 0x07A5 |= 0x10
    Also syncs MainOption.json + MyFan3 Registry + Windows cooling policy & Power Plan!
    """
    global _current_fan_mode, _current_cpu_max_pct, _last_app_fan_write_ts
    mode = (mode or "office").lower()
    if mode in ("quiet", "auto", "silent"):
        mode = "office"
    _current_fan_mode = mode
    ec_applied = False
    is_adm = is_running_as_admin()

    if mode == "office":
        _powercfg_set("SUB_PROCESSOR", "SYSCOOLPOL", 0, 0)
        _powercfg_set("SUB_PROCESSOR", "PROCTHROTTLEMAX", 85, 75)
        _current_cpu_max_pct = 85
        apply_monster_power_preset("office")
        if is_adm:
            ec_applied = _write_ec_ops([
                (0x0751, 0xA0),        # Official Monster Office Mode + Power-button Mode LED: Ofis
                (0x0726, 0x7F, 0x00),  # Clear custom mode bit
                (0x0727, 0xBF, 0x00),  # Clear custom mode LED bit
                (0x07A5, 0xEF, 0x00),  # Clear OverBoost
            ])
            _sync_monster_main_option(0, 0)
            _last_app_fan_write_ts = time.monotonic()
        msg = "🌿 Ofis Modu aktif! (Fiziksel fan + Güç yanı ışığı: Ofis)" if ec_applied else "⚠️ Sadece Windows güç profili değişti — Fiziksel fan & güç tuşu ışığı için 'Şimdi Yetki Ver' butonuna bas!"

    elif mode == "gaming":
        _powercfg_set("SUB_PROCESSOR", "SYSCOOLPOL", 1, 1)
        _powercfg_set("SUB_PROCESSOR", "PROCTHROTTLEMAX", 100, 100)
        _current_cpu_max_pct = 100
        apply_monster_power_preset("gaming")
        if is_adm:
            ec_applied = _write_ec_ops([
                (0x0751, 0x00),        # Official Monster Gaming Normal_Mode + Power-button Mode LED: Oyun
                (0x0726, 0x7F, 0x00),
                (0x0727, 0xBF, 0x00),
                (0x07A5, 0xEF, 0x00),
            ])
            _sync_monster_main_option(1, 0)
            _last_app_fan_write_ts = time.monotonic()
        msg = "🎮 Oyun Modu aktif! (Fiziksel fan + Güç yanı ışığı: Oyun)" if ec_applied else "⚠️ Sadece Windows güç profili değişti — Fiziksel fan & güç tuşu ışığı için 'Şimdi Yetki Ver' butonuna bas!"

    elif mode == "turbo":
        _powercfg_set("SUB_PROCESSOR", "SYSCOOLPOL", 1, 1)
        _powercfg_set("SUB_PROCESSOR", "PROCTHROTTLEMAX", 100, 100)
        _current_cpu_max_pct = 100
        apply_monster_power_preset("turbo")
        if is_adm:
            ec_applied = _write_ec_ops([
                (0x0751, 0x50),        # Official Monster Turbo_Mode (0x10) | FanBoost (0x40) + Mode LED: Turbo!
                (0x0726, 0x7F, 0x00),
                (0x0727, 0xBF, 0x00),
                (0x07A5, 0xFF, 0x10),  # OverBoost ON
            ])
            _sync_monster_main_option(2, 1)
            _last_app_fan_write_ts = time.monotonic()
            msg = "🚀 TURBO MOD & MAKS. FAN AKTİF! (Güç yanı ışığı: Turbo)" if ec_applied else "⚠️ Turbo EC yazılamadı!"
        else:
            msg = "⚠️ Sadece Windows güç profili değişti — Fiziksel fan & güç tuşu ışığı için 'Şimdi Yetki Ver' butonuna bas!"
    else:
        msg = "Fan modu güncellendi."

    return {
        "ok": True,
        "fanMode": _current_fan_mode,
        "ecApplied": ec_applied,
        "needsAdmin": not is_adm,
        "cpuMaxPct": _current_cpu_max_pct,
        "message": msg,
    }


def set_cpu_max_percent(pct: int) -> dict[str, Any]:
    global _current_cpu_max_pct
    val = max(40, min(100, int(pct)))
    _current_cpu_max_pct = val
    _powercfg_set("SUB_PROCESSOR", "PROCTHROTTLEMAX", val, min(val, 95))
    return {"ok": True, "cpuMaxPct": val, "message": f"Maksimum işlemci gücü %{val} olarak ayarlandı."}


def set_battery_mode(mode: str) -> dict[str, Any]:
    """Apply Battery Mode ('performance' 100% | 'balanced' 80% | 'healthy' 60%)."""
    global _current_battery_mode
    _current_battery_mode = mode
    ec_ok = False
    if mode == "performance":
        apply_monster_power_preset("turbo")
        if is_running_as_admin():
            ec_ok = _write_ec_byte(0x07A6, 100)
        msg = "Yüksek Kapasiteli Pil Modu (%100 tam şarj)."
    elif mode == "healthy":
        apply_monster_power_preset("office")
        if is_running_as_admin():
            ec_ok = _write_ec_byte(0x07A6, 60)
        msg = "Sabit Pil Koruma Modu (Uzun ömür · düşük güç)."
    else:
        apply_monster_power_preset("gaming")
        if is_running_as_admin():
            ec_ok = _write_ec_byte(0x07A6, 80)
        msg = "Dengeli Pil Modu (Performans ve pil ömrü dengesi)."
    return {"ok": True, "batteryMode": _current_battery_mode, "ecApplied": ec_ok, "message": msg}


def _hex_to_rgb_full(hex_color: str, max_ch: int = 50) -> tuple[int, int, int]:
    """Scale #RRGGBB to official Monster SingleZone.SetRGBLevel range (0..50 = 0x00..0x32)."""
    s = (hex_color or "#00e664").strip().lstrip("#")
    if len(s) != 6:
        r, g, b = 0, 230, 100
    else:
        try:
            r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        except ValueError:
            r, g, b = 0, 230, 100
    scale = float(max_ch) / 255.0
    return (max(0, min(max_ch, round(r * scale))), max(0, min(max_ch, round(g * scale))), max(0, min(max_ch, round(b * scale))))


def set_laptop_keyboard_rgb(patch: dict[str, Any]) -> dict[str, Any]:
    """Control Monster Abra A5 V20.4 built-in laptop keyboard RGB & Brightness (0..4) using the
    EXACT bit-verified EC protocol from official Monster GCUService.exe (SingleZone):
      1) 0x078C (SetBrightness_EC + SetPowerDisable_EC):
           - bit 1 (0x02): 1 = Power OFF, 0 = Power ON
           - bit 4 (0x10): 1 = Brightness change trigger
           - bits 5..7 (level << 5): 0..4 (0=0x12, 1=0x30, 2=0x50, 3=0x70, 4=0x90)
      2) 0x0769/0x076A/0x076B (SetRGBLevel): R, G, B in 0..50 (0x00..0x32)
         followed by atomic RMW 0x0767 |= 0x20 (RGBKeyboard_Trigger bit 5!)
      3) Sync HKLM\\SOFTWARE\\OEM\\GamingCenter2\\RGBKeyboard so Fn+F6/F7 & GCUService stay 100% aligned!
    """
    global _current_laptop_kbd, _last_app_kbd_write_ts
    if "color" in patch:
        _current_laptop_kbd["color"] = str(patch["color"])
    if "brightness" in patch:
        _current_laptop_kbd["brightness"] = max(0, min(4, int(patch["brightness"])))
    if "mode" in patch:
        _current_laptop_kbd["mode"] = str(patch["mode"])
    if "power" in patch:
        _current_laptop_kbd["power"] = bool(patch["power"])

    mode = _current_laptop_kbd["mode"]
    bright = 0 if (not _current_laptop_kbd["power"] or mode == "off") else int(_current_laptop_kbd["brightness"])
    pwr_on = bool(_current_laptop_kbd["power"]) and bright > 0 and mode != "off"

    r50, g50, b50 = _hex_to_rgb_full(_current_laptop_kbd["color"], max_ch=50)
    r36, g36, b36 = _hex_to_rgb_full(_current_laptop_kbd["color"], max_ch=36)

    is_adm = is_running_as_admin()
    ec_ok = False
    if is_adm:
        # Exact verified 0x078C RMW: preserve bits 0,2,3 (0x0D); set bit1=(!pwr_on), bit4=1, bits5..7=(bright<<5)
        or_78c = (0x00 if pwr_on else 0x02) | 0x10 | ((bright & 0x07) << 5)
        ops: list[tuple[int, ...]] = [
            (0x078C, 0x0D, or_78c),   # Exact SingleZone.SetPowerDisable_EC + SetBrightness_EC!
        ]
        if pwr_on:
            ops.extend([
                (0x0769, r50),        # Official ADDR_RGBKB_LEVEL_R (0..50)
                (0x076A, g50),        # Official ADDR_RGBKB_LEVEL_G (0..50)
                (0x076B, b50),        # Official ADDR_RGBKB_LEVEL_B (0..50)
                (0x0767, 0xFF, 0x20), # Atomic RGBKeyboard_Trigger (bit 5 = 0x20)!
                # Also sync lightbar if present
                (0x0749, r36),
                (0x074A, g36),
                (0x074B, b36),
            ])
        ec_ok = _write_ec_ops(ops)
        _sync_monster_kbd_registry(_current_laptop_kbd["color"], bright, pwr_on, mode)
        _last_app_kbd_write_ts = time.monotonic()

    msg = (
        f"✓ Fiziksel klavye ışığı güncellendi ({_current_laptop_kbd['color'].upper()} · Seviye {bright}/4)."
        if ec_ok
        else "⚠️ Fiziksel klavye ışığı & parlaklık için yukarıdan 'Şimdi Yetki Ver' butonuna bas!"
    )
    return {"ok": True, "ecApplied": ec_ok, "needsAdmin": not is_adm, "laptopKbd": dict(_current_laptop_kbd), "message": msg}


def setup_silent_admin_task(on_elevated_spawned: Any = None) -> dict[str, Any]:
    """Official Windows Task Scheduler (RunLevel Highest) ONE-TIME PERMANENT setup:
    - Uses exact DOMAIN\\User identity + Parallel instances (so re-opening shortcut ALWAYS opens UI!)
    - Battery-safe (AllowStartIfOnBatteries + DontStopIfGoingOnBatteries + no time limit)
    - Always keeps Desktop shortcut pointing to MelevenDriver.vbs (automatic fallback so app NEVER fails to open!)
    - Immediately starts the elevated server on port 47110 so the open UI switches to 'EC Aktif' in ~1.5s!
    """
    import tempfile as _tf
    root_dir = Path(__file__).parent.parent.resolve()
    main_py = (root_dir / "desktop" / "main.py").resolve()
    vbs_path = (root_dir / "MelevenDriver.vbs").resolve()
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pyw) if pyw.exists() else sys.executable
    ico = root_dir / "meleven.ico"
    log_file = Path(_tf.gettempdir()) / "meleven_setup_admin.log"

    ps_lines = [
        "$ErrorActionPreference = 'Continue'",
        f"$logFile = '{log_file}'",
        f"$exe = '{exe}'",
        f"$mainPy = '{main_py}'",
        f"$vbsPath = '{vbs_path}'",
        f"$rootDir = '{root_dir}'",
        "$taskName = 'MelevenDriverM11-Admin'",
        "$curUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name",
        '$argsFull = "`"$mainPy`" --port 47110 --wait-port"',
        '$argsBg   = "`"$mainPy`" --port 47110 --no-browser --wait-port"',
        "try {",
        "  $act = New-ScheduledTaskAction -Execute $exe -Argument $argsFull -WorkingDirectory $rootDir",
        "  $set = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances Parallel",
        "  $prin = New-ScheduledTaskPrincipal -UserId $curUser -LogonType Interactive -RunLevel Highest",
        "  Register-ScheduledTask -TaskName $taskName -Action $act -Settings $set -Principal $prin -Force -ErrorAction Stop | Out-Null",
        "  Set-Content -Path $logFile -Value \"OK_PS user=$curUser\" -Encoding UTF8",
        "} catch {",
        "  $err1 = $_.Exception.Message",
        "  & schtasks.exe /Create /F /RL HIGHEST /SC ONLOGON /TN $taskName /TR \"`\"$exe`\" `\"$mainPy`\" --port 47110 --wait-port\" | Out-Null",
        "  Set-Content -Path $logFile -Value \"FALLBACK_SCHTASKS rc=$LASTEXITCODE err=$err1 user=$curUser\" -Encoding UTF8",
        "}",
        "$desk = [Environment]::GetFolderPath('Desktop')",
        "if ($desk) {",
        "  $lnk = Join-Path $desk 'Meleven driver (M11).lnk'",
        "  $ws = New-Object -ComObject WScript.Shell",
        "  $s = $ws.CreateShortcut($lnk)",
        "  $s.TargetPath = 'wscript.exe'",
        '  $s.Arguments = "`"$vbsPath`""',
        "  $s.WorkingDirectory = $rootDir",
    ]
    if ico.exists():
        ps_lines.append(f"  $s.IconLocation = '{ico}'")
    ps_lines.extend([
        "  $s.Save()",
        "}",
        "Start-Process -FilePath $exe -ArgumentList $argsBg -WorkingDirectory $rootDir -WindowStyle Hidden",
    ])

    tmp_ps1 = Path(_tf.gettempdir()) / "meleven_setup_admin.ps1"
    tmp_ps1.write_text("\r\n".join(ps_lines) + "\r\n", encoding="utf-8")

    ret = shell32.ShellExecuteW(
        None,
        "runas",
        "powershell.exe",
        f'-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{tmp_ps1}"',
        str(root_dir),
        0,
    )
    ok = int(ret) > 32
    if ok and callable(on_elevated_spawned):
        on_elevated_spawned()
    return {
        "ok": ok,
        "restarting": ok,
        "message": (
            "✓ Tek seferlik kalıcı yetki kuruldu! Artık her açılışta izin sormadan Fan, Güç LED ve Klavye RGB otomatik çalışır."
            if ok
            else "İzin iptal edildi."
        ),
    }


def relaunch_as_admin(on_elevated_spawned: Any = None) -> dict[str, Any]:
    """Sanctioned Windows UAC elevation (ShellExecuteW 'runas') with clean port 47110 handoff!"""
    if is_running_as_admin():
        return {"ok": True, "alreadyAdmin": True, "message": "Meleven driver zaten Yönetici yetkisiyle çalışıyor!"}
    main_py = str(Path(__file__).parent / "main.py")
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = str(pyw) if pyw.exists() else sys.executable
    ret = shell32.ShellExecuteW(None, "runas", exe, f'"{main_py}" --port 47110 --no-browser --wait-port', str(Path(__file__).parent), 0)
    ok = int(ret) > 32
    if ok and callable(on_elevated_spawned):
        on_elevated_spawned()
    return {
        "ok": ok,
        "restarting": ok,
        "message": "Yönetici yetkisi onaylandı — Meleven driver 1 sn içinde Fan & Laptop RGB yetkisiyle bağlanıyor!" if ok else "Yönetici izni iptal edildi.",
    }


def get_monster_cc_config() -> dict[str, Any]:
    installed = MONSTER_CC_DIR.exists()
    cfg: dict[str, Any] = {
        "installed": installed,
        "installPath": str(MONSTER_CC_DIR) if installed else "",
        "canLaunch": MONSTER_CC_EXE.exists(),
        "operatingMode": 1,
        "operatingModeLabel": "Oyun Modu (Gaming)",
        "fanBoost": False,
        "whisperMode": False,
    }
    try:
        if MONSTER_MAIN_OPT.exists():
            raw = json.loads(MONSTER_MAIN_OPT.read_text(encoding="utf-8", errors="ignore"))
            op = int(raw.get("OperatingMode", 1))
            cfg["operatingMode"] = op
            cfg["operatingModeLabel"] = OP_MODE_LABELS.get(op, f"Mod {op}")
            cfg["fanBoost"] = bool(raw.get("FanBoostEnable", 0))
            cfg["whisperMode"] = bool(raw.get("WhisperModeSwitch", 0))
    except Exception:
        pass
    return cfg


def get_core_pc_drivers() -> list[dict[str, str]]:
    wanted = [
        ("UWACPIDriver", "Monster / Uniwill ACPI Kontrol Sürücüsü", "Sistem & Fan"),
        ("GCUBridge", "Monster Control Center Servisi", "Kontrol Merkezi"),
        ("nvlddmkm", "NVIDIA RTX Ekran Kartı Sürücüsü", "Ekran Kartı"),
        ("NVHDA", "NVIDIA High Definition Audio", "HDMI Ses"),
        ("IntcAudioBus", "Intel Smart Sound / Ses Veriyolu", "Ses Çipi"),
        ("Netwtw10", "Intel Wi-Fi 6 AX201 Kablosuz Ağ", "Wi-Fi"),
        ("Netwtw14", "Intel Wi-Fi 6 Kablosuz Ağ", "Wi-Fi"),
        ("ibtusb", "Intel Wireless Bluetooth", "Bluetooth"),
        ("iaLPSS2_I2C_ADL", "Intel Serial IO I2C (Touchpad)", "Yonga Seti"),
        ("rt68cx21", "Realtek Gigabit Ethernet", "Kablolu Ağ"),
    ]
    found: list[dict[str, str]] = []
    seen_roles: set[str] = set()
    for svc_name, label, role in wanted:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Services\{svc_name}") as k:
                img = str(winreg.QueryValueEx(k, "ImagePath")[0])
                if role in seen_roles and role == "Wi-Fi":
                    continue
                seen_roles.add(role)
                found.append({"service": svc_name, "name": label, "role": role, "path": img, "status": "Kurulu & Aktif"})
        except Exception:
            pass
    return found


def launch_monster_control_center() -> dict[str, Any]:
    try:
        if MONSTER_CC_EXE.exists():
            subprocess.Popen([str(MONSTER_CC_EXE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"ok": True, "message": "Monster Control Center açıldı."}
        return {"ok": False, "message": "Monster Control Center yürütülebilir dosyası bulunamadı."}
    except Exception as exc:
        return {"ok": False, "message": f"Açılamadı: {exc}"}


def apply_monster_power_preset(preset: str) -> dict[str, Any]:
    plans = get_power_plans(force=True)
    target_guid = ""
    if preset == "turbo":
        for p in plans:
            low = p["name"].lower()
            if any(k in low for k in ("yüksek", "high", "nihai", "ultimate", "turbo", "performans")):
                target_guid = p["guid"]
                break
    elif preset == "office":
        for p in plans:
            low = p["name"].lower()
            if any(k in low for k in ("tasarruf", "saver", "sessiz", "quiet")):
                target_guid = p["guid"]
                break
    if not target_guid:
        for p in plans:
            low = p["name"].lower()
            if any(k in low for k in ("dengeli", "balanced")):
                target_guid = p["guid"]
                break
    if not target_guid and plans:
        target_guid = plans[0]["guid"]
    updated = set_power_plan(target_guid) if target_guid else plans
    return {"ok": bool(target_guid), "preset": preset, "powerPlans": updated}


def get_monster_snapshot(include_drivers: bool = False) -> dict[str, Any]:
    snap: dict[str, Any] = {
        "isAdmin": is_running_as_admin(),
        "hardware": get_pc_hardware_identity(),
        "gpu": get_nvidia_gpu_telemetry(force=include_drivers),
        "controlCenter": get_monster_cc_config(),
        "fan": {
            "mode": _current_fan_mode,
            "cpuMaxPct": _current_cpu_max_pct,
            **get_ec_fan_telemetry(),
        },
        "laptopKbd": dict(_current_laptop_kbd),
        "display": get_display_info(),
        "cpu": get_cpu_percent(),
        "memory": get_memory_info(),
        "battery": get_battery_info(),
        "batteryExt": get_battery_extended(force=include_drivers),
        "powerPlans": get_power_plans(force=include_drivers),
    }
    if include_drivers:
        snap["drivers"] = get_core_pc_drivers()
        snap["disks"] = get_disk_summary()
    return snap


# ===== ULTRA-FAST LIVE PHYSICAL HARDWARE MIRROR (<5ms, detects physical Fn/RGB/Fan/Brightness/Webcam changes!) =====
import threading as _threading
from win32_audio import get_audio_device_state as _get_master_audio

# TongFang / Monster Control Center SingleZone MonochromeIndex (1..27) exact color table
_TF_MONO_PALETTE: dict[int, str] = {
    1: "#ff0000", 2: "#ff3300", 3: "#ff6600", 4: "#ff9900", 5: "#ffcc00", 6: "#ffff00",
    7: "#ccff00", 8: "#99ff00", 9: "#66ff00", 10: "#33ff00", 11: "#00ff00", 12: "#00ff33",
    13: "#00e664", 14: "#00ff99", 15: "#00ffcc", 16: "#00ffff", 17: "#00ccff", 18: "#0099ff",
    19: "#0066ff", 20: "#0033ff", 21: "#0000ff", 22: "#3300ff", 23: "#6600ff", 24: "#9900ff",
    25: "#cc00ff", 26: "#ff00cc", 27: "#ffffff",
}

_mirror_lock = _threading.Lock()
_mirror_bg_started = False
_mirror_bg_brightness: int | None = None
_mirror_bg_ec: dict[str, Any] = {}
_mirror_bg_temps: dict[str, Any] = {}
_last_reg_kbd_sig: str = ""
_last_reg_fan_sig: str = ""


def _read_reg_val(hive: int, subkey: str, name: str, default: Any = None) -> Any:
    try:
        with winreg.OpenKey(hive, subkey) as k:
            return winreg.QueryValueEx(k, name)[0]
    except Exception:
        return default


def _is_capability_in_use_fast(capability: str) -> bool:
    """Instant Registry check for active Windows webcam / microphone session (LastUsedTimeStop == 0)."""
    base = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\{capability}"
    for branch in (base, base + r"\NonPackaged"):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, branch) as root:
                count = winreg.QueryInfoKey(root)[0]
                for i in range(min(count, 40)):
                    sub = winreg.EnumKey(root, i)
                    if sub == "NonPackaged":
                        continue
                    try:
                        with winreg.OpenKey(root, sub) as k:
                            start_t = int(winreg.QueryValueEx(k, "LastUsedTimeStart")[0])
                            stop_t = int(winreg.QueryValueEx(k, "LastUsedTimeStop")[0])
                            if start_t > 0 and stop_t == 0:
                                return True
                    except Exception:
                        continue
        except Exception:
            pass
    return False


def _is_webcam_in_use_fast() -> bool:
    return _is_capability_in_use_fast("webcam")


def _is_mic_in_use_fast() -> bool:
    return _is_capability_in_use_fast("microphone")


_POWRPROF = ctypes.WinDLL("powrprof", use_last_error=True)
_KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)


class _POWER_GUID(ctypes.Structure):
    _fields_ = [("D1", wintypes.DWORD), ("D2", wintypes.WORD), ("D3", wintypes.WORD), ("D4", ctypes.c_ubyte * 8)]


_KNOWN_POWER_SCHEMES = {
    "381b4222-f694-41f0-9685-ff5bb260df2e": "Dengeli",
    "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "Yüksek Performans",
    "a1841308-3541-4fab-bc81-f71556f20b4a": "Güç Tasarrufu",
    "e9a42b02-d5df-448d-aa00-03f14749eb61": "Nihai Performans",
}


def _get_active_power_scheme_fast() -> tuple[str, str]:
    """Read active Windows power scheme GUID & friendly label in <0.1ms via powrprof.dll."""
    try:
        pguid = ctypes.POINTER(_POWER_GUID)()
        if _POWRPROF.PowerGetActiveScheme(None, ctypes.byref(pguid)) == 0 and pguid:
            g = pguid.contents
            guid_str = (
                f"{g.D1:08x}-{g.D2:04x}-{g.D3:04x}-"
                f"{g.D4[0]:02x}{g.D4[1]:02x}-" + "".join(f"{b:02x}" for b in g.D4[2:])
            ).lower()
            _KERNEL32.LocalFree(pguid)
            name = _KNOWN_POWER_SCHEMES.get(guid_str)
            if not name:
                raw = _read_reg_val(
                    winreg.HKEY_LOCAL_MACHINE,
                    rf"SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes\{guid_str}",
                    "FriendlyName",
                    "",
                )
                if isinstance(raw, str) and raw:
                    name = raw.split(",")[-1].strip() or guid_str[:8]
                else:
                    name = "Özel Güç Planı"
            return (guid_str, name)
    except Exception:
        pass
    return ("", "Dengeli")


def _get_mouse_speed_fast() -> int:
    try:
        spd = wintypes.INT(10)
        user32.SystemParametersInfoW(0x0070, 0, ctypes.byref(spd), 0)
        return int(spd.value)
    except Exception:
        return 10


def _read_physical_monster_kbd(ac_plugged: bool) -> dict[str, Any] | None:
    """Read live physical Monster / TongFang keyboard RGB color, brightness, power & effect in <0.1ms."""
    base = r"SOFTWARE\OEM\GamingCenter2\RGBKeyboard"
    pwr = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, base, "PowerSwitch", None)
    if pwr is None:
        return None
    lvl_key = "ACLight" if ac_plugged else "DCLight"
    lvl = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, base, lvl_key, None)
    if lvl is None:
        lvl = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, base, "ACLight", 4)
    try:
        bright = max(0, min(4, int(lvl)))
    except Exception:
        bright = 4

    color_hex = "#00e664"
    mode = "static"
    eff_raw = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, base + r"\SingleZone", "16_LastEffect", "")
    if isinstance(eff_raw, str) and eff_raw.strip().startswith("{"):
        try:
            ej = json.loads(eff_raw)
            se = int(ej.get("save_effect", 1))
            if se == 0:
                mode = "off"
            elif se == 2:
                mode = "breathe"
            elif se >= 3:
                mode = "rainbow"
            else:
                mode = "static"

            udc = ej.get("UserDefineColor")
            buf = udc.get("ColorBuffer") if isinstance(udc, dict) else None
            if isinstance(buf, list) and buf and isinstance(buf[0], dict):
                r = max(0, min(255, int(buf[0].get("R", 0))))
                g = max(0, min(255, int(buf[0].get("G", 230))))
                b = max(0, min(255, int(buf[0].get("B", 100))))
                if r + g + b > 0:
                    color_hex = f"#{r:02x}{g:02x}{b:02x}"
            else:
                idx = int(ej.get("MonochromeIndex", 13))
                color_hex = _TF_MONO_PALETTE.get(idx, "#00e664")
        except Exception:
            pass
    else:
        fz_raw = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, base + r"\FourZone", "16_LastEffect", "")
        if isinstance(fz_raw, str) and fz_raw.strip().startswith("{"):
            try:
                fj = json.loads(fz_raw)
                buf = (fj.get("save_layout_color") or {}).get("ColorBuffer")
                if isinstance(buf, list) and buf and isinstance(buf[0], dict):
                    r = max(0, min(255, int(buf[0].get("R", 0))))
                    g = max(0, min(255, int(buf[0].get("G", 230))))
                    b = max(0, min(255, int(buf[0].get("B", 100))))
                    color_hex = f"#{r:02x}{g:02x}{b:02x}"
            except Exception:
                pass

    return {
        "power": bool(int(pwr)) and mode != "off",
        "brightness": bright,
        "color": color_hex,
        "mode": mode,
        "sig": f"{pwr}|{bright}|{color_hex}|{mode}",
    }


def _read_physical_fan_mode() -> tuple[str, str]:
    """Read live physical OperatingMode / FanBoost from Monster Control Center JSON & Registry (<0.2ms)."""
    mode = ""
    sig = ""
    try:
        if MONSTER_MAIN_OPT.exists():
            st = MONSTER_MAIN_OPT.stat()
            raw = json.loads(MONSTER_MAIN_OPT.read_text(encoding="utf-8", errors="ignore"))
            op = int(raw.get("OperatingMode", 1))
            fb = int(raw.get("FanBoostEnable", 0))
            if fb == 1 or op == 2:
                mode = "turbo"
            elif op == 0:
                mode = "office"
            else:
                mode = "gaming"
            sig = f"opt:{int(st.st_mtime)}:{op}:{fb}"
    except Exception:
        pass

    try:
        fan_enh = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OEM\GamingCenter2\MyFan3", "FanEnhanced", None)
        fan_m = _read_reg_val(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OEM\GamingCenter2\MyFan3", "FanMode", None)
        if fan_enh is not None or fan_m is not None:
            sig += f"|reg:{fan_m}:{fan_enh}"
            if int(fan_enh or 0) == 1:
                mode = "turbo"
    except Exception:
        pass

    return mode, sig


_last_mirror_poll_ts = 0.0


def _mirror_bg_loop() -> None:
    """Ultra-low-CPU physical hardware watcher using the shared warm WMI/EC worker (~0.1% CPU).
    Automatically sleeps when no UI client has polled /api/system/live-mirror in 10s!
    Reads:
      - Screen brightness (WmiMonitorBrightness) — works WITH OR WITHOUT Admin!
      - Exact Monster EC registers (when Admin): 0x0751 (Fan/LED Mode), 0x078C (Kbd Power+Level 0..4),
        0x0769..0x076B (Kbd RGB 0..50), 0x0768 (WinLock status), Fan RPM & CPU Temp!
    """
    global _mirror_bg_brightness, _mirror_bg_ec, _mirror_bg_temps
    while True:
        try:
            if (time.monotonic() - _last_mirror_poll_ts) > 10.0:
                time.sleep(1.8)
                continue

            out = _wmi_exec("POLL")
            if "|" in out:
                segs = out.split("|")
                b_str = segs[0] if len(segs) > 0 else ""
                ec_str = segs[1] if len(segs) > 1 else ""
                tz_str = segs[2] if len(segs) > 2 else ""
                ssd_str = segs[3] if len(segs) > 3 else ""

                if b_str.strip().isdigit():
                    b_val = int(b_str.strip())
                    if 0 <= b_val <= 100:
                        _mirror_bg_brightness = b_val

                # Parse live ACPI Thermal Zones (works EVEN WITHOUT Admin!) + NVMe SSD temp
                tz_floats: list[float] = []
                for tok in tz_str.split(","):
                    t = tok.strip()
                    if t:
                        try:
                            fv = float(t)
                            if 15.0 <= fv <= 115.0:
                                tz_floats.append(fv)
                        except ValueError:
                            pass
                ssd_c_val: float | None = None
                if ssd_str.strip().isdigit():
                    sv = float(ssd_str.strip())
                    if 10.0 <= sv <= 95.0:
                        ssd_c_val = sv
                if tz_floats or ssd_c_val is not None:
                    with _mirror_lock:
                        _mirror_bg_temps = {
                            "acpiCpuC": tz_floats[0] if len(tz_floats) >= 1 else None,
                            "acpiBoardC": tz_floats[1] if len(tz_floats) >= 2 else (tz_floats[0] if tz_floats else None),
                            "ssdC": ssd_c_val,
                            "ts": time.monotonic(),
                        }

                nums = [int(x) for x in ec_str.split(",") if x.strip().lstrip("-").isdigit()]
                if len(nums) >= 11 and nums[0] >= 0:
                    v751, v78c, r50, g50, b50, v768, f1h, f1l, f2h, f2l, ctemp = nums[:11]
                    # Decode official Monster 0x0751 Fan/LED mode:
                    # 0x50/0x10/0x40 = Turbo, 0xA0/0x80 = Office, 0x00 = Gaming
                    if (v751 & 0x50) != 0:
                        ec_fan = "turbo"
                    elif (v751 & 0x80) != 0:
                        ec_fan = "office"
                    else:
                        ec_fan = "gaming"

                    # Decode official Monster 0x078C Kbd Power & Brightness:
                    # bit 1 (0x02) = PowerDisable (1=OFF, 0=ON), bits 5..7 = Level (0..4)
                    ec_kbd_lvl = max(0, min(4, (v78c >> 5) & 0x07))
                    ec_kbd_pwr = (not bool(v78c & 0x02)) and ec_kbd_lvl > 0

                    # Decode official Monster 0x0769..0x076B RGB (0..50 -> #RRGGBB)
                    ec_hex = ""
                    if (r50 + g50 + b50) > 0:
                        mx = max(r50, g50, b50, 1)
                        # Preserve true saturation when scaling 0..50 -> 0..255
                        scale = 255.0 / 50.0 if mx >= 25 else (255.0 / mx)
                        ec_hex = f"#{min(255, int(r50 * scale)):02x}{min(255, int(g50 * scale)):02x}{min(255, int(b50 * scale)):02x}"

                    rpm1 = (f1h << 8) | f1l
                    rpm2 = (f2h << 8) | f2l
                    with _mirror_lock:
                        _mirror_bg_ec = {
                            "color": ec_hex,
                            "brightness": ec_kbd_lvl,
                            "power": ec_kbd_pwr,
                            "fanMode": ec_fan,
                            "winLock": bool(v768 & 0x01),
                            "cpuFanRpm": rpm1 if 0 <= rpm1 < 12000 else None,
                            "gpuFanRpm": rpm2 if 0 <= rpm2 < 12000 else None,
                            "cpuTempC": ctemp if 15 < ctemp < 115 else None,
                            "ts": time.monotonic(),
                        }
        except Exception:
            pass
        time.sleep(1.2)


def _ensure_mirror_bg() -> None:
    global _mirror_bg_started
    if _mirror_bg_started:
        return
    with _mirror_lock:
        if _mirror_bg_started:
            return
        _mirror_bg_started = True
        _threading.Thread(target=_mirror_bg_loop, name="M11HardwareMirror", daemon=True).start()


_change_lock = _threading.Lock()
_prev_mirror_state: dict[str, Any] | None = None
_change_seq: int = 0
_recent_changes: list[dict[str, Any]] = []


def _record_pc_change(icon: str, title: str, detail: str, part: str = "chassis") -> None:
    global _change_seq
    _change_seq += 1
    _recent_changes.insert(
        0,
        {
            "seq": _change_seq,
            "time": time.strftime("%H:%M:%S"),
            "icon": icon,
            "title": title,
            "detail": detail,
            "part": part,
        },
    )
    if len(_recent_changes) > 15:
        del _recent_changes[15:]


def _diff_and_record_changes(cur: dict[str, Any]) -> None:
    global _prev_mirror_state
    with _change_lock:
        prev = _prev_mirror_state
        _prev_mirror_state = dict(cur)
        if prev is None:
            return

        if cur["fanMode"] != prev["fanMode"]:
            lbl = {"office": "Ofis (Sessiz)", "gaming": "Oyun", "turbo": "Turbo (Max)"}.get(cur["fanMode"], cur["fanMode"])
            _record_pc_change("🌀", "Fan & Mod Işığı Değişti", lbl, "fans")

        pk = prev.get("laptopKbd") or {}
        ck = cur.get("laptopKbd") or {}
        if ck.get("power") != pk.get("power") or ck.get("brightness") != pk.get("brightness"):
            st_lbl = f"Seviye {ck.get('brightness', 0)}/4" if (ck.get("power") and ck.get("brightness", 0) > 0) else "Kapalı"
            _record_pc_change("⌨️", "Klavye Parlaklığı Değişti", st_lbl, "keyboard")
        elif ck.get("color") != pk.get("color"):
            _record_pc_change("🎨", "Klavye RGB Rengi Değişti", str(ck.get("color", "")).upper(), "keyboard")

        if abs(int(cur["brightness"]) - int(prev["brightness"])) >= 2:
            _record_pc_change("☀️", "Ekran Parlaklığı Değişti", f"%{prev['brightness']} → %{cur['brightness']}", "display")

        if cur["refreshHz"] != prev["refreshHz"]:
            _record_pc_change("🖥️", "Yenileme Hızı Değişti", f"{prev['refreshHz']}Hz → {cur['refreshHz']}Hz", "display")

        if cur["resolution"] != prev["resolution"]:
            _record_pc_change("🖥️", "Ekran Çözünürlüğü Değişti", cur["resolution"], "display")

        if cur["muted"] != prev["muted"]:
            _record_pc_change("🔇" if cur["muted"] else "🔊", "Ses Susturma", "Sessize Alındı" if cur["muted"] else f"Ses Açıldı (%{cur['volume']})", "speakers")
        elif abs(int(cur["volume"]) - int(prev["volume"])) >= 2:
            _record_pc_change("🔊", "Ses Seviyesi Değişti", f"%{prev['volume']} → %{cur['volume']}", "speakers")

        if cur["micMuted"] != prev["micMuted"]:
            _record_pc_change("🔇" if cur["micMuted"] else "🎙️", "Mikrofon Durumu", "Susturuldu" if cur["micMuted"] else "Aktif", "speakers")

        if cur["audioOutput"] and prev["audioOutput"] and cur["audioOutput"] != prev["audioOutput"]:
            _record_pc_change("🎧", "Ses Çıkışı Değişti", cur["audioOutput"], "speakers")

        if cur["batteryPlugged"] != prev["batteryPlugged"]:
            _record_pc_change("⚡" if cur["batteryPlugged"] else "🔋", "Güç Adaptörü", "Şarj Adaptörü Takıldı" if cur["batteryPlugged"] else "Prizden Çıkarıldı (Pilde)", "power")

        if cur["powerPlanGuid"] and prev["powerPlanGuid"] and cur["powerPlanGuid"] != prev["powerPlanGuid"]:
            _record_pc_change("⚡", "Güç Planı Değişti", cur["powerPlanName"], "power")

        if cur["touchpadEnabled"] != prev["touchpadEnabled"]:
            _record_pc_change("👆", "Touchpad Değişti", "Açıldı" if cur["touchpadEnabled"] else "Kapatıldı (Fn+F5)", "touchpad")

        if cur["winKeyLock"] != prev["winKeyLock"]:
            _record_pc_change("🔒" if cur["winKeyLock"] else "🔓", "Windows Tuşu", "Kilitlendi" if cur["winKeyLock"] else "Kilidi Açıldı", "keyboard")

        if cur["webcamActive"] != prev["webcamActive"]:
            _record_pc_change("📷", "Webcam Durumu", "Kamera Kullanımda" if cur["webcamActive"] else "Kamera Kapandı", "webcam")

        if cur["micActive"] != prev["micActive"]:
            _record_pc_change("🎙️", "Mikrofon Kullanımı", "Bir Uygulama Kullanıyor" if cur["micActive"] else "Serbest", "speakers")

        if cur["mouseSpeed"] != prev["mouseSpeed"]:
            _record_pc_change("🖱️", "Fare Hızı Değişti", f"{prev['mouseSpeed']}/20 → {cur['mouseSpeed']}/20", "chassis")

        # Diff physical USB ports, HDMI/DP, Ethernet, 3.5mm Jack, SD card & Bluetooth!
        p_usb = prev.get("usbMap") or {}
        c_usb = cur.get("usbMap") or {}
        for uid, ulabel in c_usb.items():
            if uid not in p_usb:
                _record_pc_change("🔌", "USB Cihaz Takıldı", ulabel, "ports")
        for uid, ulabel in p_usb.items():
            if uid not in c_usb:
                _record_pc_change("🔌", "USB Cihaz Çıkarıldı", ulabel, "ports")

        p_leds = prev.get("portLeds") or {}
        c_leds = cur.get("portLeds") or {}
        port_checks = [
            ("hdmi", "🖥️", "HDMI Monitör Bağlandı", "HDMI Monitör Çıkarıldı", "display"),
            ("minidp", "🖥️", "Mini-DP Monitör Bağlandı", "Mini-DP Monitör Çıkarıldı", "display"),
            ("rj45", "🌐", "Ethernet Kablosu Takıldı", "Ethernet Kablosu Çıkarıldı", "ports"),
            ("audio_jack", "🎧", "3.5mm Kulaklık Jakı Takıldı", "3.5mm Jak Çıkarıldı", "speakers"),
            ("sd_card", "💾", "SD Kart Takıldı", "SD Kart Çıkarıldı", "ports"),
        ]
        for k, ic, on_t, off_t, pk_name in port_checks:
            if k in p_leds and k in c_leds and bool(c_leds[k]) != bool(p_leds[k]):
                _record_pc_change(ic, on_t if c_leds[k] else off_t, "Port durumu güncellendi", pk_name)

        p_bt = set(prev.get("btNames") or [])
        c_bt = set(cur.get("btNames") or [])
        for name in sorted(c_bt - p_bt):
            _record_pc_change("🔵", "Bluetooth Bağlandı", name, "ports")
        for name in sorted(p_bt - c_bt):
            _record_pc_change("🔵", "Bluetooth Koptu", name, "ports")

        # High-temperature warning with hysteresis (fires once on crossing >=88°C, resets below 82°C)
        p_hot = bool(prev.get("highTempAlert", False))
        c_hot = bool(cur.get("highTempAlert", False))
        if c_hot and not p_hot:
            _record_pc_change("🔥", "Yüksek Sıcaklık Uyarısı", str(cur.get("highTempText") or "Turbo Fan önerilir"), "fans")


def get_temperatures_snapshot(force_gpu: bool = False) -> dict[str, Any]:
    """Return full real-time CPU, GPU, Board/ACPI & SSD temperatures + session peaks & chart history."""
    from win32_temps import build_thermal_snapshot

    _ensure_mirror_bg()
    now_m = time.monotonic()
    with _mirror_lock:
        ec_snap = dict(_mirror_bg_ec)
        bg_t = dict(_mirror_bg_temps)
    ec_fresh = bool(ec_snap) and (now_m - float(ec_snap.get("ts", 0))) < 8.0
    tz_fresh = bool(bg_t) and (now_m - float(bg_t.get("ts", 0))) < 12.0
    return build_thermal_snapshot(
        ec_cpu_c=ec_snap.get("cpuTempC") if ec_fresh else None,
        acpi_cpu_c=bg_t.get("acpiCpuC") if tz_fresh else None,
        acpi_board_c=bg_t.get("acpiBoardC") if tz_fresh else None,
        ssd_c=bg_t.get("ssdC") if tz_fresh else None,
        fan_cpu_rpm=ec_snap.get("cpuFanRpm") if ec_fresh else None,
        fan_gpu_rpm=ec_snap.get("gpuFanRpm") if ec_fresh else None,
        force_gpu=force_gpu,
    )


def get_live_mirror_snapshot(device_version: int = 0) -> dict[str, Any]:
    """Ultra-fast (<5ms, 0 subprocess spawns) two-way physical hardware state mirror + live port, temp & change tracker."""
    global _last_reg_kbd_sig, _last_reg_fan_sig, _current_fan_mode, _last_mirror_poll_ts
    from win32_ports import get_cached_pc_ports
    from win32_temps import build_thermal_snapshot

    now_m = time.monotonic()
    _last_mirror_poll_ts = now_m
    _ensure_mirror_bg()

    bat = get_battery_info()
    ac_plugged = bool(bat.get("pluggedIn", True))
    cpu_pct = get_cpu_percent()
    mem = get_memory_info()
    disp = get_display_info(include_brightness=False)
    aud = _get_master_audio("")
    is_adm = is_running_as_admin()
    ports = get_cached_pc_ports(device_version=device_version, force=False, ttl_sec=4.0)

    with _mirror_lock:
        ec_snap = dict(_mirror_bg_ec)
        bg_br = _mirror_bg_brightness
        bg_t = dict(_mirror_bg_temps)

    ec_fresh = bool(ec_snap) and (now_m - float(ec_snap.get("ts", 0))) < 5.0
    tz_fresh = bool(bg_t) and (now_m - float(bg_t.get("ts", 0))) < 12.0
    temps = build_thermal_snapshot(
        ec_cpu_c=ec_snap.get("cpuTempC") if ec_fresh else None,
        acpi_cpu_c=bg_t.get("acpiCpuC") if tz_fresh else None,
        acpi_board_c=bg_t.get("acpiBoardC") if tz_fresh else None,
        ssd_c=bg_t.get("ssdC") if tz_fresh else None,
        fan_cpu_rpm=ec_snap.get("cpuFanRpm") if ec_fresh else None,
        fan_gpu_rpm=ec_snap.get("gpuFanRpm") if ec_fresh else None,
    )

    # 1. Two-way Physical Keyboard RGB & Brightness Sync (EC primary when Admin + Registry instant fallback!)
    kbd_grace = (now_m - _last_app_kbd_write_ts) < 1.8
    if not kbd_grace:
        reg_kbd = _read_physical_monster_kbd(ac_plugged)
        if reg_kbd:
            if (not _last_reg_kbd_sig) or (reg_kbd["sig"] != _last_reg_kbd_sig):
                _current_laptop_kbd["color"] = reg_kbd["color"]
                _current_laptop_kbd["brightness"] = reg_kbd["brightness"]
                _current_laptop_kbd["power"] = reg_kbd["power"]
                _current_laptop_kbd["mode"] = reg_kbd["mode"]
            _last_reg_kbd_sig = reg_kbd["sig"]
        if ec_fresh:
            if ec_snap.get("color"):
                _current_laptop_kbd["color"] = ec_snap["color"]
            _current_laptop_kbd["brightness"] = int(ec_snap.get("brightness", _current_laptop_kbd["brightness"]))
            _current_laptop_kbd["power"] = bool(ec_snap.get("power", False))

    # 2. Two-way Physical Fan & Power-Button Mode LED Sync (EC primary when Admin + MainOption/Registry fallback!)
    fan_grace = (now_m - _last_app_fan_write_ts) < 1.8
    if not fan_grace:
        phys_fan, fan_sig = _read_physical_fan_mode()
        if phys_fan:
            if (not _last_reg_fan_sig) or (fan_sig != _last_reg_fan_sig):
                _current_fan_mode = phys_fan
            _last_reg_fan_sig = fan_sig
        if ec_fresh and ec_snap.get("fanMode"):
            _current_fan_mode = str(ec_snap["fanMode"])

    # 3. Physical WinKeyLock, TouchpadToggle, CapsLock, NumLock, Webcam/Mic Active, Power Scheme, Mouse Speed
    reg_win_lock = bool(int(_read_reg_val(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OEM\GamingCenter2\MySetting", "WinKeyLock", 0) or 0))
    win_lock = bool(ec_snap.get("winLock", reg_win_lock)) if ec_fresh else reg_win_lock
    tp_on = bool(int(_read_reg_val(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OEM\GamingCenter2\MySetting", "TouchpadToggle", 1) or 1))
    caps_on = bool(user32.GetKeyState(0x14) & 1)
    num_on = bool(user32.GetKeyState(0x90) & 1)
    webcam_on = _is_webcam_in_use_fast()
    mic_active = _is_mic_in_use_fast()
    pwr_guid, pwr_name = _get_active_power_scheme_fast()
    mouse_spd = _get_mouse_speed_fast()

    br_val = bg_br if bg_br is not None else (disp.get("brightness") if disp.get("brightness") is not None else 85)
    fan_mode = _current_fan_mode if _current_fan_mode in ("office", "gaming", "turbo") else "gaming"
    res_str = f"{disp.get('width', 1920)}x{disp.get('height', 1080)}"
    audio_meta = ports.get("audio") or {}
    usb_devs = ports.get("usbDevices") or []
    bt_devs = ports.get("bluetoothDevices") or []

    # Hysteresis for high-temp alert
    prev_hot = bool((_prev_mirror_state or {}).get("highTempAlert", False))
    cpu_t_val = temps.get("cpuC")
    gpu_t_val = temps.get("gpuC")
    max_now = max([v for v in (cpu_t_val, gpu_t_val) if v is not None] or [0])
    high_alert = (max_now >= 88) or (prev_hot and max_now >= 82)
    hot_txt = f"CPU {round(cpu_t_val)}°C" if (cpu_t_val is not None and cpu_t_val >= 88) else (f"GPU {round(gpu_t_val)}°C" if (gpu_t_val is not None and gpu_t_val >= 88) else "")

    _diff_and_record_changes({
        "fanMode": fan_mode,
        "laptopKbd": dict(_current_laptop_kbd),
        "brightness": int(br_val),
        "refreshHz": int(disp.get("refreshHz", 144)),
        "resolution": res_str,
        "volume": int(aud.get("volume", 50)),
        "muted": bool(aud.get("muted", False)),
        "micMuted": bool(audio_meta.get("micMuted", False)),
        "audioOutput": str(audio_meta.get("defaultOutput") or ""),
        "batteryPlugged": ac_plugged,
        "powerPlanGuid": pwr_guid,
        "powerPlanName": pwr_name,
        "touchpadEnabled": tp_on,
        "winKeyLock": win_lock,
        "webcamActive": webcam_on,
        "micActive": mic_active,
        "mouseSpeed": mouse_spd,
        "usbMap": {u["id"]: f"{u['name']} ({u['portLabel']})" for u in usb_devs},
        "portLeds": dict(ports.get("leds") or {}),
        "btNames": [b["name"] for b in bt_devs],
        "highTempAlert": high_alert,
        "highTempText": f"{hot_txt} — Turbo Fan önerilir!" if hot_txt else "",
    })

    with _change_lock:
        changes_copy = list(_recent_changes[:10])
        cseq = _change_seq

    return {
        "ok": True,
        "isAdmin": is_adm,
        "ecActive": is_adm and ec_fresh,
        "deviceVersion": device_version,
        "cpuPercent": cpu_pct,
        "ramPercent": mem.get("percent", 0),
        "ramUsedGb": mem.get("usedGb", 0.0),
        "ramTotalGb": mem.get("totalGb", 0.0),
        "batteryPercent": bat.get("percent", 100),
        "batteryPlugged": ac_plugged,
        "batteryText": bat.get("remainingText", ""),
        "powerPlanGuid": pwr_guid,
        "powerPlanName": pwr_name,
        "brightness": int(br_val),
        "refreshHz": int(disp.get("refreshHz", 144)),
        "resolution": res_str,
        "volume": int(aud.get("volume", 50)),
        "muted": bool(aud.get("muted", False)),
        "micMuted": bool(audio_meta.get("micMuted", False)),
        "audioOutput": str(audio_meta.get("defaultOutput") or ""),
        "audioInput": str(audio_meta.get("defaultInput") or ""),
        "fanMode": fan_mode,
        "cpuFanRpm": ec_snap.get("cpuFanRpm") if ec_fresh else None,
        "gpuFanRpm": ec_snap.get("gpuFanRpm") if ec_fresh else None,
        "cpuTempC": temps.get("cpuC"),
        "gpuTempC": temps.get("gpuC"),
        "ssdTempC": temps.get("ssdC"),
        "boardTempC": temps.get("boardC"),
        "temps": temps,
        "laptopKbd": dict(_current_laptop_kbd),
        "winKeyLock": win_lock,
        "touchpadEnabled": tp_on,
        "capsLock": caps_on,
        "numLock": num_on,
        "webcamActive": webcam_on,
        "micActive": mic_active,
        "mouseSpeed": mouse_spd,
        "portsSignature": ports.get("signature", ""),
        "portsOccupied": ports.get("occupiedPhysical", 0),
        "usbCount": ports.get("usbCount", 0),
        "externalMonitorCount": ports.get("externalMonitorCount", 0),
        "portLeds": ports.get("leds") or {},
        "changeSeq": cseq,
        "recentChanges": changes_copy,
    }
