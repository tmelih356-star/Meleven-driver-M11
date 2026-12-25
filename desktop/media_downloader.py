"""Universal Link Video, Audio & Image Downloader for Meleven driver (M11):
- Uses yt-dlp for YouTube, Instagram, TikTok, X/Twitter, Kick, Twitch, Facebook, Reddit, etc.
- Also supports direct image URLs (.jpg/.png/.webp/.gif) and webpage og:image photo extraction!
- Saves downloads into %USERPROFILE%\\Downloads\\Meleven-Indirilenler\\
- Serves downloaded files back to Mobile via GET /api/media/file?id=... so phone downloads work too!
"""
from __future__ import annotations

import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from typing import Any
import urllib.parse
import urllib.request

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def _download_dir() -> Path:
    try:
        d = Path.home() / "Downloads" / "Meleven-Indirilenler"
        d.mkdir(parents=True, exist_ok=True)
        return d
    except Exception:
        fb = Path(__file__).parent / ".data" / "downloads"
        fb.mkdir(parents=True, exist_ok=True)
        return fb


def _history_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "media_downloads.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "media_downloads.json"


def _safe_filename(name: str, fallback: str = "meleven_medya") -> str:
    clean = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", (name or "").strip())
    clean = re.sub(r"\s+", " ", clean).strip(" .")
    return (clean[:80] if clean else fallback)


def _detect_platform(url: str) -> str:
    low = (url or "").lower()
    if "youtube.com" in low or "youtu.be" in low:
        return "YouTube"
    if "instagram.com" in low:
        return "Instagram"
    if "tiktok.com" in low:
        return "TikTok"
    if "twitter.com" in low or "x.com" in low:
        return "X (Twitter)"
    if "kick.com" in low:
        return "Kick"
    if "twitch.tv" in low:
        return "Twitch"
    if "facebook.com" in low or "fb.watch" in low:
        return "Facebook"
    if "pinterest." in low or "pinimg." in low:
        return "Pinterest"
    return "Web / Medya"


