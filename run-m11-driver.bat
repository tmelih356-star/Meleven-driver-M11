@echo off
title Meleven driver (M11)
cd /d "%~dp0"
schtasks.exe /query /tn "MelevenDriverM11-Admin" >nul 2>&1
if %errorlevel%==0 (
  schtasks.exe /run /tn "MelevenDriverM11-Admin" >nul 2>&1
  if %errorlevel%==0 exit /b 0
)
if exist "C:\Program Files\Python315\pythonw.exe" (
  start "" "C:\Program Files\Python315\pythonw.exe" "%~dp0desktop\main.py" --port 47110 --wait-port
) else (
  start "" pythonw.exe "%~dp0desktop\main.py" --port 47110 --wait-port
)
