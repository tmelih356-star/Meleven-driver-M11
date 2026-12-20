namespace M11.Driver.Core.Models;

public enum MouseTriggerButton
{
    XButton1,
    XButton2,
    MiddleButton
}

public enum MacroActionType
{
    KeyboardShortcut,
    RapidFireLeftClick,
    TypeText,
    MediaControl,
    LaunchApplication
}

public sealed class MouseMacro
{
    public string Id { get; set; } = Guid.NewGuid().ToString("N");
    public string Name { get; set; } = "Yeni Makro";
    public bool IsEnabled { get; set; } = true;
    public MouseTriggerButton TriggerButton { get; set; } = MouseTriggerButton.XButton1;
    public MacroActionType ActionType { get; set; } = MacroActionType.KeyboardShortcut;

    /// <summary>
    /// Action payload:
    /// - KeyboardShortcut: e.g. "Ctrl+C", "Ctrl+V", "Alt+Tab", "Win+D", "F5", "Space"
    /// - RapidFireLeftClick: ignored (uses RepeatCount and DelayMs)
    /// - TypeText: literal text to type
    /// - MediaControl: "PlayPause", "Next", "Prev", "VolUp", "VolDown", "Mute"
    /// - LaunchApplication: path or executable name (e.g. "notepad.exe", "calc.exe")
    /// </summary>
    public string Payload { get; set; } = "Ctrl+C";

    public int RepeatCount { get; set; } = 3;
    public int DelayMs { get; set; } = 35;

    /// <summary>Whether the original mouse button click is suppressed when macro triggers.</summary>
    public bool SuppressOriginalClick { get; set; } = true;

    public string TriggerDisplay => TriggerButton switch
    {
        MouseTriggerButton.XButton1 => "Yan Tuş 1 (Geri)",
        MouseTriggerButton.XButton2 => "Yan Tuş 2 (İleri)",
        MouseTriggerButton.MiddleButton => "Orta Tuş (Tekerlek)",
        _ => TriggerButton.ToString()
    };

    public string ActionSummary => ActionType switch
    {
        MacroActionType.KeyboardShortcut => $"Kısayol: {Payload}",
        MacroActionType.RapidFireLeftClick => $"Seri Tıklama: {RepeatCount}x ({DelayMs} ms)",
        MacroActionType.TypeText => $"Metin Yaz: \"{Payload}\"",
        MacroActionType.MediaControl => $"Medya: {Payload}",
        MacroActionType.LaunchApplication => $"Uygulama: {Payload}",
        _ => Payload
    };
}
