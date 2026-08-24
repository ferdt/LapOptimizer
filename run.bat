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

:: Create virtual environment if it doesn't exist
if not exist .venv (
    echo [INFO] Virtual environment .venv not found. Creating it now...
    python -m venv .venv
    if !ERRORLEVEL! neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo [SUCCESS] Virtual environment created.
)

echo [INFO] Activating virtual environment...
call .venv\Scripts\activate.bat

:: Check if dependencies are installed
python -c "import streamlit, plotly, pandas, numpy, matplotlib" >nul 2>&1
if !ERRORLEVEL! neq 0 (
    echo [INFO] Dependencies missing or incomplete. Installing now...
    python -m pip install --upgrade pip
    pip install -r requirements.txt
    if !ERRORLEVEL! neq 0 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
    echo [SUCCESS] Dependencies installed.
)

echo [INFO] Starting Lap Optimizer application...
python -m streamlit run app.py

if %ERRORLEVEL% neq 0 (
    echo [WARNING] Streamlit exited with an error code.
    pause
)

endlocal

