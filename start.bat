@echo off
setlocal

rem ============================================================
rem  AI AgentHub - one-click launcher (ASCII only).
rem  All paths are relative to this file location (%~dp0).
rem  Logic uses goto (no nested IF blocks) to avoid CMD parse errors.
rem ============================================================

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

set "URL=http://127.0.0.1:8000"
set "HEALTH=%URL%/api/health"
set "PYTHON=%ROOT%\backend\.venv\Scripts\python.exe"
set "FRONTEND=%ROOT%\frontend"
set "BACKEND=%ROOT%\backend"
set "RUN_BACKEND=%BACKEND%\run_backend.bat"
set "LOGDIR=%ROOT%\logs"
set "LOGFILE=%LOGDIR%\startup.log"

title AI AgentHub

call :log "launcher start"
echo.
echo ==============================================
echo   AI AgentHub launcher
echo ==============================================
echo.

rem [1] check components
call :log "step 1: check components"
if not exist "%PYTHON%" goto :err_python
where npm.cmd >nul 2>nul
if errorlevel 1 goto :err_npm
if not exist "%FRONTEND%\package.json" goto :err_frontend
if not exist "%BACKEND%\app\main.py" goto :err_backend
echo [1] Components OK.

rem [2] check if already running
call :healthcheck
if errorlevel 1 goto :not_running
echo [2] Already running. Opening browser.
call :log "already running - opening browser"
start "" "%URL%"
goto :done

:not_running
rem [3] check port 8000
call :log "step 3: check port 8000"
netstat -ano | findstr "LISTENING" | findstr ":8000" >nul
if not errorlevel 1 goto :err_port
echo [3] Port 8000 is free.

rem [4] build frontend
echo [4] Building frontend - npm run build...
call :log "step 4: build frontend"
pushd "%FRONTEND%"
call npm.cmd run build
set "BUILD_ERR=%errorlevel%"
popd
if not "%BUILD_ERR%"=="0" goto :err_build
echo [4] Frontend built OK.

rem [5] start backend
echo [5] Starting backend at %URL%...
call :log "step 5: start backend"
start "AI AgentHub Backend" "%RUN_BACKEND%"

rem [6] wait for readiness
echo [6] Waiting for server readiness...
call :log "step 6: wait for health"
set /a TRY=0
:wait
set /a TRY+=1
if %TRY% gtr 40 goto :err_timeout
timeout /t 1 /nobreak >nul
call :healthcheck
if errorlevel 1 goto :wait
echo [6] Server ready.

rem [7] open browser
echo [7] Opening browser.
call :log "step 7: server ready - open browser"
start "" "%URL%"

:done
echo.
echo AI AgentHub is running: %URL%
echo To stop: run stop.bat, or press Ctrl+C in the backend window.
call :log "launcher done"
echo.
pause
exit /b 0

rem ---------- error handlers ----------
:err_python
call :log "ERROR: python venv missing"
echo [ERROR] Python venv not found: %PYTHON%
echo Install backend dependencies first - see RUN_AGENTHUB.md.
goto :fail

:err_npm
call :log "ERROR: npm missing"
echo [ERROR] npm not found in PATH. Install Node.js and retry.
goto :fail

:err_frontend
call :log "ERROR: frontend missing"
echo [ERROR] frontend not found: %FRONTEND%\package.json
goto :fail

:err_backend
call :log "ERROR: backend missing"
echo [ERROR] backend not found: %BACKEND%\app\main.py
goto :fail

:err_port
call :log "ERROR: port 8000 occupied"
echo [ERROR] Port 8000 is already used by another program.
echo AgentHub will NOT terminate it. Free the port and retry.
goto :fail

:err_build
call :log "ERROR: frontend build failed - code %BUILD_ERR%"
echo [ERROR] Frontend build failed - exit code %BUILD_ERR%.
echo If dependencies are missing, run manually:
echo   cd %FRONTEND%
echo   npm install
goto :fail

:err_timeout
call :log "ERROR: server timeout"
echo [ERROR] Server did not respond within 40 seconds.
echo Check the "AI AgentHub Backend" window for the error.
goto :fail

:fail
echo.
echo Launch aborted. Fix the issue above and run start.bat again.
echo Log file: %LOGFILE%
call :log "launcher aborted"
echo.
pause
exit /b 1

rem ---------- subroutines ----------
:healthcheck
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri '%HEALTH%' -UseBasicParsing -TimeoutSec 3; if ($r.StatusCode -eq 200 -and $r.Content -match 'ok') { exit 0 } else { exit 1 } } catch { exit 1 }"
exit /b %errorlevel%

:log
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>nul
>>"%LOGFILE%" echo [%date% %time%] %~1
exit /b 0
