param([switch]$NoBrowser, [switch]$SetupIfNeeded)
$ErrorActionPreference='Stop'
$dir=Join-Path $env:LOCALAPPDATA 'Transcriber'
$python=Join-Path $dir 'env\Scripts\python.exe'
$url='http://127.0.0.1:8742'
if ($SetupIfNeeded) {
 $model=Join-Path $dir 'models\cohere-transcribe-2.0'
 $required=@($python, "$dir\mcp-env\Scripts\python.exe", "$PSScriptRoot\web\build\index.html", "$model\revision", "$model\model.safetensors")
 if (($required | Where-Object { !(Test-Path -LiteralPath $_ -PathType Leaf) }) -or
     !(Get-Command ffmpeg.exe -ErrorAction SilentlyContinue) -or
     !(Get-Command ffprobe.exe -ErrorAction SilentlyContinue)) {
  Write-Host 'Setting up Transcriber. This may download several GB. Keep this window open.'
  & "$PSScriptRoot\install.ps1" -Nano
  Write-Host 'Opening Transcriber...'
 }
}
if (!(Test-Path $python) -or !(Test-Path "$PSScriptRoot\web\build\index.html")) {throw 'Run install.ps1 first'}
function Test-TranscriberReady {
 try {return (Invoke-WebRequest "$url/api/settings" -Method POST -Headers @{'x-local'='1'} -Body '{}' -ContentType 'application/json' -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200} catch {return $false}
}
if (!(Test-TranscriberReady)) {
 $process=Start-Process $python -ArgumentList 'app.py' -WorkingDirectory $PSScriptRoot -WindowStyle Hidden -PassThru -RedirectStandardError "$dir\server.log" -RedirectStandardOutput "$dir\stdout.log"
 for ($i=0;$i -lt 60;$i++) {
  if ($process.HasExited) {throw "Startup failed. See $dir\server.log"}
  if (Test-TranscriberReady) {break}
  Start-Sleep -Milliseconds 400
 }
 if (!(Test-TranscriberReady)) {throw "Server not ready. See $dir\server.log"}
}
if (!$NoBrowser) {Start-Process $url}
