$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$envPath = Join-Path $root ".env"

if (Test-Path $envPath) {
    throw ".env already exists. Refusing to overwrite secrets. Edit it manually if you need changes."
}

if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python Launcher (py) is required to generate a random Bridge token."
}

$githubSecure = Read-Host "Paste the fine-grained GitHub token (input is hidden)" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($githubSecure)
try { $githubToken = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
if ([string]::IsNullOrWhiteSpace($githubToken)) { throw "GitHub token cannot be empty." }

$author = Read-Host "GitHub username that owns this token [kiannaseri]"
if ([string]::IsNullOrWhiteSpace($author)) { $author = "kiannaseri" }
$bridgeToken = & py -3.11 -c "import secrets; print(secrets.token_urlsafe(48))"
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($bridgeToken)) { throw "Could not generate the Bridge token. Check Python 3.11." }

$envText = @"
GITHUB_TOKEN=$githubToken
AION_GITHUB_REPOSITORY=kiannaseri/aion-enterprise
AION_BRIDGE_TOKEN=$bridgeToken
AION_BRIDGE_ALLOWED_HOSTS=localhost,127.0.0.1
AION_BRIDGE_ALLOWED_COMMENT_AUTHORS=$author
AION_BRIDGE_HOST=127.0.0.1
AION_BRIDGE_PORT=8000
"@
Set-Content -Path $envPath -Value $envText -Encoding ASCII
$githubToken = $null
Write-Host "Created .env. It is gitignored. Do not paste its contents into chat or commit it."
Write-Host "Bridge token for Claude Request header (copy it now; it is also stored in .env):"
Write-Host $bridgeToken
$bridgeToken = $null
Write-Host "Next: run .\scripts\run_bridge.ps1"
