@echo off
setlocal
title FX Research - Prospective Forecast ^& Validation Terminal
cd /d "%~dp0"

if /I "%~1"=="--stop" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "fx_research\scripts\stop.ps1"
    echo FX Research services stopped.
    exit /b %ERRORLEVEL%
)

if /I "%~1"=="--install-startup" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "fx_research\scripts\startup.ps1"
    exit /b %ERRORLEVEL%
)

if /I "%~1"=="--remove-startup" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "fx_research\scripts\startup.ps1" -Remove
    exit /b %ERRORLEVEL%
)

powershell -NoProfile -ExecutionPolicy Bypass -File "fx_research\scripts\start.ps1"
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Could not start FX Research services.
    pause
    exit /b %ERRORLEVEL%
)

if /I not "%~1"=="--no-browser" (
    timeout /t 2 /nobreak >nul
    start "" "http://127.0.0.1:8765/"
)
