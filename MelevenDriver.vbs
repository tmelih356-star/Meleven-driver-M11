Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = scriptDir & "\desktop\main.py"

Function RunFallback()
  pyExe = "pythonw.exe"
  If fso.FileExists("C:\Program Files\Python315\pythonw.exe") Then
    pyExe = """C:\Program Files\Python315\pythonw.exe"""
  End If
  WshShell.Run pyExe & " """ & mainPy & """ --port 47110 --wait-port", 0, False
End Function

' Try 1-time permanent elevated Scheduled Task first (zero UAC prompt!)
launched = False
rc = WshShell.Run("schtasks.exe /query /tn ""MelevenDriverM11-Admin""", 0, True)
If rc = 0 Then
  rc2 = WshShell.Run("schtasks.exe /run /tn ""MelevenDriverM11-Admin""", 0, True)
  If rc2 = 0 Then
    launched = True
  End If
End If

' Bulletproof fallback: ALWAYS open Meleven Driver even if Scheduled Task is missing or failed!
If Not launched Then
  RunFallback()
End If
