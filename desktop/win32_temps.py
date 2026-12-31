"""Ultra-fast (<1ms warm, 0 extra processes) hardware temperature telemetry for Meleven Driver (M11):
- GPU Temperature, Utilization, VRAM & Clock via native Windows nvml.dll (ctypes, works WITHOUT Admin!)
  with automatic nvidia-smi fallback.
- Combines CPU Temperature (Monster EC 0x043E primary when Admin + Windows ACPI ThermalZoneInformation
  \\_TZ.TZ00 / \\_SB.ECTZ when non-Admin — works on ANY Windows laptop/PC!),
  GPU Temperature, SSD/NVMe Temperature, ACPI/Board Temperature, and Fan RPMs.
- Maintains session peak temperatures and a compact 36-point rolling timeline for the live SVG chart.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import subprocess
import threading
import time
from typing import Any

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


class _NvmlUtilization(ctypes.Structure):
    _fields_ = [("gpu", wintypes.UINT), ("memory", wintypes.UINT)]


class _NvmlMemory(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


_NVML_LOCK = threading.Lock()
_NVML_DLL: Any = None
_NVML_INIT_TRIED = False
_NVML_DEV: ctypes.c_void_p | None = None
_GPU_CACHE: dict[str, Any] = {}
_GPU_CACHE_TS: float = 0.0


def _ensure_nvml() -> bool:
    global _NVML_DLL, _NVML_INIT_TRIED, _NVML_DEV
    if _NVML_DEV is not None:
        return True
    if _NVML_INIT_TRIED:
        return False
    _NVML_INIT_TRIED = True
    candidates = [
        r"C:\Windows\System32\nvml.dll",
        r"C:\Program Files\NVIDIA Corporation\NVSMI\nvml.dll",
    ]
    dll_path = next((p for p in candidates if os.path.isfile(p)), "")
    if not dll_path:
        return False
    try:
        dll = ctypes.WinDLL(dll_path)
        if dll.nvmlInit_v2() != 0:
            return False
        dev = ctypes.c_void_p(0)
        if dll.nvmlDeviceGetHandleByIndex_v2(0, ctypes.byref(dev)) != 0 or not dev.value:
            dll.nvmlShutdown()
            return False
        _NVML_DLL = dll
        _NVML_DEV = dev
        return True
    except Exception:
        return False


def get_gpu_thermal_fast(ttl_sec: float = 5.0, force: bool = False) -> dict[str, Any]:
    """Read real NVIDIA GPU temp/util/VRAM/clock in <0.5ms via native nvml.dll (cached 5s to stay cool & quiet)."""
    global _GPU_CACHE, _GPU_CACHE_TS
    now = time.monotonic()
    with _NVML_LOCK:
        if not force and _GPU_CACHE and (now - _GPU_CACHE_TS) < ttl_sec:
            return dict(_GPU_CACHE)

        info: dict[str, Any] = {
            "available": False,
            "name": "",
            "tempC": None,
            "utilPct": 0,
            "memUsedMb": 0,
            "memTotalMb": 0,
            "clockMhz": 0,
        }

        if _ensure_nvml() and _NVML_DLL is not None and _NVML_DEV is not None:
            try:
                nbuf = ctypes.create_string_buffer(96)
                _NVML_DLL.nvmlDeviceGetName(_NVML_DEV, nbuf, 96)
                tval = wintypes.UINT(0)
                t_ok = _NVML_DLL.nvmlDeviceGetTemperature(_NVML_DEV, 0, ctypes.byref(tval))
                util = _NvmlUtilization()
                u_ok = _NVML_DLL.nvmlDeviceGetUtilizationRates(_NVML_DEV, ctypes.byref(util))
                mem = _NvmlMemory()
                m_ok = _NVML_DLL.nvmlDeviceGetMemoryInfo(_NVML_DEV, ctypes.byref(mem))
                clk = wintypes.UINT(0)
                c_ok = _NVML_DLL.nvmlDeviceGetClockInfo(_NVML_DEV, 0, ctypes.byref(clk))
                info = {
                    "available": True,
                    "name": nbuf.value.decode("utf-8", errors="ignore").strip(),
                    "tempC": int(tval.value) if (t_ok == 0 and 10 <= int(tval.value) <= 115) else None,
                    "utilPct": int(util.gpu) if u_ok == 0 else 0,
                    "memUsedMb": int(mem.used // (1024 * 1024)) if m_ok == 0 else 0,
                    "memTotalMb": int(mem.total // (1024 * 1024)) if m_ok == 0 else 0,
                    "clockMhz": int(clk.value) if c_ok == 0 else 0,
                }
            except Exception:
                pass

        # Fallback to nvidia-smi only if NVML unavailable
        if not info["available"]:
            try:
                out = subprocess.check_output(
                    [
                        "nvidia-smi",
                        "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total,clocks.gr",
                        "--format=csv,noheader,nounits",
                    ],
                    stderr=subprocess.DEVNULL,
                    creationflags=NO_WINDOW,
                    timeout=2.0,
                ).decode("utf-8", errors="ignore").strip()
                if out:
                    p = [x.strip() for x in out.splitlines()[0].split(",")]
                    if len(p) >= 6:
                        info = {
                            "available": True,
                            "name": p[0],
                            "tempC": int(float(p[1])) if p[1].replace(".", "").isdigit() else None,
                            "utilPct": int(float(p[2])) if p[2].replace(".", "").isdigit() else 0,
                            "memUsedMb": int(float(p[3])) if p[3].replace(".", "").isdigit() else 0,
                            "memTotalMb": int(float(p[4])) if p[4].replace(".", "").isdigit() else 0,
                            "clockMhz": int(float(p[5])) if p[5].replace(".", "").isdigit() else 0,
                        }
            except Exception:
                pass

        _GPU_CACHE = info
        _GPU_CACHE_TS = now
        return dict(info)


def classify_temp(temp_c: float | int | None, is_ssd: bool = False) -> dict[str, str]:
    if temp_c is None:
        return {"level": "unknown", "label": "Ölçülüyor", "color": "#6c8075"}
    t = float(temp_c)
    if is_ssd:
        if t < 45:
            return {"level": "cool", "label": "❄️ Serin", "color": "#38bdf8"}
        if t < 60:
            return {"level": "normal", "label": "✅ Normal", "color": "#00e664"}
        if t < 72:
            return {"level": "warm", "label": "🟠 Sıcak", "color": "#f59e0b"}
        return {"level": "hot", "label": "🔥 Yüksek", "color": "#ff4d6d"}
    if t < 50:
        return {"level": "cool", "label": "❄️ Serin", "color": "#38bdf8"}
    if t < 72:
        return {"level": "normal", "label": "✅ Normal", "color": "#00e664"}
    if t < 85:
        return {"level": "warm", "label": "🟠 Sıcak", "color": "#f59e0b"}
    return {"level": "hot", "label": "🔥 Yüksek", "color": "#ff4d6d"}


_HIST_LOCK = threading.Lock()
_CPU_MAX_C: float | None = None
_GPU_MAX_C: float | None = None
_TEMP_HISTORY: list[dict[str, Any]] = []
_LAST_HIST_TS: float = 0.0


def build_thermal_snapshot(
    ec_cpu_c: float | int | None = None,
    acpi_cpu_c: float | int | None = None,
    acpi_board_c: float | int | None = None,
    ssd_c: float | int | None = None,
    ssd_name: str = "",
    fan_cpu_rpm: int | None = None,
    fan_gpu_rpm: int | None = None,
    force_gpu: bool = False,
) -> dict[str, Any]:
    """Build complete unified thermal snapshot + update session peaks & 36-point rolling chart history."""
    global _CPU_MAX_C, _GPU_MAX_C, _LAST_HIST_TS

    gpu = get_gpu_thermal_fast(ttl_sec=4.5, force=force_gpu)
    gpu_c = gpu.get("tempC")

    if ec_cpu_c is not None and 15 <= float(ec_cpu_c) <= 115:
        cpu_c: float | None = round(float(ec_cpu_c), 1)
        cpu_src = "Monster EC Sensörü"
    elif acpi_cpu_c is not None and 15 <= float(acpi_cpu_c) <= 115:
        cpu_c = round(float(acpi_cpu_c), 1)
        cpu_src = "ACPI Termal Sensör"
    else:
        cpu_c = None
        cpu_src = "Bekleniyor"

    board_c = round(float(acpi_board_c), 1) if (acpi_board_c is not None and 15 <= float(acpi_board_c) <= 115) else None
    ssd_val = round(float(ssd_c), 1) if (ssd_c is not None and 10 <= float(ssd_c) <= 100) else None

    now = time.monotonic()
    with _HIST_LOCK:
        if cpu_c is not None:
            _CPU_MAX_C = max(_CPU_MAX_C, cpu_c) if _CPU_MAX_C is not None else cpu_c
        if gpu_c is not None:
            _GPU_MAX_C = max(_GPU_MAX_C, float(gpu_c)) if _GPU_MAX_C is not None else float(gpu_c)
        if (now - _LAST_HIST_TS) >= 2.0 and (cpu_c is not None or gpu_c is not None):
            _LAST_HIST_TS = now
            _TEMP_HISTORY.append({
                "t": time.strftime("%H:%M:%S"),
                "cpu": round(cpu_c) if cpu_c is not None else None,
                "gpu": round(float(gpu_c)) if gpu_c is not None else None,
            })
            if len(_TEMP_HISTORY) > 36:
                del _TEMP_HISTORY[:-36]
        hist_copy = list(_TEMP_HISTORY)
        c_max = _CPU_MAX_C
        g_max = _GPU_MAX_C

    return {
        "ok": True,
        "cpuC": cpu_c,
        "cpuSource": cpu_src,
        "cpuMaxC": c_max,
        "cpuStatus": classify_temp(cpu_c),
        "gpuC": gpu_c,
        "gpuName": gpu.get("name") or "GPU",
        "gpuUtilPct": gpu.get("utilPct", 0),
        "gpuMemUsedMb": gpu.get("memUsedMb", 0),
        "gpuMemTotalMb": gpu.get("memTotalMb", 0),
        "gpuClockMhz": gpu.get("clockMhz", 0),
        "gpuMaxC": g_max,
        "gpuStatus": classify_temp(gpu_c),
        "boardC": board_c,
        "boardStatus": classify_temp(board_c),
        "ssdC": ssd_val,
        "ssdName": ssd_name or "NVMe SSD",
        "ssdStatus": classify_temp(ssd_val, is_ssd=True),
        "fanCpuRpm": fan_cpu_rpm,
        "fanGpuRpm": fan_gpu_rpm,
        "history": hist_copy,
    }
