using System.Collections.ObjectModel;
using System.Diagnostics;
using System.Windows;
using System.Windows.Input;
using M11.Driver.App.Helpers;
using M11.Driver.Core.Models;
using M11.Driver.Core.Services;

namespace M11.Driver.App.ViewModels;

public sealed class MouseConfigViewModel : ObservableObject, IDisposable
{
    private readonly MouseSettingsService _settingsService;
    private readonly RawInputPollingService _pollingService;
    private readonly MouseMacroEngine _macroEngine;
    private readonly ProfileStorageService _profileStorage;
    private readonly Action<string> _notifyStatus;

    private bool _isLoading;
    private int _pointerSpeed = 10;
    private bool _enhancePointerPrecision;
    private int _scrollLines = 3;
    private int _doubleClickTimeMs = 500;
    private bool _swapPrimaryButtons;

    private long _lastTestClickTicks;
    private string _doubleClickTestFeedback = "Test etmek için buraya çift tıkla";
    private bool _doubleClickTestSuccess;

    private bool _isPollingActive;
    private int _currentHz;
    private int _peakHz;
    private int _averageHz;
    private double _minIntervalMs;
    private long _totalReports;

    private bool _isMacroEngineActive;
    private string _newMacroName = "Hızlı Kopyala";
    private MouseTriggerButton _newMacroTrigger = MouseTriggerButton.XButton1;
    private MacroActionType _newMacroActionType = MacroActionType.KeyboardShortcut;
    private string _newMacroPayload = "Ctrl+C";
    private int _newMacroRepeatCount = 3;
    private int _newMacroDelayMs = 40;
    private bool _newMacroSuppressOriginal = true;

    private MouseProfile? _selectedProfile;
    private int _selectedTabIndex;

    public ObservableCollection<MouseProfile> Profiles { get; } = new();
    public ObservableCollection<MouseMacro> Macros { get; } = new();
    public ObservableCollection<string> MacroLogs { get; } = new();

    public Array TriggerButtonOptions => Enum.GetValues(typeof(MouseTriggerButton));
    public Array ActionTypeOptions => Enum.GetValues(typeof(MacroActionType));

    public event Action<int>? PollingSampleRecorded;
    public event Action? PollingChartCleared;

    public MouseConfigViewModel(
        MouseSettingsService settingsService,
        RawInputPollingService pollingService,
        MouseMacroEngine macroEngine,
        ProfileStorageService profileStorage,
        Action<string> notifyStatus)
    {
        _settingsService = settingsService;
        _pollingService = pollingService;
        _macroEngine = macroEngine;
        _profileStorage = profileStorage;
        _notifyStatus = notifyStatus;

        _macroEngine.MacroTriggered += OnMacroTriggered;

        ReadSystemSettingsCommand = new RelayCommand(LoadCurrentSystemSettings);
        ResetDefaultsCommand = new RelayCommand(ResetToDefaults);
        SaveCurrentProfileCommand = new RelayCommand(SaveCurrentProfile);
        TogglePollingCommand = new RelayCommand(TogglePolling);
        ResetPollingCommand = new RelayCommand(ResetPolling);
        AddMacroCommand = new RelayCommand(AddMacro);
        DeleteMacroCommand = new RelayCommand(DeleteMacro);
        ClearMacroLogsCommand = new RelayCommand(() => MacroLogs.Clear());
        DoubleClickTestCommand = new RelayCommand(HandleDoubleClickTest);

        LoadProfiles();
        LoadCurrentSystemSettings();
    }

    public int SelectedTabIndex
    {
        get => _selectedTabIndex;
        set => SetProperty(ref _selectedTabIndex, value);
    }

    public int PointerSpeed
    {
        get => _pointerSpeed;
        set
        {
            if (SetProperty(ref _pointerSpeed, Math.Clamp(value, 1, 20)))
            {
                OnPropertyChanged(nameof(PointerSpeedLabel));
                if (!_isLoading)
                {
                    _settingsService.SetPointerSpeed(_pointerSpeed);
                    _notifyStatus($"İşaretçi hızı {_pointerSpeed}/20 olarak uygulandı.");
                }
            }
        }
    }

    public string PointerSpeedLabel => PointerSpeed == 10
        ? $"{PointerSpeed} / 20  (1:1 Saf Windows Hızı)"
        : $"{PointerSpeed} / 20";

    public bool EnhancePointerPrecision
    {
        get => _enhancePointerPrecision;
        set
        {
            if (SetProperty(ref _enhancePointerPrecision, value) && !_isLoading)
            {
                _settingsService.SetEnhancePointerPrecision(value);
                _notifyStatus(value ? "Fare ivmelenmesi açıldı." : "Fare ivmelenmesi kapatıldı (Saf hareket).");
            }
        }
    }