def _is_direct_image_url(url: str) -> bool:
    p = urllib.parse.urlparse(url).path.lower()
    return any(p.endswith(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"))


def _fetch_og_image_and_title(url: str) -> tuple[str, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=8.0) as resp:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if ctype.startswith("image/"):
            return (Path(urllib.parse.urlparse(url).path).stem or "resim", url)
        html = resp.read(220_000).decode("utf-8", errors="ignore")
    title = ""
    img = ""
    m_t = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
    if m_t:
        title = m_t.group(1).strip()
    elif (m_t2 := re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)):
        title = re.sub(r"\s+", " ", m_t2.group(1)).strip()
    m_i = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
    if not m_i:
        m_i = re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', html, re.I)
    if m_i:
        img = urllib.parse.urljoin(url, m_i.group(1).replace("&amp;", "&").strip())
    return (title, img)


class MediaDownloaderService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hist_path = _history_path()
        self._history: list[dict[str, Any]] = self._load_history()
        self._active_jobs: dict[str, dict[str, Any]] = {}

    def _load_history(self) -> list[dict[str, Any]]:
        try:
            if self._hist_path.is_file():
                raw = json.loads(self._hist_path.read_text(encoding="utf-8"))
                if isinstance(raw, list):
                    return [x for x in raw if isinstance(x, dict) and x.get("id")][:30]
        except Exception:
            pass
        return []

    def _save_history(self) -> None:
        with self._lock:
            payload = json.dumps(self._history[:30], ensure_ascii=False, indent=2)
        try:
            self._hist_path.write_text(payload, encoding="utf-8")
        except Exception:
            pass

    def _has_ytdlp(self) -> bool:
        try:
            import yt_dlp  # noqa: F401
            return True
        except Exception:
            return False

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            jobs = list(self._active_jobs.values())
            hist = []
            for h in self._history:
                p = Path(str(h.get("filePath") or ""))
                item = dict(h)
                item["exists"] = p.is_file()
                hist.append(item)
        return {
            "ok": True,
            "ytdlpReady": self._has_ytdlp(),
            "downloadDir": str(_download_dir()),
            "activeJobs": jobs,
            "history": hist[:20],
        }

    def inspect_url(self, url: str) -> dict[str, Any]:
        u = str(url or "").strip()
        if not u.startswith(("http://", "https://")):
            return {"ok": False, "error": "Geçerli bir http:// veya https:// linki yapıştır."}

        plat = _detect_platform(u)
        if _is_direct_image_url(u):
            nm = Path(urllib.parse.urlparse(u).path).name or "resim.jpg"
            return {
                "ok": True,
                "url": u,
                "platform": plat,
                "title": nm,
                "thumbnail": u,
                "durationText": "Resim",
                "isImageOnly": True,
            }

        if self._has_ytdlp():
            try:
                import yt_dlp
                opts = {
                    "quiet": True,
                    "no_warnings": True,
                    "skip_download": True,
                    "noplaylist": True,
                    "socket_timeout": 10,
                }
                with yt_dlp.YoutubeDL(opts) as ydl:
                    info = ydl.extract_info(u, download=False)
                if isinstance(info, dict):
                    dur = int(info.get("duration") or 0)
                    dm, ds = divmod(dur, 60)
                    dh, dm = divmod(dm, 60)
                    dur_txt = f"{dh}:{dm:02d}:{ds:02d}" if dh > 0 else (f"{dm:02d}:{ds:02d}" if dur > 0 else "")
                    return {
                        "ok": True,
                        "url": u,
                        "platform": str(info.get("extractor_key") or plat),
                        "title": str(info.get("title") or "Medya"),
                        "uploader": str(info.get("uploader") or ""),
                        "thumbnail": str(info.get("thumbnail") or ""),
                        "durationText": dur_txt,
                        "isImageOnly": False,
                    }
            except Exception:
                pass

        # Fallback: OpenGraph image/title extraction (great for image posts & web pages)
        try:
            title, og_img = _fetch_og_image_and_title(u)
            if og_img or title:
                return {
                    "ok": True,
                    "url": u,
                    "platform": plat,
                    "title": title or "Web Görseli",
                    "thumbnail": og_img,
                    "durationText": "Görsel / Sayfa",
                    "isImageOnly": True,
                }
        except Exception as e:
            return {"ok": False, "error": f"Link incelenemedi: {e}"}

        return {"ok": False, "error": "Bu linkten indirilebilir video/resim bulunamadı."}

    def resolve_direct_url(self, url: str, fmt: str = "mp4_best") -> dict[str, Any]:
        """Fast 1-step resolver: returns direct CDN media URL when single-stream so phone saves straight to Gallery!"""
        u = str(url or "").strip()
        if not u.startswith(("http://", "https://")):
            return {"ok": False, "error": "Geçerli bir link gir!"}
        mode = str(fmt or "mp4_best").lower()
        low = u.lower().split("?")[0]
        if mode == "image" or _is_direct_image_url(u):
            if _is_direct_image_url(u):
                nm = Path(urllib.parse.urlparse(u).path).name or f"meleven-{secrets.token_hex(3)}.jpg"
                mime = mimetypes.guess_type(nm)[0] or "image/jpeg"
                return {"ok": True, "direct": True, "directUrl": u, "fileName": nm, "mimeType": mime, "title": nm}
            title, og_img = _fetch_og_image_and_title(u)
            if og_img:
                nm = f"{_safe_filename(title or 'resim')}-{secrets.token_hex(2)}.jpg"
                return {"ok": True, "direct": True, "directUrl": og_img, "fileName": nm, "mimeType": "image/jpeg", "title": title or "Resim"}
        if low.endswith((".mp4", ".webm", ".mov")):
            nm = Path(urllib.parse.urlparse(u).path).name or f"meleven-{secrets.token_hex(3)}.mp4"
            return {"ok": True, "direct": True, "directUrl": u, "fileName": nm, "mimeType": "video/mp4", "title": nm}

        if not self._has_ytdlp():
            return {"ok": True, "direct": False}
        try:
            import yt_dlp
            if mode == "audio":
                ydl_fmt = "bestaudio[ext=m4a][protocol^=http]/bestaudio[protocol^=http]"
            elif mode == "mp4_720":
                ydl_fmt = "best[height<=720][ext=mp4][vcodec!=none][acodec!=none][protocol^=http]/best[height<=720][ext=mp4][protocol^=http]"
            else:
                ydl_fmt = "best[ext=mp4][vcodec!=none][acodec!=none][protocol^=http]/best[ext=mp4][protocol^=http]"
            opts = {
                "format": ydl_fmt,
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "noplaylist": True,
                "socket_timeout": 9,
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(u, download=False)
            if isinstance(info, dict):
                direct_u = str(info.get("url") or "")
                proto = str(info.get("protocol") or "").lower()
                if direct_u.startswith(("http://", "https://")) and "m3u8" not in direct_u.lower() and "m3u8" not in proto:
                    ext = str(info.get("ext") or ("m4a" if mode == "audio" else "mp4")).lstrip(".")
                    title = str(info.get("title") or "meleven_medya")
                    fname = f"{_safe_filename(title)}-{secrets.token_hex(2)}.{ext}"
                    mime = "audio/mp4" if mode == "audio" else (mimetypes.guess_type(fname)[0] or "video/mp4")
                    return {"ok": True, "direct": True, "directUrl": direct_u, "fileName": fname, "mimeType": mime, "title": title}
        except Exception:
            pass
        return {"ok": True, "direct": False}

    def start_download(self, url: str, fmt: str = "mp4_best") -> dict[str, Any]:
        u = str(url or "").strip()
        if not u.startswith(("http://", "https://")):
            return {"ok": False, "error": "Geçerli bir link gir!"}
        mode = str(fmt or "mp4_best").lower()
        jid = f"dl_{secrets.token_hex(4)}"
        job = {
            "id": jid,
            "url": u,
            "mode": mode,
            "platform": _detect_platform(u),
            "status": "downloading",
            "progress": 5,
            "message": "İndirme başlatılıyor...",
            "title": _detect_platform(u),
            "filePath": "",
            "fileName": "",
            "sizeText": "",
            "error": "",
        }
        with self._lock:
            self._active_jobs[jid] = job

        threading.Thread(target=self._run_download_job, args=(jid, u, mode), daemon=True).start()
        return {"ok": True, "jobId": jid, "job": dict(job), **self.get_status()}

    def _run_download_job(self, jid: str, url: str, mode: str) -> None:
        out_dir = _download_dir()
        try:
            if mode == "image" or _is_direct_image_url(url):
                self._download_image_job(jid, url, out_dir)
                return

            if not self._has_ytdlp():
                raise RuntimeError("yt-dlp kurulu değil (pip install --user yt-dlp).")

            import yt_dlp

            def _hook(d: dict[str, Any]) -> None:
                st = d.get("status")
                if st == "downloading":
                    tot = float(d.get("total_bytes") or d.get("total_bytes_estimate") or 0)
                    done = float(d.get("downloaded_bytes") or 0)
                    pct = int(round((done / tot) * 100)) if tot > 0 else 40
                    with self._lock:
                        if jid in self._active_jobs:
                            self._active_jobs[jid]["progress"] = max(5, min(98, pct))
                            self._active_jobs[jid]["message"] = f"İndiriliyor... %{pct}"
                elif st == "finished":
                    with self._lock:
                        if jid in self._active_jobs:
                            self._active_jobs[jid]["progress"] = 99
                            self._active_jobs[jid]["message"] = "Dosya hazırlanıyor..."

            has_ff = bool(shutil.which("ffmpeg"))
            if mode == "audio":
                ydl_fmt = "bestaudio[ext=m4a]/bestaudio/best"
            elif mode == "mp4_720":
                ydl_fmt = "best[height<=720][ext=mp4][vcodec!=none][acodec!=none]/best[height<=720][ext=mp4]/best[height<=720]/best"
            elif has_ff:
                ydl_fmt = "best[ext=mp4][vcodec!=none][acodec!=none]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
            else:
                ydl_fmt = "best[ext=mp4][vcodec!=none][acodec!=none]/best[vcodec!=none][acodec!=none]/best[ext=mp4]/best"

            out_tmpl = str(out_dir / "%(title).75s-%(id)s.%(ext)s")
            opts = {
                "format": ydl_fmt,
                "outtmpl": out_tmpl,
                "noplaylist": True,
                "quiet": True,
                "no_warnings": True,
                "progress_hooks": [_hook],
                "socket_timeout": 15,
            }
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
                fpath = Path(ydl.prepare_filename(info))
                if not fpath.is_file():
                    # Check if yt-dlp merged into .mp4/.mkv/.webm
                    req_dls = info.get("requested_downloads") if isinstance(info, dict) else None
                    if isinstance(req_dls, list) and req_dls and req_dls[0].get("filepath"):
                        fpath = Path(req_dls[0]["filepath"])
                title = str((info or {}).get("title") or fpath.stem)
                thumb = str((info or {}).get("thumbnail") or "")
                self._finish_job_ok(jid, title, fpath, thumb, mode)
        except Exception as e:
            with self._lock:
                if jid in self._active_jobs:
                    self._active_jobs[jid]["status"] = "error"
                    self._active_jobs[jid]["error"] = str(e)[:200]
                    self._active_jobs[jid]["message"] = f"Hata: {str(e)[:120]}"

    def _download_image_job(self, jid: str, url: str, out_dir: Path) -> None:
        img_url = url
        title = "Resim"
        if not _is_direct_image_url(url):
            # Try yt-dlp thumbnail first, then og:image
            got = ""
            if self._has_ytdlp():
                try:
                    import yt_dlp
                    with yt_dlp.YoutubeDL({"quiet": True, "skip_download": True, "noplaylist": True}) as ydl:
                        info = ydl.extract_info(url, download=False)
                    if isinstance(info, dict):
                        title = str(info.get("title") or title)
                        got = str(info.get("thumbnail") or "")
                except Exception:
                    pass
            if not got:
                t2, og = _fetch_og_image_and_title(url)
                if t2:
                    title = t2
                got = og
            if not got:
                raise RuntimeError("Bu linkte indirilebilir görsel bulunamadı.")
            img_url = got

        req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=12.0) as resp:
            ctype = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip().lower()
            blob = resp.read(25_000_000)
        ext = mimetypes.guess_extension(ctype) or ".jpg"
        if ext == ".jpe":
            ext = ".jpg"
        fname = f"{_safe_filename(title)}-{jid[-4:]}{ext}"
        fpath = out_dir / fname
        fpath.write_bytes(blob)
        self._finish_job_ok(jid, title, fpath, img_url, "image")

    def _finish_job_ok(self, jid: str, title: str, fpath: Path, thumb: str, mode: str) -> None:
        sz = fpath.stat().st_size if fpath.is_file() else 0
        sz_txt = f"{sz / (1024 * 1024):.1f} MB" if sz >= 1024 * 1024 else f"{max(1, sz // 1024)} KB"
        entry = {
            "id": jid,
            "title": title[:90],
            "fileName": fpath.name,
            "filePath": str(fpath),
            "sizeText": sz_txt,
            "thumbnail": thumb,
            "mode": mode,
            "createdAt": int(time.time()),
        }
        with self._lock:
            self._history.insert(0, entry)
            self._history = self._history[:30]
            if jid in self._active_jobs:
                self._active_jobs[jid].update({
                    "status": "done",
                    "progress": 100,
                    "title": entry["title"],
                    "fileName": entry["fileName"],
                    "filePath": entry["filePath"],
                    "sizeText": sz_txt,
                    "message": f"✓ İndirildi ({sz_txt})",
                })
        self._save_history()

    def get_file_path(self, dl_id: str) -> Path | None:
        with self._lock:
            for h in self._history:
                if h.get("id") == dl_id:
                    p = Path(str(h.get("filePath") or ""))
                    if p.is_file():
                        return p
        return None

    def open_downloads_folder(self, item_id: str = "") -> dict[str, Any]:
        d = _download_dir()
        d.mkdir(parents=True, exist_ok=True)
        target_file: Path | None = self.get_file_path(item_id) if item_id else None
        try:
            if target_file and target_file.is_file():
                norm_f = os.path.normpath(str(target_file))
                subprocess.Popen(["explorer.exe", f"/select,{norm_f}"])
                return {"ok": True, "path": norm_f, "message": f"📂 Dosya klasörde gösterildi: {target_file.name}"}
            norm_d = os.path.normpath(str(d))
            subprocess.Popen(["explorer.exe", norm_d])
            return {"ok": True, "path": norm_d, "message": f"📂 İndirilenler klasörü açıldı: {norm_d}"}
        except Exception:
            try:
                os.startfile(str(d))
                return {"ok": True, "path": str(d), "message": f"📂 Klasör açıldı: {d}"}
            except Exception as e:
                return {"ok": False, "error": str(e)}


MEDIA_DOWNLOADER = MediaDownloaderService()
