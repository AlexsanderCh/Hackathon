@echo off
setlocal

rem AI AgentHub - start backend only (ASCII only, goto logic).

set "LOGDIR=%~dp0..\logs"
set "LOGFILE=%LOGDIR%\startup.log"

cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"

call :log "backend: start"

if not exist "%PY%" goto :err_python

echo AI AgentHub backend: http://127.0.0.1:8000
echo To stop: press Ctrl+C here, or run stop.bat.

"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000

if errorlevel 1 goto :err_exit

call :log "backend: stopped"
exit /b 0

:err_python
echo [ERROR] Python venv not found: %~dp0%PY%
echo Install backend dependencies first - see RUN_AGENTHUB.md.
call :log "backend: ERROR - venv missing"
pause
exit /b 1

:err_exit
echo.
echo Backend process exited with code %errorlevel%.
echo Check the output above for the error details.
call :log "backend: ERROR - exited with code %errorlevel%"
pause
exit /b 1

:log
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>nul
>>"%LOGFILE%" echo [%date% %time%] %~1
exit /b 0
