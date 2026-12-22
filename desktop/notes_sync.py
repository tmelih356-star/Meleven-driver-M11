"""Synced Plain Notebook (Defter) & Offline-First Missing Items List (Eksikler Listesi)
for Meleven driver (M11):
- Defter (notebooks): Unlimited titled pages with free plain text editing on both PC & Mobile.
- Eksikler Listesi (missingItems): Offline-first checklist that works on Mobile without internet
  and performs automatic Last-Write-Wins two-way merge whenever Mobile & PC connect!
- Stored in %AppData%\\M11.driver\\notes_and_missing.json.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import threading
import time
from typing import Any


def _notes_path() -> Path:
    try:
        base = Path(os.environ.get("APPDATA", str(Path.home()))) / "M11.driver"
        base.mkdir(parents=True, exist_ok=True)
        return base / "notes_and_missing.json"
    except Exception:
        fb = Path(__file__).parent / ".data"
        fb.mkdir(parents=True, exist_ok=True)
        return fb / "notes_and_missing.json"


class NotesAndMissingManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path = _notes_path()
        self._notebooks: dict[str, dict[str, Any]] = {}
        self._missing: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        try:
            if self._path.is_file():
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    for nb in (raw.get("notebooks") or []):
                        if isinstance(nb, dict) and nb.get("id"):
                            self._notebooks[str(nb["id"])] = nb
                    for mi in (raw.get("missingItems") or []):
                        if isinstance(mi, dict) and mi.get("id"):
                            self._missing[str(mi["id"])] = mi
        except Exception:
            pass

    def _save_unlocked(self) -> None:
        try:
            payload = {
                "notebooks": list(self._notebooks.values()),
                "missingItems": list(self._missing.values()),
            }
            self._path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _snapshot_unlocked(self) -> dict[str, Any]:
        # Keep tombstones internally for sync, return both active lists and full tombstones
        nbs = sorted(
            [dict(v) for v in self._notebooks.values() if not v.get("deleted")],
            key=lambda x: int(x.get("updatedAt") or 0),
            reverse=True,
        )
        mis = sorted(
            [dict(v) for v in self._missing.values() if not v.get("deleted")],
            key=lambda x: (bool(x.get("done")), -int(x.get("updatedAt") or 0)),
        )
        return {
            "ok": True,
            "notebooks": nbs,
            "missingItems": mis,
            "allNotebooks": list(self._notebooks.values()),
            "allMissingItems": list(self._missing.values()),
            "serverTime": int(time.time() * 1000),
        }

    def get_snapshot(self) -> dict[str, Any]:
        with self._lock:
            return self._snapshot_unlocked()

    def sync_merge(self, client_notebooks: list[dict[str, Any]] | None, client_missing: list[dict[str, Any]] | None) -> dict[str, Any]:
        """Two-way Last-Write-Wins merge by updatedAt timestamp (handles offline edits & deletes!)."""
        now_ms = int(time.time() * 1000)
        changed = False
        with self._lock:
            if isinstance(client_notebooks, list):
                for item in client_notebooks:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    iid = str(item["id"]).strip()[:64]
                    ts = int(item.get("updatedAt") or now_ms)
                    cur = self._notebooks.get(iid)
                    if cur is None or ts > int(cur.get("updatedAt") or 0):
                        self._notebooks[iid] = {
                            "id": iid,
                            "title": str(item.get("title") or "Başlıksız Sayfa")[:80],
                            "content": str(item.get("content") or "")[:120000],
                            "deleted": bool(item.get("deleted", False)),
                            "updatedAt": ts,
                        }
                        changed = True

            if isinstance(client_missing, list):
                for item in client_missing:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    iid = str(item["id"]).strip()[:64]
                    ts = int(item.get("updatedAt") or now_ms)
                    cur = self._missing.get(iid)
                    if cur is None or ts > int(cur.get("updatedAt") or 0):
                        self._missing[iid] = {
                            "id": iid,
                            "text": str(item.get("text") or "").strip()[:160],
                            "qty": str(item.get("qty") or "").strip()[:32],
                            "done": bool(item.get("done", False)),
                            "deleted": bool(item.get("deleted", False)),
                            "updatedAt": ts,
                        }
                        changed = True

            if changed:
                # Prune very old tombstones (> 30 days)
                cutoff = now_ms - (30 * 86400 * 1000)
                self._notebooks = {k: v for k, v in self._notebooks.items() if not (v.get("deleted") and int(v.get("updatedAt") or 0) < cutoff)}
                self._missing = {k: v for k, v in self._missing.items() if not (v.get("deleted") and int(v.get("updatedAt") or 0) < cutoff)}
                self._save_unlocked()

            return self._snapshot_unlocked()


NOTES_SYNC = NotesAndMissingManager()
