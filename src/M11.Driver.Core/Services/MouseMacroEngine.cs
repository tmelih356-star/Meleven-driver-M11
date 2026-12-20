using System.Diagnostics;
using System.Runtime.InteropServices;
using M11.Driver.Core.Models;
using M11.Driver.Core.Native;

namespace M11.Driver.Core.Services;

public sealed class MouseMacroEngine : IDisposable
{
    private readonly object _lock = new();
    private List<MouseMacro> _macros = new();
    private NativeMethods.LowLevelMouseProc? _hookProc;
    private nint _hookHandle = nint.Zero;
    private bool _isRunning;

    public bool IsRunning => _isRunning;
    public event Action<MouseMacro>? MacroTriggered;

    public void UpdateMacros(IEnumerable<MouseMacro> macros)
    {
        lock (_lock)
        {
            _macros = macros.Where(m => m.IsEnabled).ToList();
        }
    }

    public bool Start()
    {
        if (_isRunning)
            return true;

        _hookProc = HookCallback;
        using var currentProcess = Process.GetCurrentProcess();
        using var mainModule = currentProcess.MainModule;
        nint moduleHandle = NativeMethods.GetModuleHandle(mainModule?.ModuleName);

        _hookHandle = NativeMethods.SetWindowsHookEx(NativeMethods.WH_MOUSE_LL, _hookProc, moduleHandle, 0);
        _isRunning = _hookHandle != nint.Zero;
        return _isRunning;
    }

    public void Stop()
    {
        if (_hookHandle != nint.Zero)
        {
            NativeMethods.UnhookWindowsHookEx(_hookHandle);
            _hookHandle = nint.Zero;
        }

        _isRunning = false;
    }

    private nint HookCallback(int nCode, nint wParam, nint lParam)
    {
        if (nCode >= 0)
        {
            int msg = wParam.ToInt32();
            if (msg is NativeMethods.WM_XBUTTONDOWN or NativeMethods.WM_MBUTTONDOWN)
            {
                var hookStruct = Marshal.PtrToStructure<NativeMethods.MSLLHOOKSTRUCT>(lParam);

                // Ignore events injected by M11.driver itself
                if (hookStruct.dwExtraInfo != NativeMethods.InjectedSignature)
                {
                    MouseTriggerButton? trigger = msg switch
                    {
                        NativeMethods.WM_MBUTTONDOWN => MouseTriggerButton.MiddleButton,
                        NativeMethods.WM_XBUTTONDOWN => ((hookStruct.mouseData >> 16) & 0xFFFF) switch
                        {
                            NativeMethods.XBUTTON1 => MouseTriggerButton.XButton1,
                            NativeMethods.XBUTTON2 => MouseTriggerButton.XButton2,
                            _ => null
                        },
                        _ => null
                    };

                    if (trigger.HasValue)
                    {
                        MouseMacro? matched;
                        lock (_lock)
                        {
                            matched = _macros.FirstOrDefault(m => m.IsEnabled && m.TriggerButton == trigger.Value);
                        }

                        if (matched is not null)
                        {
                            Task.Run(() => ExecuteMacro(matched));
                            if (matched.SuppressOriginalClick)
                                return new nint(1);
                        }
                    }
                }
            }
        }

        return NativeMethods.CallNextHookEx(_hookHandle, nCode, wParam, lParam);
    }

    private void ExecuteMacro(MouseMacro macro)
    {
        try
        {
            switch (macro.ActionType)
            {
                case MacroActionType.KeyboardShortcut:
                    SendKeyboardShortcut(macro.Payload);
                    break;

                case MacroActionType.RapidFireLeftClick:
                    SendRapidFireClicks(Math.Clamp(macro.RepeatCount, 1, 20), Math.Clamp(macro.DelayMs, 10, 1000));
                    break;

                case MacroActionType.TypeText:
                    SendUnicodeText(macro.Payload);
                    break;

                case MacroActionType.MediaControl:
                    SendMediaKey(macro.Payload);
                    break;

                case MacroActionType.LaunchApplication:
                    LaunchApp(macro.Payload);
                    break;
            }

            MacroTriggered?.Invoke(macro);
        }
        catch
        {
            // Keep hook resilient against invalid payloads
        }
    }

    private static void SendRapidFireClicks(int count, int delayMs)
    {
        int inputSize = Marshal.SizeOf<NativeMethods.INPUT>();
        for (int i = 0; i < count; i++)
        {
            var inputs = new[]
            {
                new NativeMethods.INPUT
                {
                    type = NativeMethods.INPUT_MOUSE,
                    U = new NativeMethods.InputUnion
                    {
                        mi = new NativeMethods.MOUSEINPUT
                        {
                            dwFlags = NativeMethods.MOUSEEVENTF_LEFTDOWN,
                            dwExtraInfo = NativeMethods.InjectedSignature
                        }
                    }
                },
                new NativeMethods.INPUT
                {
                    type = NativeMethods.INPUT_MOUSE,
                    U = new NativeMethods.InputUnion
                    {
                        mi = new NativeMethods.MOUSEINPUT
                        {
                            dwFlags = NativeMethods.MOUSEEVENTF_LEFTUP,
                            dwExtraInfo = NativeMethods.InjectedSignature
                        }
                    }
                }
            };

            NativeMethods.SendInput((uint)inputs.Length, inputs, inputSize);
            if (i < count - 1)
                Thread.Sleep(delayMs);
        }
    }

