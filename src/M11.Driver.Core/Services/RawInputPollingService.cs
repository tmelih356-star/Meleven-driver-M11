using System.Diagnostics;
using System.Runtime.InteropServices;
using M11.Driver.Core.Native;

namespace M11.Driver.Core.Services;

public sealed record PollingRateSnapshot(
    int CurrentHz,
    int PeakHz,
    int AverageHz,
    double MinIntervalMs,
    long TotalReports);

public sealed class RawInputPollingService
{
    private readonly Queue<long> _timestamps = new();
    private readonly long _ticksPerSecond = Stopwatch.Frequency;
    private readonly long _windowTicks;

    private long _lastTimestamp;
    private double _minIntervalMs = double.MaxValue;
    private int _peakHz;
    private long _hzSum;
    private long _hzSamples;
    private long _totalReports;
    private bool _isMeasuring;

    public bool IsMeasuring => _isMeasuring;

    public RawInputPollingService()
    {
        // 250ms rolling window for responsive & accurate Hz tracking (125Hz - 8000Hz)
        _windowTicks = _ticksPerSecond / 4;
    }

    public bool RegisterWindow(nint hwnd)
    {
        if (hwnd == nint.Zero)
            return false;

        var devices = new[]
        {
            new NativeMethods.RAWINPUTDEVICE
            {
                usUsagePage = NativeMethods.HID_USAGE_PAGE_GENERIC,
                usUsage = NativeMethods.HID_USAGE_GENERIC_MOUSE,
                dwFlags = NativeMethods.RIDEV_INPUTSINK,
                hwndTarget = hwnd
            }
        };

        return NativeMethods.RegisterRawInputDevices(
            devices,
            (uint)devices.Length,
            (uint)Marshal.SizeOf<NativeMethods.RAWINPUTDEVICE>());
    }

    public void Start()
    {
        ResetStats();
        _isMeasuring = true;
    }

    public void Stop()
    {
        _isMeasuring = false;
    }

    public void ResetStats()
    {
        _timestamps.Clear();
        _lastTimestamp = 0;
        _minIntervalMs = double.MaxValue;
        _peakHz = 0;
        _hzSum = 0;
        _hzSamples = 0;
        _totalReports = 0;
    }

    public void ProcessWindowMessage(int msg, nint lParam)
    {
        if (!_isMeasuring || msg != NativeMethods.WM_INPUT)
            return;

        uint size = 0;
        uint headerSize = (uint)Marshal.SizeOf<NativeMethods.RAWINPUTHEADER>();

        NativeMethods.GetRawInputData(lParam, NativeMethods.RID_INPUT, nint.Zero, ref size, headerSize);
        if (size == 0 || size > 256)
            return;

        nint buffer = Marshal.AllocHGlobal((int)size);
        try
        {
            if (NativeMethods.GetRawInputData(lParam, NativeMethods.RID_INPUT, buffer, ref size, headerSize) != size)
                return;

            var header = Marshal.PtrToStructure<NativeMethods.RAWINPUTHEADER>(buffer);
            if (header.dwType != NativeMethods.RIM_TYPEMOUSE)
                return;

            var rawMouse = Marshal.PtrToStructure<NativeMethods.RAWINPUT_MOUSE>(buffer);
            // Count actual motion or button reports
            if (rawMouse.mouse.lLastX == 0 && rawMouse.mouse.lLastY == 0 && rawMouse.mouse.usButtonFlags == 0)
                return;

            long now = Stopwatch.GetTimestamp();
            if (_lastTimestamp > 0)
            {
                double dtMs = (now - _lastTimestamp) * 1000.0 / _ticksPerSecond;
                if (dtMs > 0.05 && dtMs < _minIntervalMs)
                    _minIntervalMs = dtMs;
            }

            _lastTimestamp = now;
            _totalReports++;
            _timestamps.Enqueue(now);

            long cutoff = now - _windowTicks;
            while (_timestamps.Count > 0 && _timestamps.Peek() < cutoff)
                _timestamps.Dequeue();
        }
        finally
        {
            Marshal.FreeHGlobal(buffer);
        }
    }

    public PollingRateSnapshot GetSnapshot()
    {
        long now = Stopwatch.GetTimestamp();
        long cutoff = now - _windowTicks;
        while (_timestamps.Count > 0 && _timestamps.Peek() < cutoff)
            _timestamps.Dequeue();

        int currentHz = _timestamps.Count * 4; // 250ms window * 4 = Hz
        if (currentHz > _peakHz)
            _peakHz = currentHz;

        if (currentHz > 0)
        {
            _hzSum += currentHz;
            _hzSamples++;
        }

        int averageHz = _hzSamples > 0 ? (int)(_hzSum / _hzSamples) : 0;
        double minMs = _minIntervalMs < double.MaxValue ? Math.Round(_minIntervalMs, 2) : 0;

        return new PollingRateSnapshot(currentHz, _peakHz, averageHz, minMs, _totalReports);
    }
}
