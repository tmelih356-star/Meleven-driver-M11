from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

from storage import get_app_folder


def _safe_data_dir() -> Path:
    try:
        p = get_app_folder()
        p.mkdir(parents=True, exist_ok=True)
        return p
    except Exception:
        p = Path(__file__).parent / ".data"
        p.mkdir(parents=True, exist_ok=True)
        return p

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CLOUDFLARED_DL_URL = "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
TUNNEL_URL_RE = re.compile(r"https://[a-zA-Z0-9\-]+\.trycloudflare\.com")


def _detect_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class RemoteAccessManager:
    """Internet Remote Access & Saved Device Discovery (Cloudflare Quick Tunnel + Signed ntfy Beacon)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path: Path = _safe_data_dir() / "remote_access.json"
        self._cfg: dict[str, Any] = self._load()
        self._proc: subprocess.Popen | None = None
        self._tunnel_url: str = ""
        self._status: str = "stopped"  # stopped | downloading | starting | active | error
        self._error: str = ""
        self._port: int = 47110
        self._beacon_stop = threading.Event()

    def _load(self) -> dict[str, Any]:
        try:
            if self._path.is_file():
                d = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(d, dict) and d.get("deviceId") and d.get("remoteSecret"):
                    return d
        except Exception:
            pass
        host = socket.gethostname() or "Meleven-PC"
        cfg = {
            "deviceId": f"M11-{secrets.token_hex(2).upper()}-{secrets.token_hex(2).upper()}",
            "deviceName": host,
            "remoteSecret": secrets.token_hex(16),
            "autoStart": False,
            "customRemoteUrl": "",
        }
        self._save_dict(cfg)
        return cfg

    def _save_dict(self, cfg: dict[str, Any]) -> None:
        try:
            self._path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _beacon_channel(self) -> str:
        raw = f"{self._cfg['deviceId']}:{self._cfg['remoteSecret']}".encode("utf-8")
        h = hashlib.sha256(raw).hexdigest()[:24]
        return f"m11_bcn_{h}"

    def _sign_payload(self, url: str, ts: int) -> str:
        msg = f"{self._cfg['deviceId']}|{url}|{ts}".encode("utf-8")
        return hmac.new(self._cfg["remoteSecret"].encode("utf-8"), msg, hashlib.sha256).hexdigest()[:24]

    def _bin_path(self) -> Path:
        try:
            bdir = _safe_data_dir() / "bin"
            bdir.mkdir(parents=True, exist_ok=True)
            return bdir / "cloudflared.exe"
        except Exception:
            bdir = Path(__file__).parent / ".data" / "bin"
            bdir.mkdir(parents=True, exist_ok=True)
            return bdir / "cloudflared.exe"

    def _find_cloudflared(self) -> str:
        local = self._bin_path()
        if local.is_file() and local.stat().st_size > 1_000_000:
            return str(local)
        found = shutil.which("cloudflared")
        if found:
            return found
        return ""

    def _download_cloudflared(self) -> str:
        dst = self._bin_path()
        tmp = dst.with_suffix(".tmp")
        req = urllib.request.Request(CLOUDFLARED_DL_URL, headers={"User-Agent": "MelevenM11/7.0"})
        with urllib.request.urlopen(req, timeout=90) as resp, open(tmp, "wb") as f:
            shutil.copyfileobj(resp, f)
        tmp.replace(dst)
        return str(dst)

    def _publish_beacon(self, remote_url: str) -> None:
        if not remote_url:
            return
        try:
            ts = int(time.time())
            payload = json.dumps({
                "deviceId": self._cfg["deviceId"],
                "deviceName": self._cfg["deviceName"],
                "remoteUrl": remote_url,
                "lanIp": _detect_lan_ip(),
                "port": self._port,
                "ts": ts,
                "sig": self._sign_payload(remote_url, ts),
            }, ensure_ascii=False).encode("utf-8")
            ch = self._beacon_channel()
            req = urllib.request.Request(
                f"https://ntfy.sh/{ch}",
                data=payload,
                method="POST",
                headers={"Title": "M11Beacon", "User-Agent": "MelevenM11/7.0"},
            )
            with urllib.request.urlopen(req, timeout=8):
                pass
        except Exception:
            pass

    def verify_remote_key(self, candidate: str) -> bool:
        c = str(candidate or "").strip()
        if not c:
            return False
        return hmac.compare_digest(c, str(self._cfg.get("remoteSecret") or ""))

    def get_pairing_bundle(self, port: int = 47110) -> dict[str, Any]:
        self._port = port
        active_url = self._tunnel_url or str(self._cfg.get("customRemoteUrl") or "").strip()
        bundle = {
            "deviceId": self._cfg["deviceId"],
            "deviceName": self._cfg["deviceName"],
            "lanIp": _detect_lan_ip(),
            "port": port,
            "remoteUrl": active_url,
            "beaconChannel": self._beacon_channel(),
            "remoteSecret": self._cfg["remoteSecret"],
        }
        code = base64.urlsafe_b64encode(json.dumps(bundle, separators=(",", ":")).encode("utf-8")).decode("ascii")
        bundle["pairingCode"] = code
        return bundle

    def get_status(self, port: int = 47110) -> dict[str, Any]:
        self._port = port
        with self._lock:
            alive = self._proc is not None and self._proc.poll() is None
            if not alive and self._status == "active":
                self._status = "stopped"
                self._tunnel_url = ""
            active_url = self._tunnel_url or str(self._cfg.get("customRemoteUrl") or "").strip()
            bundle = self.get_pairing_bundle(port)
            return {
                "ok": True,
                "status": self._status,
                "active": bool(alive and self._tunnel_url) or bool(self._cfg.get("customRemoteUrl")),
                "tunnelUrl": active_url,
                "mobileRemoteUrl": f"{active_url}/mobile?rkey={self._cfg['remoteSecret']}" if active_url else "",
                "deviceId": self._cfg["deviceId"],
                "deviceName": self._cfg["deviceName"],
                "beaconChannel": bundle["beaconChannel"],
                "pairingCode": bundle["pairingCode"],
                "customRemoteUrl": str(self._cfg.get("customRemoteUrl") or ""),
                "autoStart": bool(self._cfg.get("autoStart")),
                "cloudflaredInstalled": bool(self._find_cloudflared()),
                "error": self._error,
            }

    def start_tunnel(self, port: int = 47110) -> dict[str, Any]:
        self._port = port
        with self._lock:
            if self._proc is not None and self._proc.poll() is None and self._tunnel_url:
                return {"ok": True, "message": "🌐 Uzaktan erişim zaten aktif!", **self.get_status(port)}
            self._error = ""
            self._status = "starting"

        threading.Thread(target=self._run_tunnel_worker, args=(port,), daemon=True).start()
        return {"ok": True, "message": "🌐 İnternet tüneli başlatılıyor (ilk seferde araç otomatik indirilir)...", **self.get_status(port)}

    def _run_tunnel_worker(self, port: int) -> None:
        try:
            exe = self._find_cloudflared()
            if not exe:
                with self._lock:
                    self._status = "downloading"
                exe = self._download_cloudflared()

            with self._lock:
                self._status = "starting"
                self._tunnel_url = ""
                self._beacon_stop.clear()

            proc = subprocess.Popen(
                [exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=NO_WINDOW,
            )
            with self._lock:
                self._proc = proc

            found_url = ""
            if proc.stdout:
                for raw_line in iter(proc.stdout.readline, b""):
                    line = raw_line.decode("utf-8", errors="ignore")
                    m = TUNNEL_URL_RE.search(line)
                    if m and not found_url:
                        found_url = m.group(0)
                        with self._lock:
                            self._tunnel_url = found_url
                            self._status = "active"
                            self._error = ""
                        self._publish_beacon(found_url)
                        threading.Thread(target=self._beacon_keepalive, args=(found_url,), daemon=True).start()
                    if proc.poll() is not None:
                        break
            with self._lock:
                if self._proc is proc:
                    self._proc = None
                    if self._status != "stopped":
                        self._status = "stopped"
                    self._tunnel_url = ""
        except Exception as e:
            with self._lock:
                self._status = "error"
                self._error = str(e)
                self._tunnel_url = ""

    def _beacon_keepalive(self, url: str) -> None:
        while not self._beacon_stop.wait(600.0):
            with self._lock:
                if self._tunnel_url != url or self._status != "active":
                    return
            self._publish_beacon(url)

    def stop_tunnel(self) -> dict[str, Any]:
        self._beacon_stop.set()
        with self._lock:
            proc = self._proc
            self._proc = None
            self._tunnel_url = ""
            self._status = "stopped"
            self._error = ""
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        return {"ok": True, "message": "Uzaktan erişim kapatıldı.", **self.get_status(self._port)}

    def save_prefs(self, data: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            if "autoStart" in data:
                self._cfg["autoStart"] = bool(data["autoStart"])
            if "customRemoteUrl" in data:
                u = str(data["customRemoteUrl"] or "").strip().rstrip("/")
                self._cfg["customRemoteUrl"] = u
                if u:
                    threading.Thread(target=self._publish_beacon, args=(u,), daemon=True).start()
            if "deviceName" in data and str(data["deviceName"]).strip():
                self._cfg["deviceName"] = str(data["deviceName"]).strip()[:40]
            self._save_dict(self._cfg)
        return {"ok": True, "message": "Uzaktan erişim ayarları kaydedildi!", **self.get_status(self._port)}


REMOTE_ACCESS = RemoteAccessManager()