    public int ScrollLines
    {
        get => _scrollLines;
        set
        {
            if (SetProperty(ref _scrollLines, Math.Clamp(value, 1, 20)))
            {
                OnPropertyChanged(nameof(ScrollLinesLabel));
                if (!_isLoading)
                {
                    _settingsService.SetScrollLines(_scrollLines);
                    _notifyStatus($"Tekerlek kaydırma hızı {_scrollLines} satır olarak ayarlandı.");
                }
            }
        }
    }

    public string ScrollLinesLabel => $"{ScrollLines} satır / adım";

    public int DoubleClickTimeMs
    {
        get => _doubleClickTimeMs;
        set
        {
            if (SetProperty(ref _doubleClickTimeMs, Math.Clamp(value, 200, 900)))
            {
                OnPropertyChanged(nameof(DoubleClickLabel));
                if (!_isLoading)
                {
                    _settingsService.SetDoubleClickTime(_doubleClickTimeMs);
                    _notifyStatus($"Çift tıklama eşiği {_doubleClickTimeMs} ms olarak ayarlandı.");
                }
            }
        }
    }

    public string DoubleClickLabel => $"{DoubleClickTimeMs} ms";

    public bool SwapPrimaryButtons
    {
        get => _swapPrimaryButtons;
        set
        {
            if (SetProperty(ref _swapPrimaryButtons, value) && !_isLoading)
            {
                _settingsService.SetSwapPrimaryButtons(value);
                _notifyStatus(value ? "Sol/Sağ tuşlar değiştirildi (Solak modu)." : "Standart tuş düzeni (Sağlak modu) aktif.");
            }
        }
    }

    public string DoubleClickTestFeedback
    {
        get => _doubleClickTestFeedback;
        set => SetProperty(ref _doubleClickTestFeedback, value);
    }

    public bool DoubleClickTestSuccess
    {
        get => _doubleClickTestSuccess;
        set => SetProperty(ref _doubleClickTestSuccess, value);
    }

    // --- Polling Rate Properties ---
    public bool IsPollingActive
    {
        get => _isPollingActive;
        set
        {
            if (SetProperty(ref _isPollingActive, value))
                OnPropertyChanged(nameof(PollingToggleText));
        }
    }

    public string PollingToggleText => IsPollingActive ? "Ölçümü Durdur" : "Ölçümü Başlat";

    public int CurrentHz { get => _currentHz; private set => SetProperty(ref _currentHz, value); }
    public int PeakHz { get => _peakHz; private set => SetProperty(ref _peakHz, value); }
    public int AverageHz { get => _averageHz; private set => SetProperty(ref _averageHz, value); }
    public double MinIntervalMs { get => _minIntervalMs; private set => SetProperty(ref _minIntervalMs, value); }
    public long TotalReports { get => _totalReports; private set => SetProperty(ref _totalReports, value); }

    // --- Profiles ---
    public MouseProfile? SelectedProfile
    {
        get => _selectedProfile;
        set
        {
            if (SetProperty(ref _selectedProfile, value) && value is not null)
                ApplyProfile(value);
        }
    }

    // --- Macro Engine Properties ---
    public bool IsMacroEngineActive
    {
        get => _isMacroEngineActive;
        set
        {
            if (SetProperty(ref _isMacroEngineActive, value))
            {
                if (value)
                {
                    SyncMacrosToEngine();
                    bool started = _macroEngine.Start();
                    if (!started)
                    {
                        _isMacroEngineActive = false;
                        OnPropertyChanged();
                        _notifyStatus("Makro motoru başlatılamadı (Windows hook hatası).");
                        return;
                    }
                    _notifyStatus("Global fare makro motoru aktif.");
                }
                else
                {
                    _macroEngine.Stop();
                    _notifyStatus("Global fare makro motoru durduruldu.");
                }
            }
        }
    }

    public string NewMacroName { get => _newMacroName; set => SetProperty(ref _newMacroName, value); }
    public MouseTriggerButton NewMacroTrigger { get => _newMacroTrigger; set => SetProperty(ref _newMacroTrigger, value); }

    public MacroActionType NewMacroActionType
    {
        get => _newMacroActionType;
        set
        {
            if (SetProperty(ref _newMacroActionType, value))
            {
                OnPropertyChanged(nameof(IsRapidFireSelected));
                OnPropertyChanged(nameof(PayloadHint));
                NewMacroPayload = value switch
                {
                    MacroActionType.KeyboardShortcut => "Ctrl+C",
                    MacroActionType.TypeText => "Merhaba M11.driver!",
                    MacroActionType.MediaControl => "PlayPause",
                    MacroActionType.LaunchApplication => "calc.exe",
                    _ => string.Empty
                };
            }
        }
    }

