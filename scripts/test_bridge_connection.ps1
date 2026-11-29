[CmdletBinding()]
param([string]$Endpoint = "http://127.0.0.1:8000/mcp")

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$envFile = Join-Path $root ".env"

if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$') {
            $name = $Matches[1]
            $value = $Matches[2].Trim()
            if ($value.Length -ge 2 -and
                (($value.StartsWith('"') -and $value.EndsWith('"')) -or
                 ($value.StartsWith("'") -and $value.EndsWith("'")))) {
                $value = $value.Substring(1, $value.Length - 2)
            }
            if (-not [Environment]::GetEnvironmentVariable($name, "Process")) {
                [Environment]::SetEnvironmentVariable($name, $value, "Process")
            }
        }
    }
}

$uri = $null
if (-not [Uri]::TryCreate($Endpoint, [UriKind]::Absolute, [ref]$uri)) {
    throw "Endpoint must be an absolute URL."
}
if ($uri.AbsolutePath.TrimEnd("/") -ne "/mcp") {
    throw "Endpoint path must end in /mcp."
}
$isLoopback = $uri.Host -in @("localhost", "127.0.0.1", "::1")
if (-not $isLoopback -and $uri.Scheme -ne "https") {
    throw "Non-local endpoints must use HTTPS."
}

$allowedHosts = @(
    ([Environment]::GetEnvironmentVariable("AION_BRIDGE_ALLOWED_HOSTS", "Process") -split ",") |
    ForEach-Object { $_.Trim().ToLowerInvariant() } |
    Where-Object { $_ }
)
if ($uri.Host.ToLowerInvariant() -notin $allowedHosts) {
    throw "Endpoint hostname is not present in AION_BRIDGE_ALLOWED_HOSTS. Add the exact hostname to .env and restart AION."
}

$token = [Environment]::GetEnvironmentVariable("AION_BRIDGE_CLAUDE_TOKEN", "Process")
if ([string]::IsNullOrWhiteSpace($token) -or $token.Length -lt 32) {
    throw "AION_BRIDGE_CLAUDE_TOKEN is missing or shorter than 32 characters. Configure it in the gitignored .env file."
}

Add-Type -AssemblyName System.Net.Http
$client = [System.Net.Http.HttpClient]::new()
$client.Timeout = [TimeSpan]::FromSeconds(15)

function Invoke-McpPost {
    param(
        [System.Net.Http.HttpClient]$HttpClient,
        [string]$Url,
        [string]$JsonBody,
        [string]$BearerToken,
        [string]$ProtocolVersion
    )
    $request = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::Post, $Url)
    $request.Headers.Accept.ParseAdd("application/json")
    $request.Headers.Accept.ParseAdd("text/event-stream")
    if ($BearerToken) {
        $request.Headers.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new("Bearer", $BearerToken)
    }
    if ($ProtocolVersion) {
        $request.Headers.Add("MCP-Protocol-Version", $ProtocolVersion)
    }
    $request.Content = [System.Net.Http.StringContent]::new($JsonBody, [Text.Encoding]::UTF8, "application/json")
    try {
        $response = $HttpClient.SendAsync($request).GetAwaiter().GetResult()
        $body = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        return [PSCustomObject]@{ StatusCode = [int]$response.StatusCode; Body = $body }
    }
    finally { $request.Dispose() }
}

try {
    Write-Host "AION MCP connection smoke test"
    Write-Host "Endpoint: $($uri.Scheme)://$($uri.Authority)$($uri.AbsolutePath)"
    Write-Host "1/4 Checking unauthenticated access..."
    $unauthorized = Invoke-McpPost -HttpClient $client -Url $Endpoint -JsonBody '{"jsonrpc":"2.0","id":0,"method":"tools/list","params":{}}' -BearerToken $null -ProtocolVersion $null
    if ($unauthorized.StatusCode -ne 401) {
        throw "Expected HTTP 401 without a bearer token; received HTTP $($unauthorized.StatusCode)."
    }
    Write-Host "PASS: unauthenticated request rejected (401)."

    Write-Host "2/4 Initializing authenticated MCP session..."
    $initialize = @{
        jsonrpc = "2.0"
        id = 1
        method = "initialize"
        params = @{
            protocolVersion = "2025-03-26"
            capabilities = @{}
            clientInfo = @{ name = "aion-connection-smoke-test"; version = "1.0.0" }
        }
    } | ConvertTo-Json -Depth 8 -Compress
    $initResponse = Invoke-McpPost -HttpClient $client -Url $Endpoint -JsonBody $initialize -BearerToken $token -ProtocolVersion $null
    if ($initResponse.StatusCode -ne 200) {
        throw "MCP initialize failed with HTTP $($initResponse.StatusCode). Check server logs and transport compatibility."
    }
    $initJson = $initResponse.Body | ConvertFrom-Json
    if ($initJson.error -or -not $initJson.result.protocolVersion) {
        throw "MCP initialize response was not a valid JSON-RPC initialize result."
    }
    $protocolVersion = [string]$initJson.result.protocolVersion
    Write-Host "PASS: MCP initialized using protocol $protocolVersion."

    Write-Host "3/4 Sending initialized notification..."
    $notification = '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    $notifyResponse = Invoke-McpPost -HttpClient $client -Url $Endpoint -JsonBody $notification -BearerToken $token -ProtocolVersion $protocolVersion
    if ($notifyResponse.StatusCode -notin @(200, 202, 204)) {
        throw "MCP initialized notification failed with HTTP $($notifyResponse.StatusCode)."
    }
    Write-Host "PASS: initialized notification accepted."

    Write-Host "4/4 Reading the MCP tool catalog..."
    $toolsRequest = '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
    $toolsResponse = Invoke-McpPost -HttpClient $client -Url $Endpoint -JsonBody $toolsRequest -BearerToken $token -ProtocolVersion $protocolVersion
    if ($toolsResponse.StatusCode -ne 200) {
        throw "MCP tools/list failed with HTTP $($toolsResponse.StatusCode)."
    }
    $toolsJson = $toolsResponse.Body | ConvertFrom-Json
    if ($toolsJson.error -or -not $toolsJson.result.tools) {
        throw "MCP tools/list did not return a valid tools array."
    }
    $toolNames = @($toolsJson.result.tools | ForEach-Object { $_.name })
    $required = @("list_tasks", "get_task", "submit_result", "submit_review", "update_status")
    $missing = @($required | Where-Object { $_ -notin $toolNames })
    if ($missing.Count -gt 0) {
        throw "MCP connected, but required collaboration tools are missing: $($missing -join ', ')."
    }
    Write-Host "PASS: found $($toolNames.Count) tools, including all required collaboration tools."
    Write-Host ""
    Write-Host "RESULT: PASS. Authentication, MCP initialization, and tool discovery succeeded."
    Write-Host "No task or comment was created."
}
catch {
    Write-Error $_.Exception.Message
    Write-Host "RESULT: FAIL. No task or comment was created."
    exit 1
}
finally {
    $token = $null
    if ($client) { $client.Dispose() }
}
