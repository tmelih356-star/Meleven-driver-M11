namespace M11.Driver.Core.Models;

public sealed class ConnectedDevice
{
    public string InstanceId { get; init; } = string.Empty;
    public string Name { get; init; } = "Bilinmeyen Cihaz";
    public string Description { get; init; } = string.Empty;
    public string Manufacturer { get; init; } = "Bilinmiyor";
    public string VendorId { get; init; } = string.Empty;
    public string ProductId { get; init; } = string.Empty;
    public string ConnectionType { get; init; } = "USB / HID";
    public string HardwareId { get; init; } = string.Empty;
    public string DeviceClass { get; init; } = string.Empty;
    public DeviceCategory Category { get; init; } = DeviceCategory.OtherUsb;
    public bool IsConnected { get; init; } = true;
    public DateTime DetectedAt { get; init; } = DateTime.Now;

    public string CategoryLabel => Category.ToTurkishLabel();
    public string IconGlyph => Category.ToIconGlyph();
    public string VidPidDisplay =>
        !string.IsNullOrWhiteSpace(VendorId) && !string.IsNullOrWhiteSpace(ProductId)
            ? $"VID_{VendorId} · PID_{ProductId}"
            : "Standart Sistem Aygıtı";

    public bool HasActiveModule => Category == DeviceCategory.Mouse;
}
