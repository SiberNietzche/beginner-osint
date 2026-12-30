# EXE'yi yeniden derler. -Latest: önce motoru ve kütüphanelerini PyPI'daki son sürüme yükseltir.
param([switch]$Latest)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Sanal ortam yok. README içindeki kurulum adımını uygula.' }
if ($Latest) {
    $uv = Join-Path $env:USERPROFILE '.local\share\consensus-app\uv\uv.exe'
    if (-not (Test-Path -LiteralPath $uv)) { $uv = 'uv' }
    & $uv pip install --no-config --python $python --upgrade 'consensus-osint[modules,pdf]'
    if ($LASTEXITCODE -ne 0) { throw 'Motor yükseltilemedi.' }
}
& $python tests\sync_engine.py
if ($LASTEXITCODE -ne 0) { throw 'Motor kopyalanamadı.' }
& $python -m PyInstaller --noconfirm --log-level WARN consensus_gui.spec
if ($LASTEXITCODE -ne 0) { throw 'Derleme başarısız.' }
Copy-Item -Recurse -Force -LiteralPath kilavuz -Destination dist\BeginnerOSINT
Copy-Item -Force -LiteralPath tools\dist\NASIL-ACILIR.txt -Destination dist\BeginnerOSINT
Write-Host "Hazır: $PSScriptRoot\dist\BeginnerOSINT\BeginnerOSINT.exe"
