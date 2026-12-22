"""GoodbyeDPI One-Click Controller (PC Only) for Meleven driver (M11):
- Auto-detects installed GoodbyeDPI Windows service, running goodbyedpi.exe process,
  or local GoodbyeDPI / goodbyedpi-turkey folder on Desktop, Downloads, C:\\, D:\\.
- Also supports user-specified custom folder/cmd/exe path saved in %AppData%\\M11.driver\\goodbyedpi_cfg.json.
- Uses sanctioned Windows ShellExecuteW('runas') only when Admin rights are required to start/stop DPI driver.
"""
from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import subprocess
import time
from typing import Any

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
_shell32 = ctypes.WinDLL("shell32", use_last_error=True)


def _cfg_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "goodbyedpi_cfg.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "goodbyedpi_cfg.json"


def _is_admin() -> bool:
    try:
        return bool(_shell32.IsUserAnAdmin())
    except Exception:
        return False


def _is_process_running() -> bool:
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq goodbyedpi.exe", "/NH"],
            stderr=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
            timeout=2.5,
        ).decode("utf-8", errors="ignore").lower()
        return "goodbyedpi.exe" in out
    except Exception:
        return False


def _query_service_state() -> tuple[bool, bool]:
    """Return (service_exists, service_running)."""
    try:
        r = subprocess.run(
            ["sc", "query", "GoodbyeDPI"],
            capture_output=True,
            creationflags=NO_WINDOW,
            timeout=2.5,
        )
        out = (r.stdout or b"").decode("utf-8", errors="ignore") + (r.stderr or b"").decode("utf-8", errors="ignore")
        if "1060" in out:
            return (False, False)
        if "RUNNING" in out.upper():
            return (True, True)
        if "STOPPED" in out.upper() or "STATE" in out.upper() or "FAILED 5" in out.upper():
            return (True, False)
    except Exception:
        pass
    return (False, False)


def _discover_goodbyedpi_paths(saved_custom: str = "") -> tuple[str, str]:
    """Return (exe_path, cmd_path) if found on disk."""
    candidates: list[Path] = []
    if saved_custom:
        p = Path(saved_custom.strip().strip('"'))
        if p.exists():
            candidates.append(p)

    home = Path.home()
    roots = [
        Path(r"C:\GoodbyeDPI"),
        Path(r"C:\goodbyedpi"),
        Path(r"C:\goodbyedpi-turkey"),
        home / "Desktop",
        home / "Downloads",
        Path("C:/"),
        Path("D:/"),
    ]
    for root in roots:
        try:
            if not root.exists():
                continue
            if root.is_dir() and "goodbyedpi" in root.name.lower():
                candidates.append(root)
            elif root.is_dir():
                for child in root.iterdir():
                    if child.is_dir() and "goodbyedpi" in child.name.lower():
                        candidates.append(child)
        except Exception:
            continue

    found_exe = ""
    found_cmd = ""
    for cand in candidates:
        if cand.is_file():
            low = cand.name.lower()
            if low.endswith(".exe") and not found_exe:
                found_exe = str(cand)
            elif low.endswith((".cmd", ".bat")) and not found_cmd:
                found_cmd = str(cand)
            continue
        if cand.is_dir():
            for rel in (
                "x86_64/goodbyedpi.exe",
                "goodbyedpi.exe",
                "x86/goodbyedpi.exe",
            ):
                ep = cand / rel
                if ep.is_file() and not found_exe:
                    found_exe = str(ep)
            # Prefer Turkey preset cmd if present
            for pat in ("*turkey*dnsredir*.cmd", "*turkey*.cmd", "2_any_country*.cmd", "*.cmd"):
                for cp in cand.glob(pat):
                    if "service" not in cp.name.lower() and not found_cmd:
                        found_cmd = str(cp)
                        break
                if found_cmd:
                    break
        if found_exe and found_cmd:
            break
    return (found_exe, found_cmd)


