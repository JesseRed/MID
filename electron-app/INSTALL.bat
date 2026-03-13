@echo off
setlocal enabledelayedexpansion

REM Always work from the folder containing this script
cd /d "%~dp0"

set "LOGFILE=%~dp0install_log.txt"
echo. > "!LOGFILE!"

call :log "========================================"
call :log "MID Task - Electron App Installation"
call :log "========================================"
call :log "Time: %DATE% %TIME%"
call :log "Working dir: %CD%"
call :log ""

REM ------------------------------------------------------------------
REM Call the real work as a subroutine so this wrapper always reaches
REM the end (cmd /k) regardless of errors - window stays open.
REM ------------------------------------------------------------------
call :main
goto :always_end

REM ==================== MAIN LOGIC ====================
:main

REM --- Detect Node.js ---
call :log "--- Detecting Node.js ---"

set "SCRIPT_DIR=%~dp0"
if "!SCRIPT_DIR:~-1!"=="\" set "SCRIPT_DIR=!SCRIPT_DIR:~0,-1!"
set "NPM_CMD=npm"
set "NPM_FOUND=0"

REM 1. Nested layout: nodejs-portable\node-v*\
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

REM 2. Direct layout: nodejs-portable\npm.cmd + node_modules
if exist "!SCRIPT_DIR!\nodejs-portable\npm.cmd" (
    if exist "!SCRIPT_DIR!\nodejs-portable\node_modules\npm\bin\npm-cli.js" (
        set "NPM_CMD=!SCRIPT_DIR!\nodejs-portable\npm.cmd"
        set "NODEJS_DIR=!SCRIPT_DIR!\nodejs-portable"
        set "NPM_FOUND=1"
        call :log "Found bundled Node.js (direct): !NODEJS_DIR!"
        set "PATH=!NODEJS_DIR!;!PATH!"
        goto :node_detected
    ) else (
        call :log "WARNING: nodejs-portable\npm.cmd found but node_modules is MISSING."
        call :log "  The Node.js zip was extracted incompletely."
        call :log "  Fix: open the zip, enter the node-v20* folder, copy everything"
        call :log "  into electron-app\nodejs-portable\ (needs node.exe + node_modules\)"
    )
)

REM 3. System PATH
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

call :log "ERROR: No working Node.js found."
call :log "  Option A: extract node-v20.11.0-win-x64.zip into electron-app\nodejs-portable\"
call :log "            (place node.exe + npm.cmd + node_modules\ directly inside nodejs-portable)"
call :log "  Option B: install Node.js from https://nodejs.org/"
exit /b 1

:node_detected
call :log ""

REM --- Verify npm runs ---
call :log "--- Verifying npm ---"
call "!NPM_CMD!" --version >> "!LOGFILE!" 2>&1
if "!ERRORLEVEL!"=="0" (
    for /f %%V in ('"!NPM_CMD!" --version 2^>nul') do call :log "npm version: %%V"
) else (
    call :log "ERROR: npm failed to execute. Node.js may still be incomplete."
    exit /b 1
)

REM --- npm install ---
call :log ""
call :log "--- Installing dependencies ---"
call :log "Target directory: %CD%"
call :log "(this can take several minutes on first run)"
echo.
echo Installing dependencies... (output below + in install_log.txt)
echo.

call "!NPM_CMD!" install 2>&1
set "INSTALL_ERR=!ERRORLEVEL!"

call :log ""
if "!INSTALL_ERR!"=="0" (
    call :log "npm install exit code: 0 (success)"
) else (
    call :log "npm install exit code: !INSTALL_ERR! (ERROR)"
    call :log "See output above for npm error details."
    exit /b 1
)

if not exist "node_modules" (
    call :log "ERROR: node_modules folder was NOT created - installation failed."
    exit /b 1
)

call :log "node_modules folder created: OK"
call :log ""
call :log "========================================"
call :log "Installation SUCCESSFUL"
call :log "========================================"
call :log "Next: run START.bat to launch the app"
call :log "      or BUILD_PORTABLE.bat to build an .exe"
exit /b 0

REM ==================== HELPERS ====================
:log
echo %~1
echo %~1 >> "!LOGFILE!"
exit /b 0

REM ==================== ALWAYS END ====================
:always_end
echo.
if "!ERRORLEVEL!"=="0" (
    echo === DONE - see install_log.txt for full log ===
) else (
    echo === FAILED - see install_log.txt for details ===
    echo Log file: %~dp0install_log.txt
)
echo.
echo This window will stay open. Press Ctrl+C or close it when finished.
cmd /k
