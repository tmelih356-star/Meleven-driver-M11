using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using M11.Driver.Core.Models;
using M11.Driver.Core.Native;

namespace M11.Driver.Core.Services;

public sealed partial class DeviceDetectionService : IDisposable
{
    private nint _notificationHandle = nint.Zero;

    [GeneratedRegex(@"VID_([0-9A-Fa-f]{4})", RegexOptions.IgnoreCase)]
    private static partial Regex VidRegex();

    [GeneratedRegex(@"PID_([0-9A-Fa-f]{4})", RegexOptions.IgnoreCase)]
    private static partial Regex PidRegex();

    public IReadOnlyList<ConnectedDevice> ScanConnectedDevices()
    {
        var devices = new List<ConnectedDevice>();
        var seenInstanceIds = new HashSet<string>(StringComparer.OrdinalIgnoreCase);

        nint devInfoSet = NativeMethods.SetupDiGetClassDevs(
            nint.Zero,
            null,
            nint.Zero,
            NativeMethods.DIGCF_PRESENT | NativeMethods.DIGCF_ALLCLASSES);

        if (devInfoSet == nint.Zero || devInfoSet == new nint(-1))
            return devices;

        try
        {
            var devInfoData = new NativeMethods.SP_DEVINFO_DATA
            {
                cbSize = (uint)Marshal.SizeOf<NativeMethods.SP_DEVINFO_DATA>()
            };

            uint index = 0;
            while (NativeMethods.SetupDiEnumDeviceInfo(devInfoSet, index++, ref devInfoData))
            {
                string deviceClass = GetRegistryPropertyString(devInfoSet, ref devInfoData, NativeMethods.SPDRP_CLASS);
                if (string.IsNullOrWhiteSpace(deviceClass))
                    continue;

                string enumerator = GetRegistryPropertyString(devInfoSet, ref devInfoData, NativeMethods.SPDRP_ENUMERATOR_NAME);
                string friendlyName = GetRegistryPropertyString(devInfoSet, ref devInfoData, NativeMethods.SPDRP_FRIENDLYNAME);
                string description = GetRegistryPropertyString(devInfoSet, ref devInfoData, NativeMethods.SPDRP_DEVICEDESC);
                string manufacturer = GetRegistryPropertyString(devInfoSet, ref devInfoData, NativeMethods.SPDRP_MFG);
                string hardwareId = GetRegistryPropertyMultiStringFirst(devInfoSet, ref devInfoData, NativeMethods.SPDRP_HARDWAREID);
                string instanceId = GetDeviceInstanceId(devInfoSet, ref devInfoData);

                if (string.IsNullOrWhiteSpace(instanceId) || !seenInstanceIds.Add(instanceId))
                    continue;

                string rawName = !string.IsNullOrWhiteSpace(friendlyName) ? friendlyName : description;
                if (string.IsNullOrWhiteSpace(rawName))
                    continue;

                DeviceCategory? category = ClassifyDevice(deviceClass, enumerator, rawName, hardwareId);
                if (category is null)
                    continue;

                string vid = ExtractMatch(VidRegex(), hardwareId, instanceId);
                string pid = ExtractMatch(PidRegex(), hardwareId, instanceId);
                string? resolvedVendor = VendorDatabase.ResolveVendor(vid);

                string finalManufacturer = resolvedVendor
                    ?? (string.IsNullOrWhiteSpace(manufacturer) || manufacturer.StartsWith("(")
                        ? "Standart / Bilinmiyor"
                        : manufacturer);

                string displayName = EnrichDisplayName(rawName, resolvedVendor, category.Value);
                string connectionType = DetermineConnectionType(enumerator, instanceId, deviceClass);

                devices.Add(new ConnectedDevice
                {
                    InstanceId = instanceId,
                    Name = displayName,
                    Description = description,
                    Manufacturer = finalManufacturer,
                    VendorId = vid,
                    ProductId = pid,
                    ConnectionType = connectionType,
                    HardwareId = hardwareId,
                    DeviceClass = deviceClass,
                    Category = category.Value,
                    IsConnected = true,
                    DetectedAt = DateTime.Now
                });
            }
        }
        finally
        {
            NativeMethods.SetupDiDestroyDeviceInfoList(devInfoSet);
        }

        return devices
            .OrderBy(d => d.Category)
            .ThenBy(d => d.Name, StringComparer.CurrentCultureIgnoreCase)
            .ToList();
    }

