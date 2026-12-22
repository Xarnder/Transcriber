param([string]$Video,[switch]$Both)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dir=Join-Path $env:LOCALAPPDATA 'Transcriber'
$python=Join-Path $dir 'env\Scripts\python.exe'
if (!$Video) {
 $folder=Join-Path $dir ('validation\Nested '+[char]233)
 New-Item -ItemType Directory -Force -Path $folder | Out-Null
 $Video=Join-Path $folder 'Speech test.mp4'
 if (!(Test-Path "$dir\sample.wav")) {
  curl.exe -fsSL --retry 3 -o "$dir\sample.wav" https://huggingface.co/datasets/hf-internal-testing/dummy-audio-samples/resolve/main/fleurs_en_us_test_0346.wav
  if ($LASTEXITCODE) {throw 'Sample download failed'}
 }
 if (!(Test-Path $Video)) {
  ffmpeg -nostdin -v error -f lavfi -i color=s=320x180:r=5 -stream_loop 4 -i "$dir\sample.wav" -shortest $Video
  if ($LASTEXITCODE) {throw 'Fixture creation failed'}
 }
 $env:RUN_GPU='1'
 try { & $python -m pytest -q test_app.py; if ($LASTEXITCODE) {throw 'Tests failed'} }
 finally {Remove-Item Env:RUN_GPU}
}
$options=@()
if ($Both) {$options+='--both'}
& $python engine.py $Video @options
if ($LASTEXITCODE) {throw 'GPU benchmark failed'}
