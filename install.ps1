param([switch]$Nano)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dir=Join-Path $env:LOCALAPPDATA 'Transcriber'
$python=Join-Path $dir 'env\Scripts\python.exe'
function Invoke-Checked {
  $command=$args[0]
  $params=$args[1..($args.Count-1)]
  & $command @params
  if ($LASTEXITCODE -ne 0) {throw "$command failed with code $LASTEXITCODE"}
}
Get-Command py,node,npm.cmd,nvidia-smi,curl.exe | Out-Null
Invoke-Checked py -3.12 --version
Invoke-Checked node --version
Invoke-Checked npm.cmd --version
Invoke-Checked nvidia-smi '--query-gpu=name,driver_version' --format=csv
if (!(Get-Command ffmpeg,ffprobe -ErrorAction SilentlyContinue | Measure-Object | Where-Object Count -eq 2)) {
 Invoke-Checked winget install --id Gyan.FFmpeg --exact --scope user
 $env:Path+=";$env:LOCALAPPDATA\Microsoft\WinGet\Links"
}
Get-Command ffmpeg,ffprobe | Out-Null
if (!(Test-Path $python)) {Invoke-Checked py -3.12 -m venv "$dir\env"}
Invoke-Checked $python -m pip install torch==2.11.0 torchaudio==2.11.0 --index-url https://download.pytorch.org/whl/cu130
Invoke-Checked $python -m pip install -r requirements.txt
Invoke-Checked $python -m pip check
if (!(Test-Path "$dir\mcp-env\Scripts\python.exe")) {Invoke-Checked py -3.12 -m venv "$dir\mcp-env"}
Invoke-Checked "$dir\mcp-env\Scripts\python.exe" -m pip install -r requirements-editor.txt
Invoke-Checked $python -c "import torch,torchaudio; assert torch.cuda.is_available() and torch.cuda.is_bf16_supported() and '4090' in torch.cuda.get_device_name(); print(torch.cuda.get_device_name())"
Invoke-Checked $python download.py "$dir\models"
if ($Nano) {Invoke-Checked $python download.py "$dir\models" --nano}
Push-Location web
try {
 Invoke-Checked npm.cmd ci
 Invoke-Checked npm.cmd run build
} finally {Pop-Location}
Write-Host 'Ready. Launch with .\start.ps1'