    public bool RegisterForDeviceNotifications(nint windowHandle)
    {
        if (windowHandle == nint.Zero)
            return false;

        UnregisterDeviceNotifications();

        var filter = new NativeMethods.DEV_BROADCAST_DEVICEINTERFACE
        {
            dbcc_size = Marshal.SizeOf<NativeMethods.DEV_BROADCAST_DEVICEINTERFACE>(),
            dbcc_devicetype = NativeMethods.DBT_DEVTYP_DEVICEINTERFACE,
            dbcc_reserved = 0,
            dbcc_classguid = Guid.Empty
        };

        _notificationHandle = NativeMethods.RegisterDeviceNotification(
            windowHandle,
            ref filter,
            NativeMethods.DEVICE_NOTIFY_WINDOW_HANDLE | NativeMethods.DEVICE_NOTIFY_ALL_INTERFACE_CLASSES);

        return _notificationHandle != nint.Zero;
    }

    public void UnregisterDeviceNotifications()
    {
        if (_notificationHandle != nint.Zero)
        {
            NativeMethods.UnregisterDeviceNotification(_notificationHandle);
            _notificationHandle = nint.Zero;
        }
    }

    public static bool IsDeviceChangeEvent(int msg, nint wParam)
    {
        if (msg != NativeMethods.WM_DEVICECHANGE)
            return false;

        int eventCode = wParam.ToInt32();
        return eventCode is NativeMethods.DBT_DEVICEARRIVAL
            or NativeMethods.DBT_DEVICEREMOVECOMPLETE
            or NativeMethods.DBT_DEVNODES_CHANGED;
    }

    private static DeviceCategory? ClassifyDevice(string deviceClass, string enumerator, string name, string hardwareId)
    {
        string cls = deviceClass.Trim();
        string lowerName = name.ToLowerInvariant();
        string lowerEnum = enumerator.ToUpperInvariant();

        // Filter out internal system/virtual noise
        if (lowerEnum is "ROOT" or "HTREE")
            return null;

        if (cls.Equals("Mouse", StringComparison.OrdinalIgnoreCase))
            return DeviceCategory.Mouse;

        if (cls.Equals("Keyboard", StringComparison.OrdinalIgnoreCase))
            return DeviceCategory.Keyboard;

        if (cls.Equals("AudioEndpoint", StringComparison.OrdinalIgnoreCase))
            return DeviceCategory.Audio;

        if (cls.Equals("Camera", StringComparison.OrdinalIgnoreCase) ||
            cls.Equals("Image", StringComparison.OrdinalIgnoreCase))
            return DeviceCategory.Camera;

        if (cls.Equals("XboxComposite", StringComparison.OrdinalIgnoreCase) ||
            cls.Equals("XnaComposite", StringComparison.OrdinalIgnoreCase))
            return DeviceCategory.Gamepad;

        if (cls.Equals("HIDClass", StringComparison.OrdinalIgnoreCase))
        {
            if (lowerName.Contains("controller") ||
                lowerName.Contains("gamepad") ||
                lowerName.Contains("joystick") ||
                lowerName.Contains("xbox") ||
                lowerName.Contains("dualshock") ||
                lowerName.Contains("dualsense") ||
                lowerName.Contains("game controller") ||
                lowerName.Contains("oyun denetleyici"))
            {
                return DeviceCategory.Gamepad;
            }

            if (lowerName.Contains("headset") ||
                lowerName.Contains("headphone") ||
                lowerName.Contains("kulak") ||
                lowerName.Contains("microphone") ||
                lowerName.Contains("mikrofon"))
            {
                return DeviceCategory.Audio;
            }

            return null;
        }

        if (cls.Equals("USB", StringComparison.OrdinalIgnoreCase) && lowerEnum == "USB")
        {
            if (lowerName.Contains("root hub") ||
                lowerName.Contains("kök hub") ||
                lowerName.Contains("generic usb hub") ||
                lowerName.Contains("genel usb hub") ||
                lowerName.Contains("host controller") ||
                lowerName.Contains("ana bilgisayar denetleyicisi") ||
                lowerName.Contains("composite device") ||
                lowerName.Contains("bileşik aygıt") ||
                lowerName.Contains("usb input device") ||
                lowerName.Contains("usb giriş aygıtı"))
            {
                return null;
            }

            if (hardwareId.Contains("VID_", StringComparison.OrdinalIgnoreCase))
                return DeviceCategory.OtherUsb;
        }

        return null;
    }