    public bool IsRapidFireSelected => NewMacroActionType == MacroActionType.RapidFireLeftClick;

    public string PayloadHint => NewMacroActionType switch
    {
        MacroActionType.KeyboardShortcut => "Örn: Ctrl+C, Ctrl+V, Alt+Tab, Win+D, F5, Space",
        MacroActionType.TypeText => "Yazılacak metin (Türkçe karakter destekli)",
        MacroActionType.MediaControl => "PlayPause, Next, Prev, VolUp, VolDown, Mute",
        MacroActionType.LaunchApplication => "Örn: notepad.exe, calc.exe, https://google.com",
        MacroActionType.RapidFireLeftClick => "Seri sol tıklama tekrar sayısı ve gecikme (ms)",
        _ => string.Empty
    };

    public string NewMacroPayload { get => _newMacroPayload; set => SetProperty(ref _newMacroPayload, value); }
    public int NewMacroRepeatCount { get => _newMacroRepeatCount; set => SetProperty(ref _newMacroRepeatCount, Math.Clamp(value, 1, 20)); }
    public int NewMacroDelayMs { get => _newMacroDelayMs; set => SetProperty(ref _newMacroDelayMs, Math.Clamp(value, 10, 1000)); }
    public bool NewMacroSuppressOriginal { get => _newMacroSuppressOriginal; set => SetProperty(ref _newMacroSuppressOriginal, value); }

    // --- Commands ---
    public ICommand ReadSystemSettingsCommand { get; }
    public ICommand ResetDefaultsCommand { get; }
    public ICommand SaveCurrentProfileCommand { get; }
    public ICommand TogglePollingCommand { get; }
    public ICommand ResetPollingCommand { get; }
    public ICommand AddMacroCommand { get; }
    public ICommand DeleteMacroCommand { get; }
    public ICommand ClearMacroLogsCommand { get; }
    public ICommand DoubleClickTestCommand { get; }

    public void LoadCurrentSystemSettings()
    {
        _isLoading = true;
        try
        {
            var current = _settingsService.GetCurrentSettings();
            PointerSpeed = current.PointerSpeed;
            EnhancePointerPrecision = current.EnhancePointerPrecision;
            ScrollLines = current.ScrollLines;
            DoubleClickTimeMs = current.DoubleClickTimeMs;
            SwapPrimaryButtons = current.SwapPrimaryButtons;
        }
        finally
        {
            _isLoading = false;
        }
    }

    public void UpdatePollingMetrics()
    {
        if (!IsPollingActive)
            return;

        var snap = _pollingService.GetSnapshot();
        CurrentHz = snap.CurrentHz;
        PeakHz = snap.PeakHz;
        AverageHz = snap.AverageHz;
        MinIntervalMs = snap.MinIntervalMs;
        TotalReports = snap.TotalReports;
        PollingSampleRecorded?.Invoke(snap.CurrentHz);
    }

    public void NotifyMacroToggled()
    {
        SyncMacrosToEngine();
        SaveProfilesQuietly();
    }

    private void LoadProfiles()
    {
        Profiles.Clear();
        foreach (var profile in _profileStorage.LoadProfiles())
            Profiles.Add(profile);

        if (Profiles.Count > 0)
        {
            _selectedProfile = Profiles[0];
            OnPropertyChanged(nameof(SelectedProfile));
            Macros.Clear();
            foreach (var macro in _selectedProfile.Macros)
                Macros.Add(macro);
            SyncMacrosToEngine();
        }
    }

    private void ApplyProfile(MouseProfile profile)
    {
        _isLoading = true;
        try
        {
            _settingsService.ApplySettings(profile.Settings);
            PointerSpeed = profile.Settings.PointerSpeed;
            EnhancePointerPrecision = profile.Settings.EnhancePointerPrecision;
            ScrollLines = profile.Settings.ScrollLines;
            DoubleClickTimeMs = profile.Settings.DoubleClickTimeMs;
            SwapPrimaryButtons = profile.Settings.SwapPrimaryButtons;
        }
        finally
        {
            _isLoading = false;
        }

        Macros.Clear();
        foreach (var macro in profile.Macros)
            Macros.Add(macro);

        SyncMacrosToEngine();
        _notifyStatus($"\"{profile.Name}\" profili uygulandı.");
    }

