namespace M11.Driver.Core.Models;

public enum DeviceCategory
{
    Mouse,
    Keyboard,
    Audio,
    Gamepad,
    Camera,
    OtherUsb
}

public static class DeviceCategoryExtensions
{
    public static string ToTurkishLabel(this DeviceCategory category) => category switch
    {
        DeviceCategory.Mouse => "Fare",
        DeviceCategory.Keyboard => "Klavye",
        DeviceCategory.Audio => "Kulaklık / Ses",
        DeviceCategory.Gamepad => "Oyun Kolu",
        DeviceCategory.Camera => "Kamera",
        _ => "Diğer USB / HID"
    };

    public static string ToIconGlyph(this DeviceCategory category) => category switch
    {
        DeviceCategory.Mouse => "\uE962",      // Segoe MDL2 / Fluent Mouse glyph
        DeviceCategory.Keyboard => "\uE765",   // Keyboard glyph
        DeviceCategory.Audio => "\uE7F6",      // Headphone glyph
        DeviceCategory.Gamepad => "\uE7FC",    // Game glyph
        DeviceCategory.Camera => "\uE722",     // Camera glyph
        _ => "\uE88E"                          // USB / Plug glyph
    };
}
