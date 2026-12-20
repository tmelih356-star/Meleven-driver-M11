"""Real-time Windows device detection using native SetupAPI (ctypes):
- Recognizes Blic T60 (VID_258A · PID_0049) specifically
- Separates Touchpad from Mouse
- Merges each physical Audio device's Speaker/Headphones + Microphone into ONE unified device
- Filters out Hands-Free duplicate audio endpoints and virtual system noise
- Reads rich Driver Version/Date/Provider/INF/Service/Location telemetry
- Scans paired/active Bluetooth devices
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import datetime
import re
import time
from typing import Any

setupapi = ctypes.WinDLL("setupapi", use_last_error=True)

DIGCF_PRESENT = 0x00000002
DIGCF_ALLCLASSES = 0x00000004

SPDRP_DEVICEDESC = 0x00000000
SPDRP_HARDWAREID = 0x00000001
SPDRP_SERVICE = 0x00000004
SPDRP_CLASS = 0x00000007
SPDRP_MFG = 0x0000000B
SPDRP_FRIENDLYNAME = 0x0000000C
SPDRP_LOCATION_INFORMATION = 0x0000000D
SPDRP_PHYSICAL_DEVICE_OBJECT_NAME = 0x0000000E
SPDRP_ENUMERATOR_NAME = 0x00000016

INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

VID_RE = re.compile(r"VID_([0-9A-Fa-f]{4})", re.IGNORECASE)
PID_RE = re.compile(r"PID_([0-9A-Fa-f]{4})", re.IGNORECASE)
PAREN_RE = re.compile(r"\(([^()]+)\)")

# Exact known hardware profiles (VID, PID) -> (Model Name, Manufacturer, Model Tag)
KNOWN_DEVICES: dict[tuple[str, str], tuple[str, str, str]] = {
    ("258A", "0049"): ("Blic T60 (%60 Mekanik Klavye)", "Blic / SinoWealth", "BLIC_T60"),
}

VENDORS: dict[str, str] = {
    "046D": "Logitech", "1532": "Razer", "1038": "SteelSeries", "1B1C": "Corsair",
    "0951": "HyperX / Kingston", "03F0": "HP / HyperX", "0B05": "ASUS ROG",
    "045E": "Microsoft", "054C": "Sony", "05AC": "Apple", "1E7D": "ROCCAT",
    "258A": "Blic / SinoWealth", "320F": "Glorious / Keychron", "3434": "Keychron",
    "31E3": "Wooting", "3710": "Pulsar Gaming Gears", "373B": "Lamzu",
    "3554": "VXE / VGN / ATK", "25A7": "Areson / Attack Shark", "046A": "Cherry",
    "2516": "Cooler Master", "12CF": "Cougar", "24AE": "Rapoo", "1EA7": "Sharkoon",
    "04D9": "Holtek", "093A": "PixArt Imaging", "30FA": "Instant Microelectronics",
    "1BCF": "Sunplus / Gaming Mouse", "0458": "Genius", "1395": "Sennheiser / EPOS",
    "0BDA": "Realtek", "0D8C": "C-Media Audio", "1235": "Focusrite",
    "0ECB": "JBL / Harman", "041E": "Creative Labs", "1462": "MSI",
    "1044": "Gigabyte", "057E": "Nintendo", "28DE": "Valve", "2DC8": "8BitDo",
    "04F2": "Chicony", "17EF": "Lenovo", "413C": "Dell", "04E8": "Samsung",
    "262A": "Savitech Audio", "18D1": "Google", "2B89": "Fifine Audio",
    "2F24": "Rampage / Gamepower", "1A2C": "Semico Keyboard",
    "0C45": "Microdia / Redragon", "3151": "YICHIP / Royal Kludge",
}

CATEGORY_LABELS = {
    "Mouse": "Fare",
    "Touchpad": "Dokunmatik Yüzey",
    "Keyboard": "Klavye",
    "Audio": "Kulaklık / Ses",
    "Camera": "Kamera",
    "Gamepad": "Oyun Kolu",
    "OtherUsb": "Diğer USB / HID",
}

CATEGORY_ORDER = {
    "Mouse": 0, "Keyboard": 1, "Audio": 2, "Touchpad": 3, "Camera": 4, "Gamepad": 5, "OtherUsb": 6,
}

VIRTUAL_INSTANCE_TOKENS = (
    "CONVERTEDDEVICE", "SYNTHETICGAMEPAD", "INTC816", "INTC81",
    "ACPI\\INT", "RDP_MOU", "RDP_KBD", "ROOT\\", "HTREE\\",
)

MOUSE_HINTS = ("mouse", "fare", "trackball", "pointer", "viper", "deathadder", "superlight", "g pro", "g502", "aerox", "basilisk")
KEYBOARD_HINTS = ("keyboard", "klavye", "keypad", "keychron", "wooting", "blackwidow", "huntsman", "apex pro", "alloy", "t60")


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class DEVPROPKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


class SP_DEVINFO_DATA(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("ClassGuid", GUID), ("DevInst", wintypes.DWORD), ("Reserved", ctypes.c_size_t)]


def _pk(d1: int, d2: int, d3: int, d4: tuple[int, ...], pid: int) -> DEVPROPKEY:
    return DEVPROPKEY(GUID(d1, d2, d3, (ctypes.c_ubyte * 8)(*d4)), pid)


DEVPKEY_BUS_REPORTED_DESC = _pk(0x540B947E, 0x8B40, 0x45BC, (0xA8, 0xA2, 0x6A, 0x0B, 0x89, 0x4C, 0xBD, 0xA2), 4)
DEVPKEY_DRIVER_DATE = _pk(0xA8B865DD, 0x2E3D, 0x4094, (0xAD, 0x97, 0xE5, 0x93, 0xA7, 0x0C, 0x75, 0xD6), 2)
DEVPKEY_DRIVER_VERSION = _pk(0xA8B865DD, 0x2E3D, 0x4094, (0xAD, 0x97, 0xE5, 0x93, 0xA7, 0x0C, 0x75, 0xD6), 3)
DEVPKEY_DRIVER_INF_PATH = _pk(0xA8B865DD, 0x2E3D, 0x4094, (0xAD, 0x97, 0xE5, 0x93, 0xA7, 0x0C, 0x75, 0xD6), 5)
DEVPKEY_DRIVER_PROVIDER = _pk(0xA8B865DD, 0x2E3D, 0x4094, (0xAD, 0x97, 0xE5, 0x93, 0xA7, 0x0C, 0x75, 0xD6), 9)
DEVPKEY_BT_BATTERY = _pk(0x104EA319, 0x6EE2, 0x4701, (0xBD, 0x47, 0x8D, 0xDB, 0xF4, 0x25, 0xBB, 0xE5), 2)
DEVPKEY_AEP_IS_CONNECTED = _pk(0x83DA6326, 0x97A6, 0x4088, (0x94, 0x53, 0xA1, 0x92, 0x3F, 0x57, 0x3B, 0x29), 15)

BT_MAC_RE = re.compile(r"(?:DEV_|BLUETOOTHDEVICE_|&)([0-9A-Fa-f]{12})(?:_|\\|$)")

setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, wintypes.HWND, wintypes.DWORD]
setupapi.SetupDiGetClassDevsW.restype = ctypes.c_void_p
setupapi.SetupDiEnumDeviceInfo.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(SP_DEVINFO_DATA)]
setupapi.SetupDiEnumDeviceInfo.restype = wintypes.BOOL
setupapi.SetupDiGetDeviceRegistryPropertyW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA), wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
]
setupapi.SetupDiGetDeviceRegistryPropertyW.restype = wintypes.BOOL
setupapi.SetupDiGetDevicePropertyW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA), ctypes.POINTER(DEVPROPKEY),
    ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p, wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
]
setupapi.SetupDiGetDevicePropertyW.restype = wintypes.BOOL
setupapi.SetupDiGetDeviceInstanceIdW.argtypes = [
    ctypes.c_void_p, ctypes.POINTER(SP_DEVINFO_DATA), wintypes.LPWSTR,
    wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
]
setupapi.SetupDiGetDeviceInstanceIdW.restype = wintypes.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
setupapi.SetupDiDestroyDeviceInfoList.restype = wintypes.BOOL


def _get_reg_prop(dev_info: int, dev_data: SP_DEVINFO_DATA, prop: int) -> str:
    rt, rs = wintypes.DWORD(0), wintypes.DWORD(0)
    setupapi.SetupDiGetDeviceRegistryPropertyW(dev_info, ctypes.byref(dev_data), prop, ctypes.byref(rt), None, 0, ctypes.byref(rs))
    if rs.value == 0:
        return ""
    buf = ctypes.create_string_buffer(rs.value)
    ok = setupapi.SetupDiGetDeviceRegistryPropertyW(dev_info, ctypes.byref(dev_data), prop, ctypes.byref(rt), buf, rs.value, ctypes.byref(rs))
    return buf.raw.decode("utf-16-le", errors="ignore").rstrip("\x00") if ok else ""


def _get_devprop_bytes(dev_info: int, dev_data: SP_DEVINFO_DATA, propkey: DEVPROPKEY) -> bytes:
    pt, rs = wintypes.DWORD(0), wintypes.DWORD(0)
    setupapi.SetupDiGetDevicePropertyW(dev_info, ctypes.byref(dev_data), ctypes.byref(propkey), ctypes.byref(pt), None, 0, ctypes.byref(rs), 0)
    if rs.value == 0:
        return b""
    buf = ctypes.create_string_buffer(rs.value)
    ok = setupapi.SetupDiGetDevicePropertyW(dev_info, ctypes.byref(dev_data), ctypes.byref(propkey), ctypes.byref(pt), buf, rs.value, ctypes.byref(rs), 0)
    return buf.raw if ok else b""


def _get_devprop_str(dev_info: int, dev_data: SP_DEVINFO_DATA, propkey: DEVPROPKEY) -> str:
    raw = _get_devprop_bytes(dev_info, dev_data, propkey)
    return raw.decode("utf-16-le", errors="ignore").rstrip("\x00").strip() if raw else ""


def _get_driver_date_str(dev_info: int, dev_data: SP_DEVINFO_DATA) -> str:
    raw = _get_devprop_bytes(dev_info, dev_data, DEVPKEY_DRIVER_DATE)
    if len(raw) < 8:
        return ""
    ft = int.from_bytes(raw[:8], "little")
    if ft <= 0:
        return ""
    try:
        return (datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=ft / 10)).strftime("%d.%m.%Y")
    except Exception:
        return ""


def _get_instance_id(dev_info: int, dev_data: SP_DEVINFO_DATA) -> str:
    req = wintypes.DWORD(0)
    setupapi.SetupDiGetDeviceInstanceIdW(dev_info, ctypes.byref(dev_data), None, 0, ctypes.byref(req))
    if req.value == 0:
        return ""
    buf = ctypes.create_unicode_buffer(req.value)
    ok = setupapi.SetupDiGetDeviceInstanceIdW(dev_info, ctypes.byref(dev_data), buf, req.value, ctypes.byref(req))
    return buf.value if ok else ""


def _extract(pattern: re.Pattern[str], *sources: str) -> str:
    for src in sources:
        if not src:
            continue
        m = pattern.search(src)
        if m:
            return m.group(1).upper()
    return ""


def _is_virtual_noise(instance_id: str, enumerator: str) -> bool:
    ui, ue = instance_id.upper(), enumerator.upper()
    return ue in ("ROOT", "HTREE") or any(tok in ui for tok in VIRTUAL_INSTANCE_TOKENS)


def _classify(device_class: str, enumerator: str, name: str, hardware_id: str) -> str | None:
    cls = device_class.strip().lower()
    lower_name = name.lower()
    upper_enum = enumerator.strip().upper()

    if cls == "mouse":
        return "Mouse"
    if cls == "keyboard":
        return "Keyboard"
    if cls == "audioendpoint":
        return "Audio"
    if cls in ("camera", "image"):
        return "Camera"
    if cls in ("xboxcomposite", "xnacomposite"):
        return "Gamepad"
    if cls == "hidclass":
        if any(k in lower_name for k in ("controller", "gamepad", "joystick", "xbox", "dualshock", "dualsense", "oyun denetleyici")):
            return "Gamepad"
        return None
    if cls == "usb" and upper_enum == "USB":
        noise = ("root hub", "kök hub", "generic usb hub", "genel usb hub", "host controller", "ana bilgisayar denetleyicisi", "composite device", "bileşik aygıt", "usb input device", "usb giriş aygıtı")
        if any(n in lower_name for n in noise):
            return None
        if "vid_" in hardware_id.lower():
            return "OtherUsb"
    return None


def _extract_audio_hardware_group(raw_name: str) -> tuple[str, bool]:
    """Extract clean physical audio hardware name from Windows endpoint name.
    e.g. 'Kulaklıklar (QCY H3S)' & 'Kulaklık (QCY H3S)' -> ('QCY H3S', False)
         'Hoparlör (Realtek(R) Audio)' & 'Mikrofon (Realtek(R) Audio)' -> ('Realtek(R) Audio', True)
    """
    m = PAREN_RE.search(raw_name)
    inner = m.group(1).strip() if m else raw_name.strip()
    # Normalize "Realtek(R) Audio" when nested parens exist
    if "realtek" in raw_name.lower():
        return ("Laptop Ses Sistemi (Realtek Audio)", True)
    # Strip "Hands-Free" suffix for grouping check
    clean = re.sub(r"\s*hands-free.*$", "", inner, flags=re.IGNORECASE).strip()
    is_laptop = any(k in clean.lower() for k in ("realtek", "high definition audio", "intel", "amd audio", "conexant", "synaptics"))
    return (clean or raw_name.strip(), is_laptop)


def _infer_primary_category(usb_name: str) -> str | None:
    low = usb_name.lower()
    has_m = any(h in low for h in MOUSE_HINTS)
    has_k = any(h in low for h in KEYBOARD_HINTS)
    if has_m and not has_k:
        return "Mouse"
    if has_k and not has_m:
        return "Keyboard"
    return None


def scan_connected_devices() -> list[dict[str, Any]]:
    dev_info = setupapi.SetupDiGetClassDevsW(None, None, None, DIGCF_PRESENT | DIGCF_ALLCLASSES)
    if not dev_info or dev_info == INVALID_HANDLE_VALUE:
        return []

    raw_rows: list[dict[str, Any]] = []
    usb_product_names: dict[tuple[str, str], str] = {}
    usb_locations: dict[tuple[str, str], str] = {}
    touchpad_prefixes: set[str] = set()

    try:
        dev_data = SP_DEVINFO_DATA()
        dev_data.cbSize = ctypes.sizeof(SP_DEVINFO_DATA)
        idx = 0
        while setupapi.SetupDiEnumDeviceInfo(dev_info, idx, ctypes.byref(dev_data)):
            idx += 1
            instance_id = _get_instance_id(dev_info, dev_data)
            if not instance_id:
                continue

            device_class = _get_reg_prop(dev_info, dev_data, SPDRP_CLASS)
            enumerator = _get_reg_prop(dev_info, dev_data, SPDRP_ENUMERATOR_NAME)
            friendly = _get_reg_prop(dev_info, dev_data, SPDRP_FRIENDLYNAME)
            desc = _get_reg_prop(dev_info, dev_data, SPDRP_DEVICEDESC)
            mfg = _get_reg_prop(dev_info, dev_data, SPDRP_MFG)
            hw_raw = _get_reg_prop(dev_info, dev_data, SPDRP_HARDWAREID)
            hardware_id = hw_raw.split("\x00", 1)[0] if hw_raw else ""
            service_name = _get_reg_prop(dev_info, dev_data, SPDRP_SERVICE)
            location_info = _get_reg_prop(dev_info, dev_data, SPDRP_LOCATION_INFORMATION)
            pdo_name = _get_reg_prop(dev_info, dev_data, SPDRP_PHYSICAL_DEVICE_OBJECT_NAME)

            vid = _extract(VID_RE, hardware_id, instance_id)
            pid = _extract(PID_RE, hardware_id, instance_id)

            if vid and pid and instance_id.upper().startswith("USB\\"):
                bus_desc = _get_devprop_str(dev_info, dev_data, DEVPKEY_BUS_REPORTED_DESC)
                if bus_desc and len(bus_desc) >= 2:
                    key = (vid, pid)
                    if key not in usb_product_names or len(bus_desc) > len(usb_product_names[key]):
                        usb_product_names[key] = bus_desc
                if location_info and (vid, pid) not in usb_locations:
                    usb_locations[(vid, pid)] = location_info

            combined_desc = f"{friendly} {desc}".lower()
            if ("touchpad" in combined_desc or "dokunmatik yüzey" in combined_desc) and "&COL" in instance_id.upper():
                touchpad_prefixes.add(instance_id.upper().split("&COL", 1)[0])

            if not device_class or _is_virtual_noise(instance_id, enumerator):
                continue
            raw_name = friendly or desc
            if not raw_name:
                continue
            category = _classify(device_class, enumerator, raw_name, hardware_id)
            if not category:
                continue

            raw_rows.append(
                {
                    "instanceId": instance_id,
                    "rawName": raw_name,
                    "description": desc,
                    "manufacturer": mfg,
                    "hardwareId": hardware_id,
                    "deviceClass": device_class,
                    "enumerator": enumerator,
                    "serviceName": service_name,
                    "locationInfo": location_info,
                    "pdoName": pdo_name,
                    "driverVersion": _get_devprop_str(dev_info, dev_data, DEVPKEY_DRIVER_VERSION),
                    "driverProvider": _get_devprop_str(dev_info, dev_data, DEVPKEY_DRIVER_PROVIDER),
                    "driverInf": _get_devprop_str(dev_info, dev_data, DEVPKEY_DRIVER_INF_PATH),
                    "driverDate": _get_driver_date_str(dev_info, dev_data),
                    "vid": vid,
                    "pid": pid,
                    "category": category,
                }
            )
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(dev_info)

    # 1. Resolve composite USB Mouse/Keyboard dominant category
    vidpid_cats: dict[tuple[str, str], dict[str, int]] = {}
    for row in raw_rows:
        if row["vid"] and row["pid"] and row["category"] in ("Mouse", "Keyboard"):
            vp = (row["vid"], row["pid"])
            vidpid_cats.setdefault(vp, {})
            vidpid_cats[vp][row["category"]] = vidpid_cats[vp].get(row["category"], 0) + 1

    dominant_cat: dict[tuple[str, str], str] = {}
    for vp, counts in vidpid_cats.items():
        if len(counts) > 1:
            if vp in KNOWN_DEVICES:
                dominant_cat[vp] = "Keyboard" if "klavye" in KNOWN_DEVICES[vp][0].lower() else "Mouse"
            else:
                inferred = _infer_primary_category(usb_product_names.get(vp, ""))
                dominant_cat[vp] = inferred or ("Keyboard" if counts.get("Keyboard", 0) > counts.get("Mouse", 0) else "Mouse")

    # 2. Separate Audio rows for clean Output+Input merging (skip Hands-Free duplicates!)
    audio_groups: dict[str, dict[str, Any]] = {}
    other_devices: dict[str, dict[str, Any]] = {}

    for row in raw_rows:
        vid, pid = row["vid"], row["pid"]
        category = row["category"]
        iid = row["instanceId"]
        iid_upper = iid.upper()

        if category == "Audio":
            is_handsfree = "hands-free" in row["rawName"].lower()
            is_input = "{0.0.1." in iid_upper
            # Skip virtual / HDMI / NVIDIA / Steam / VB-Cable noise unless real laptop audio or connected headset
            low_raw = row["rawName"].lower()
            if any(junk in low_raw for junk in ("digital audio (hdmi)", "nvidia high definition", "steam streaming", "oculus", "vb-audio")):
                continue

            group_name, is_laptop_audio = _extract_audio_hardware_group(row["rawName"])
            gkey = f"AUDIO:{group_name.lower()}"

            if gkey not in audio_groups:
                audio_groups[gkey] = {
                    "instanceId": iid,
                    "name": group_name,
                    "firmwareName": group_name,
                    "description": "Birleşik Ses Çıkışı & Mikrofon",
                    "manufacturer": "Dahili Laptop Ses" if is_laptop_audio else "Harici Kulaklık / Ses",
                    "vendorId": vid,
                    "productId": pid,
                    "vidPidDisplay": "Bluetooth / Ses Aygıtı" if not is_laptop_audio else "Dahili HD Audio",
                    "connectionType": "Dahili HD Audio" if is_laptop_audio else "Kulaklık + Mikrofon",
                    "enumerator": row["enumerator"] or "MMDEVAPI",
                    "locationInfo": "Dahili Anakart Ses Çipi" if is_laptop_audio else "Bluetooth / USB Ses",
                    "pdoName": row["pdoName"] or "-",
                    "serviceName": row["serviceName"] or "AudioSrv",
                    "driverProvider": row["driverProvider"] or "Microsoft",
                    "driverVersion": row["driverVersion"] or "Yerleşik CoreAudio",
                    "driverDate": row["driverDate"] or "-",
                    "driverInf": row["driverInf"] or "-",
                    "statusLabel": "Aktif · Sorunsuz Çalışıyor",
                    "hardwareId": row["hardwareId"],
                    "deviceClass": "AudioEndpoint",
                    "category": "Audio",
                    "categoryLabel": CATEGORY_LABELS["Audio"],
                    "hasActiveModule": True,
                    "isInternal": is_laptop_audio,
                    "interfaceCount": 0,
                    "interfaces": [],
                    "outputEndpointId": "",
                    "outputName": "",
                    "inputEndpointId": "",
                    "inputName": "",
                    "modelTag": "",
                    "detectedAt": time.strftime("%H:%M:%S"),
                }

            grp = audio_groups[gkey]
            if is_input:
                # Prefer non-Hands-Free mic or take it if none set yet
                if not grp["inputEndpointId"] or (not is_handsfree and "hands-free" in grp["inputName"].lower()):
                    grp["inputEndpointId"] = iid
                    grp["inputName"] = row["rawName"]
                    grp["interfaceCount"] += 1
                    grp["interfaces"].append(f"Mikrofon: {iid}")
            else:
                # Never overwrite Stereo headset output with low-quality Hands-Free output!
                if is_handsfree and grp["outputEndpointId"]:
                    continue
                if not grp["outputEndpointId"] or (not is_handsfree and "hands-free" in grp["outputName"].lower()):
                    grp["outputEndpointId"] = iid
                    grp["outputName"] = row["rawName"]
                    grp["instanceId"] = iid  # Primary ID = stereo output
                    grp["interfaceCount"] += 1
                    grp["interfaces"].append(f"Çıkış: {iid}")
            continue

        # Non-audio devices
        if vid and pid and (vid, pid) in dominant_cat and category != dominant_cat[(vid, pid)]:
            continue

        is_touchpad = any(iid_upper.startswith(p) for p in touchpad_prefixes)
        if is_touchpad and category == "Mouse":
            category = "Touchpad"

        is_laptop_kbd = category == "Keyboard" and ("ACPI\\MSFT0001" in iid_upper or "PS/2" in row["rawName"].upper())

        if vid and pid:
            group_key = f"{category}:{vid}:{pid}"
        elif is_touchpad:
            group_key = "Touchpad:INTERNAL"
        elif is_laptop_kbd:
            group_key = "Keyboard:INTERNAL_PS2"
        else:
            group_key = f"{category}:{iid_upper}"

        if group_key in other_devices:
            other_devices[group_key]["interfaceCount"] += 1
            other_devices[group_key]["interfaces"].append(iid)
            continue

        known = KNOWN_DEVICES.get((vid, pid)) if (vid and pid) else None
        resolved_vendor = VENDORS.get(vid) if vid else None
        usb_fw_name = usb_product_names.get((vid, pid), "") if (vid and pid) else ""
        usb_loc = usb_locations.get((vid, pid), "") if (vid and pid) else ""

        model_tag = known[2] if known else ""
        if known:
            display_name, final_mfg = known[0], known[1]
        elif usb_fw_name:
            final_mfg = resolved_vendor or (row["manufacturer"] if row["manufacturer"] and not row["manufacturer"].startswith("(") else "USB Üreticisi")
            display_name = f"{resolved_vendor} {usb_fw_name}" if resolved_vendor and resolved_vendor.lower() not in usb_fw_name.lower() else usb_fw_name
        elif is_touchpad:
            display_name, final_mfg = "Dahili Dokunmatik Yüzey (Touchpad)", "Dahili Donanım (I2C)"
        elif is_laptop_kbd:
            display_name, final_mfg = "Dahili Laptop Klavyesi (PS/2)", "Dahili Donanım"
        else:
            display_name = row["rawName"]
            final_mfg = resolved_vendor or ("Standart / Dahili" if (not row["manufacturer"] or row["manufacturer"].startswith("(")) else row["manufacturer"])

        ue = row["enumerator"].upper()
        if is_touchpad:
            conn_type = "Dahili I2C / Precision Touchpad"
        elif "BTH" in ue or "BTHENUM" in iid_upper:
            conn_type = "Bluetooth"
        elif ue == "USB" or "USB\\" in iid_upper or "VID_" in iid_upper:
            conn_type = "USB / HID" if ue == "HID" else "USB"
        elif is_laptop_kbd:
            conn_type = "Dahili / PS2"
        else:
            conn_type = row["enumerator"] or "Sistem"

        other_devices[group_key] = {
            "instanceId": iid,
            "name": display_name,
            "firmwareName": usb_fw_name or row["rawName"],
            "description": row["description"] or row["rawName"],
            "manufacturer": final_mfg,
            "vendorId": vid,
            "productId": pid,
            "vidPidDisplay": f"VID_{vid} · PID_{pid}" if vid and pid else "Dahili / Sistem Aygıtı",
            "connectionType": conn_type,
            "enumerator": row["enumerator"] or "Sistem",
            "locationInfo": usb_loc or row["locationInfo"] or ("Dahili Anakart Yolu" if (is_touchpad or is_laptop_kbd) else "Doğrudan Sistem Bağlantısı"),
            "pdoName": row["pdoName"] or "-",
            "serviceName": row["serviceName"] or "-",
            "driverProvider": row["driverProvider"] or final_mfg,
            "driverVersion": row["driverVersion"] or "Yerleşik Windows Sürücüsü",
            "driverDate": row["driverDate"] or "-",
            "driverInf": row["driverInf"] or "-",
            "statusLabel": "Aktif · Sorunsuz Çalışıyor",
            "hardwareId": row["hardwareId"],
            "deviceClass": row["deviceClass"],
            "category": category,
            "categoryLabel": CATEGORY_LABELS[category],
            "hasActiveModule": category in ("Mouse", "Touchpad", "Keyboard", "Audio", "Camera"),
            "isInternal": is_touchpad or is_laptop_kbd,
            "interfaceCount": 1,
            "interfaces": [iid],
            "modelTag": model_tag,
            "detectedAt": time.strftime("%H:%M:%S"),
        }

    # Finalize audio groups (clean label showing Hoparlör + Mikrofon + live Bluetooth battery if available!)
    bt_batteries = scan_device_batteries()
    final_audio = []
    for grp in audio_groups.values():
        parts = []
        if grp["outputEndpointId"]:
            parts.append("Hoparlör/Kulaklık")
        if grp["inputEndpointId"]:
            parts.append("Mikrofon")
        if not parts:
            continue
        grp["connectionType"] = " + ".join(parts)
        grp["batteryPercent"] = _match_battery(grp["name"], bt_batteries)
        final_audio.append(grp)

    for dev in other_devices.values():
        dev["batteryPercent"] = _match_battery(dev["name"], bt_batteries)

    devices = list(other_devices.values()) + final_audio
    devices.sort(key=lambda d: (CATEGORY_ORDER.get(d["category"], 99), 1 if d.get("isInternal") else 0, d["name"].lower()))
    return devices


def _clean_bt_name(name: str) -> str:
    return re.sub(r"\s*(hands-free\s*ag|hands-free|avrcp|stereo|audio).*$", "", name, flags=re.IGNORECASE).strip()


def _match_battery(device_name: str, batteries: dict[str, int]) -> int | None:
    low = device_name.lower()
    for bt_name, pct in batteries.items():
        if bt_name and (bt_name.lower() in low or low in bt_name.lower()):
            return pct
    return None


def _extract_bt_mac(instance_id: str) -> str:
    m = BT_MAC_RE.search(instance_id or "")
    return m.group(1).upper() if m else ""


def _scan_bt_connection_and_batteries() -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Read ONLY actively connected Bluetooth devices and their live battery percentages.
    Disconnected/paired-only devices are filtered out via DEVPKEY_AEP_IS_CONNECTED so stale
    cached battery values are never displayed.
    """
    dev_info = setupapi.SetupDiGetClassDevsW(None, None, None, DIGCF_PRESENT | DIGCF_ALLCLASSES)
    if not dev_info or dev_info == INVALID_HANDLE_VALUE:
        return ([], {})

    connected_by_mac: dict[str, str] = {}
    connected_names: set[str] = set()
    disconnected_macs: set[str] = set()
    raw_batteries: list[tuple[str, str, int, bool, bool]] = []  # (clean_name, mac, pct, is_bt, self_connected)

    skip_tokens = (
        "enumerator", "adapter", "radio", "avrcp", "rfcomm", "generic attribute",
        "protocol", "service", "wireless bluetooth", "numaralandırıcı", "bağdaştırıcı", "aktarım",
    )

    try:
        dd = SP_DEVINFO_DATA()
        dd.cbSize = ctypes.sizeof(dd)
        idx = 0
        while setupapi.SetupDiEnumDeviceInfo(dev_info, idx, ctypes.byref(dd)):
            idx += 1
            iid = _get_instance_id(dev_info, dd)
            iid_upper = iid.upper()
            cls = _get_reg_prop(dev_info, dd, SPDRP_CLASS).lower()
            name = _get_reg_prop(dev_info, dd, SPDRP_FRIENDLYNAME) or _get_reg_prop(dev_info, dd, SPDRP_DEVICEDESC)
            clean = _clean_bt_name(name)
            mac = _extract_bt_mac(iid_upper)
            aep_raw = _get_devprop_bytes(dev_info, dd, DEVPKEY_AEP_IS_CONNECTED)
            is_conn = bool(aep_raw and aep_raw[0] != 0)
            is_explicit_disconn = bool(aep_raw and aep_raw[0] == 0)

            # Primary Bluetooth device node (BTHENUM\DEV_<MAC> or BTHLE\DEV_<MAC>)
            if cls == "bluetooth" and ("DEV_" in iid_upper or "BLUETOOTHDEVICE_" in iid_upper) and clean:
                if not any(sk in name.lower() for sk in skip_tokens):
                    if is_conn:
                        if mac:
                            connected_by_mac[mac] = clean
                        connected_names.add(clean.lower())
                    elif is_explicit_disconn and mac:
                        disconnected_macs.add(mac)

            bat_raw = _get_devprop_bytes(dev_info, dd, DEVPKEY_BT_BATTERY)
            if bat_raw:
                pct = int(bat_raw[0])
                if 0 <= pct <= 100 and clean:
                    is_bt = "BTH" in iid_upper
                    raw_batteries.append((clean, mac, pct, is_bt, is_conn))
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(dev_info)

    # Keep battery ONLY for currently connected devices!
    live_batteries: dict[str, int] = {}
    for clean, mac, pct, is_bt, self_conn in raw_batteries:
        if is_bt:
            if mac and mac in connected_by_mac:
                live_batteries[connected_by_mac[mac]] = pct
            elif self_conn and (not mac or mac not in disconnected_macs):
                live_batteries[clean] = pct
            elif clean.lower() in connected_names and (not mac or mac not in disconnected_macs):
                live_batteries[clean] = pct
        else:
            # Non-Bluetooth present HID/wireless device
            live_batteries[clean] = pct

    connected_list: list[dict[str, Any]] = []
    seen: set[str] = set()
    for mac, clean in connected_by_mac.items():
        if clean.lower() in seen:
            continue
        seen.add(clean.lower())
        connected_list.append({
            "name": clean,
            "connected": True,
            "status": "Bağlı",
            "batteryPercent": _match_battery(clean, live_batteries),
        })

    for name, pct in live_batteries.items():
        if name.lower() not in seen:
            seen.add(name.lower())
            connected_list.append({
                "name": name,
                "connected": True,
                "status": "Bağlı",
                "batteryPercent": pct,
            })

    connected_list.sort(key=lambda x: (0 if x["batteryPercent"] is not None else 1, x["name"].lower()))
    return (connected_list, live_batteries)


def scan_device_batteries() -> dict[str, int]:
    """Read real battery levels ONLY for actively connected devices."""
    _, live_batteries = _scan_bt_connection_and_batteries()
    return live_batteries


def scan_bluetooth_devices() -> list[dict[str, Any]]:
    """Return ONLY actively connected Bluetooth devices with their live battery percentages."""
    connected_list, _ = _scan_bt_connection_and_batteries()
    return connected_list
