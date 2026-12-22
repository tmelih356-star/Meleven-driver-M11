Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = scriptDir & "\desktop\main.py"
WshShell.Run "pythonw.exe """ & mainPy & """ --port 47110 --wait-port", 0, False
