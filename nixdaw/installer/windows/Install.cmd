@echo off
rem Double-click for the menu: install, update, delete temporary files.
rem With options, such as -Yes, it installs without the menu.
setlocal
set "name=menu.ps1"
if not "%~1"=="" set "name=install.ps1"
set "script=%~dp0source\installer\windows\%name%"
if not exist "%script%" set "script=%~dp0%name%"
if not exist "%script%" (
  echo Unpack the whole zip file first, then run this file from the unpacked folder.
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%script%" %*
if "%~1"=="" exit /b
echo.
pause
