"""Standalone Always-on-Top Floating Desktop Spotify Mini Widget for Meleven driver (M11):
- Runs as its own lightweight frameless native Windows window (tkinter, <12 MB RAM).
- Draggable ANYWHERE on the entire desktop over every app (games, browser, desktop),
  even when the main Meleven driver window is closed or minimized!
- Corner-snapping, bottom-right resize grip, live track/artist polling, Play/Pause/Prev/Next,
  Pin-on-Top toggle, and persistent screen position saved in %AppData%\\M11.driver\\spotify_widget.json.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from typing import Any
import urllib.request


def _pos_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "spotify_widget.json"
    except Exception:
        return Path(__file__).parent / "spotify_widget.json"


class DesktopSpotifyWidgetManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._proc: subprocess.Popen | None = None

    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def launch(self, port: int = 47110) -> dict[str, Any]:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                return {"ok": True, "open": True, "message": "Masaüstü Spotify Widget zaten açık!"}
            pyw = Path(sys.executable).with_name("pythonw.exe")
            exe = str(pyw) if pyw.exists() else sys.executable
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            self._proc = subprocess.Popen(
                [exe, str(Path(__file__).resolve()), "--port", str(port)],
                creationflags=flags,
            )
            return {"ok": True, "open": True, "message": "🎵 Bağımsız Masaüstü Spotify Widget'ı açıldı — ekranın her yerine taşıyabilirsin!"}

    def close(self) -> dict[str, Any]:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                try:
                    self._proc.terminate()
                except Exception:
                    pass
            self._proc = None
        return {"ok": True, "open": False, "message": "Masaüstü Spotify Widget'ı kapatıldı."}

    def get_status(self) -> dict[str, Any]:
        return {"ok": True, "open": self.is_running()}


DESKTOP_SPOTIFY_WIDGET = DesktopSpotifyWidgetManager()


def _run_widget_ui(port: int) -> None:
    import tkinter as tk

    base_url = f"http://127.0.0.1:{port}"
    pos_file = _pos_path()
    saved = {"x": None, "y": None, "w": 300, "h": 92, "topmost": True}
    try:
        if pos_file.is_file():
            saved.update(json.loads(pos_file.read_text(encoding="utf-8")))
    except Exception:
        pass

    root = tk.Tk()
    root.title("Meleven Mini Spotify")
    root.overrideredirect(True)
    root.configure(bg="#09130d")
    root.attributes("-topmost", bool(saved.get("topmost", True)))
    root.attributes("-alpha", 0.94)

    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    w = max(240, min(520, int(saved.get("w") or 300)))
    h = max(78, min(180, int(saved.get("h") or 92)))
    x = int(saved["x"]) if saved.get("x") is not None else (sw - w - 24)
    y = int(saved["y"]) if saved.get("y") is not None else (sh - h - 72)
    x = max(0, min(sw - w, x))
    y = max(0, min(sh - h, y))
    root.geometry(f"{w}x{h}+{x}+{y}")

    def save_geo() -> None:
        try:
            pos_file.write_text(json.dumps({
                "x": root.winfo_x(),
                "y": root.winfo_y(),
                "w": root.winfo_width(),
                "h": root.winfo_height(),
                "topmost": bool(root.attributes("-topmost")),
            }), encoding="utf-8")
        except Exception:
            pass

    frame = tk.Frame(root, bg="#09130d", highlightbackground="#00e664", highlightthickness=1)
    frame.pack(fill="both", expand=True)

    # Top row: Brand + Track + Pin + Close
    top = tk.Frame(frame, bg="#09130d")
    top.pack(fill="x", padx=9, pady=(7, 2))

    lbl_title = tk.Label(top, text="🎵 Spotify Bekleniyor...", fg="#f3f7f5", bg="#09130d", font=("Segoe UI", 10, "bold"), anchor="w")
    lbl_title.pack(side="left", fill="x", expand=True)

    pinned = [bool(saved.get("topmost", True))]

    def toggle_pin() -> None:
        pinned[0] = not pinned[0]
        root.attributes("-topmost", pinned[0])
        btn_pin.configure(fg="#00e664" if pinned[0] else "#7f998a")
        save_geo()

    btn_pin = tk.Button(top, text="📌", fg="#00e664" if pinned[0] else "#7f998a", bg="#09130d", activeforeground="#fff", activebackground="#12241a", bd=0, cursor="hand2", font=("Segoe UI", 9), command=toggle_pin)
    btn_pin.pack(side="right", padx=(2, 0))

    btn_close = tk.Button(top, text="✕", fg="#ff6b7a", bg="#09130d", activeforeground="#fff", activebackground="#2b1216", bd=0, cursor="hand2", font=("Segoe UI", 9, "bold"), command=lambda: (save_geo(), root.destroy()))
    btn_close.pack(side="right", padx=(4, 0))

    lbl_sub = tk.Label(frame, text="Meleven Mini · Her yere sürükle", fg="#8fa899", bg="#09130d", font=("Segoe UI", 8), anchor="w")
    lbl_sub.pack(fill="x", padx=9)

    # Bottom row: Controls + Resize Grip
    bot = tk.Frame(frame, bg="#09130d")
    bot.pack(fill="x", padx=8, pady=(5, 6))

    def send_cmd(act: str) -> None:
        def _go() -> None:
            try:
                req = urllib.request.Request(
                    f"{base_url}/api/spotify/control",
                    data=json.dumps({"action": act}).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=2.0).read()
            except Exception:
                pass
        threading.Thread(target=_go, daemon=True).start()

    btn_style = {"bg": "#112319", "fg": "#f3f7f5", "activebackground": "#00e664", "activeforeground": "#04130a", "bd": 0, "cursor": "hand2", "font": ("Segoe UI", 9, "bold"), "padx": 10, "pady": 2}
    tk.Button(bot, text="⏮", command=lambda: send_cmd("prev"), **btn_style).pack(side="left", padx=2)
    btn_play = tk.Button(bot, text="⏯", bg="#00e664", fg="#04130a", activebackground="#34f584", activeforeground="#04130a", bd=0, cursor="hand2", font=("Segoe UI", 9, "bold"), padx=14, pady=2, command=lambda: send_cmd("play_pause"))
    btn_play.pack(side="left", padx=3)
    tk.Button(bot, text="⏭", command=lambda: send_cmd("next"), **btn_style).pack(side="left", padx=2)
    tk.Button(bot, text="−", command=lambda: send_cmd("vol_down"), **btn_style).pack(side="left", padx=(8, 2))
    tk.Button(bot, text="+", command=lambda: send_cmd("vol_up"), **btn_style).pack(side="left", padx=2)

    grip = tk.Label(bot, text="◢", fg="#436652", bg="#09130d", cursor="size_nw_se", font=("Segoe UI", 9))
    grip.pack(side="right")

    # Dragging anywhere on the window
    drag = {"x": 0, "y": 0}

    def start_drag(ev: Any) -> None:
        drag["x"] = ev.x_root - root.winfo_x()
        drag["y"] = ev.y_root - root.winfo_y()

    def do_drag(ev: Any) -> None:
        nx = max(0, min(sw - root.winfo_width(), ev.x_root - drag["x"]))
        ny = max(0, min(sh - root.winfo_height(), ev.y_root - drag["y"]))
        root.geometry(f"+{nx}+{ny}")

    def end_drag(_ev: Any) -> None:
        # Gentle magnetic snap to screen edges (within 18px)
        cx, cy = root.winfo_x(), root.winfo_y()
        cw, ch = root.winfo_width(), root.winfo_height()
        if cx < 18:
            cx = 8
        elif sw - (cx + cw) < 18:
            cx = sw - cw - 8
        if cy < 18:
            cy = 8
        elif sh - (cy + ch) < 18:
            cy = sh - ch - 48
        root.geometry(f"+{cx}+{cy}")
        save_geo()

    for wgt in (frame, top, lbl_title, lbl_sub, bot):
        wgt.bind("<ButtonPress-1>", start_drag)
        wgt.bind("<B1-Motion>", do_drag)
        wgt.bind("<ButtonRelease-1>", end_drag)

    # Resize grip
    rsz = {"x": 0, "y": 0, "w": w, "h": h}

    def start_rsz(ev: Any) -> None:
        rsz["x"], rsz["y"] = ev.x_root, ev.y_root
        rsz["w"], rsz["h"] = root.winfo_width(), root.winfo_height()

    def do_rsz(ev: Any) -> None:
        nw = max(240, min(520, rsz["w"] + (ev.x_root - rsz["x"])))
        nh = max(80, min(170, rsz["h"] + (ev.y_root - rsz["y"])))
        root.geometry(f"{nw}x{nh}")

    grip.bind("<ButtonPress-1>", start_rsz)
    grip.bind("<B1-Motion>", do_rsz)
    grip.bind("<ButtonRelease-1>", lambda _e: save_geo())

    # Live Spotify state polling
    def poll_loop() -> None:
        while True:
            try:
                with urllib.request.urlopen(f"{base_url}/api/spotify/state", timeout=2.0) as resp:
                    d = json.loads(resp.read().decode("utf-8", errors="ignore"))
                if isinstance(d, dict):
                    track = str(d.get("track") or d.get("title") or "").strip()
                    artist = str(d.get("artist") or "").strip()
                    playing = bool(d.get("playing"))
                    t_txt = f"🎵 {track}" if track else "🎵 Spotify Hazır"
                    s_txt = f"{artist} · {'Çalıyor' if playing else 'Duraklatıldı'}" if artist else ("Çalıyor" if playing else "Duraklatıldı · Sürükle")
                    root.after(0, lambda tt=t_txt, ss=s_txt, pl=playing: (
                        lbl_title.configure(text=tt),
                        lbl_sub.configure(text=ss),
                        btn_play.configure(text="⏸" if pl else "▶"),
                    ))
            except Exception:
                pass
            time.sleep(1.5)

    threading.Thread(target=poll_loop, daemon=True).start()
    root.mainloop()


if __name__ == "__main__":
    p = 47110
    if "--port" in sys.argv:
        try:
            p = int(sys.argv[sys.argv.index("--port") + 1])
        except Exception:
            p = 47110
    _run_widget_ui(p)
