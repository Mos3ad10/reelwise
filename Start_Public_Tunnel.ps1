$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$devtunnel = Get-Command devtunnel.exe -ErrorAction SilentlyContinue
if (!$devtunnel) {
    $devtunnel = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Microsoft.devtunnel*" -Recurse -Filter devtunnel.exe -ErrorAction SilentlyContinue | Select-Object -First 1
}
if (!$devtunnel) { throw 'Dev Tunnel CLI is missing. Install Microsoft.devtunnel first.' }
$devtunnelPath = if ($devtunnel -is [System.Management.Automation.CommandInfo]) { $devtunnel.Source } else { $devtunnel.FullName }
& $devtunnelPath show reelwise.eun1 *> $null
if ($LASTEXITCODE -ne 0) {
    & $devtunnelPath create reelwise --allow-anonymous --expiration 30d 2>&1 | Out-Null
}
$portList = (& $devtunnelPath port list reelwise.eun1 2>&1 | Out-String)
if ($portList -notmatch '\b8000\b') {
    & $devtunnelPath port create reelwise.eun1 -p 8000 --protocol http 2>&1 | Out-Null
}
& $devtunnelPath host reelwise.eun1 --allow-anonymous
