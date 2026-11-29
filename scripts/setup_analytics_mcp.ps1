$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python Launcher (py) is required."
}
$envPath = Join-Path $root ".env"
if (-not (Test-Path $envPath)) {
    New-Item -Path $envPath -ItemType File | Out-Null
}
if (Select-String -Path $envPath -Pattern '^AION_MCP_TOKEN=' -Quiet) {
    throw "AION_MCP_TOKEN already exists in .env. Refusing to overwrite it."
}

$token = & py -3.11 -c "import secrets; print(secrets.token_urlsafe(48))"
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($token)) {
    throw "Could not generate an MCP token. Check Python 3.11."
}
Add-Content -Path $envPath -Value "AION_MCP_TOKEN=$token"
Write-Host "Created a dedicated MCP token in the gitignored .env file."
Write-Host "Copy this token into Claude's Authorization header as: Bearer <token>"
Write-Host $token
Write-Host "Do not paste the token into chat or commit it."
