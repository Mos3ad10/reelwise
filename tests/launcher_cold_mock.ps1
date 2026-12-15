$script:tagCalls=0
$global:serveCalls=0
function Invoke-RestMethod {
 param([string]$Uri,[int]$TimeoutSec)
 if($Uri -like '*11434/api/tags'){
  if($env:REELWISE_MOCK_MISSING_MODEL -eq '1'){return [pscustomobject]@{models=@()}}
  $script:tagCalls++
  if($script:tagCalls -eq 1){throw 'Simulated stopped Ollama'}
  return [pscustomobject]@{models=@([pscustomobject]@{name='qwen3:8b'})}
 }
 return [pscustomobject]@{service='reelwise';mode='compact';qwen=$true;rows=100000}
}
function Start-Process {
 param($FilePath,$ArgumentList,$WindowStyle,$RedirectStandardOutput,$RedirectStandardError)
 if($ArgumentList -ne 'serve' -or $WindowStyle -ne 'Hidden'){throw 'Unexpected background start'}
 $global:serveCalls++
}
& (Join-Path (Split-Path $PSScriptRoot -Parent) 'launch.ps1') -Action Start -NoBrowser
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
if($global:serveCalls -ne 1){throw 'Ollama start branch was not exercised'}
Write-Output 'Cold Ollama start branch passed with isolated API/process mocks.'