class GoodbyeDpiController:
    def __init__(self) -> None:
        self._cfg_file = _cfg_path()
        self._custom_path: str = self._load_cfg()

    def _load_cfg(self) -> str:
        try:
            if self._cfg_file.is_file():
                d = json.loads(self._cfg_file.read_text(encoding="utf-8"))
                return str(d.get("customPath") or "")
        except Exception:
            pass
        return ""

    def set_custom_path(self, path_str: str) -> dict[str, Any]:
        self._custom_path = str(path_str or "").strip().strip('"')
        try:
            self._cfg_file.write_text(json.dumps({"customPath": self._custom_path}, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
        return {"ok": True, **self.get_status()}

    def get_status(self) -> dict[str, Any]:
        svc_exists, svc_run = _query_service_state()
        proc_run = _is_process_running()
        exe_path, cmd_path = _discover_goodbyedpi_paths(self._custom_path)
        running = svc_run or proc_run
        installed = svc_exists or bool(exe_path) or bool(cmd_path)
        return {
            "ok": True,
            "running": running,
            "installed": installed,
            "serviceExists": svc_exists,
            "serviceRunning": svc_run,
            "processRunning": proc_run,
            "exePath": exe_path,
            "cmdPath": cmd_path,
            "customPath": self._custom_path,
            "statusLabel": "🟢 Aktif (Çalışıyor)" if running else ("⚪ Kapalı (Hazır)" if installed else "⚠ Klasör/Servis Bulunamadı"),
        }

    def toggle(self, want_on: bool) -> dict[str, Any]:
        st = self.get_status()
        adm = _is_admin()

        if want_on:
            if st["running"]:
                return {"ok": True, "message": "GoodbyeDPI zaten çalışıyor!", **st}
            if st["serviceExists"]:
                if adm:
                    subprocess.run(["net", "start", "GoodbyeDPI"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=6)
                else:
                    _shell32.ShellExecuteW(None, "runas", "net.exe", "start GoodbyeDPI", None, 0)
                    time.sleep(1.2)
            elif st["exePath"]:
                exe = st["exePath"]
                work_dir = str(Path(exe).parent)
                args = "-5 --set-ttl 5 --dns-addr 77.88.8.8 --dns-port 1253 --dnsv6-addr 2a02:6b8::feed:0ff --dnsv6-port 1253"
                if adm:
                    subprocess.Popen([exe, *args.split()], cwd=work_dir, creationflags=NO_WINDOW)
                else:
                    _shell32.ShellExecuteW(None, "runas", exe, args, work_dir, 0)
                time.sleep(0.9)
            elif st["cmdPath"]:
                cmd = st["cmdPath"]
                _shell32.ShellExecuteW(None, "runas", "cmd.exe", f'/c "{cmd}"', str(Path(cmd).parent), 0)
                time.sleep(1.0)
            else:
                return {
                    "ok": False,
                    "error": "GoodbyeDPI klasörü veya servisi bulunamadı. Aşağıya kurulu klasör yolunu yapıştırıp kaydet!",
                    **st,
                }
            new_st = self.get_status()
            return {
                "ok": True,
                "message": "🟢 GoodbyeDPI başlatıldı!" if new_st["running"] else "Başlatma komutu gönderildi (UAC iznini onayla).",
                **new_st,
            }

        # Stop GoodbyeDPI (service + process)
        stop_cmd = '/c "net stop GoodbyeDPI >nul 2>&1 & taskkill /F /IM goodbyedpi.exe >nul 2>&1"'
        if adm:
            subprocess.run(["cmd.exe", "/c", "net stop GoodbyeDPI & taskkill /F /IM goodbyedpi.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, timeout=6)
        else:
            _shell32.ShellExecuteW(None, "runas", "cmd.exe", stop_cmd, None, 0)
            time.sleep(1.1)
        new_st = self.get_status()
        return {
            "ok": True,
            "message": "⚪ GoodbyeDPI kapatıldı." if not new_st["running"] else "Durdurma komutu gönderildi (UAC iznini onayla).",
            **new_st,
        }


GOODBYEDPI = GoodbyeDpiController()
