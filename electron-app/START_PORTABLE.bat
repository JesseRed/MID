@echo off
setlocal enabledelayedexpansion

REM Always run from the script's directory
cd /d "%~dp0"

echo ========================================
echo MID Task - Starting Application (Portable)
echo ========================================
echo.

REM Check if portable executable exists
if exist "dist\MID Task*.exe" (
    echo Found portable executable!
    echo Starting application...
    echo.
    
    REM Find the most recent exe file
    for /f "delims=" %%i in ('dir /b /o-d "dist\MID Task*.exe" 2^>nul') do (
        start "" "dist\%%i"
        echo Application started!
        echo.
        pause
        exit /b 0
    )
)

REM If no portable exe, try to use npm
set "NPM_CMD=npm"
set NPM_FOUND=0
set "SCRIPT_DIR=%~dp0"
if "!SCRIPT_DIR:~-1!"=="\" set "SCRIPT_DIR=!SCRIPT_DIR:~0,-1!"

REM Check for NESTED structure (nodejs-portable\node-v20.11.0-win-x64\)
for /d %%D in ("%SCRIPT_DIR%\nodejs-portable\node-v*") do (
    if exist "%%D\npm.cmd" if exist "%%D\node_modules\npm\bin\npm-cli.js" (
        set "NPM_CMD=%%D\npm.cmd"
        set "NODEJS_DIR=%%D"
        set NPM_FOUND=1
        set "PATH=!NODEJS_DIR!;%PATH%"
        goto :portable_npm_found
    )
)

REM Check for DIRECT structure
if exist "%SCRIPT_DIR%\nodejs-portable\node_modules\npm\bin\npm-cli.js" (
    set "NPM_CMD=%SCRIPT_DIR%\nodejs-portable\npm.cmd"
    set "NODEJS_DIR=%SCRIPT_DIR%\nodejs-portable"
    set NPM_FOUND=1
    set "PATH=!NODEJS_DIR!;%PATH%"
    goto :portable_npm_found
)

REM Try system PATH
where npm >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set NPM_FOUND=1
    goto :portable_npm_found
)

REM Check user and parent folders
for /d %%D in ("%USERPROFILE%\nodejs-portable\node-v*") do (
    if exist "%%D\node_modules\npm\bin\npm-cli.js" (
        set "NPM_CMD=%%D\npm.cmd"
        set "NODEJS_DIR=%%D"
        set NPM_FOUND=1
        set "PATH=!NODEJS_DIR!;%PATH%"
        goto :portable_npm_found
    )
)
for /d %%D in ("%SCRIPT_DIR%\..\nodejs-portable\node-v*") do (
    if exist "%%D\node_modules\npm\bin\npm-cli.js" (
        set "NPM_CMD=%%D\npm.cmd"
        set "NODEJS_DIR=%%D"
        set NPM_FOUND=1
        set "PATH=!NODEJS_DIR!;%PATH%"
        goto :portable_npm_found
    )
)

:portable_npm_found
if "!NPM_FOUND!"=="1" (
    echo Using BUNDLED portable Node.js
) else (
    echo ERROR: No portable executable found and npm is not available.
    echo.
    echo Please either:
    echo 1. Build a portable executable using BUILD_PORTABLE.bat
    echo 2. Run INSTALL.bat to install Node.js and dependencies, then use START.bat
    echo.
    pause
    exit /b 1
)

REM Check if node_modules exists (must be in script directory after cd above)
if not exist "node_modules" (
    echo WARNING: Dependencies not found in %CD%
    echo.
    echo Please run INSTALL.bat first to install required packages.
    echo Make sure you run INSTALL.bat from the electron-app folder.
    echo.
    pause
    exit /b 1
)

echo Starting Electron application...
echo.

call !NPM_CMD! start

pause

