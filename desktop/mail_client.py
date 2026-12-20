"""Native IMAP Mail Client & Inbox Manager for Meleven driver (M11) — zero external dependencies.
Supports Gmail (App Password), Outlook/Hotmail, Yahoo, Yandex, iCloud, and custom IMAP SSL servers.
Persists account config in %AppData%/M11.driver/mail_config.json and notifies on newly arrived unread mail.
"""
from __future__ import annotations

import datetime
import email
from email.header import decode_header
from email.utils import parsedate_to_datetime
import imaplib
import json
import os
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable

from google_account import GOOGLE_ACCOUNT

PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "gmail":   {"label": "Gmail (Google)",       "host": "imap.gmail.com",          "port": 993},
    "outlook": {"label": "Outlook / Hotmail",    "host": "outlook.office365.com",   "port": 993},
    "yandex":  {"label": "Yandex Mail",          "host": "imap.yandex.com",         "port": 993},
    "yahoo":   {"label": "Yahoo Mail",           "host": "imap.mail.yahoo.com",     "port": 993},
    "icloud":  {"label": "iCloud Mail",          "host": "imap.mail.me.com",        "port": 993},
    "custom":  {"label": "Özel IMAP Sunucusu",   "host": "",                        "port": 993},
}


def _config_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "mail_config.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "mail_config.json"


def _decode_mime(raw: str | None) -> str:
    if not raw:
        return ""
    parts: list[str] = []
    for chunk, enc in decode_header(raw):
        if isinstance(chunk, bytes):
            try:
                parts.append(chunk.decode(enc or "utf-8", errors="ignore"))
            except Exception:
                parts.append(chunk.decode("utf-8", errors="ignore"))
        else:
            parts.append(str(chunk))
    return "".join(parts).strip()


def _strip_html(html_text: str) -> str:
    txt = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", html_text)
    txt = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", txt)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt.strip()


def _extract_body(msg: email.message.Message) -> str:
    plain = ""
    html_part = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = (part.get_content_type() or "").lower()
            disp = str(part.get("Content-Disposition") or "").lower()
            if "attachment" in disp:
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="ignore")
            except Exception:
                decoded = payload.decode("utf-8", errors="ignore")
            if ctype == "text/plain" and not plain:
                plain = decoded
            elif ctype == "text/html" and not html_part:
                html_part = decoded
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            try:
                decoded = payload.decode(charset, errors="ignore")
            except Exception:
                decoded = payload.decode("utf-8", errors="ignore")
            if (msg.get_content_type() or "").lower() == "text/html":
                html_part = decoded
            else:
                plain = decoded

    text = plain.strip() if plain.strip() else _strip_html(html_part)
    return text[:4000]


def _format_mail_date(date_hdr: str) -> str:
    if not date_hdr:
        return ""
    try:
        dt = parsedate_to_datetime(date_hdr)
        if dt.tzinfo is not None:
            dt = dt.astimezone()
        now = datetime.datetime.now(dt.tzinfo)
        if dt.date() == now.date():
            return dt.strftime("%H:%M")
        return dt.strftime("%d.%m %H:%M")
    except Exception:
        return date_hdr[:16]


class MailManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _config_path()
        self._config: dict[str, Any] = self._load_config()
        self._messages: list[dict[str, Any]] = []
        self._seen_uids: set[str] = set()
        self._bootstrapped = False
        self._last_sync = ""
        self._last_error = ""
        self._syncing = False
        self._on_new_mail: Callable[[str, str, str, str], None] | None = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._poll_loop, name="M11MailPoller", daemon=True)

    def _load_config(self) -> dict[str, Any]:
        try:
            if self._path.exists():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return raw
        except Exception:
            pass
        return {"email": "", "password": "", "provider": "gmail", "host": "imap.gmail.com", "port": 993}

    def _save_config(self) -> None:
        with self._lock:
            payload = json.dumps(self._config, ensure_ascii=False, indent=2)
        try:
            self._path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def start(self, on_new_mail: Callable[[str, str, str, str], None] | None = None) -> None:
        self._on_new_mail = on_new_mail
        if not self._thread.is_alive():
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def is_configured(self) -> bool:
        if GOOGLE_ACCOUNT.is_connected():
            return True
        with self._lock:
            return bool(self._config.get("email") and self._config.get("password") and self._config.get("host"))

    def connect_account(self, email_addr: str, password: str, provider: str = "gmail", host: str = "", port: int = 993) -> dict[str, Any]:
        addr = (email_addr or "").strip()
        pwd = (password or "").strip().replace(" ", "") if provider == "gmail" else (password or "").strip()
        prov = provider if provider in PROVIDER_PRESETS else "custom"
        imap_host = (host or "").strip() or PROVIDER_PRESETS[prov]["host"]
        imap_port = int(port or PROVIDER_PRESETS[prov]["port"] or 993)

        if not addr or "@" not in addr:
            return {"ok": False, "error": "Geçerli bir e-posta adresi gir."}
        if not pwd:
            return {"ok": False, "error": "Şifre / Uygulama Şifresi boş olamaz."}
        if not imap_host:
            return {"ok": False, "error": "IMAP sunucu adresi gerekli."}

        # Test connection immediately before saving
        try:
            conn = imaplib.IMAP4_SSL(imap_host, imap_port, timeout=10)
            try:
                conn.login(addr, pwd)
                conn.select("INBOX", readonly=True)
            finally:
                try:
                    conn.logout()
                except Exception:
                    pass
        except imaplib.IMAP4.error as exc:
            err = str(exc)
            hint = " (Gmail için normal şifre değil, Google Hesabı → Güvenlik → Uygulama Şifreleri gerekir!)" if prov == "gmail" else ""
            return {"ok": False, "error": f"Giriş reddedildi: {err}{hint}"}
        except Exception as exc:
            return {"ok": False, "error": f"Sunucuya bağlanılamadı: {exc}"}

        with self._lock:
            self._config = {"email": addr, "password": pwd, "provider": prov, "host": imap_host, "port": imap_port}
            self._seen_uids.clear()
            self._bootstrapped = False
            self._last_error = ""
        self._save_config()
        self.sync_inbox(notify=False)
        return {"ok": True, "message": f"{addr} başarıyla bağlandı!", **self.get_snapshot()}

    def disconnect_account(self) -> dict[str, Any]:
        with self._lock:
            self._config = {"email": "", "password": "", "provider": "gmail", "host": "imap.gmail.com", "port": 993}
            self._messages = []
            self._seen_uids.clear()
            self._bootstrapped = False
            self._last_sync = ""
            self._last_error = ""
        self._save_config()
        return {"ok": True, "message": "Mail hesabı bağlantısı kaldırıldı.", **self.get_snapshot()}

    def sync_inbox(self, limit: int = 22, notify: bool = True) -> dict[str, Any]:
        use_google = GOOGLE_ACCOUNT.is_connected()
        with self._lock:
            if self._syncing:
                return self.get_snapshot()
            cfg = dict(self._config)
            if not use_google and (not cfg.get("email") or not cfg.get("password") or not cfg.get("host")):
                return self.get_snapshot()
            self._syncing = True

        msgs: list[dict[str, Any]] = []
        err = ""
        if use_google:
            try:
                msgs = GOOGLE_ACCOUNT.fetch_gmail_messages(limit=limit)
            except Exception as exc:
                err = str(exc)
        else:
            try:
                conn = imaplib.IMAP4_SSL(cfg["host"], int(cfg.get("port", 993)), timeout=12)
                try:
                    conn.login(cfg["email"], cfg["password"])
                    conn.select("INBOX", readonly=True)
                    status, data = conn.uid("search", None, "ALL")
                    uids = (data[0].split() if status == "OK" and data and data[0] else [])
                    latest_uids = list(reversed(uids[-limit:]))

                    unseen_status, unseen_data = conn.uid("search", None, "UNSEEN")
                    unseen_set = set(unseen_data[0].split()) if unseen_status == "OK" and unseen_data and unseen_data[0] else set()

                    for u in latest_uids:
                        uid_s = u.decode("ascii", errors="ignore")
                        f_stat, f_data = conn.uid("fetch", u, "(BODY.PEEK[])")
                        if f_stat != "OK" or not f_data or not isinstance(f_data[0], tuple):
                            continue
                        raw_bytes = f_data[0][1]
                        parsed = email.message_from_bytes(raw_bytes)
                        subj = _decode_mime(parsed.get("Subject")) or "(Konu Yok)"
                        frm_raw = _decode_mime(parsed.get("From"))
                        frm_name = re.sub(r"<[^>]+>", "", frm_raw).strip().strip('"') or frm_raw
                        body = _extract_body(parsed)
                        snippet = re.sub(r"\s+", " ", body).strip()[:140]
                        msgs.append({
                            "uid": uid_s,
                            "subject": subj[:160],
                            "from": frm_name[:90],
                            "fromFull": frm_raw[:140],
                            "date": _format_mail_date(parsed.get("Date") or ""),
                            "unread": u in unseen_set,
                            "snippet": snippet,
                            "body": body,
                        })
                finally:
                    try:
                        conn.logout()
                    except Exception:
                        pass
            except Exception as exc:
                err = str(exc)

        with self._lock:
            self._syncing = False
            self._last_error = err
            if not err:
                self._messages = msgs
                self._last_sync = datetime.datetime.now().strftime("%H:%M:%S")
                new_unread = []
                for m in msgs:
                    if m["uid"] not in self._seen_uids:
                        self._seen_uids.add(m["uid"])
                        if self._bootstrapped and notify and m["unread"]:
                            new_unread.append(m)
                self._bootstrapped = True
                if new_unread and self._on_new_mail:
                    for m in new_unread[:2]:
                        self._on_new_mail(
                            f"📧 Yeni Mail: {m['from']}",
                            f"{m['subject']} — {m['snippet'][:80]}",
                            "info",
                            "",
                        )
        return self.get_snapshot()

    def _poll_loop(self) -> None:
        time.sleep(5.0)
        if self.is_configured():
            self.sync_inbox(notify=False)
        while not self._stop.is_set():
            for _ in range(90):
                if self._stop.is_set():
                    return
                time.sleep(1.0)
            if self.is_configured():
                self.sync_inbox(notify=True)

    def get_snapshot(self) -> dict[str, Any]:
        g_st = GOOGLE_ACCOUNT.get_status()
        with self._lock:
            via_google = bool(g_st.get("connected"))
            configured = via_google or bool(self._config.get("email") and self._config.get("password"))
            unread = sum(1 for m in self._messages if m.get("unread"))
            return {
                "connected": configured,
                "viaGoogle": via_google,
                "email": g_st.get("email") if via_google else self._config.get("email", ""),
                "provider": "google_oauth" if via_google else self._config.get("provider", "gmail"),
                "host": self._config.get("host", "imap.gmail.com"),
                "port": int(self._config.get("port", 993)),
                "syncing": self._syncing,
                "lastSync": self._last_sync or "--",
                "error": self._last_error,
                "unreadCount": unread,
                "messages": list(self._messages),
                "providers": PROVIDER_PRESETS,
            }


MAIL_MANAGER = MailManager()
