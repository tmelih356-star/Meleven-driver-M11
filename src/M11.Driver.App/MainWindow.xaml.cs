using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Threading;
using M11.Driver.App.ViewModels;
using M11.Driver.Core.Services;

namespace M11.Driver.App;

public partial class MainWindow : Window
{
    private readonly DeviceDetectionService _deviceService = new();
    private readonly MouseSettingsService _mouseSettingsService = new();
    private readonly RawInputPollingService _pollingService = new();
    private readonly MouseMacroEngine _macroEngine = new();
    private readonly ProfileStorageService _profileStorage = new();

    private readonly MainViewModel _viewModel;
    private readonly DispatcherTimer _pollingUiTimer;
    private readonly DispatcherTimer _hotplugDebounceTimer;
    private HwndSource? _hwndSource;

    [DllImport("dwmapi.dll", PreserveSig = true)]
    private static extern int DwmSetWindowAttribute(nint hwnd, int attr, ref int attrValue, int attrSize);

    private const int DWMWA_USE_IMMERSIVE_DARK_MODE = 20;

    public MainWindow()
    {
        InitializeComponent();

        _viewModel = new MainViewModel(
            _deviceService,
            _mouseSettingsService,
            _pollingService,
            _macroEngine,
            _profileStorage);

        DataContext = _viewModel;

        _viewModel.MouseConfig.PollingSampleRecorded += hz => PollingChart.PushSample(hz);
        _viewModel.MouseConfig.PollingChartCleared += () => PollingChart.Clear();

        _pollingUiTimer = new DispatcherTimer
        {
            Interval = TimeSpan.FromMilliseconds(100)
        };
        _pollingUiTimer.Tick += (_, _) => _viewModel.MouseConfig.UpdatePollingMetrics();
        _pollingUiTimer.Start();

        _hotplugDebounceTimer = new DispatcherTimer
        {
            Interval = TimeSpan.FromMilliseconds(450)
        };
        _hotplugDebounceTimer.Tick += (_, _) =>
        {
            _hotplugDebounceTimer.Stop();
            _viewModel.RefreshDevices(isHotplug: true);
        };
    }

    protected override void OnSourceInitialized(EventArgs e)
    {
        base.OnSourceInitialized(e);

        nint hwnd = new WindowInteropHelper(this).Handle;
        EnableDarkTitleBar(hwnd);

        _hwndSource = HwndSource.FromHwnd(hwnd);
        _hwndSource?.AddHook(WndProc);

        _deviceService.RegisterForDeviceNotifications(hwnd);
        _pollingService.RegisterWindow(hwnd);
    }

    private nint WndProc(nint hwnd, int msg, nint wParam, nint lParam, ref bool handled)
    {
        _pollingService.ProcessWindowMessage(msg, lParam);

        if (DeviceDetectionService.IsDeviceChangeEvent(msg, wParam))
        {
            _hotplugDebounceTimer.Stop();
            _hotplugDebounceTimer.Start();
        }

        return nint.Zero;
    }

    private void MacroToggle_Click(object sender, RoutedEventArgs e)
    {
        _viewModel.MouseConfig.NotifyMacroToggled();
    }

    private static void EnableDarkTitleBar(nint hwnd)
    {
        try
        {
            int useDark = 1;
            _ = DwmSetWindowAttribute(hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, ref useDark, sizeof(int));
        }
        catch
        {
            // Ignore on older Windows versions
        }
    }

    protected override void OnClosed(EventArgs e)
    {
        _pollingUiTimer.Stop();
        _hotplugDebounceTimer.Stop();
        _hwndSource?.RemoveHook(WndProc);
        _viewModel.Dispose();
        base.OnClosed(e);
    }
}
