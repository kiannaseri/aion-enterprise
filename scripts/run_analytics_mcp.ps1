$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$envPath = Join-Path $root ".env"
if (-not (Test-Path $envPath) -or -not (Select-String -Path $envPath -Pattern '^AION_MCP_TOKEN=' -Quiet)) {
    throw "Run .\scripts\setup_analytics_mcp.ps1 first to create AION_MCP_TOKEN."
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

Write-Host "Starting AION Analytics MCP on http://127.0.0.1:8001/mcp"
Write-Host "This service exposes read-only synthetic analytics tools only."
& $python -m app.mcp_server
