Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = scriptDir & "\desktop\main.py"
' If the user completed 1-time permanent admin setup, launch silently elevated with zero UAC prompt!
rc = WshShell.Run("schtasks.exe /query /tn ""MelevenDriverM11-Admin""", 0, True)
If rc = 0 Then
  WshShell.Run "schtasks.exe /run /tn ""MelevenDriverM11-Admin""", 0, False
Else
  WshShell.Run "pythonw.exe """ & mainPy & """ --port 47110 --wait-port", 0, False
End If
