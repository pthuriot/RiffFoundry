@echo off
REM RiffFoundry GUI Launcher
REM Uses venv Python directly to avoid activation issues

REM Store current directory and switch to script location
pushd "%~dp0"

REM Use venv Python directly (not activate.bat - avoids path issues)
if exist "venv\Scripts\python.exe" (
    echo Starting RiffFoundry GUI...
    venv\Scripts\python.exe -m rifffoundry.app
) else (
    echo ERROR: Virtual environment not found
    echo Please run: python -m venv venv
    echo Then: venv\Scripts\pip.exe install -e .
    pause
    popd
    exit /b 1
)

REM Check for errors
if errorlevel 1 (
    echo.
    echo ERROR: Failed to start RiffFoundry GUI
    echo.
    pause
)

REM Return to original directory
popd
