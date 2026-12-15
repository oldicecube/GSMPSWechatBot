@echo off
chcp 65001 >nul
if "%PYTHONUTF8%"=="" set "PYTHONUTF8=1"
if "%PYTHONIOENCODING%"=="" set "PYTHONIOENCODING=utf-8"
title Wechat Bot

echo ============================================
echo   Wechat Bot + weflow-core
echo ============================================
echo.

cd /d %~dp0

:: WebUI live management defaults; override these per host when needed.
if "%WECHATBOT_WEBUI_ENABLED%"=="" (
    if exist "webui\server.py" (
        set "WECHATBOT_WEBUI_ENABLED=1"
    ) else (
        set "WECHATBOT_WEBUI_ENABLED=0"
    )
)
if "%WECHATBOT_WEBUI_HOST%"=="" set "WECHATBOT_WEBUI_HOST=0.0.0.0"
if "%WECHATBOT_WEBUI_PORT%"=="" set "WECHATBOT_WEBUI_PORT=8765"
if "%WECHATBOT_WEBUI_ALLOWED_NETWORKS%"=="" set "WECHATBOT_WEBUI_ALLOWED_NETWORKS=127.0.0.0/8,::1/128,192.168.0.0/16"

:: Generate a local config from the template before any build or startup work.
if not exist "config.json" (
    if not exist "sample_config.json" (
        echo [ERROR] config.json and sample_config.json were not found.
        exit /b 1
    )
    copy /y "sample_config.json" "config.json" >nul
    if errorlevel 1 (
        echo [ERROR] Failed to generate config.json from sample_config.json.
        exit /b 1
    )
    echo [SETUP] config.json has been generated from sample_config.json.
    echo [SETUP] Please complete config.json, then run start.bat again.
    pause
    exit /b 0
)

:: Check if weflow-core has been built
if not exist "weflow-core\dist\index.js" (
    echo [SETUP] First run, building weflow-core...
    if not exist "weflow-core\package.json" (
        echo [ERROR] weflow-core\package.json not found, skipping build.
        goto skip_weflow_build
    )
    pushd weflow-core
    call npm install
    if %errorlevel% neq 0 (
        echo [WARN] npm install failed, continuing anyway...
    )
    node esbuild.config.mjs
    popd
    echo [SETUP] Build complete
    echo.
)
:skip_weflow_build

:: Create WeFlow.exe (rename node.exe to bypass DLL process check)
if not exist "weflow-core\WeFlow.exe" (
    echo [SETUP] Creating WeFlow.exe...
    for /f "tokens=*" %%i in ('where node 2^>nul') do (
        copy /y "%%i" "weflow-core\WeFlow.exe" >nul
    )
    if exist "weflow-core\WeFlow.exe" (
        echo [SETUP] WeFlow.exe created
    ) else (
        echo [WARN] WeFlow.exe not created, node.exe may not be in PATH
    )
    echo.
)

:: Install Python dependencies (if needed)
pip install -r requirements.txt -q 2>nul
echo.

:loop
echo [INFO] Starting...
python main.py

echo.
echo [WARN] Exited, restarting in 3 seconds...
:: timeout requires console input and fails under a redirected/background launcher.
python -c "import time; time.sleep(3)"

goto loop