    private static string EnrichDisplayName(string rawName, string? resolvedVendor, DeviceCategory category)
    {
        if (string.IsNullOrWhiteSpace(resolvedVendor))
            return rawName;

        bool isGenericName =
            rawName.Contains("HID-compliant", StringComparison.OrdinalIgnoreCase) ||
            rawName.Contains("HID uyumlu", StringComparison.OrdinalIgnoreCase) ||
            rawName.Contains("HID Keyboard Device", StringComparison.OrdinalIgnoreCase) ||
            rawName.Contains("HID Klavye Aygıtı", StringComparison.OrdinalIgnoreCase) ||
            rawName.Contains("USB Input Device", StringComparison.OrdinalIgnoreCase);

        if (isGenericName && !rawName.Contains(resolvedVendor, StringComparison.OrdinalIgnoreCase))
        {
            return $"{resolvedVendor} {category.ToTurkishLabel()} ({rawName})";
        }

        return rawName;
    }

    private static string DetermineConnectionType(string enumerator, string instanceId, string deviceClass)
    {
        string upperEnum = enumerator.ToUpperInvariant();
        string upperInst = instanceId.ToUpperInvariant();

        if (upperEnum.Contains("BTH") || upperInst.Contains("BTHENUM") || upperInst.Contains("BTHLE"))
            return "Bluetooth";

        if (upperEnum == "USB" || upperInst.Contains("USB\\") || upperInst.Contains("VID_"))
            return upperEnum == "HID" ? "USB / HID" : "USB";

        if (upperEnum == "HID")
            return "HID";

        if (upperEnum == "ACPI" || upperInst.Contains("PS2") || upperInst.Contains("PNP0303") || upperInst.Contains("PNP0F"))
            return "Dahili / PS2";

        if (deviceClass.Equals("AudioEndpoint", StringComparison.OrdinalIgnoreCase))
            return "Ses Çıkış/Giriş";

        return string.IsNullOrWhiteSpace(enumerator) ? "Sistem" : enumerator;
    }

    private static string ExtractMatch(Regex regex, params string[] sources)
    {
        foreach (string src in sources)
        {
            if (string.IsNullOrWhiteSpace(src))
                continue;

            var match = regex.Match(src);
            if (match.Success)
                return match.Groups[1].Value.ToUpperInvariant();
        }

        return string.Empty;
    }

    private static string GetRegistryPropertyString(nint devInfoSet, ref NativeMethods.SP_DEVINFO_DATA devInfoData, uint property)
    {
        NativeMethods.SetupDiGetDeviceRegistryProperty(
            devInfoSet, ref devInfoData, property, out _, null, 0, out uint requiredSize);

        if (requiredSize == 0)
            return string.Empty;

        byte[] buffer = new byte[requiredSize];
        if (!NativeMethods.SetupDiGetDeviceRegistryProperty(
                devInfoSet, ref devInfoData, property, out _, buffer, requiredSize, out _))
        {
            return string.Empty;
        }

        return Encoding.Unicode.GetString(buffer).TrimEnd('\0');
    }

    private static string GetRegistryPropertyMultiStringFirst(nint devInfoSet, ref NativeMethods.SP_DEVINFO_DATA devInfoData, uint property)
    {
        string raw = GetRegistryPropertyString(devInfoSet, ref devInfoData, property);
        if (string.IsNullOrWhiteSpace(raw))
            return string.Empty;

        int nullIdx = raw.IndexOf('\0');
        return nullIdx >= 0 ? raw[..nullIdx] : raw;
    }

    private static string GetDeviceInstanceId(nint devInfoSet, ref NativeMethods.SP_DEVINFO_DATA devInfoData)
    {
        NativeMethods.SetupDiGetDeviceInstanceId(devInfoSet, ref devInfoData, null, 0, out uint requiredSize);
        if (requiredSize == 0)
            return string.Empty;

        char[] buffer = new char[requiredSize];
        if (!NativeMethods.SetupDiGetDeviceInstanceId(devInfoSet, ref devInfoData, buffer, requiredSize, out _))
            return string.Empty;

        return new string(buffer).TrimEnd('\0');
    }

    public void Dispose()
    {
        UnregisterDeviceNotifications();
    }
}
