@echo off
setlocal

rem AI AgentHub - stop backend safely (ASCII only, goto logic).

set "URL=http://127.0.0.1:8000"
set "HEALTH=%URL%/api/health"

echo Stopping AI AgentHub...

rem [1] confirm it is AgentHub responding
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri '%HEALTH%' -UseBasicParsing -TimeoutSec 3; if ($r.StatusCode -eq 200 -and $r.Content -match 'ok') { exit 0 } else { exit 1 } } catch { exit 1 }"
if errorlevel 1 goto :not_running

rem [2] terminate only the process listening on port 8000
for /f "tokens=5" %%P in ('netstat -ano ^| findstr "LISTENING" ^| findstr ":8000"') do taskkill /F /PID %%P >nul 2>nul

echo AI AgentHub stopped.
pause
exit /b 0

:not_running
echo AI AgentHub is not running - no response from %URL%.
echo Nothing was terminated.
pause
exit /b 0
