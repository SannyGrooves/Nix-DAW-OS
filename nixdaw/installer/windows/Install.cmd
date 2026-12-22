@echo off
rem Double-click to install or update ISO DAW Builder.
setlocal
set "script=%~dp0source\installer\windows\install.ps1"
if not exist "%script%" set "script=%~dp0install.ps1"
if not exist "%script%" (
  echo Unpack the whole zip file first, then run this file from the unpacked folder.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%script%" %*
echo.
pause
