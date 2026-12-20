"""JSON profile, rapid-fire, and keyboard macro persistence in %AppData%/M11.driver."""
from __future__ import annotations

import json
import os
from pathlib import Path
import uuid
from typing import Any


def get_app_folder() -> Path:
    appdata = os.environ.get("APPDATA") or str(Path.home())
    folder = Path(appdata) / "M11.driver"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def get_storage_path() -> Path:
    return get_app_folder() / "profiles.json"


def default_profiles() -> list[dict[str, Any]]:
    return [
        {
            "id": uuid.uuid4().hex,
            "name": "FPS / Rekabetçi",
            "description": "İvmelenme kapalı, 6/11 (10) saf Windows hassasiyeti",
            "settings": {
                "pointerSpeed": 10,
                "enhancePointerPrecision": False,
                "scrollLines": 3,
                "doubleClickTimeMs": 500,
                "swapPrimaryButtons": False,
            },
            "macros": [
                {
                    "id": uuid.uuid4().hex,
                    "name": "Hızlı Ses Kapat (Mute)",
                    "isEnabled": False,
                    "triggerButton": "XButton1",
                    "actionType": "MediaControl",
                    "payload": "Mute",
                    "repeatCount": 3,
                    "delayMs": 40,
                    "suppressOriginalClick": True,
                },
                {
                    "id": uuid.uuid4().hex,
                    "name": "3x Seri Tıklama",
                    "isEnabled": False,
                    "triggerButton": "XButton2",
                    "actionType": "RapidFireLeftClick",
                    "payload": "",
                    "repeatCount": 3,
                    "delayMs": 40,
                    "suppressOriginalClick": True,
                },
            ],
        },
        {
            "id": uuid.uuid4().hex,
            "name": "Günlük / Ofis",
            "description": "Hızlı imleç ve rahat sayfa kaydırma",
            "settings": {
                "pointerSpeed": 12,
                "enhancePointerPrecision": True,
                "scrollLines": 5,
                "doubleClickTimeMs": 500,
                "swapPrimaryButtons": False,
            },
            "macros": [
                {
                    "id": uuid.uuid4().hex,
                    "name": "Kopyala (Ctrl+C)",
                    "isEnabled": False,
                    "triggerButton": "XButton1",
                    "actionType": "KeyboardShortcut",
                    "payload": "Ctrl+C",
                    "repeatCount": 1,
                    "delayMs": 40,
                    "suppressOriginalClick": True,
                },
                {
                    "id": uuid.uuid4().hex,
                    "name": "Yapıştır (Ctrl+V)",
                    "isEnabled": False,
                    "triggerButton": "XButton2",
                    "actionType": "KeyboardShortcut",
                    "payload": "Ctrl+V",
                    "repeatCount": 1,
                    "delayMs": 40,
                    "suppressOriginalClick": True,
                },
            ],
        },
        {
            "id": uuid.uuid4().hex,
            "name": "Hassas Tasarım",
            "description": "Piksel hassasiyeti için düşük imleç hızı",
            "settings": {
                "pointerSpeed": 7,
                "enhancePointerPrecision": False,
                "scrollLines": 2,
                "doubleClickTimeMs": 550,
                "swapPrimaryButtons": False,
            },
            "macros": [],
        },
    ]


def default_keyboard_macros() -> list[dict[str, Any]]:
    return [
        {
            "id": uuid.uuid4().hex,
            "name": "CapsLock → Esc (Oyun / Kod)",
            "isEnabled": False,
            "triggerKey": "CapsLock",
            "actionType": "KeyboardShortcut",
            "payload": "Esc",
            "suppressOriginalKey": True,
        },
        {
            "id": uuid.uuid4().hex,
            "name": "F9 → Medya Oynat/Duraklat",
            "isEnabled": False,
            "triggerKey": "F9",
            "actionType": "MediaControl",
            "payload": "PlayPause",
            "suppressOriginalKey": True,
        },
    ]


def load_profiles() -> list[dict[str, Any]]:
    path = get_storage_path()
    if not path.exists():
        profiles = default_profiles()
        save_profiles(profiles)
        return profiles
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list) and len(raw) > 0:
            normalized = []
            for p in raw:
                settings = p.get("settings") or p.get("Settings") or {}
                macros = p.get("macros") or p.get("Macros") or []
                normalized.append(
                    {
                        "id": p.get("id") or p.get("Id") or uuid.uuid4().hex,
                        "name": p.get("name") or p.get("Name") or "Profil",
                        "description": p.get("description") or p.get("Description") or "",
                        "settings": {
                            "pointerSpeed": settings.get("pointerSpeed", settings.get("PointerSpeed", 10)),
                            "enhancePointerPrecision": settings.get(
                                "enhancePointerPrecision", settings.get("EnhancePointerPrecision", False)
                            ),
                            "scrollLines": settings.get("scrollLines", settings.get("ScrollLines", 3)),
                            "doubleClickTimeMs": settings.get(
                                "doubleClickTimeMs", settings.get("DoubleClickTimeMs", 500)
                            ),
                            "swapPrimaryButtons": settings.get(
                                "swapPrimaryButtons", settings.get("SwapPrimaryButtons", False)
                            ),
                        },
                        "macros": [
                            {
                                "id": m.get("id") or m.get("Id") or uuid.uuid4().hex,
                                "name": m.get("name") or m.get("Name") or "Makro",
                                "isEnabled": bool(m.get("isEnabled", m.get("IsEnabled", False))),
                                "triggerButton": str(m.get("triggerButton", m.get("TriggerButton", "XButton1"))),
                                "actionType": str(m.get("actionType", m.get("ActionType", "KeyboardShortcut"))),
                                "payload": str(m.get("payload", m.get("Payload", ""))),
                                "repeatCount": int(m.get("repeatCount", m.get("RepeatCount", 3))),
                                "delayMs": int(m.get("delayMs", m.get("DelayMs", 40))),
                                "suppressOriginalClick": bool(
                                    m.get("suppressOriginalClick", m.get("SuppressOriginalClick", True))
                                ),
                            }
                            for m in macros
                        ],
                    }
                )
            return normalized
    except Exception:
        pass
    profiles = default_profiles()
    save_profiles(profiles)
    return profiles


def save_profiles(profiles: list[dict[str, Any]]) -> None:
    get_storage_path().write_text(json.dumps(profiles, ensure_ascii=False, indent=2), encoding="utf-8")


def load_keyboard_macros() -> list[dict[str, Any]]:
    path = get_app_folder() / "keyboard_macros.json"
    if not path.exists():
        items = default_keyboard_macros()
        save_keyboard_macros(items)
        return items
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return raw
    except Exception:
        pass
    items = default_keyboard_macros()
    save_keyboard_macros(items)
    return items


def save_keyboard_macros(macros: list[dict[str, Any]]) -> None:
    path = get_app_folder() / "keyboard_macros.json"
    path.write_text(json.dumps(macros, ensure_ascii=False, indent=2), encoding="utf-8")


def load_rapid_fire_config() -> dict[str, Any]:
    path = get_app_folder() / "rapidfire.json"
    defaults = {
        "enabled": False,
        "leftEnabled": True,
        "rightEnabled": True,
        "intervalMs": 55,
        "holdDelayMs": 130,
        "hotkeyEnabled": True,
    }
    if not path.exists():
        return defaults
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            defaults.update(raw)
            defaults["enabled"] = False  # Always start safe (OFF) on app boot
    except Exception:
        pass
    return defaults


def save_rapid_fire_config(cfg: dict[str, Any]) -> None:
    path = get_app_folder() / "rapidfire.json"
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
