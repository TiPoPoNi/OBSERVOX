# ==============================================================================
# OBSERVOX Local Startup Script (Windows PowerShell)
# ==============================================================================

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "   OBSERVOX - Classroom Intelligence Platform" -ForegroundColor Cyan
Write-Host "   Local-First, Privacy-Preserving Multimodal Agent" -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

if (Test-Path ".venv\Scripts\Activate.ps1") {
    Write-Host "Activating .venv virtual environment..." -ForegroundColor Green
    & .\.venv\Scripts\Activate.ps1
} elseif (Test-Path "venv\Scripts\Activate.ps1") {
    Write-Host "Activating venv virtual environment..." -ForegroundColor Green
    & .\venv\Scripts\Activate.ps1
}

$env:PYTHONPATH = "src;$env:PYTHONPATH"

# Ensure directories exist
@("data", "logs", "exports", "models") | ForEach-Object {
    if (-not (Test-Path $_)) { New-Item -ItemType Directory -Path $_ | Out-Null }
}

Write-Host "Launching Streamlit observation dashboard at http://localhost:8501..." -ForegroundColor Yellow
streamlit run app.py