    private void SaveCurrentProfile()
    {
        if (SelectedProfile is null)
            return;

        SelectedProfile.Settings = new MouseSettings
        {
            PointerSpeed = PointerSpeed,
            EnhancePointerPrecision = EnhancePointerPrecision,
            ScrollLines = ScrollLines,
            DoubleClickTimeMs = DoubleClickTimeMs,
            SwapPrimaryButtons = SwapPrimaryButtons
        };
        SelectedProfile.Macros = Macros.ToList();

        SaveProfilesQuietly();
        _notifyStatus($"\"{SelectedProfile.Name}\" profili diske kaydedildi.");
    }

    private void SaveProfilesQuietly()
    {
        try
        {
            _profileStorage.SaveProfiles(Profiles);
        }
        catch
        {
            // Ignore write errors
        }
    }

    private void ResetToDefaults()
    {
        var defaults = new MouseSettings();
        _settingsService.ApplySettings(defaults);
        LoadCurrentSystemSettings();
        _notifyStatus("Windows varsayılan fare ayarları geri yüklendi (10/20, İvmelenme Kapalı).");
    }

    private void HandleDoubleClickTest()
    {
        long now = Stopwatch.GetTimestamp();
        if (_lastTestClickTicks > 0)
        {
            double elapsedMs = (now - _lastTestClickTicks) * 1000.0 / Stopwatch.Frequency;
            if (elapsedMs <= DoubleClickTimeMs)
            {
                DoubleClickTestSuccess = true;
                DoubleClickTestFeedback = $"Çift tıklama algılandı! ({elapsedMs:F0} ms <= {DoubleClickTimeMs} ms)";
                _lastTestClickTicks = 0;
                return;
            }
        }

        DoubleClickTestSuccess = false;
        DoubleClickTestFeedback = "1. tıklama algılandı — hızlıca 2. kez tıkla...";
        _lastTestClickTicks = now;
    }

    private void TogglePolling()
    {
        if (IsPollingActive)
        {
            _pollingService.Stop();
            IsPollingActive = false;
            _notifyStatus($"Polling rate ölçümü durduruldu (Zirve: {PeakHz} Hz).");
        }
        else
        {
            PollingChartCleared?.Invoke();
            _pollingService.Start();
            IsPollingActive = true;
            _notifyStatus("Raw Input polling rate ölçümü başladı — farenizi hareket ettirin.");
        }
    }

    private void ResetPolling()
    {
        _pollingService.ResetStats();
        CurrentHz = 0;
        PeakHz = 0;
        AverageHz = 0;
        MinIntervalMs = 0;
        TotalReports = 0;
        PollingChartCleared?.Invoke();
    }

    private void AddMacro()
    {
        if (string.IsNullOrWhiteSpace(NewMacroName))
            NewMacroName = "Özel Makro";

        var macro = new MouseMacro
        {
            Name = NewMacroName.Trim(),
            IsEnabled = true,
            TriggerButton = NewMacroTrigger,
            ActionType = NewMacroActionType,
            Payload = NewMacroPayload?.Trim() ?? string.Empty,
            RepeatCount = NewMacroRepeatCount,
            DelayMs = NewMacroDelayMs,
            SuppressOriginalClick = NewMacroSuppressOriginal
        };

        Macros.Add(macro);
        if (SelectedProfile is not null)
            SelectedProfile.Macros = Macros.ToList();

        SyncMacrosToEngine();
        SaveProfilesQuietly();
        _notifyStatus($"Makro eklendi: {macro.Name} ({macro.TriggerDisplay})");
    }

    private void DeleteMacro(object? param)
    {
        if (param is not MouseMacro macro)
            return;

        Macros.Remove(macro);
        if (SelectedProfile is not null)
            SelectedProfile.Macros = Macros.ToList();

        SyncMacrosToEngine();
        SaveProfilesQuietly();
        _notifyStatus($"Makro silindi: {macro.Name}");
    }

    private void SyncMacrosToEngine()
    {
        _macroEngine.UpdateMacros(Macros);
    }

    private void OnMacroTriggered(MouseMacro macro)
    {
        Application.Current?.Dispatcher.BeginInvoke(() =>
        {
            string entry = $"[{DateTime.Now:HH:mm:ss}]  {macro.TriggerDisplay}  →  {macro.Name} ({macro.ActionSummary})";
            MacroLogs.Insert(0, entry);
            while (MacroLogs.Count > 30)
                MacroLogs.RemoveAt(MacroLogs.Count - 1);
        });
    }

    public void Dispose()
    {
        _macroEngine.MacroTriggered -= OnMacroTriggered;
        _macroEngine.Dispose();
    }
}
