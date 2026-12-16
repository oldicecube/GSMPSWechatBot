@echo off
chcp 65001 >nul
setlocal
if "%PYTHONUTF8%"=="" set "PYTHONUTF8=1"
if "%PYTHONIOENCODING%"=="" set "PYTHONIOENCODING=utf-8"
title Wechat Bot - Claw v2
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found in PATH.
    pause
    exit /b 1
)
python -u scripts\claw_launch.py
set "CLAW_EXIT=%ERRORLEVEL%"
echo [STOP] Runtime exited with code %CLAW_EXIT%. No automatic restart.
if exist "data\claw_state.db" python scripts\claw_weekly_audit.py --output data\claw\weekly-audit-latest.md
if not "%CLAW_EXIT%"=="0" pause
exit /b %CLAW_EXIT%
