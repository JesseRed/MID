@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

set "LOGFILE=%~dp0build_log.txt"
echo. > "!LOGFILE!"

call :log "========================================"
call :log "MID Task - Building Portable Executable"
call :log "========================================"
call :log "Time: %DATE% %TIME%"
call :log "Working dir: %CD%"
call :log ""

call :main
goto :always_end

REM ==================== MAIN LOGIC ====================
:main

call :log "--- Detecting Node.js ---"
set "SCRIPT_DIR=%~dp0"
if "!SCRIPT_DIR:~-1!"=="\" set "SCRIPT_DIR=!SCRIPT_DIR:~0,-1!"
set "NPM_CMD=npm"
set "NPM_FOUND=0"

REM 1. Nested layout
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

REM 2. Direct layout
if exist "!SCRIPT_DIR!\nodejs-portable\node_modules\npm\bin\npm-cli.js" (
    set "NPM_CMD=!SCRIPT_DIR!\nodejs-portable\npm.cmd"
    set "NODEJS_DIR=!SCRIPT_DIR!\nodejs-portable"
    set "NPM_FOUND=1"
    call :log "Found bundled Node.js (direct): !NODEJS_DIR!"
    set "PATH=!NODEJS_DIR!;!PATH!"
    goto :node_detected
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

call :log "ERROR: No working Node.js found. Run INSTALL.bat first."
exit /b 1

:node_detected
call :log ""

REM --- Verify npm ---
call "!NPM_CMD!" --version >> "!LOGFILE!" 2>&1
if not "!ERRORLEVEL!"=="0" (
    call :log "ERROR: npm failed to run."
    exit /b 1
)
for /f %%V in ('"!NPM_CMD!" --version 2^>nul') do call :log "npm version: %%V"

REM --- Ensure dependencies are installed ---
if not exist "node_modules" (
    call :log ""
    call :log "node_modules not found - running npm install first..."
    echo.
    echo Installing dependencies first...
    echo.
    call "!NPM_CMD!" install 2>&1
    if not "!ERRORLEVEL!"=="0" (
        call :log "ERROR: npm install failed."
        exit /b 1
    )
    if not exist "node_modules" (
        call :log "ERROR: node_modules still missing after install."
        exit /b 1
    )
    call :log "npm install OK."
)

REM --- Build ---
call :log ""
call :log "--- Building portable executable ---"
call :log "(this can take several minutes)"
echo.
echo Building... (output below + in build_log.txt)
echo.

call "!NPM_CMD!" run build-portable 2>&1
set "BUILD_ERR=!ERRORLEVEL!"

call :log ""
if "!BUILD_ERR!"=="0" (
    call :log "Build exit code: 0 (success)"
    if exist "dist" (
        call :log "Output files in dist\:"
        for %%F in ("dist\*.exe") do call :log "  %%F"
    )
    call :log ""
    call :log "========================================"
    call :log "Build SUCCESSFUL"
    call :log "========================================"
    call :log "Copy dist\MID Task*.exe to any Windows PC - no installation needed."
) else (
    call :log "Build exit code: !BUILD_ERR! (ERROR)"
    call :log "See output above for details."
    exit /b 1
)
exit /b 0

REM ==================== HELPERS ====================
:log
echo %~1
echo %~1 >> "!LOGFILE!"
exit /b 0

REM ==================== ALWAYS END ====================
:always_end
echo.
if exist "!LOGFILE!" (
    echo === Log saved to: %~dp0build_log.txt ===
)
echo.
echo This window will stay open. Press Ctrl+C or close it when finished.
cmd /k
