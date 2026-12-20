Set Shell = CreateObject("Shell.Application")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = scriptDir & "\desktop\main.py"
Shell.ShellExecute "pythonw.exe", """" & mainPy & """ --port 47110 --wait-port", scriptDir, "runas", 0