    private static void SendKeyboardShortcut(string shortcut)
    {
        if (string.IsNullOrWhiteSpace(shortcut))
            return;

        var parts = shortcut.Split('+', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var keyCodes = new List<ushort>();
        foreach (string part in parts)
        {
            if (TryMapVirtualKey(part, out ushort vk))
                keyCodes.Add(vk);
        }

        if (keyCodes.Count == 0)
            return;

        var inputs = new List<NativeMethods.INPUT>();
        foreach (ushort vk in keyCodes)
            inputs.Add(CreateKeyInput(vk, isKeyUp: false));

        for (int i = keyCodes.Count - 1; i >= 0; i--)
            inputs.Add(CreateKeyInput(keyCodes[i], isKeyUp: true));

        NativeMethods.SendInput((uint)inputs.Count, inputs.ToArray(), Marshal.SizeOf<NativeMethods.INPUT>());
    }

    private static void SendUnicodeText(string text)
    {
        if (string.IsNullOrEmpty(text))
            return;

        var inputs = new List<NativeMethods.INPUT>(text.Length * 2);
        foreach (char c in text)
        {
            inputs.Add(new NativeMethods.INPUT
            {
                type = NativeMethods.INPUT_KEYBOARD,
                U = new NativeMethods.InputUnion
                {
                    ki = new NativeMethods.KEYBDINPUT
                    {
                        wVk = 0,
                        wScan = c,
                        dwFlags = NativeMethods.KEYEVENTF_UNICODE,
                        dwExtraInfo = NativeMethods.InjectedSignature
                    }
                }
            });

            inputs.Add(new NativeMethods.INPUT
            {
                type = NativeMethods.INPUT_KEYBOARD,
                U = new NativeMethods.InputUnion
                {
                    ki = new NativeMethods.KEYBDINPUT
                    {
                        wVk = 0,
                        wScan = c,
                        dwFlags = NativeMethods.KEYEVENTF_UNICODE | NativeMethods.KEYEVENTF_KEYUP,
                        dwExtraInfo = NativeMethods.InjectedSignature
                    }
                }
            });
        }

        NativeMethods.SendInput((uint)inputs.Count, inputs.ToArray(), Marshal.SizeOf<NativeMethods.INPUT>());
    }

    private static void SendMediaKey(string mediaCommand)
    {
        ushort vk = mediaCommand.Trim().ToLowerInvariant() switch
        {
            "playpause" or "play" or "pause" => 0xB3, // VK_MEDIA_PLAY_PAUSE
            "next" => 0xB0,                           // VK_MEDIA_NEXT_TRACK
            "prev" or "previous" => 0xB1,             // VK_MEDIA_PREV_TRACK
            "volup" or "volumeup" => 0xAF,            // VK_VOLUME_UP
            "voldown" or "volumedown" => 0xAE,        // VK_VOLUME_DOWN
            "mute" => 0xAD,                           // VK_VOLUME_MUTE
            _ => 0
        };

        if (vk == 0)
            return;

        var inputs = new[]
        {
            CreateKeyInput(vk, isKeyUp: false, extended: true),
            CreateKeyInput(vk, isKeyUp: true, extended: true)
        };

        NativeMethods.SendInput((uint)inputs.Length, inputs, Marshal.SizeOf<NativeMethods.INPUT>());
    }

    private static void LaunchApp(string target)
    {
        if (string.IsNullOrWhiteSpace(target))
            return;

        Process.Start(new ProcessStartInfo
        {
            FileName = target.Trim(),
            UseShellExecute = true
        });
    }

    private static NativeMethods.INPUT CreateKeyInput(ushort vk, bool isKeyUp, bool extended = false)
    {
        uint flags = 0;
        if (extended) flags |= NativeMethods.KEYEVENTF_EXTENDEDKEY;
        if (isKeyUp) flags |= NativeMethods.KEYEVENTF_KEYUP;

        return new NativeMethods.INPUT
        {
            type = NativeMethods.INPUT_KEYBOARD,
            U = new NativeMethods.InputUnion
            {
                ki = new NativeMethods.KEYBDINPUT
                {
                    wVk = vk,
                    wScan = 0,
                    dwFlags = flags,
                    dwExtraInfo = NativeMethods.InjectedSignature
                }
            }
        };
    }

    private static bool TryMapVirtualKey(string token, out ushort vk)
    {
        string upper = token.Trim().ToUpperInvariant();
        vk = upper switch
        {
            "CTRL" or "CONTROL" => 0x11,
            "ALT" => 0x12,
            "SHIFT" => 0x10,
            "WIN" or "LWIN" => 0x5B,
            "TAB" => 0x09,
            "ENTER" or "RETURN" => 0x0D,
            "ESC" or "ESCAPE" => 0x1B,
            "SPACE" => 0x20,
            "BACKSPACE" => 0x08,
            "DELETE" or "DEL" => 0x2E,
            "INSERT" or "INS" => 0x2D,
            "HOME" => 0x24,
            "END" => 0x23,
            "PAGEUP" or "PGUP" => 0x21,
            "PAGEDOWN" or "PGDN" => 0x22,
            "UP" => 0x26,
            "DOWN" => 0x28,
            "LEFT" => 0x25,
            "RIGHT" => 0x27,
            "PRINTSCREEN" or "PRTSC" => 0x2C,
            "F1" => 0x70,
            "F2" => 0x71,
            "F3" => 0x72,
            "F4" => 0x73,
            "F5" => 0x74,
            "F6" => 0x75,
            "F7" => 0x76,
            "F8" => 0x77,
            "F9" => 0x78,
            "F10" => 0x79,
            "F11" => 0x7A,
            "F12" => 0x7B,
            _ => 0
        };

        if (vk != 0)
            return true;

        if (upper.Length == 1)
        {
            char c = upper[0];
            if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9'))
            {
                vk = c;
                return true;
            }
        }

        return false;
    }

    public void Dispose()
    {
        Stop();
    }
}
