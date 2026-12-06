@echo off
REM ==============================================================================
REM OBSERVOX Local Startup Script (Windows Command Prompt)
REM ==============================================================================

echo ==========================================================
echo    OBSERVOX - Classroom Intelligence Platform
echo    Local-First, Privacy-Preserving Multimodal Agent
echo ==========================================================

IF EXIST .venv\Scripts\activate.bat (
    echo Activating .venv virtual environment...
    call .venv\Scripts\activate.bat
) ELSE IF EXIST venv\Scripts\activate.bat (
    echo Activating venv virtual environment...
    call venv\Scripts\activate.bat
)

set PYTHONPATH=src;%PYTHONPATH%

if not exist data mkdir data
if not exist logs mkdir logs
if not exist exports mkdir exports
if not exist models mkdir models

echo Launching Streamlit observation dashboard at http://localhost:8501...
streamlit run app.py

