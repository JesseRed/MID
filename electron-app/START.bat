@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

set "LOGFILE=%~dp0start_log.txt"
echo. > "!LOGFILE!"

call :log "========================================"
call :log "MID Task - Starting Application"
call :log "========================================"
call :log "Time: %DATE% %TIME%"
call :log "Working dir: %CD%"
call :log ""

call :main
goto :always_end

:main
call :log "--- Detecting Node.js ---"
set "SCRIPT_DIR=%~dp0"
if "!SCRIPT_DIR:~-1!"=="\" set "SCRIPT_DIR=!SCRIPT_DIR:~0,-1!"
set "NPM_CMD=npm"
set "NPM_FOUND=0"

for /d %%D in ("!SCRIPT_DIR!\nodejs-portable\node-v*") do (
    if exist "%%D\npm.cmd" (
        if exist "%%D\node_modules\npm\bin\npm-cli.js" (
            set "NPM_CMD=%%D\npm.cmd"
            set "NODEJS_DIR=%%D"
            set "NPM_FOUND=1"
        )
    )
)
if "!NPM_FOUND!"=="1" (
    call :log "Found bundled Node.js (nested): !NODEJS_DIR!"
    set "PATH=!NODEJS_DIR!;!PATH!"
    goto :node_detected
)

if exist "!SCRIPT_DIR!\nodejs-portable\node_modules\npm\bin\npm-cli.js" (
    set "NPM_CMD=!SCRIPT_DIR!\nodejs-portable\npm.cmd"
    set "NODEJS_DIR=!SCRIPT_DIR!\nodejs-portable"
    set "NPM_FOUND=1"
    call :log "Found bundled Node.js (direct): !NODEJS_DIR!"
    set "PATH=!NODEJS_DIR!;!PATH!"
    goto :node_detected
)

where npm >nul 2>&1
if "!ERRORLEVEL!"=="0" (
    set "NPM_FOUND=1"
    for /f "delims=" %%N in ('where npm 2^>nul') do (
        set "NPM_CMD=%%N"
        goto :got_sys_npm
    )
    :got_sys_npm
    call :log "Found system npm: !NPM_CMD!"
    goto :node_detected
)

call :log "ERROR: No Node.js found. Run INSTALL.bat first."
exit /b 1

:node_detected
call :log ""

if not exist "node_modules" (
    call :log "ERROR: node_modules not found in %CD%"
    call :log "Run INSTALL.bat first."
    exit /b 1
)

call :log "node_modules: OK"
call :log "Starting Electron..."
call :log ""
echo.
echo Starting application...
echo.

call "!NPM_CMD!" start
call :log "Electron exited with code: !ERRORLEVEL!"
exit /b 0

:log
echo %~1
echo %~1 >> "!LOGFILE!"
exit /b 0

:always_end
echo.
echo === Log saved to: %~dp0start_log.txt ===
echo.
echo This window will stay open. Press Ctrl+C or close it when finished.
cmd /k
