<#
Build Reachy-Setup-<version>.exe on a Windows machine.

  powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1

Needs: uv on PATH (https://docs.astral.sh/uv/) and Inno Setup 6 (https://jrsoftware.org/isinfo.php;
or `winget install JRSoftware.InnoSetup`). Downloads the pinned uv for Windows once
(packaging\.cache, checksummed).
Output: packaging\dist\Reachy-Setup-<version>.exe
#>
$ErrorActionPreference = 'Stop'

$Here = $PSScriptRoot
$Pkg = Split-Path -Parent $Here
$Build = Join-Path $Pkg 'build\windows'
$Stage = Join-Path $Build 'app'
$Dist = Join-Path $Pkg 'dist'

function Run([string]$exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "failed ($LASTEXITCODE): $exe $arguments" }
}

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'uv is not on PATH' }
$iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    foreach ($c in "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
                   "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") {
        if (Test-Path $c) { $iscc = $c; break }
    }
}
if (-not $iscc) { throw 'Inno Setup 6 (ISCC.exe) not found' }

if (Test-Path $Build) { Remove-Item -Recurse -Force $Build }
New-Item -ItemType Directory -Force -Path $Stage, $Dist | Out-Null

Write-Host '==> payload (wheel, pinned requirements, defaults)'
Run uv @('run', '--no-project', '--python', '3.13', 'python', (Join-Path $Pkg 'common\stage.py'), (Join-Path $Stage 'payload'))
$version = (Get-Content -Raw (Join-Path $Stage 'payload\version')).Trim()
# the macOS mic helper is no use here
Remove-Item -Force (Join-Path $Stage 'payload\micvol.swift'), (Join-Path $Stage 'payload\micvol.tag')

Write-Host '==> uv (pinned, checksummed)'
$uvExe = (& uv run --no-project --python 3.13 python (Join-Path $Pkg 'common\fetch_uv.py') 'x86_64-pc-windows-msvc' | Select-Object -Last 1).Trim()
if ($LASTEXITCODE -ne 0) { throw 'uv download failed' }
Copy-Item $uvExe (Join-Path $Stage 'uv.exe')

Write-Host '==> icon'
Run uv @('run', '--no-project', '--python', '3.13', '--with', 'pillow', 'python', (Join-Path $Pkg 'common\make_icon.py'), (Join-Path $Build 'icon'))
Copy-Item (Join-Path $Build 'icon\Reachy.ico') (Join-Path $Stage 'Reachy.ico')

Write-Host '==> launcher'
Copy-Item (Join-Path $Here 'Reachy.ps1'), (Join-Path $Here 'Reachy.vbs') $Stage

Write-Host '==> installer'
Run $iscc @("/DAppVersion=$version", "/DStageDir=$Stage", "/DOutDir=$Dist", (Join-Path $Here 'reachy.iss'))
$exe = Join-Path $Dist "Reachy-Setup-$version.exe"
Write-Host ("built {0} ({1:N1} MB)" -f $exe, ((Get-Item $exe).Length / 1MB))
