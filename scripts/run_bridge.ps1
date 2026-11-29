$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$envFile = Join-Path $root ".env"
if (-not (Test-Path $envFile)) {
    Copy-Item (Join-Path $root ".env.example") $envFile
    Write-Host "Created .env from .env.example. Fill GITHUB_TOKEN and the actor-specific AION_BRIDGE_*_TOKEN values, then run this script again."
    exit 1
}

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    py -3.11 -m venv (Join-Path $root ".venv")
}
if (-not (Test-Path $python)) {
    throw "Python 3.11 was not found. Install Python 3.11 and enable the py launcher."
}

& $python -m pip install --upgrade pip
& $python -m pip install -r (Join-Path $root "requirements.txt")

Write-Host "Starting local AION Bridge on http://127.0.0.1:8000/mcp"
Write-Host "Claude Web cannot reach localhost. Use this only for local MCP Inspector testing."
& $python -m bridge.server
