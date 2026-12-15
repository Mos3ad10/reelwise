param([Parameter(Mandatory)][string]$Weights)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = if (Test-Path '.venv/Scripts/python.exe') { '.venv/Scripts/python.exe' } else { "$env:LOCALAPPDATA/reco-gpu/Scripts/python.exe" }
$quantize = Join-Path (Split-Path (Get-Command ollama.exe).Source) 'lib/ollama/llama-quantize.exe'
if (!(Test-Path $quantize)) {throw 'This script needs llama-quantize.exe in the Ollama Windows installation.'}
if ((Get-Content -LiteralPath (Join-Path $Weights 'config.json') -Raw|ConvertFrom-Json).architectures[0] -ne 'Qwen3ForCausalLM') {throw 'Select the Qwen3-8B model folder.'}
if (ollama list | Select-String '^qwen3:8b\s') {throw 'The model qwen3:8b already exists. No conversion required.'}
New-Item -ItemType Directory -Force data/convert | Out-Null
if ((Test-Path data/convert/base.gguf) -or (Test-Path data/convert/qwen.gguf)) {throw 'Previous conversion files exist. Inspect data/convert before starting again.'}
Invoke-WebRequest 'https://raw.githubusercontent.com/ggml-org/llama.cpp/b5600/convert_hf_to_gguf.py' -OutFile data/convert/convert.py
if ((Get-FileHash data/convert/convert.py).Hash -ne '0BCA6B7479BFA2171A3E4B8A7841561E56ED9A97337A32F86B33E0EB9085DAD2') {throw 'Unexpected converter checksum'}
$env:HF_HUB_OFFLINE='1'
& $python -X utf8 data/convert/convert.py $Weights --outtype f16 --outfile data/convert/base.gguf
if ($LASTEXITCODE) {throw 'GGUF conversion failed'}
& $quantize data/convert/base.gguf data/convert/qwen.gguf Q4_K_M 6
if ($LASTEXITCODE) {throw 'Quantization failed'}
ollama create qwen3:8b -f Modelfile
if ($LASTEXITCODE) {throw 'Ollama registration failed'}
ollama show qwen3:8b


