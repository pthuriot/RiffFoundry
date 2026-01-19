#!/bin/bash
# RiffFoundry GUI Launcher
# Works with relative paths - runs from any location

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check for Python
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "ERROR: Python not found"
        echo "Please install Python 3.12+ and ensure it's in your PATH"
        exit 1
    fi
    PYTHON_CMD="python"
else
    PYTHON_CMD="python3"
fi

# Check for virtual environment
if [ -d "venv" ] && [ -f "venv/bin/python" ]; then
    echo "Using virtual environment..."
    source venv/bin/activate
    python -m rifffoundry.app
elif [ -d "venv" ] && [ -f "venv/Scripts/python.exe" ]; then
    # Windows-style venv in WSL/Git Bash
    echo "Using virtual environment..."
    source venv/Scripts/activate
    python -m rifffoundry.app
else
    echo "Running with system Python..."
    $PYTHON_CMD -m rifffoundry.app
fi

# Check exit status
if [ $? -ne 0 ]; then
    echo ""
    echo "ERROR: Failed to start RiffFoundry GUI"
    echo "Check that all dependencies are installed:"
    echo "  pip install -e ."
    echo ""
    read -p "Press Enter to continue..."
fi
