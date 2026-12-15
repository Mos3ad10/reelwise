$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = if (Test-Path '.venv/Scripts/python.exe') { '.venv/Scripts/python.exe' } else { "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" }
if (!(Test-Path $python)) { throw 'Install the Python dependencies following README.md first.' }
if (!(Test-Path 'data/movies.faiss') -or !(Test-Path 'web/dist/index.html')) { throw 'Build the indexes and UI following README.md first.' }
& $python -X utf8 -m uvicorn app:app --host 127.0.0.1 --port 8000
exit $LASTEXITCODE

