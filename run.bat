@echo off
setlocal enabledelayedexpansion

echo ===================================================
echo 🏎️  Lap Optimizer Startup Script
echo ===================================================

:: Check for Python
where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python was not found in your PATH.
    echo Please install Python 3.8+ and ensure "Add Python to PATH" is checked during installation.
    echo Website: https://www.python.org/
    pause
    exit /b 1
)

:: Check if virtual environment exists and is functional
set "RECREATE_VENV=0"
if not exist .venv goto :VENV_CHECK_DONE

if exist .venv\Scripts (
    set "TEST_PYTHON=.venv\Scripts\python.exe"
) else if exist .venv\bin (
    set "TEST_PYTHON=.venv\bin\python.exe"
) else (
    set "RECREATE_VENV=1"
    goto :VENV_CHECK_DONE
)

"!TEST_PYTHON!" --version >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Virtual environment is broken or base Python is missing. Recreating it...
    set "RECREATE_VENV=1"
    goto :VENV_CHECK_DONE
)

findstr /I /C:"include-system-site-packages = true" .venv\pyvenv.cfg >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Virtual environment is missing system site packages. Recreating it...
    set "RECREATE_VENV=1"
    goto :VENV_CHECK_DONE
)

:VENV_CHECK_DONE
if "!RECREATE_VENV!"=="1" (
    echo [INFO] Removing broken virtual environment...
    rmdir /s /q .venv
)

:: Create virtual environment if it doesn't exist
if not exist .venv (
    echo [INFO] Virtual environment .venv not found. Creating it now with system site packages...
    python -m venv --system-site-packages .venv
    if !ERRORLEVEL! neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [SUCCESS] Virtual environment created.
)

echo [INFO] Activating virtual environment...
if exist .venv\Scripts (
    set "VENV_BIN=.venv\Scripts"
) else if exist .venv\bin (
    set "VENV_BIN=.venv\bin"
) else (
    echo [ERROR] Virtual environment structure not recognized: .venv\Scripts or .venv\bin not found.
    pause
    exit /b 1
)

set "PATH=!VENV_BIN!;%PATH%"
set "VIRTUAL_ENV=%~dp0.venv"

:: Check if dependencies are installed
"!VENV_BIN!\python" -c "import streamlit, plotly, pandas, numpy, matplotlib" >nul 2>&1
if !ERRORLEVEL! neq 0 (
    echo [INFO] Dependencies missing or incomplete. Installing now...
    "!VENV_BIN!\python" -m pip install --upgrade pip
    "!VENV_BIN!\pip" install -r requirements.txt
    if !ERRORLEVEL! neq 0 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
    echo [SUCCESS] Dependencies installed.
)

echo [INFO] Starting Lap Optimizer application...
"!VENV_BIN!\python" -m streamlit run app.py

if !ERRORLEVEL! neq 0 (
    echo [WARNING] Streamlit exited with an error code.
    pause
)

endlocal

