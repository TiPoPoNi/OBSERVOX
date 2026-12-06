#!/usr/bin/env bash
# ==============================================================================
# OBSERVOX Local Startup Script (Linux / macOS)
# ==============================================================================

set -eo pipefail

echo "=========================================================="
echo "   OBSERVOX — Classroom Intelligence Platform"
echo "   Local-First, Privacy-Preserving Multimodal Agent"
echo "=========================================================="

# Check Python version
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed or not in PATH."
    exit 1
fi

# Detect virtual environment
if [ -d ".venv" ]; then
    echo "Activating virtual environment (.venv)..."
    source .venv/bin/activate
elif [ -d "venv" ]; then
    echo "Activating virtual environment (venv)..."
    source venv/bin/activate
fi

# Set PYTHONPATH
export PYTHONPATH="src:${PYTHONPATH}"

# Create required operational directories
mkdir -p data logs exports models

# Launch Streamlit interface
echo "Launching Streamlit observation dashboard at http://localhost:8501..."
streamlit run app.py

