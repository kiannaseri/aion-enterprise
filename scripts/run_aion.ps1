$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    Write-Host "Creating Python 3.11 virtual environment..."
    py -3.11 -m venv (Join-Path $root ".venv")
}
if (-not (Test-Path $python)) {
    throw "Python 3.11 was not found. Install Python 3.11 and enable the py launcher."
}

Write-Host "Installing project dependencies..."
& $python -m pip install --upgrade pip
& $python -m pip install -r (Join-Path $root "requirements.txt")

Write-Host "Starting AION at http://127.0.0.1:8000"
& $python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
