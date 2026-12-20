using System.Collections.ObjectModel;
using System.Windows.Input;
using M11.Driver.App.Helpers;
using M11.Driver.Core.Models;
using M11.Driver.Core.Services;

namespace M11.Driver.App.ViewModels;

public sealed class MainViewModel : ObservableObject, IDisposable
{
    private readonly DeviceDetectionService _deviceService;
    private readonly List<ConnectedDevice> _allDevices = new();
    private ConnectedDevice? _selectedDevice;
    private string _activeCategoryFilter = "All";
    private string _statusMessage = "M11.driver hazır — takılı cihazlar taranıyor...";
    private int _totalDeviceCount;
    private int _mouseCount;
    private int _keyboardCount;
    private int _audioCount;

    public ObservableCollection<ConnectedDevice> FilteredDevices { get; } = new();
    public MouseConfigViewModel MouseConfig { get; }

    public ICommand RefreshDevicesCommand { get; }
    public ICommand SetFilterCommand { get; }

    public MainViewModel(
        DeviceDetectionService deviceService,
        MouseSettingsService mouseSettingsService,
        RawInputPollingService pollingService,
        MouseMacroEngine macroEngine,
        ProfileStorageService profileStorage)
    {
        _deviceService = deviceService;
        MouseConfig = new MouseConfigViewModel(
            mouseSettingsService,
            pollingService,
            macroEngine,
            profileStorage,
            msg => StatusMessage = msg);

        RefreshDevicesCommand = new RelayCommand(() => RefreshDevices(isHotplug: false));
        SetFilterCommand = new RelayCommand(p => ActiveCategoryFilter = p?.ToString() ?? "All");

        RefreshDevices(isHotplug: false);
    }

    public ConnectedDevice? SelectedDevice
    {
        get => _selectedDevice;
        set
        {
            if (SetProperty(ref _selectedDevice, value))
            {
                OnPropertyChanged(nameof(IsMouseSelected));
                OnPropertyChanged(nameof(IsOtherDeviceSelected));
            }
        }
    }

    public bool IsMouseSelected => SelectedDevice?.Category == DeviceCategory.Mouse;
    public bool IsOtherDeviceSelected => SelectedDevice is not null && SelectedDevice.Category != DeviceCategory.Mouse;

    public string ActiveCategoryFilter
    {
        get => _activeCategoryFilter;
        set
        {
            if (SetProperty(ref _activeCategoryFilter, value))
                ApplyFilter();
        }
    }

    public string StatusMessage
    {
        get => _statusMessage;
        set => SetProperty(ref _statusMessage, value);
    }

    public int TotalDeviceCount { get => _totalDeviceCount; private set => SetProperty(ref _totalDeviceCount, value); }
    public int MouseCount { get => _mouseCount; private set => SetProperty(ref _mouseCount, value); }
    public int KeyboardCount { get => _keyboardCount; private set => SetProperty(ref _keyboardCount, value); }
    public int AudioCount { get => _audioCount; private set => SetProperty(ref _audioCount, value); }

    public void RefreshDevices(bool isHotplug)
    {
        var previousIds = _allDevices.Select(d => d.InstanceId).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var previousSelectedId = SelectedDevice?.InstanceId;

        var scanned = _deviceService.ScanConnectedDevices();

        ConnectedDevice? newlyAdded = null;
        ConnectedDevice? removed = null;
        if (isHotplug && previousIds.Count > 0)
        {
            var currentIds = scanned.Select(d => d.InstanceId).ToHashSet(StringComparer.OrdinalIgnoreCase);
            newlyAdded = scanned.FirstOrDefault(d => !previousIds.Contains(d.InstanceId));
            removed = _allDevices.FirstOrDefault(d => !currentIds.Contains(d.InstanceId));
        }

        _allDevices.Clear();
        _allDevices.AddRange(scanned);

        TotalDeviceCount = _allDevices.Count;
        MouseCount = _allDevices.Count(d => d.Category == DeviceCategory.Mouse);
        KeyboardCount = _allDevices.Count(d => d.Category == DeviceCategory.Keyboard);
        AudioCount = _allDevices.Count(d => d.Category == DeviceCategory.Audio);

        ApplyFilter(preferredInstanceId: newlyAdded?.InstanceId ?? previousSelectedId);

        if (newlyAdded is not null)
        {
            StatusMessage = $"Yeni cihaz algılandı: {newlyAdded.Name} ({newlyAdded.CategoryLabel})";
        }
        else if (removed is not null)
        {
            StatusMessage = $"Cihaz çıkarıldı: {removed.Name} ({removed.CategoryLabel})";
        }
        else
        {
            StatusMessage = $"{TotalDeviceCount} aktif cihaz algılandı ({MouseCount} fare, {KeyboardCount} klavye, {AudioCount} ses aygıtı).";
        }
    }

    private void ApplyFilter(string? preferredInstanceId = null)
    {
        IEnumerable<ConnectedDevice> query = _activeCategoryFilter switch
        {
            "Mouse" => _allDevices.Where(d => d.Category == DeviceCategory.Mouse),
            "Keyboard" => _allDevices.Where(d => d.Category == DeviceCategory.Keyboard),
            "Audio" => _allDevices.Where(d => d.Category == DeviceCategory.Audio),
            "Other" => _allDevices.Where(d => d.Category is DeviceCategory.Gamepad or DeviceCategory.Camera or DeviceCategory.OtherUsb),
            _ => _allDevices
        };

        FilteredDevices.Clear();
        foreach (var device in query)
            FilteredDevices.Add(device);

        if (!string.IsNullOrWhiteSpace(preferredInstanceId))
        {
            var match = FilteredDevices.FirstOrDefault(d =>
                d.InstanceId.Equals(preferredInstanceId, StringComparison.OrdinalIgnoreCase));
            if (match is not null)
            {
                SelectedDevice = match;
                return;
            }
        }

        // Prefer selecting a mouse first on initial load so user sees the active control center
        SelectedDevice = FilteredDevices.FirstOrDefault(d => d.Category == DeviceCategory.Mouse)
            ?? FilteredDevices.FirstOrDefault();
    }

    public void Dispose()
    {
        MouseConfig.Dispose();
        _deviceService.Dispose();
    }
}
