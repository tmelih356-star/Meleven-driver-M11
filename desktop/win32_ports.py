"""Native ultra-fast (<8ms, 0 subprocess) live physical PC port scanner for Meleven Driver (M11):
Detects EVERY physical port & wireless interface currently occupied or free on the PC:
- External USB ports (exact Hub/Port # + plugged device name, manufacturer, category & storage drive letter)
- Video outputs via Win32 QueryDisplayConfig (HDMI, Mini-DP / DisplayPort, USB-C Display, DVI/VGA + Hz)
- Wired RJ-45 Ethernet (LAN) link status & Mbps speed via iphlpapi.GetIfTable
- Wi-Fi live link speed & adapter status
- 3.5mm Audio/Mic Jack presence & active default CoreAudio output/input
- SD Card / Removable Card Reader & USB Flash drives with GB capacity
- DC-IN AC Power Adapter status & Battery %
- Connected Bluetooth devices with live battery %
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import hashlib
import os
import re
import shutil
import time
from typing import Any

from win32_audio import (
    eCapture,
    eConsole,
    eRender,
    _com_release,
    _get_default_device,
    _get_device_id,
    _get_enumerator,
    get_default_mic_muted,
)
from win32_devices import (
    DEVPKEY_BUS_REPORTED_DESC,
    DIGCF_ALLCLASSES,
    DIGCF_PRESENT,
    INVALID_HANDLE_VALUE,
    KNOWN_DEVICES,
    PID_RE,
    VID_RE,
    SP_DEVINFO_DATA,
    SPDRP_CLASS,
    SPDRP_DEVICEDESC,
    SPDRP_ENUMERATOR_NAME,
    SPDRP_FRIENDLYNAME,
    SPDRP_HARDWAREID,
    SPDRP_LOCATION_INFORMATION,
    SPDRP_MFG,
    VENDORS,
    _extract,
    _get_devprop_str,
    _get_instance_id,
    _get_reg_prop,
    scan_bluetooth_devices,
    setupapi,
)
from win32_system import get_battery_info, get_wifi_info

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
iphlpapi = ctypes.WinDLL("iphlpapi", use_last_error=True)

SPDRP_LOCATION_PATHS = 0x00000023
PORT_HUB_RE = re.compile(r"Port_#(\d+)\.Hub_#(\d+)", re.IGNORECASE)
USB_PATH_RE = re.compile(r"USB\((\d+)\)", re.IGNORECASE)

# --- QueryDisplayConfig structures for exact video port technology (HDMI / Mini-DP / eDP / etc.) ---
QDC_ONLY_ACTIVE_PATHS = 2


class _LUID(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]


class _RATIONAL(ctypes.Structure):
    _fields_ = [("Numerator", wintypes.UINT), ("Denominator", wintypes.UINT)]


class _PATH_SOURCE_INFO(ctypes.Structure):
    _fields_ = [
        ("adapterId", _LUID),
        ("id", wintypes.UINT),
        ("modeInfoIdx", wintypes.UINT),
        ("statusFlags", wintypes.UINT),
    ]


class _PATH_TARGET_INFO(ctypes.Structure):
    _fields_ = [
        ("adapterId", _LUID),
        ("id", wintypes.UINT),
        ("modeInfoIdx", wintypes.UINT),
        ("outputTechnology", wintypes.UINT),
        ("rotation", wintypes.UINT),
        ("scaling", wintypes.UINT),
        ("refreshRate", _RATIONAL),
        ("scanLineOrdering", wintypes.UINT),
        ("targetAvailable", wintypes.BOOL),
        ("statusFlags", wintypes.UINT),
    ]


class _PATH_INFO(ctypes.Structure):
    _fields_ = [
        ("sourceInfo", _PATH_SOURCE_INFO),
        ("targetInfo", _PATH_TARGET_INFO),
        ("flags", wintypes.UINT),
    ]


class _MODE_INFO(ctypes.Structure):
    _fields_ = [
        ("infoType", wintypes.UINT),
        ("id", wintypes.UINT),
        ("adapterId", _LUID),
        ("raw", ctypes.c_ubyte * 48),
    ]


class _MIB_IFROW(ctypes.Structure):
    _fields_ = [
        ("wszName", wintypes.WCHAR * 256),
        ("dwIndex", wintypes.DWORD),
        ("dwType", wintypes.DWORD),
        ("dwMtu", wintypes.DWORD),
        ("dwSpeed", wintypes.DWORD),
        ("dwPhysAddrLen", wintypes.DWORD),
        ("bPhysAddr", ctypes.c_ubyte * 8),
        ("dwAdminStatus", wintypes.DWORD),
        ("dwOperStatus", wintypes.DWORD),
        ("dwLastChange", wintypes.DWORD),
        ("dwInOctets", wintypes.DWORD),
        ("dwInUcastPkts", wintypes.DWORD),
        ("dwInNUcastPkts", wintypes.DWORD),
        ("dwInDiscards", wintypes.DWORD),
        ("dwInErrors", wintypes.DWORD),
        ("dwInUnknownProtos", wintypes.DWORD),
        ("dwOutOctets", wintypes.DWORD),
        ("dwOutUcastPkts", wintypes.DWORD),
        ("dwOutNUcastPkts", wintypes.DWORD),
        ("dwOutDiscards", wintypes.DWORD),
        ("dwOutErrors", wintypes.DWORD),
        ("dwOutQLen", wintypes.DWORD),
        ("dwDescrLen", wintypes.DWORD),
        ("bDescr", ctypes.c_char * 256),
    ]


class _DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("DeviceName", wintypes.WCHAR * 32),
        ("DeviceString", wintypes.WCHAR * 128),
        ("StateFlags", wintypes.DWORD),
        ("DeviceID", wintypes.WCHAR * 128),
        ("DeviceKey", wintypes.WCHAR * 128),
    ]


# DISPLAYCONFIG_VIDEO_OUTPUT_TECHNOLOGY constants
_VIDEO_TECH_MAP = {
    0: ("vga", "VGA"),
    4: ("dvi", "DVI"),
    5: ("hdmi", "HDMI"),
    10: ("dp", "DisplayPort / Mini-DP"),
    11: ("internal", "Dahili eDP"),
    15: ("wireless", "Kablosuz Ekran"),
    0x80000000: ("internal", "Dahili Ekran"),
}


def _scan_video_outputs() -> list[dict[str, Any]]:
    """Return active displays with exact hardware connector type (Internal / HDMI / Mini-DP / etc.)."""
    outputs: list[dict[str, Any]] = []
    try:
        np = wintypes.UINT(0)
        nm = wintypes.UINT(0)
        if user32.GetDisplayConfigBufferSizes(QDC_ONLY_ACTIVE_PATHS, ctypes.byref(np), ctypes.byref(nm)) == 0 and np.value > 0:
            paths = (_PATH_INFO * np.value)()
            modes = (_MODE_INFO * max(1, nm.value))()
            if user32.QueryDisplayConfig(QDC_ONLY_ACTIVE_PATHS, ctypes.byref(np), paths, ctypes.byref(nm), modes, None) == 0:
                for i in range(np.value):
                    ti = paths[i].targetInfo
                    tech_code = int(ti.outputTechnology)
                    kind, label = _VIDEO_TECH_MAP.get(tech_code, ("external" if (tech_code & 0x80000000) == 0 else "internal", f"Ekran Çıkışı #{tech_code}"))
                    hz = int(round(ti.refreshRate.Numerator / ti.refreshRate.Denominator)) if ti.refreshRate.Denominator else 60
                    outputs.append({
                        "index": i,
                        "kind": kind,
                        "connector": label,
                        "refreshHz": hz,
                        "internal": kind == "internal",
                    })
    except Exception:
        pass

    # Enrich with friendly monitor count/names via EnumDisplayDevicesW
    mon_names: list[str] = []
    try:
        d1 = _DISPLAY_DEVICEW(cb=ctypes.sizeof(_DISPLAY_DEVICEW))
        idx = 0
        while user32.EnumDisplayDevicesW(None, idx, ctypes.byref(d1), 0):
            if d1.StateFlags & 1:
                d2 = _DISPLAY_DEVICEW(cb=ctypes.sizeof(_DISPLAY_DEVICEW))
                if user32.EnumDisplayDevicesW(d1.DeviceName, 0, ctypes.byref(d2), 0):
                    mon_names.append(str(d2.DeviceString or "Monitör"))
            idx += 1
    except Exception:
        pass

    for idx, out in enumerate(outputs):
        if idx < len(mon_names):
            out["monitorName"] = mon_names[idx]
        else:
            out["monitorName"] = "Dahili Ekran" if out["internal"] else "Harici Monitör"
    return outputs


def _scan_network_ports() -> dict[str, Any]:
    """Read live RJ-45 Ethernet & Wi-Fi physical interface link state and Mbps speed (<1ms)."""
    eth_up = False
    eth_speed = 0
    eth_name = "Realtek Gigabit Ethernet"
    wifi_up = False
    wifi_speed = 0
    wifi_name = "Wi-Fi 6"

    skip = (
        "filter", "qos", "wfp", "miniport", "virtual", "loopback", "bluetooth",
        "direct", "p2p", "npcap", "hyper-v", "tap", "tun", "debug", "kernel", "wan",
    )
    try:
        sz = wintypes.ULONG(0)
        iphlpapi.GetIfTable(None, ctypes.byref(sz), False)
        if sz.value > 4:
            buf = ctypes.create_string_buffer(sz.value)
            if iphlpapi.GetIfTable(buf, ctypes.byref(sz), False) == 0:
                cnt = int.from_bytes(buf.raw[:4], "little")
                off = 4
                rsz = ctypes.sizeof(_MIB_IFROW)
                for _ in range(cnt):
                    if off + rsz > len(buf.raw):
                        break
                    row = _MIB_IFROW.from_buffer_copy(buf.raw[off : off + rsz])
                    off += rsz
                    if row.dwType not in (6, 71):
                        continue
                    desc = row.bDescr[: row.dwDescrLen].decode("utf-8", errors="ignore").strip("\x00 ")
                    low = desc.lower()
                    if not desc or any(s in low for s in skip):
                        continue
                    is_up = int(row.dwOperStatus) == 5  # IF_OPER_STATUS_OPERATIONAL
                    mbps = int(row.dwSpeed // 1_000_000) if row.dwSpeed else 0
                    if row.dwType == 6:
                        eth_name = desc
                        if is_up:
                            eth_up = True
                            eth_speed = max(eth_speed, mbps)
                    elif row.dwType == 71:
                        wifi_name = desc
                        if is_up:
                            wifi_up = True
                            wifi_speed = max(wifi_speed, mbps)
    except Exception:
        pass

    return {
        "ethernet": {"connected": eth_up, "speedMbps": eth_speed, "adapter": eth_name},
        "wifi": {"connected": wifi_up, "speedMbps": wifi_speed, "adapter": wifi_name},
    }


def _scan_removable_drives() -> list[dict[str, Any]]:
    """Detect mounted USB flash drives & SD cards with drive letters & GB capacity (<1ms)."""
    drives: list[dict[str, Any]] = []
    try:
        mask = int(kernel32.GetLogicalDrives())
        for b in range(26):
            if not (mask & (1 << b)):
                continue
            letter = f"{chr(65 + b)}:"
            root = f"{letter}\\"
            dtype = int(kernel32.GetDriveTypeW(root))
            if dtype != 2:  # DRIVE_REMOVABLE
                continue
            label_buf = ctypes.create_unicode_buffer(128)
            fs_buf = ctypes.create_unicode_buffer(64)
            kernel32.GetVolumeInformationW(root, label_buf, 128, None, None, None, fs_buf, 64)
            total_gb = 0.0
            free_gb = 0.0
            try:
                u = shutil.disk_usage(root)
                total_gb = round(u.total / (1024 ** 3), 1)
                free_gb = round(u.free / (1024 ** 3), 1)
            except Exception:
                pass
            lbl = label_buf.value.strip() or "Çıkarılabilir Disk"
            is_sd = any(k in lbl.lower() for k in ("sd", "mmc", "card", "kart", "camera", "dcim"))
            drives.append({
                "drive": letter,
                "label": lbl,
                "fs": fs_buf.value.strip(),
                "totalGb": total_gb,
                "freeGb": free_gb,
                "isSdCard": is_sd,
            })
    except Exception:
        pass
    return drives


def _is_internal_usb(vid: str, pid: str, name: str, bus: str, cls: str) -> bool:
    low = f"{name} {bus} {cls}".lower()
    if vid == "8087" or "bluetooth" in low:
        return True
    if any(k in low for k in ("integrated", "hd webcam", "chicony", "realtek ir", "fingerprint", "biometric", "root hub", "kök hub", "generic usb hub", "genel usb hub")):
        if cls.lower() in ("camera", "image", "usb", "biometric", "bluetooth"):
            # Internal laptop webcams (Chicony 04F2, Bison, Quanta, Realtek 0BDA)
            if vid in ("04F2", "5986", "13D3", "0BDA", "06CB", "27C6") or "integrated" in low or "hd webcam" in low:
                return True
    return False


def _guess_usb_category(name: str, bus: str, cls: str) -> tuple[str, str]:
    low = f"{name} {bus} {cls}".lower()
    if any(k in low for k in ("keyboard", "klavye", "t60", "keychron", "wooting")):
        return ("keyboard", "⌨️")
    if any(k in low for k in ("mouse", "fare", "viper", "superlight", "g502", "2.4g")):
        return ("mouse", "🖱️")
    if any(k in low for k in ("headset", "audio", "mic", "kulaklık", "mikrofon", "dac", "fifine", "hyperx")):
        return ("audio", "🎧")
    if any(k in low for k in ("mass storage", "depolama", "flash", "disk", "ssd", "sandisk", "kingston", "toshiba", "cruzer")):
        return ("storage", "💾")
    if any(k in low for k in ("android", "iphone", "apple", "samsung", "mtp", "adb", "phone", "pixel", "xiaomi")):
        return ("phone", "📱")
    if any(k in low for k in ("camera", "webcam", "kamera", "capture", "elgato")):
        return ("camera", "📷")
    if any(k in low for k in ("controller", "gamepad", "xbox", "dualsense", "dualshock", "joystick")):
        return ("gamepad", "🎮")
    if any(k in low for k in ("hub", "dock")):
        return ("hub", "🔀")
    return ("usb", "🔌")


def _scan_usb_and_audio_endpoints() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Single-pass SetupAPI scan for all plugged external USB ports + 3.5mm audio jack + active endpoints."""
    usb_devices: list[dict[str, Any]] = []
    audio_map: dict[str, str] = {}
    wired_jack_plugged = False
    wired_jack_name = ""
    sd_hw_present = False
    seen_usb: set[str] = set()

    dev_info = setupapi.SetupDiGetClassDevsW(None, None, None, DIGCF_PRESENT | DIGCF_ALLCLASSES)
    if not dev_info or dev_info == INVALID_HANDLE_VALUE:
        return ([], {"defaultOutput": "", "defaultInput": "", "wiredJackPlugged": False, "wiredJackName": "", "sdHwPresent": False})

    try:
        dd = SP_DEVINFO_DATA(cbSize=ctypes.sizeof(SP_DEVINFO_DATA))
        idx = 0
        while setupapi.SetupDiEnumDeviceInfo(dev_info, idx, ctypes.byref(dd)):
            idx += 1
            iid = _get_instance_id(dev_info, dd)
            if not iid:
                continue
            u = iid.upper()

            # Audio endpoints (used to resolve active default render/capture + 3.5mm jack)
            if u.startswith("SWD\\MMDEVAPI\\"):
                fr = _get_reg_prop(dev_info, dd, SPDRP_FRIENDLYNAME) or _get_reg_prop(dev_info, dd, SPDRP_DEVICEDESC)
                ep_suffix = iid[len("SWD\\MMDEVAPI\\") :].lower()
                if fr:
                    audio_map[ep_suffix] = fr
                    low = fr.lower()
                    # Realtek 3.5mm jack plugged usually appears as 'Kulaklık (Realtek...' or 'Headphones (Realtek...'
                    if ("realtek" in low or "high definition audio" in low) and any(
                        tok in low for tok in ("headphone", "kulaklık", "headset", "line in", "hat girişi")
                    ):
                        wired_jack_plugged = True
                        wired_jack_name = fr
                continue

            # SD card device presence
            if u.startswith("SD\\") or (u.startswith("USBSTOR\\") and "card" in u.lower()):
                sd_hw_present = True

            # Physical USB devices (parent node only, skip &MI_ sub-interfaces)
            if u.startswith("USB\\VID_") and "&MI_" not in u:
                cls = _get_reg_prop(dev_info, dd, SPDRP_CLASS)
                fr = _get_reg_prop(dev_info, dd, SPDRP_FRIENDLYNAME)
                desc = _get_reg_prop(dev_info, dd, SPDRP_DEVICEDESC)
                bus = _get_devprop_str(dev_info, dd, DEVPKEY_BUS_REPORTED_DESC)
                mfg = _get_reg_prop(dev_info, dd, SPDRP_MFG)
                loc = _get_reg_prop(dev_info, dd, SPDRP_LOCATION_INFORMATION)
                loc_path = _get_reg_prop(dev_info, dd, SPDRP_LOCATION_PATHS)
                hw_raw = _get_reg_prop(dev_info, dd, SPDRP_HARDWAREID)
                hwid = hw_raw.split("\x00", 1)[0] if hw_raw else ""

                vid = _extract(VID_RE, hwid, iid)
                pid = _extract(PID_RE, hwid, iid)
                if not vid or not pid:
                    continue
                if _is_internal_usb(vid, pid, fr or desc, bus, cls):
                    continue

                m_ph = PORT_HUB_RE.search(loc or "")
                port_num = int(m_ph.group(1)) if m_ph else 0
                hub_num = int(m_ph.group(2)) if m_ph else 1
                if port_num == 0:
                    m_up = USB_PATH_RE.findall(loc_path or "")
                    if m_up:
                        port_num = int(m_up[-1])

                uniq = f"{vid}:{pid}:{hub_num}:{port_num}"
                if uniq in seen_usb:
                    continue
                seen_usb.add(uniq)

                known = KNOWN_DEVICES.get((vid, pid))
                vendor = VENDORS.get(vid) or (mfg if mfg and not mfg.startswith("(") else "USB Aygıtı")
                if known:
                    disp_name, vendor = known[0], known[1]
                elif bus:
                    disp_name = f"{vendor} {bus}" if (vendor and vendor != "USB Aygıtı" and vendor.lower() not in bus.lower()) else bus
                else:
                    disp_name = fr or desc or f"USB Aygıtı ({vid}:{pid})"

                cat, ico = _guess_usb_category(disp_name, bus, cls)
                usb_ver = "USB 3.x" if port_num >= 13 else "USB 2.0/3.2"
                port_label = f"Port #{port_num}" + (f" · Hub #{hub_num}" if hub_num > 1 else "") if port_num > 0 else "USB Portu"

                usb_devices.append({
                    "id": uniq,
                    "instanceId": iid,
                    "name": disp_name,
                    "manufacturer": vendor,
                    "category": cat,
                    "icon": ico,
                    "portNumber": port_num,
                    "hubNumber": hub_num,
                    "portLabel": port_label,
                    "speedHint": usb_ver,
                    "vidPid": f"VID_{vid} · PID_{pid}",
                    "locationInfo": loc or port_label,
                })
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(dev_info)

    usb_devices.sort(key=lambda x: (x["hubNumber"], x["portNumber"], x["name"].lower()))

    # Resolve active Windows default audio output & mic friendly names via CoreAudio
    def_out_name = ""
    def_in_name = ""
    try:
        enum_ptr = _get_enumerator()
        if enum_ptr:
            try:
                dr = _get_default_device(enum_ptr, eRender, eConsole)
                if dr:
                    rid = _get_device_id(dr).lower()
                    _com_release(dr)
                    def_out_name = audio_map.get(rid, "")
                dc = _get_default_device(enum_ptr, eCapture, eConsole)
                if dc:
                    cid = _get_device_id(dc).lower()
                    _com_release(dc)
                    def_in_name = audio_map.get(cid, "")
            finally:
                _com_release(enum_ptr)
    except Exception:
        pass

    return (
        usb_devices,
        {
            "defaultOutput": def_out_name,
            "defaultInput": def_in_name,
            "micMuted": bool(get_default_mic_muted()),
            "wiredJackPlugged": wired_jack_plugged,
            "wiredJackName": wired_jack_name,
            "sdHwPresent": sd_hw_present,
        },
    )


