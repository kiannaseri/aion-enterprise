$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$envPath = Join-Path $root ".env"

if (Test-Path $envPath) {
    throw ".env already exists. Refusing to overwrite secrets. Edit it manually if you need changes."
}
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    throw "Python Launcher (py) is required to generate random Bridge tokens."
}

$githubSecure = Read-Host "Paste the fine-grained GitHub token (input is hidden)" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($githubSecure)
try { $githubToken = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
if ([string]::IsNullOrWhiteSpace($githubToken)) { throw "GitHub token cannot be empty." }

$author = Read-Host "GitHub username that owns this token [kiannaseri]"
if ([string]::IsNullOrWhiteSpace($author)) { $author = "kiannaseri" }

$claudeToken = & py -3.11 -c "import secrets; print(secrets.token_urlsafe(48))"
$chatgptToken = & py -3.11 -c "import secrets; print(secrets.token_urlsafe(48))"
$userToken = & py -3.11 -c "import secrets; print(secrets.token_urlsafe(48))"
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($claudeToken) -or
    [string]::IsNullOrWhiteSpace($chatgptToken) -or [string]::IsNullOrWhiteSpace($userToken)) {
    throw "Could not generate Bridge tokens. Check Python 3.11."
}

$envText = @"
GITHUB_TOKEN=$githubToken
AION_GITHUB_REPOSITORY=kiannaseri/aion-enterprise
AION_BRIDGE_CLAUDE_TOKEN=$claudeToken
AION_BRIDGE_CHATGPT_TOKEN=$chatgptToken
AION_BRIDGE_USER_TOKEN=$userToken
AION_BRIDGE_ALLOWED_HOSTS=localhost,127.0.0.1
AION_BRIDGE_ALLOWED_COMMENT_AUTHORS=$author
AION_BRIDGE_HOST=127.0.0.1
AION_BRIDGE_PORT=8000
AION_MCP_RATE_LIMIT_PER_MINUTE=120
"@
Set-Content -Path $envPath -Value $envText -Encoding ASCII
$githubToken = $null
Write-Host "Created .env. It is gitignored. Never paste its contents into chat or commit it."
Write-Host "Claude connector token:"
Write-Host $claudeToken
Write-Host "ChatGPT token (for a future MCP connection):"
Write-Host $chatgptToken
Write-Host "Owner token:"
Write-Host $userToken
$claudeToken = $null
$chatgptToken = $null
$userToken = $null
Write-Host "Next: run .\scripts\run_bridge.ps1"
