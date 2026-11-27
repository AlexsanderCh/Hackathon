@echo off
setlocal

rem AI AgentHub - create desktop shortcut (run once, ASCII only).

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "TARGET=%ROOT%\start.bat"
set "ICON=%ROOT%\assets\AgentHub.ico"

echo Creating desktop shortcut "AI AgentHub"...

if not exist "%TARGET%" (
    echo [ERROR] Not found: %TARGET%
    pause
    exit /b 1
)
if not exist "%ICON%" (
    echo [ERROR] Icon not found: %ICON%
    pause
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws=New-Object -ComObject WScript.Shell; $desktop=[Environment]::GetFolderPath('Desktop'); $path=Join-Path $desktop 'AI AgentHub.lnk'; $lnk=$ws.CreateShortcut($path); $lnk.TargetPath=$env:TARGET; $lnk.WorkingDirectory=$env:ROOT; $lnk.IconLocation=$env:ICON; $lnk.Description='AI AgentHub'; $lnk.Save(); if (Test-Path $path) { Write-Host ('Shortcut created: ' + $path); exit 0 } else { exit 1 }"

if errorlevel 1 (
    echo [ERROR] Failed to create desktop shortcut.
    pause
    exit /b 1
)

echo.
echo Done. Double-click "AI AgentHub" on the desktop to launch.
pause
exit /b 0
