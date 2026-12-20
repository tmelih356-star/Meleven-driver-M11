using System.Text.Json;
using M11.Driver.Core.Models;

namespace M11.Driver.Core.Services;

public sealed class ProfileStorageService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
        PropertyNameCaseInsensitive = true
    };

    private readonly string _storagePath;

    public ProfileStorageService()
    {
        string appData = Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
        string folder = Path.Combine(appData, "M11.driver");
        Directory.CreateDirectory(folder);
        _storagePath = Path.Combine(folder, "profiles.json");
    }

    public List<MouseProfile> LoadProfiles()
    {
        if (!File.Exists(_storagePath))
        {
            var defaults = CreateDefaultProfiles();
            SaveProfiles(defaults);
            return defaults;
        }

        try
        {
            string json = File.ReadAllText(_storagePath);
            var profiles = JsonSerializer.Deserialize<List<MouseProfile>>(json, JsonOptions);
            return profiles is { Count: > 0 } ? profiles : CreateDefaultProfiles();
        }
        catch
        {
            return CreateDefaultProfiles();
        }
    }

    public void SaveProfiles(IEnumerable<MouseProfile> profiles)
    {
        string json = JsonSerializer.Serialize(profiles, JsonOptions);
        File.WriteAllText(_storagePath, json);
    }

    public string StorageFilePath => _storagePath;

    private static List<MouseProfile> CreateDefaultProfiles() =>
    [
        new MouseProfile
        {
            Name = "FPS / Rekabetçi",
            Description = "İvmelenme kapalı, 6/11 (10) saf Windows hassasiyeti",
            Settings = new MouseSettings
            {
                PointerSpeed = 10,
                EnhancePointerPrecision = false,
                ScrollLines = 3,
                DoubleClickTimeMs = 500,
                SwapPrimaryButtons = false
            },
            Macros =
            [
                new MouseMacro
                {
                    Name = "Hızlı Ses Kapat (Mute)",
                    TriggerButton = MouseTriggerButton.XButton1,
                    ActionType = MacroActionType.MediaControl,
                    Payload = "Mute",
                    IsEnabled = false
                },
                new MouseMacro
                {
                    Name = "3x Seri Tıklama",
                    TriggerButton = MouseTriggerButton.XButton2,
                    ActionType = MacroActionType.RapidFireLeftClick,
                    RepeatCount = 3,
                    DelayMs = 40,
                    IsEnabled = false
                }
            ]
        },
        new MouseProfile
        {
            Name = "Günlük / Ofis",
            Description = "Hızlı imleç ve rahat sayfa kaydırma",
            Settings = new MouseSettings
            {
                PointerSpeed = 12,
                EnhancePointerPrecision = true,
                ScrollLines = 5,
                DoubleClickTimeMs = 500,
                SwapPrimaryButtons = false
            },
            Macros =
            [
                new MouseMacro
                {
                    Name = "Kopyala (Ctrl+C)",
                    TriggerButton = MouseTriggerButton.XButton1,
                    ActionType = MacroActionType.KeyboardShortcut,
                    Payload = "Ctrl+C",
                    IsEnabled = false
                },
                new MouseMacro
                {
                    Name = "Yapıştır (Ctrl+V)",
                    TriggerButton = MouseTriggerButton.XButton2,
                    ActionType = MacroActionType.KeyboardShortcut,
                    Payload = "Ctrl+V",
                    IsEnabled = false
                }
            ]
        },
        new MouseProfile
        {
            Name = "Hassas Tasarım",
            Description = "Piksel hassasiyeti için düşük imleç hızı",
            Settings = new MouseSettings
            {
                PointerSpeed = 7,
                EnhancePointerPrecision = false,
                ScrollLines = 2,
                DoubleClickTimeMs = 550,
                SwapPrimaryButtons = false
            },
            Macros = []
        }
    ];
}
