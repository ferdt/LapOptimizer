#!/bin/bash

echo "==================================================="
echo "🏎️  Lap Optimizer Startup Script"
echo "==================================================="

# Check for Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 was not found in your PATH."
    echo "Please install Python 3.8+."
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d ".venv" ]; then
    echo "[INFO] Virtual environment (.venv) not found. Creating it now..."
    python3 -m venv .venv
    if [ $? -ne 0 ]; then
        echo "[ERROR] Failed to create virtual environment."
        exit 1
    fi
    echo "[SUCCESS] Virtual environment created."
    
    echo "[INFO] Activating virtual environment and installing dependencies..."
    source .venv/bin/activate
    
    python3 -m pip install --upgrade pip
    pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "[ERROR] Failed to install dependencies."
        exit 1
    fi
    echo "[SUCCESS] Dependencies installed."
else
    echo "[INFO] Activating existing virtual environment..."
    source .venv/bin/activate
fi

echo "[INFO] Starting Lap Optimizer application..."
streamlit run app.py
