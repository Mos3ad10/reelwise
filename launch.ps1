param(
 [ValidateSet('Start','Stop')][string]$Action='Start',
 [ValidateRange(1024,65535)][int]$Port=8000,
 [ValidateSet('Compact','Frozen')][string]$Mode,
 [switch]$NoBrowser
)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
New-Item -ItemType Directory -Force logs | Out-Null
$statePath=Join-Path $PSScriptRoot "logs/launcher-$Port.json"
$url="http://localhost:$Port"
function Write-LaunchStatus([string]$Text){
 Write-Host $Text
 Add-Content -LiteralPath (Join-Path $PSScriptRoot 'logs/launcher.log') -Value "$(Get-Date -Format s) $Text"
}
function Get-ReelwiseHealth {
 try {return Invoke-RestMethod "http://127.0.0.1:$Port/api/health" -TimeoutSec 10} catch {return $null}
}
try {
 if($Action -eq 'Stop'){
  if(!(Test-Path -LiteralPath $statePath)){Write-LaunchStatus "No launcher-owned backend recorded on port $Port.";exit 0}
  $state=Get-Content -LiteralPath $statePath -Raw |ConvertFrom-Json
  $process=Get-Process -Id $state.pid -ErrorAction SilentlyContinue
  $recordedStart=if($state.started -is [datetime]){$state.started.ToUniversalTime().ToString('o')}else{[string]$state.started}
  if($process -and $process.StartTime.ToUniversalTime().ToString('o') -eq $recordedStart){
   $children=Get-CimInstance Win32_Process -Filter "ParentProcessId=$($state.pid)" | Where-Object {$_.CommandLine -like "*$PSScriptRoot*server.py*"}
   foreach($child in $children){Stop-Process -Id $child.ProcessId -ErrorAction SilentlyContinue}
   Stop-Process -Id $state.pid -ErrorAction SilentlyContinue
   Write-LaunchStatus "Stopped Reelwise on port $Port. Ollama stays available."
  } else {Write-LaunchStatus 'Recorded backend has already stopped.'}
  Remove-Item -LiteralPath $statePath
  exit 0
 }
 $ollama=(Get-Command ollama.exe -ErrorAction SilentlyContinue).Source
 if(!$ollama){throw 'Ollama is missing. Install Ollama and register qwen3:8b first.'}
 Write-LaunchStatus 'Checking Ollama...'
 $tags=$null
 try{$tags=Invoke-RestMethod 'http://localhost:11434/api/tags' -TimeoutSec 3}catch{}
 if(!$tags){
  Write-LaunchStatus 'Starting Ollama in the background...'
  Start-Process -FilePath $ollama -ArgumentList 'serve' -WindowStyle Hidden -RedirectStandardOutput 'logs/ollama-launch.log' -RedirectStandardError 'logs/ollama-launch-errors.log' |Out-Null
  for($attempt=0;$attempt -lt 45;$attempt++){
   Start-Sleep -Seconds 1
   try{$tags=Invoke-RestMethod 'http://localhost:11434/api/tags' -TimeoutSec 2;break}catch{}
  }
 }
 if(!$tags){throw 'Ollama did not become ready. See logs/ollama-launch-errors.log.'}
 if(!($tags.models |Where-Object {$_.name -eq 'qwen3:8b'})){throw 'qwen3:8b is not registered. Import the existing weights using import-local.ps1. No download was started.'}
 Write-LaunchStatus 'Ollama ready; qwen3:8b is available.'
 $health=Get-ReelwiseHealth
 if($health){
  if($health.service -ne 'reelwise'){throw "Port $Port is occupied by another service."}
  if($Mode -and $health.mode -ne $Mode.ToLower()){throw "Existing server mode is $($health.mode). Stop it before selecting $Mode."}
  Write-LaunchStatus "Reusing ready Reelwise server ($($health.mode))."
 } else {
  $python=Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
  if(!(Test-Path -LiteralPath $python)){$python=Join-Path $env:LOCALAPPDATA 'reco-gpu/Scripts/python.exe'}
  if(!(Test-Path -LiteralPath $python)){throw 'Python environment missing. Follow README.md setup.'}
  foreach($required in @('data/movies.faiss','reports/index.json','web/dist/index.html')){
   if(!(Test-Path -LiteralPath $required)){throw "Missing $required. Follow README.md build steps."}
  }
  $arguments='-X utf8 "'+(Join-Path $PSScriptRoot 'server.py')+'" --port '+$Port
  if($Mode){$arguments+=' --mode '+$Mode}
  Write-LaunchStatus "Starting FastAPI on $url..."
  $backend=Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -RedirectStandardOutput "logs/backend-$Port.log" -RedirectStandardError "logs/backend-$Port-errors.log" -PassThru
  @{pid=$backend.Id;started=$backend.StartTime.ToUniversalTime().ToString('o');port=$Port;project=$PSScriptRoot} |ConvertTo-Json |Set-Content -LiteralPath $statePath
  for($attempt=0;$attempt -lt 180;$attempt++){
   Start-Sleep -Seconds 1
   $health=Get-ReelwiseHealth
   if($health -and $health.service -eq 'reelwise'){break}
   if($backend.HasExited){throw "Backend exited. See logs/backend-$Port-errors.log."}
  }
  if(!$health -or $health.service -ne 'reelwise'){throw "Backend did not become ready. See logs/backend-$Port-errors.log."}
  # Venv launchers can hand the server to a child Python process.
  $listener=Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
  if($listener){
   $owner=Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
   if($owner.CommandLine -like "*$(Join-Path $PSScriptRoot 'server.py')*"){
    $backend=Get-Process -Id $listener.OwningProcess
    @{pid=$backend.Id;started=$backend.StartTime.ToUniversalTime().ToString('o');port=$Port;project=$PSScriptRoot} |ConvertTo-Json |Set-Content -LiteralPath $statePath
   }
  }
 }
 if(!$health.qwen){throw 'Backend is reachable, but its configured Qwen model is unavailable.'}
 Write-LaunchStatus "Ready at $url ($($health.mode), $($health.rows) movies)."
 if(!$NoBrowser){Start-Process $url;Write-LaunchStatus 'Opened the default browser.'}
 Write-LaunchStatus "Use Stop_Movie_Recommender.bat -Port $Port to stop the backend."
 exit 0
} catch {
 Write-LaunchStatus "ERROR: $($_.Exception.Message)"
 exit 1
}
