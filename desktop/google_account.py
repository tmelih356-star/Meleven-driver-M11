"""Official Google Account OAuth 2.0 (PKCE Loopback) Client for Meleven driver (M11).
Zero external dependencies (100% Python stdlib):
- Authenticates cleanly via Google OAuth 2.0 PKCE on http://127.0.0.1:47110/api/google/callback
- Persists OAuth Client config & refresh_token in %AppData%/M11.driver/
- Reads Gmail Inbox directly via Gmail REST API v1 (no App Password needed!)
- Syncs ALL followed YouTube channels automatically via YouTube Data API v3 subscriptions!
"""
from __future__ import annotations

import base64
import datetime
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from typing import Any
import urllib.error
import urllib.parse
import urllib.request

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_SCOPES = (
    "openid email profile "
    "https://www.googleapis.com/auth/gmail.readonly "
    "https://www.googleapis.com/auth/youtube.readonly"
)


def _data_dir() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _http_json(url: str, data: dict[str, Any] | None = None, headers: dict[str, str] | None = None, timeout: float = 10.0) -> dict[str, Any]:
    hdrs = {"Accept": "application/json", **(headers or {})}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=body, headers=hdrs, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="ignore")
        try:
            err_obj = json.loads(raw)
            msg = err_obj.get("error_description") or (err_obj.get("error") or {}).get("message") or str(err_obj.get("error") or raw)
        except Exception:
            msg = raw or str(exc)
        raise RuntimeError(f"Google API ({exc.code}): {msg}") from exc


def _decode_b64_part(data: str) -> str:
    if not data:
        return ""
    pad = "=" * ((4 - len(data) % 4) % 4)
    try:
        return base64.urlsafe_b64decode(data + pad).decode("utf-8", errors="ignore")
    except Exception:
        return ""


def _extract_gmail_body(payload: dict[str, Any]) -> str:
    plain, html_part = "", ""

    def walk(part: dict[str, Any]) -> None:
        nonlocal plain, html_part
        mime = (part.get("mimeType") or "").lower()
        body_data = (part.get("body") or {}).get("data") or ""
        if mime == "text/plain" and body_data and not plain:
            plain = _decode_b64_part(body_data)
        elif mime == "text/html" and body_data and not html_part:
            html_part = _decode_b64_part(body_data)
        for sub in part.get("parts") or []:
            if isinstance(sub, dict):
                walk(sub)

    walk(payload or {})
    if plain.strip():
        return plain.strip()[:4000]
    if html_part.strip():
        txt = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html_part)
        txt = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", txt)
        txt = re.sub(r"<[^>]+>", " ", txt)
        txt = re.sub(r"[ \t]+", " ", txt)
        txt = re.sub(r"\n{3,}", "\n\n", txt)
        return txt.strip()[:4000]
    return ""


def _fmt_date(hdr: str) -> str:
    if not hdr:
        return ""
    try:
        dt = parsedate_to_datetime(hdr)
        if dt.tzinfo is not None:
            dt = dt.astimezone()
        now = datetime.datetime.now(dt.tzinfo)
        return dt.strftime("%H:%M") if dt.date() == now.date() else dt.strftime("%d.%m %H:%M")
    except Exception:
        return hdr[:16]


class GoogleAccountManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cfg_path = _data_dir() / "google_oauth.json"
        self._tok_path = _data_dir() / "google_tokens.json"
        self._oauth_cfg: dict[str, str] = self._load_json(self._cfg_path, {"clientId": "", "clientSecret": ""})
        self._tokens: dict[str, Any] = self._load_json(self._tok_path, {})
        self._pending_state: str = ""
        self._pending_verifier: str = ""
        self._pending_redirect: str = ""
        self._last_error: str = ""

    def _load_json(self, path: Path, default: dict[str, Any]) -> dict[str, Any]:
        try:
            if path.exists():
                raw = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return {**default, **raw}
        except Exception:
            pass
        return dict(default)

    def _save_json(self, path: Path, data: dict[str, Any]) -> None:
        try:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def save_oauth_client(self, client_id: str, client_secret: str = "") -> dict[str, Any]:
        cid = (client_id or "").strip()
        csec = (client_secret or "").strip()
        if not cid or ".apps.googleusercontent.com" not in cid:
            return {"ok": False, "error": "Geçerli bir Google OAuth Client ID gir (...apps.googleusercontent.com)."}
        with self._lock:
            self._oauth_cfg = {"clientId": cid, "clientSecret": csec}
            self._last_error = ""
        self._save_json(self._cfg_path, self._oauth_cfg)
        return {"ok": True, "message": "Google OAuth istemcisi kaydedildi — şimdi 'Google ile Giriş Yap'a tıkla!", **self.get_status()}

    def start_auth_flow(self, port: int = 47110) -> dict[str, Any]:
        with self._lock:
            cid = (self._oauth_cfg.get("clientId") or "").strip()
        if not cid:
            return {"ok": False, "needsConfig": True, "error": "Önce Google Cloud OAuth Client ID bilgisini kaydetmelisin."}

        verifier = _b64url(secrets.token_bytes(32))
        challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
        state = secrets.token_urlsafe(16)
        redirect_uri = f"http://127.0.0.1:{port}/api/google/callback"

        with self._lock:
            self._pending_state = state
            self._pending_verifier = verifier
            self._pending_redirect = redirect_uri
            self._last_error = ""

        params = urllib.parse.urlencode({
            "client_id": cid,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": GOOGLE_SCOPES,
            "access_type": "offline",
            "prompt": "consent",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "state": state,
        })
        auth_url = f"{GOOGLE_AUTH_URL}?{params}"
        return {"ok": True, "authUrl": auth_url, "redirectUri": redirect_uri}

    def handle_oauth_callback(self, code: str, state: str, error: str = "") -> tuple[bool, str]:
        if error:
            with self._lock:
                self._last_error = f"Google girişi iptal edildi: {error}"
            return (False, self._last_error)

        with self._lock:
            expected_state = self._pending_state
            verifier = self._pending_verifier
            redirect_uri = self._pending_redirect
            cid = self._oauth_cfg.get("clientId", "")
            csec = self._oauth_cfg.get("clientSecret", "")

        if not code or not expected_state or state != expected_state:
            return (False, "Geçersiz veya süresi dolmuş OAuth doğrulama kodu.")

        payload = {
            "client_id": cid,
            "code": code,
            "code_verifier": verifier,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }
        if csec:
            payload["client_secret"] = csec

        try:
            tok = _http_json(GOOGLE_TOKEN_URL, data=payload)
            access = tok.get("access_token", "")
            if not access:
                return (False, "Google erişim anahtarı alınamadı.")
            expires_at = time.time() + int(tok.get("expires_in", 3600)) - 60
            profile = _http_json(GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {access}"})
            merged = {
                "accessToken": access,
                "refreshToken": tok.get("refresh_token") or self._tokens.get("refreshToken", ""),
                "expiresAt": expires_at,
                "email": profile.get("email", ""),
                "name": profile.get("name", ""),
                "picture": profile.get("picture", ""),
            }
            with self._lock:
                self._tokens = merged
                self._pending_state = ""
                self._last_error = ""
            self._save_json(self._tok_path, merged)
            return (True, f"Google hesabın bağlandı: {merged['email']}!")
        except Exception as exc:
            with self._lock:
                self._last_error = str(exc)
            return (False, str(exc))

    def _get_valid_access_token(self) -> str | None:
        with self._lock:
            tok = dict(self._tokens)
            cfg = dict(self._oauth_cfg)
        access = tok.get("accessToken")
        if not access:
            return None
        if time.time() < float(tok.get("expiresAt", 0)):
            return str(access)
        refresh = tok.get("refreshToken")
        cid = cfg.get("clientId")
        if not refresh or not cid:
            return str(access)
        payload = {"client_id": cid, "refresh_token": refresh, "grant_type": "refresh_token"}
        if cfg.get("clientSecret"):
            payload["client_secret"] = cfg["clientSecret"]
        try:
            res = _http_json(GOOGLE_TOKEN_URL, data=payload)
            new_access = res.get("access_token")
            if new_access:
                with self._lock:
                    self._tokens["accessToken"] = new_access
                    self._tokens["expiresAt"] = time.time() + int(res.get("expires_in", 3600)) - 60
                    self._save_json(self._tok_path, self._tokens)
                return str(new_access)
        except Exception as exc:
            with self._lock:
                self._last_error = str(exc)
        return None

    def is_connected(self) -> bool:
        with self._lock:
            return bool(self._tokens.get("accessToken") and self._tokens.get("email"))

    def disconnect(self) -> dict[str, Any]:
        with self._lock:
            self._tokens = {}
            self._last_error = ""
        try:
            if self._tok_path.exists():
                self._tok_path.unlink()
        except Exception:
            pass
        return {"ok": True, "message": "Google hesabı bağlantısı kaldırıldı.", **self.get_status()}

    def fetch_gmail_messages(self, limit: int = 20) -> list[dict[str, Any]]:
        token = self._get_valid_access_token()
        if not token:
            raise RuntimeError("Google oturumu bulunamadı.")
        hdr = {"Authorization": f"Bearer {token}"}
        lst = _http_json(f"https://gmail.googleapis.com/gmail/v1/users/me/messages?maxResults={limit}&labelIds=INBOX", headers=hdr)
        out: list[dict[str, Any]] = []
        for item in (lst.get("messages") or [])[:limit]:
            mid = item.get("id")
            if not mid:
                continue
            try:
                full = _http_json(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{mid}?format=full", headers=hdr)
                payload = full.get("payload") or {}
                headers_map = {h["name"].lower(): h["value"] for h in (payload.get("headers") or []) if "name" in h}
                frm_raw = headers_map.get("from", "")
                frm_name = re.sub(r"<[^>]+>", "", frm_raw).strip().strip('"') or frm_raw
                body = _extract_gmail_body(payload)
                labels = full.get("labelIds") or []
                out.append({
                    "uid": str(mid),
                    "subject": (headers_map.get("subject") or "(Konu Yok)")[:160],
                    "from": frm_name[:90],
                    "fromFull": frm_raw[:140],
                    "date": _fmt_date(headers_map.get("date", "")),
                    "unread": "UNREAD" in labels,
                    "snippet": (full.get("snippet") or body[:140]).strip()[:140],
                    "body": body or full.get("snippet", ""),
                })
            except Exception:
                continue
        return out

    def fetch_youtube_subscriptions(self, limit: int = 50) -> list[dict[str, str]]:
        token = self._get_valid_access_token()
        if not token:
            raise RuntimeError("Google oturumu bulunamadı.")
        hdr = {"Authorization": f"Bearer {token}"}
        url = f"https://www.googleapis.com/youtube/v3/subscriptions?part=snippet&mine=true&maxResults={min(50, limit)}&order=relevance"
        res = _http_json(url, headers=hdr)
        subs: list[dict[str, str]] = []
        for item in res.get("items") or []:
            sn = item.get("snippet") or {}
            cid = ((sn.get("resourceId") or {}).get("channelId") or "").strip()
            title = (sn.get("title") or "").strip()
            if cid:
                subs.append({"channelId": cid, "name": title or cid, "url": f"https://www.youtube.com/channel/{cid}"})
        return subs

    def get_status(self, port: int = 47110) -> dict[str, Any]:
        with self._lock:
            connected = bool(self._tokens.get("accessToken") and self._tokens.get("email"))
            return {
                "connected": connected,
                "configured": bool(self._oauth_cfg.get("clientId")),
                "clientId": self._oauth_cfg.get("clientId", ""),
                "redirectUri": f"http://127.0.0.1:{port}/api/google/callback",
                "email": self._tokens.get("email", ""),
                "name": self._tokens.get("name", ""),
                "picture": self._tokens.get("picture", ""),
                "error": self._last_error,
            }


GOOGLE_ACCOUNT = GoogleAccountManager()
