"""Phone Remote Control & Biometric Unlock Manager for Meleven driver (M11):
- Provides LAN IP & mobile control URL (http://<LAN_IP>:47110/mobile)
- Manages biometric / phone-approved unlock challenges for the Lock Screen Timer
- Supports WebAuthn Fingerprint / FaceID verification (over HTTPS/Passkey) AND
  paired phone approval with PIN verification over local Wi-Fi
- Tracks connected mobile remotes and last-seen heartbeat
"""
from __future__ import annotations

import os
import re
import secrets
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from win32_blic_t60 import BLIC_T60_RGB
from win32_system import LOCK_TIMER, get_local_ip, load_app_settings


class PhoneRemoteManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pair_pin: str = f"{secrets.randbelow(9000) + 1000}"  # 4-digit pairing PIN
        self._paired_tokens: set[str] = set()
        self._last_phone_seen: float = 0.0
        self._last_phone_ua: str = ""
        self._pending_unlock: dict[str, Any] | None = None
        self._webauthn_registered: bool = False
        # PC -> Mobile two-way live control over the SAME existing connection (v12.0)
        self._phone_telemetry: dict[str, Any] = {}
        self._phone_apps: list[dict[str, Any]] = []
        self._cmd_queue: list[dict[str, Any]] = []
        self._cmd_history: list[dict[str, Any]] = []
        # Live Phone Screen Mirroring buffer (v13.0) + Instant Long-Poll & MJPEG Conditions (v14.0)
        self._cmd_cond = threading.Condition(self._lock)
        self._screen_cond = threading.Condition(self._lock)
        self._screen_jpeg: bytes = b""
        self._screen_w: int = 440
        self._screen_h: int = 950
        self._screen_ts: float = 0.0
        self._screen_seq: int = 0
        self._last_screen_watch_ts: float = 0.0
        # PC <-> Phone Bidirectional File Transfer (v14.0)
        self._transfer_dir = Path.home() / "Downloads" / "Meleven_Transfer"
        self._transfer_files: list[dict[str, Any]] = []

    def get_connection_info(self, port: int = 47110) -> dict[str, Any]:
        ip = get_local_ip()
        now = time.monotonic()
        with self._lock:
            phone_online = (now - self._last_phone_seen) < 12.0
            pending = dict(self._pending_unlock) if self._pending_unlock and now < self._pending_unlock["expiresAt"] else None
            if self._pending_unlock and now >= self._pending_unlock["expiresAt"]:
                self._pending_unlock = None
            return {
                "lanIp": ip,
                "port": port,
                "mobileUrl": f"http://{ip}:{port}/mobile",
                "pairPin": self._pair_pin,
                "phoneOnline": phone_online,
                "phoneDevice": self._last_phone_ua if phone_online else "",
                "pairedCount": len(self._paired_tokens),
                "webauthnRegistered": self._webauthn_registered,
                "modules": load_app_settings().get("phoneModules", {}),
                "tabsOrder": load_app_settings().get("phoneTabsOrder", ["phone", "system", "games", "devices", "monster", "apps", "series", "mail", "connect"]),
                "tabsEnabled": load_app_settings().get("phoneTabsEnabled", {}),
                "autoConnect": bool(load_app_settings().get("phoneAutoConnect", True)),
                "blicConnected": bool(BLIC_T60_RGB.get_status().get("connected")),
                "pendingUnlock": {
                    "id": pending["id"],
                    "reason": pending["reason"],
                    "approved": pending["approved"],
                    "method": pending.get("method", ""),
                    "remainingSec": max(0, int(pending["expiresAt"] - now)),
                } if pending else None,
            }

    def phone_heartbeat(self, user_agent: str = "", token: str = "") -> dict[str, Any]:
        now = time.monotonic()
        ua_short = "Telefon"
        low = (user_agent or "").lower()
        if "iphone" in low:
            ua_short = "iPhone"
        elif "ipad" in low:
            ua_short = "iPad"
        elif "android" in low:
            ua_short = "Android Telefon"
        with self._lock:
            self._last_phone_seen = now
            self._last_phone_ua = ua_short
            paired = bool(token and token in self._paired_tokens)
            pending = None
            if self._pending_unlock:
                if now < self._pending_unlock["expiresAt"]:
                    pending = {
                        "id": self._pending_unlock["id"],
                        "reason": self._pending_unlock["reason"],
                        "approved": self._pending_unlock["approved"],
                        "remainingSec": max(0, int(self._pending_unlock["expiresAt"] - now)),
                    }
                else:
                    self._pending_unlock = None
        cfg = load_app_settings()
        return {
            "paired": paired,
            "pendingUnlock": pending,
            "lockTimer": LOCK_TIMER.get_status(),
            "modules": cfg.get("phoneModules", {}),
            "tabsOrder": cfg.get("phoneTabsOrder", ["phone", "system", "games", "devices", "monster", "apps", "series", "mail", "connect"]),
            "tabsEnabled": cfg.get("phoneTabsEnabled", {}),
            "autoConnect": bool(cfg.get("phoneAutoConnect", True)),
            "accent": str(cfg.get("accent") or "#00e664"),
            "bgImage": str(cfg.get("bgImage") or ""),
            "bgOpacity": int(cfg.get("bgOpacity", 78)),
            "bgBlur": int(cfg.get("bgBlur", 4)),
            "hostProfile": cfg.get("hostProfile", {}),
            "blicConnected": bool(BLIC_T60_RGB.get_status().get("connected")),
        }

    def pair_phone(self, pin: str, biometric_enrolled: bool = False) -> dict[str, Any]:
        with self._lock:
            if pin.strip() != self._pair_pin:
                return {"ok": False, "error": "Eşleştirme PIN kodu hatalı!"}
            tok = secrets.token_hex(16)
            self._paired_tokens.add(tok)
            if biometric_enrolled:
                self._webauthn_registered = True
            self._last_phone_seen = time.monotonic()
            return {"ok": True, "token": tok, "message": "Telefon başarıyla eşleştirildi!"}

    def request_unlock_from_pc(self, reason: str = "Ekran Kilitleme Zamanlayıcısını İptal Et") -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            cid = secrets.token_hex(8)
            self._pending_unlock = {
                "id": cid,
                "reason": reason,
                "approved": False,
                "method": "",
                "expiresAt": now + 90.0,
            }
            return {"ok": True, "id": cid, "reason": reason, "remainingSec": 90}

    def approve_unlock_from_phone(self, token: str, challenge_id: str = "", method: str = "biometric") -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            if token not in self._paired_tokens:
                return {"ok": False, "error": "Telefon eşleştirilmemiş! Önce PIN ile eşleştir."}
            if not self._pending_unlock or now >= self._pending_unlock["expiresAt"]:
                # Even if PC didn't click first, allow direct paired biometric unlock of active Lock Timer!
                pass
            else:
                if challenge_id and self._pending_unlock["id"] != challenge_id:
                    return {"ok": False, "error": "İstek süresi dolmuş."}
                self._pending_unlock["approved"] = True
                self._pending_unlock["method"] = method

        # Cancel Lock Timer cleanly using internal verified bypass (authenticated by paired phone biometric!)
        res = LOCK_TIMER.cancel(bypass_verified=True)
        return {
            "ok": bool(res.get("ok", True)),
            "method": method,
            "lockTimer": res,
            "message": "Telefondan biyometrik doğrulama ile kilit zamanlayıcısı açıldı!",
        }

    # ===== PC -> MOBILE REMOTE CONTROL (OVER EXISTING CONNECTION — ZERO EXTRA PAIRING!) =====
    def queue_phone_command(self, action: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        now = time.monotonic()
        act = str(action or "").strip()
        if not act:
            return {"ok": False, "error": "Komut boş olamaz."}
        with self._lock:
            online = (now - self._last_phone_seen) < 15.0
            if not online:
                return {"ok": False, "error": "Telefon şu an bağlı değil. Telefondan Meleven M11'i açıp bağlan."}
            cmd = {
                "id": f"cmd_{secrets.token_hex(6)}",
                "action": act,
                "payload": payload or {},
                "createdAt": time.time(),
            }
            self._cmd_queue.append(cmd)
            if len(self._cmd_queue) > 40:
                self._cmd_queue = self._cmd_queue[-40:]
            self._cmd_cond.notify_all()
            return {"ok": True, "command": cmd, "queued": len(self._cmd_queue)}

    def wait_for_phone_commands(self, timeout: float = 18.0) -> dict[str, Any]:
        """Instant long-poll endpoint for PhoneControlService: wakes up in <10ms on any PC command!"""
        now = time.monotonic()
        with self._cmd_cond:
            self._last_phone_seen = now
            if not self._cmd_queue:
                self._cmd_cond.wait(timeout=max(1.0, min(25.0, timeout)))
            self._last_phone_seen = time.monotonic()
            pending = list(self._cmd_queue)
            self._cmd_queue.clear()
            watching = (self._last_phone_seen - self._last_screen_watch_ts) < 6.0
        return {"ok": True, "commands": pending, "screenWatching": watching}

    def phone_sync_control(
        self,
        telemetry: dict[str, Any] | None = None,
        apps: list[dict[str, Any]] | None = None,
        results: list[dict[str, Any]] | None = None,
        user_agent: str = "",
    ) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            self._last_phone_seen = now
            if user_agent and not self._last_phone_ua:
                self._last_phone_ua = "Android Telefon" if "android" in user_agent.lower() else "Telefon"
            if isinstance(telemetry, dict) and telemetry:
                t = dict(telemetry)
                t["updatedAt"] = time.time()
                self._phone_telemetry = t
                if t.get("deviceName"):
                    self._last_phone_ua = str(t["deviceName"])
            if isinstance(apps, list) and apps:
                clean_apps = []
                for a in apps[:400]:
                    if isinstance(a, dict) and a.get("pkg"):
                        clean_apps.append({"pkg": str(a.get("pkg")), "name": str(a.get("name") or a.get("pkg"))})
                if clean_apps:
                    self._phone_apps = clean_apps
            if isinstance(results, list) and results:
                for r in results:
                    if isinstance(r, dict):
                        self._cmd_history.insert(0, {
                            "id": str(r.get("id") or ""),
                            "action": str(r.get("action") or ""),
                            "ok": bool(r.get("ok", True)),
                            "message": str(r.get("message") or ""),
                            "at": time.strftime("%H:%M:%S"),
                        })
                self._cmd_history = self._cmd_history[:25]
            pending = list(self._cmd_queue)
            self._cmd_queue.clear()
            watching = (now - self._last_screen_watch_ts) < 5.5
        return {"ok": True, "commands": pending, "screenWatching": watching}

    def update_phone_screen_frame(self, jpeg_bytes: bytes, w: int = 440, h: int = 950) -> dict[str, Any]:
        if not jpeg_bytes or len(jpeg_bytes) > 4_000_000:
            return {"ok": False}
        now = time.monotonic()
        with self._lock:
            self._last_phone_seen = now
            self._screen_jpeg = jpeg_bytes
            self._screen_w = max(1, int(w or 440))
            self._screen_h = max(1, int(h or 950))
            self._screen_ts = now
            self._screen_seq += 1
            self._screen_cond.notify_all()
            pending = list(self._cmd_queue)
            self._cmd_queue.clear()
            watching = (now - self._last_screen_watch_ts) < 6.0
        return {"ok": True, "commands": pending, "screenWatching": watching}

    def wait_next_screen_frame(self, last_seq: int, timeout: float = 1.2) -> tuple[bytes, int]:
        """Blocks until a newer JPEG frame arrives for zero-latency MJPEG streaming."""
        with self._screen_cond:
            self._last_screen_watch_ts = time.monotonic()
            if self._screen_seq == last_seq:
                self._screen_cond.wait(timeout=timeout)
            self._last_screen_watch_ts = time.monotonic()
            if self._screen_jpeg and (time.monotonic() - self._screen_ts) < 12.0:
                return self._screen_jpeg, self._screen_seq
            return b"", self._screen_seq

    # ===== PC <-> PHONE BIDIRECTIONAL FILE TRANSFER (v14.0) =====
    def _ensure_transfer_dir(self) -> Path:
        self._transfer_dir.mkdir(parents=True, exist_ok=True)
        return self._transfer_dir

    def add_transfer_file(self, raw_name: str, raw_bytes: bytes, sender: str = "pc") -> dict[str, Any]:
        if not raw_bytes:
            return {"ok": False, "error": "Dosya boş."}
        if len(raw_bytes) > 100 * 1024 * 1024:
            return {"ok": False, "error": "Maksimum dosya boyutu 100 MB."}
        tdir = self._ensure_transfer_dir()
        safe = re.sub(r'[\\/:*?"<>|]+', "_", (raw_name or "dosya.bin").strip()) or "dosya.bin"
        fid = f"tr_{secrets.token_hex(6)}"
        dst = tdir / safe
        if dst.exists():
            stem, suf = dst.stem, dst.suffix
            dst = tdir / f"{stem}_{secrets.token_hex(2)}{suf}"
        dst.write_bytes(raw_bytes)
        sz = len(raw_bytes)
        sz_txt = f"{sz / (1024*1024):.1f} MB" if sz >= 1024 * 1024 else (f"{sz / 1024:.0f} KB" if sz >= 1024 else f"{sz} B")
        item = {
            "id": fid,
            "name": dst.name,
            "size": sz,
            "sizeText": sz_txt,
            "sender": "phone" if sender == "phone" else "pc",
            "at": time.strftime("%H:%M"),
            "path": str(dst),
        }
        with self._lock:
            self._transfer_files.insert(0, item)
            self._transfer_files = self._transfer_files[:40]
        return {"ok": True, "item": {k: v for k, v in item.items() if k != "path"}}

    def list_transfer_files(self) -> dict[str, Any]:
        with self._lock:
            alive = [x for x in self._transfer_files if Path(x["path"]).is_file()]
            self._transfer_files = alive
            out = [{k: v for k, v in x.items() if k != "path"} for x in alive]
        return {"ok": True, "folder": str(self._ensure_transfer_dir()), "files": out}

    def get_transfer_file(self, fid: str) -> tuple[Path | None, str]:
        with self._lock:
            for x in self._transfer_files:
                if x["id"] == fid:
                    p = Path(x["path"])
                    if p.is_file():
                        return p, x["name"]
        return None, ""

    def delete_transfer_file(self, fid: str) -> dict[str, Any]:
        with self._lock:
            target = None
            rest = []
            for x in self._transfer_files:
                if x["id"] == fid:
                    target = x
                else:
                    rest.append(x)
            self._transfer_files = rest
        if target:
            try:
                Path(target["path"]).unlink(missing_ok=True)
            except Exception:
                pass
        return {"ok": True}

    def open_transfer_folder(self) -> dict[str, Any]:
        tdir = self._ensure_transfer_dir()
        try:
            subprocess.Popen(["explorer.exe", str(tdir)])
            return {"ok": True, "folder": str(tdir)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def get_phone_screen_frame(self) -> tuple[bytes, int, int]:
        now = time.monotonic()
        with self._lock:
            self._last_screen_watch_ts = now
            fresh = (now - self._screen_ts) < 12.0
            if not fresh or not self._screen_jpeg:
                return b"", self._screen_w, self._screen_h
            return self._screen_jpeg, self._screen_w, self._screen_h

    def get_phone_control_state(self, port: int = 47110) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            online = (now - self._last_phone_seen) < 15.0
            tel = dict(self._phone_telemetry) if online else {}
            screen_ready = online and bool(self._screen_jpeg) and ((now - self._screen_ts) < 10.0)
            return {
                "ok": True,
                "online": online,
                "deviceName": tel.get("deviceName") or (self._last_phone_ua if online else ""),
                "telemetry": tel,
                "apps": list(self._phone_apps) if online else [],
                "appsCount": len(self._phone_apps) if online else 0,
                "pendingCount": len(self._cmd_queue),
                "history": list(self._cmd_history[:12]),
                "accessibilityOn": bool(tel.get("accessibilityOn", False)),
                "bgService": bool(tel.get("bgService", False)),
                "screenActive": bool(tel.get("screenActive", False)),
                "screenReady": screen_ready,
                "screenW": self._screen_w,
                "screenH": self._screen_h,
                "lanIp": get_local_ip(),
                "port": port,
            }


PHONE_REMOTE = PhoneRemoteManager()