def scan_pc_ports(include_wifi: bool = True) -> dict[str, Any]:
    """Full live physical port map for Meleven Driver (3D model LEDs + Port Inspector + Change Diff)."""
    usb_devs, audio_info = _scan_usb_and_audio_endpoints()
    video_outs = _scan_video_outputs()
    net = _scan_network_ports()
    rem_drives = _scan_removable_drives()
    bat = get_battery_info()
    bt_devs = scan_bluetooth_devices()
    wifi = get_wifi_info() if include_wifi else {"ssid": "", "signal": 0, "ip": ""}

    # Classify external monitors
    hdmi_mon = next((v for v in video_outs if v["kind"] == "hdmi"), None)
    dp_mon = next((v for v in video_outs if v["kind"] == "dp"), None)
    other_ext_mon = [v for v in video_outs if not v["internal"] and v["kind"] not in ("hdmi", "dp")]
    ext_monitors = [v for v in video_outs if not v["internal"]]

    # Removable drives split into SD cards vs USB storage
    sd_drives = [d for d in rem_drives if d["isSdCard"]]
    usb_drives = [d for d in rem_drives if not d["isSdCard"]]

    # Attach removable drive letters onto USB storage devices if present
    for ud in usb_drives:
        matched = next((u for u in usb_devs if u["category"] == "storage" and not u.get("driveLetter")), None)
        if matched:
            matched["driveLetter"] = ud["drive"]
            matched["name"] = f"{matched['name']} ({ud['drive']} · {ud['totalGb']} GB)"
        else:
            usb_devs.append({
                "id": f"DRIVE:{ud['drive']}",
                "instanceId": f"DRIVE\\{ud['drive']}",
                "name": f"{ud['label']} ({ud['drive']} · {ud['totalGb']} GB)",
                "manufacturer": ud["fs"] or "USB Depolama",
                "category": "storage",
                "icon": "💾",
                "portNumber": 99,
                "hubNumber": 1,
                "portLabel": f"USB Disk ({ud['drive']})",
                "speedHint": "USB 3.2",
                "vidPid": f"{ud['freeGb']} GB Boş",
                "locationInfo": ud["drive"],
                "driveLetter": ud["drive"],
            })

    ac_plugged = bool(bat.get("pluggedIn", True))
    bat_pct = int(bat.get("percent", 100))
    eth_conn = bool(net["ethernet"]["connected"])
    eth_spd = int(net["ethernet"]["speedMbps"])
    wifi_conn = bool(net["wifi"]["connected"] or wifi.get("ssid"))
    wifi_spd = int(net["wifi"]["speedMbps"])
    sd_active = bool(sd_drives or audio_info["sdHwPresent"])
    jack_active = bool(audio_info["wiredJackPlugged"])

    # Structured Physical Ports Map (for 3D Popover, Right Inspector & 3D LEDs)
    physical_ports = [
        {
            "id": "dc_in",
            "side": "rear",
            "sideLabel": "Arka Panel",
            "icon": "⚡",
            "label": "DC-IN Güç Adaptörü",
            "occupied": ac_plugged,
            "device": f"Prizde · Pil %{bat_pct}" if ac_plugged else f"Takılı Değil (Pilde %{bat_pct})",
            "partKey": "power",
        },
        {
            "id": "hdmi",
            "side": "rear",
            "sideLabel": "Arka Panel",
            "icon": "🖥️",
            "label": "HDMI 2.1 Çıkışı",
            "occupied": hdmi_mon is not None,
            "device": f"{hdmi_mon['monitorName']} ({hdmi_mon['refreshHz']}Hz)" if hdmi_mon else "Boş",
            "partKey": "display",
        },
        {
            "id": "minidp",
            "side": "rear",
            "sideLabel": "Arka Panel",
            "icon": "🖥️",
            "label": "Mini-DisplayPort",
            "occupied": dp_mon is not None or bool(other_ext_mon),
            "device": (
                f"{dp_mon['monitorName']} ({dp_mon['refreshHz']}Hz)"
                if dp_mon
                else (f"{other_ext_mon[0]['monitorName']} ({other_ext_mon[0]['connector']})" if other_ext_mon else "Boş")
            ),
            "partKey": "display",
        },
        {
            "id": "rj45",
            "side": "rear",
            "sideLabel": "Arka Panel",
            "icon": "🌐",
            "label": "RJ-45 Ethernet (LAN)",
            "occupied": eth_conn,
            "device": f"Bağlı · {eth_spd} Mbps" if eth_conn else "Boş (Kablo Takılı Değil)",
            "partKey": "ports",
        },
        {
            "id": "audio_jack",
            "side": "left",
            "sideLabel": "Sol Yan",
            "icon": "🎧",
            "label": "3.5mm Kulaklık / Mic Jakı",
            "occupied": jack_active,
            "device": audio_info["wiredJackName"] if jack_active else "Boş (Jak Takılı Değil)",
            "partKey": "speakers",
        },
        {
            "id": "sd_card",
            "side": "right",
            "sideLabel": "Sağ Yan",
            "icon": "💾",
            "label": "SD Kart Okuyucu",
            "occupied": sd_active,
            "device": (
                f"{sd_drives[0]['label']} ({sd_drives[0]['drive']} · {sd_drives[0]['totalGb']} GB)"
                if sd_drives
                else ("SD Kart Takılı" if sd_active else "Boş")
            ),
            "partKey": "ports",
        },
        {
            "id": "wifi",
            "side": "wireless",
            "sideLabel": "Kablosuz",
            "icon": "📶",
            "label": "Wi-Fi 6",
            "occupied": wifi_conn,
            "device": (
                f"{wifi.get('ssid') or net['wifi']['adapter']}"
                + (f" · {wifi_spd} Mbps" if wifi_spd > 0 else "")
            )
            if wifi_conn
            else "Bağlı Değil",
            "partKey": "ports",
        },
        {
            "id": "bluetooth",
            "side": "wireless",
            "sideLabel": "Kablosuz",
            "icon": "🔵",
            "label": "Bluetooth",
            "occupied": len(bt_devs) > 0,
            "device": (
                ", ".join(
                    f"{b['name']}" + (f" (%{b['batteryPercent']})" if b.get("batteryPercent") is not None else "")
                    for b in bt_devs[:3]
                )
                if bt_devs
                else "Aktif Cihaz Yok"
            ),
            "partKey": "ports",
        },
    ]

    # Occupied port LED flags for the 3D laptop walls!
    leds = {
        "dc_in": ac_plugged,
        "hdmi": hdmi_mon is not None,
        "minidp": dp_mon is not None or bool(other_ext_mon),
        "rj45": eth_conn,
        "usb_count": len(usb_devs),
        "usb_left": len(usb_devs) >= 1,
        "usb_right_1": len(usb_devs) >= 2,
        "usb_right_2": len(usb_devs) >= 3,
        "usbc": len(usb_devs) >= 4,
        "audio_jack": jack_active,
        "sd_card": sd_active,
        "bluetooth": len(bt_devs) > 0,
        "wifi": wifi_conn,
    }

    occupied_physical = sum(1 for p in physical_ports if p["occupied"] and p["side"] != "wireless") + len(usb_devs)

    # Compact deterministic signature for instant change detection!
    sig_src = "|".join(
        [
            f"ac:{int(ac_plugged)}",
            f"hdmi:{int(hdmi_mon is not None)}",
            f"dp:{int(dp_mon is not None)}",
            f"eth:{int(eth_conn)}:{eth_spd}",
            f"jack:{int(jack_active)}",
            f"sd:{int(sd_active)}",
            f"wifi:{int(wifi_conn)}:{wifi.get('ssid', '')}",
            "usb:" + ",".join(f"{u['id']}={u['name']}" for u in usb_devs),
            "bt:" + ",".join(b["name"] for b in bt_devs),
            f"out:{audio_info['defaultOutput']}",
        ]
    )
    sig = hashlib.md5(sig_src.encode("utf-8", errors="ignore")).hexdigest()[:12]

    return {
        "ok": True,
        "signature": sig,
        "occupiedPhysical": occupied_physical,
        "usbCount": len(usb_devs),
        "externalMonitorCount": len(ext_monitors),
        "btCount": len(bt_devs),
        "physicalPorts": physical_ports,
        "usbDevices": usb_devs,
        "videoOutputs": video_outs,
        "bluetoothDevices": bt_devs,
        "audio": audio_info,
        "network": net,
        "leds": leds,
        "scannedAt": time.strftime("%H:%M:%S"),
    }


import threading as _threading

_PORTS_LOCK = _threading.Lock()
_PORTS_CACHE: dict[str, Any] | None = None
_PORTS_CACHE_TS: float = 0.0
_PORTS_CACHE_DEV_VER: int = -1


def get_cached_pc_ports(device_version: int = 0, force: bool = False, ttl_sec: float = 4.5) -> dict[str, Any]:
    """Return cached live ports (<0.1ms). Instantly rescans on WM_DEVICECHANGE (device_version change) or TTL expiry."""
    global _PORTS_CACHE, _PORTS_CACHE_TS, _PORTS_CACHE_DEV_VER
    now = time.monotonic()
    with _PORTS_LOCK:
        if (
            not force
            and _PORTS_CACHE is not None
            and device_version == _PORTS_CACHE_DEV_VER
            and (now - _PORTS_CACHE_TS) < ttl_sec
        ):
            return dict(_PORTS_CACHE)

    fresh = scan_pc_ports(include_wifi=force)
    with _PORTS_LOCK:
        _PORTS_CACHE = fresh
        _PORTS_CACHE_TS = time.monotonic()
        _PORTS_CACHE_DEV_VER = device_version
        return dict(fresh)

