using M11.Driver.Core.Models;
using M11.Driver.Core.Native;

namespace M11.Driver.Core.Services;

public sealed class MouseSettingsService
{
    public MouseSettings GetCurrentSettings()
    {
        var settings = new MouseSettings();

        int pointerSpeed = 10;
        if (NativeMethods.SystemParametersInfo(NativeMethods.SPI_GETMOUSESPEED, 0, ref pointerSpeed, 0))
            settings.PointerSpeed = Math.Clamp(pointerSpeed, 1, 20);

        int[] mouseParams = new int[3];
        if (NativeMethods.SystemParametersInfo(NativeMethods.SPI_GETMOUSE, 0, mouseParams, 0))
            settings.EnhancePointerPrecision = mouseParams[2] != 0;

        int scrollLines = 3;
        if (NativeMethods.SystemParametersInfo(NativeMethods.SPI_GETWHEELSCROLLLINES, 0, ref scrollLines, 0))
            settings.ScrollLines = scrollLines == -1 ? 20 : Math.Clamp(scrollLines, 1, 20);

        uint doubleClickMs = NativeMethods.GetDoubleClickTime();
        if (doubleClickMs > 0)
            settings.DoubleClickTimeMs = (int)Math.Clamp(doubleClickMs, 200u, 900u);

        settings.SwapPrimaryButtons = NativeMethods.GetSystemMetrics(NativeMethods.SM_SWAPBUTTON) != 0;

        return settings;
    }

    public void ApplySettings(MouseSettings settings)
    {
        SetPointerSpeed(settings.PointerSpeed);
        SetEnhancePointerPrecision(settings.EnhancePointerPrecision);
        SetScrollLines(settings.ScrollLines);
        SetDoubleClickTime(settings.DoubleClickTimeMs);
        SetSwapPrimaryButtons(settings.SwapPrimaryButtons);
    }

    public bool SetPointerSpeed(int speed)
    {
        int clamped = Math.Clamp(speed, 1, 20);
        return NativeMethods.SystemParametersInfo(
            NativeMethods.SPI_SETMOUSESPEED,
            0,
            (nint)clamped,
            NativeMethods.SPIF_UPDATEINIFILE | NativeMethods.SPIF_SENDCHANGE);
    }

    public bool SetEnhancePointerPrecision(bool enabled)
    {
        int[] mouseParams = enabled ? [6, 10, 1] : [0, 0, 0];
        return NativeMethods.SystemParametersInfo(
            NativeMethods.SPI_SETMOUSE,
            0,
            mouseParams,
            NativeMethods.SPIF_UPDATEINIFILE | NativeMethods.SPIF_SENDCHANGE);
    }

    public bool SetScrollLines(int lines)
    {
        uint clamped = (uint)Math.Clamp(lines, 1, 20);
        return NativeMethods.SystemParametersInfo(
            NativeMethods.SPI_SETWHEELSCROLLLINES,
            clamped,
            nint.Zero,
            NativeMethods.SPIF_UPDATEINIFILE | NativeMethods.SPIF_SENDCHANGE);
    }

    public bool SetDoubleClickTime(int milliseconds)
    {
        uint clamped = (uint)Math.Clamp(milliseconds, 200, 900);
        return NativeMethods.SetDoubleClickTime(clamped);
    }

    public void SetSwapPrimaryButtons(bool swap)
    {
        NativeMethods.SwapMouseButton(swap);
    }
}
