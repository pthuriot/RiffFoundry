@echo off
REM RiffFoundry Installation Script
REM Creates virtual environment and installs dependencies

pushd "%~dp0"

echo.
echo ========================================
echo RiffFoundry Installation
echo ========================================
echo.

REM Check Python version
python --version 2>nul
if errorlevel 1 (
    echo ERROR: Python not found in PATH
    echo Please install Python 3.12+ from https://python.org
    pause
    popd
    exit /b 1
)

REM Create virtual environment if it doesn't exist
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment
        pause
        popd
        exit /b 1
    )
)

REM Activate and install
echo Activating virtual environment...
call venv\Scripts\activate.bat

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing RiffFoundry...
pip install -e .

if errorlevel 1 (
    echo.
    echo ERROR: Installation failed
    pause
    popd
    exit /b 1
)

echo.
echo ========================================
echo Installation complete!
echo ========================================
echo.
echo To start the GUI, run: START_GUI.bat
echo To use the CLI, run: venv\Scripts\activate.bat ^& rifffoundry --help
echo.
pause

popd
