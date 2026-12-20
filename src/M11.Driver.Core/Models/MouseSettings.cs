namespace M11.Driver.Core.Models;

public sealed class MouseSettings
{
    /// <summary>Windows pointer speed (1..20, default 10).</summary>
    public int PointerSpeed { get; set; } = 10;

    /// <summary>Enhance Pointer Precision (mouse acceleration).</summary>
    public bool EnhancePointerPrecision { get; set; } = false;

    /// <summary>Number of lines scrolled per wheel notch (1..20, or -1 for 1 screen at a time).</summary>
    public int ScrollLines { get; set; } = 3;

    /// <summary>Double-click threshold in milliseconds (200..900, default 500).</summary>
    public int DoubleClickTimeMs { get; set; } = 500;

    /// <summary>Swap primary (left) and secondary (right) mouse buttons.</summary>
    public bool SwapPrimaryButtons { get; set; } = false;

    public MouseSettings Clone() => new()
    {
        PointerSpeed = PointerSpeed,
        EnhancePointerPrecision = EnhancePointerPrecision,
        ScrollLines = ScrollLines,
        DoubleClickTimeMs = DoubleClickTimeMs,
        SwapPrimaryButtons = SwapPrimaryButtons
    };
}
