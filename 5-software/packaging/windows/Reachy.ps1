<#
Reachy's Windows launcher (Windows PowerShell 5.1, no extra modules). Started hidden by Reachy.vbs.

  - First launch (or after an update): installs Python, the dependencies and the reachy wheel with
    the bundled uv, showing a small progress window.
  - Starts `reachy dashboard` on 127.0.0.1 and a free port, opens the browser.
  - Puts a Reachy icon in the notification area: Open Reachy / Show logs / Quit Reachy.
  - Quit closes the server's stdin, so it stops cleanly and the robot goes to sleep.
  - One instance only: a second launch just opens the page.

  Reachy.ps1 [-Sim] [-Stop]
    -Sim   no hardware (same as REACHY_SIM=1 in %USERPROFILE%\.reachy\app.env)
    -Stop  ask a running Reachy to quit (the installer uses it before an update)

Layout (made by the installer, reachy.iss):
  %LOCALAPPDATA%\Reachy\app\        this script, Reachy.vbs, Reachy.ico, uv.exe, payload\
  %LOCALAPPDATA%\Reachy\runtime\    venv, Python, uv cache, moves data (made here)
  %LOCALAPPDATA%\Reachy\logs\       launcher.log, server.log
  %USERPROFILE%\.reachy\            settings.json, calibration.json, optional app.env
#>
param([switch]$Sim, [switch]$Stop)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$AppDir   = $PSScriptRoot
$Root     = Split-Path -Parent $AppDir
$Runtime  = Join-Path $Root 'runtime'
$Logs     = Join-Path $Root 'logs'
$Payload  = Join-Path $AppDir 'payload'
$Uv       = Join-Path $AppDir 'uv.exe'
$Venv     = Join-Path $Runtime 'venv'
$VenvPy   = Join-Path $Venv 'Scripts\python.exe'
$Reachy   = Join-Path $Venv 'Scripts\reachy.exe'
$RHome    = if ($env:REACHY_HOME) { $env:REACHY_HOME } else { Join-Path $env:USERPROFILE '.reachy' }
$State    = Join-Path $Runtime 'server.json'
$LaunchLog = Join-Path $Logs 'launcher.log'
$ServerLog = Join-Path $Logs 'server.log'
$MutexName = 'Local\dev.reachy-hobby.app'
$QuitName  = 'Local\dev.reachy-hobby.app.quit'

New-Item -ItemType Directory -Force -Path $Runtime, $Logs | Out-Null

function Write-Log([string]$msg) {
    $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-ddTHH:mm:ss'), $msg
    Add-Content -LiteralPath $LaunchLog -Value $line -Encoding UTF8
}

function Rotate-Log([string]$path) {
    if ((Test-Path $path) -and ((Get-Item $path).Length -gt 5MB)) {
        Move-Item -Force $path "$path.1"
    }
}

Rotate-Log $LaunchLog

# --- -Stop: ask the running instance to quit, wait for it -----------------------------------
if ($Stop) {
    $ev = $null
    if ([System.Threading.EventWaitHandle]::TryOpenExisting($QuitName, [ref]$ev)) {
        Write-Log 'asked the running Reachy to quit'
        [void]$ev.Set()
        $m = New-Object System.Threading.Mutex($false, $MutexName)
        try { [void]$m.WaitOne(30000) } catch [System.Threading.AbandonedMutexException] { }
        try { $m.ReleaseMutex() } catch { }
    }
    exit 0
}

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

# --- one instance --------------------------------------------------------------------------
$mutex = New-Object System.Threading.Mutex($false, $MutexName)
$owned = $false
try { $owned = $mutex.WaitOne(0) } catch [System.Threading.AbandonedMutexException] { $owned = $true }
if (-not $owned) {
    Write-Log 'another Reachy is running: opening its page'
    if (Test-Path $State) {
        try { Start-Process ((Get-Content -Raw $State | ConvertFrom-Json).url) } catch { }
    }
    exit 0
}
$quitEvent = New-Object System.Threading.EventWaitHandle($false, 'ManualReset', $QuitName)

# --- settings: %USERPROFILE%\.reachy\app.env, then the real environment ----------------------
$AppEnv = @{}
$envFile = Join-Path $RHome 'app.env'
if (Test-Path $envFile) {
    foreach ($raw in Get-Content $envFile) {
        $line = $raw.Trim()
        if ($line -eq '' -or $line.StartsWith('#') -or -not $line.Contains('=')) { continue }
        $k, $v = $line.Split('=', 2)
        $v = $v.Trim().Trim('"').Trim("'")
        $AppEnv[$k.Trim()] = $v
    }
}
function Get-Setting([string]$name, [string]$default) {
    $v = [Environment]::GetEnvironmentVariable($name)
    if ($v) { return $v }
    if ($AppEnv.ContainsKey($name)) { return $AppEnv[$name] }
    return $default
}
$SimMode = $Sim -or (@('1', 'true', 'yes') -contains (Get-Setting 'REACHY_SIM' '').ToLower())

function Set-ChildEnv {
    foreach ($k in $AppEnv.Keys) {
        if (-not [Environment]::GetEnvironmentVariable($k)) { [Environment]::SetEnvironmentVariable($k, $AppEnv[$k]) }
    }
    foreach ($k in 'VIRTUAL_ENV', 'PYTHONPATH', 'PYTHONHOME', 'CONDA_PREFIX', 'UV_PYTHON', 'UV_SYSTEM_PYTHON') {
        [Environment]::SetEnvironmentVariable($k, $null)
    }
    $env:REACHY_HOME = $RHome
    if (-not $env:REACHY_DATA) { $env:REACHY_DATA = Join-Path $Runtime 'data\hf' }
    if (-not $env:REACHY_CALIBRATION) { $env:REACHY_CALIBRATION = Join-Path $RHome 'calibration.json' }
    $env:PYTHONUNBUFFERED = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    $env:UV_CACHE_DIR = Join-Path $Runtime 'cache\uv'
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $Runtime 'python'
    $env:UV_NO_CONFIG = '1'
    $env:UV_NO_PROGRESS = '1'
}
Set-ChildEnv

# --- the small progress window ---------------------------------------------------------------
$icon = $null
try { $icon = New-Object System.Drawing.Icon (Join-Path $AppDir 'Reachy.ico') } catch { }
$form = New-Object System.Windows.Forms.Form
$form.Text = 'Reachy'
$form.Size = New-Object System.Drawing.Size(480, 170)
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.MinimizeBox = $true
$form.StartPosition = 'CenterScreen'
$form.ControlBox = $false
if ($icon) { $form.Icon = $icon }
$title = New-Object System.Windows.Forms.Label
$title.Font = New-Object System.Drawing.Font('Segoe UI', 11, [System.Drawing.FontStyle]::Bold)
$title.Location = New-Object System.Drawing.Point(20, 15); $title.Size = New-Object System.Drawing.Size(430, 24)
$step = New-Object System.Windows.Forms.Label
$step.Location = New-Object System.Drawing.Point(20, 45); $step.Size = New-Object System.Drawing.Size(430, 20)
$bar = New-Object System.Windows.Forms.ProgressBar
$bar.Style = 'Marquee'; $bar.MarqueeAnimationSpeed = 30
$bar.Location = New-Object System.Drawing.Point(20, 72); $bar.Size = New-Object System.Drawing.Size(425, 18)
$detail = New-Object System.Windows.Forms.Label
$detail.ForeColor = [System.Drawing.Color]::Gray
$detail.Location = New-Object System.Drawing.Point(20, 98); $detail.Size = New-Object System.Drawing.Size(430, 18)
$form.Controls.AddRange(@($title, $step, $bar, $detail))

function Show-Progress([string]$t, [string]$s) {
    $title.Text = $t; $step.Text = $s; $detail.Text = ''
    if (-not $form.Visible) { $form.Show() }
    $form.Activate()
    [System.Windows.Forms.Application]::DoEvents()
}
function Hide-Progress { if ($form.Visible) { $form.Hide() } }

# Run a program hidden, its output appended to the launcher log, keeping the window responsive.
function Invoke-Step([string]$exe, [string[]]$arguments) {
    $quoted = ($arguments | ForEach-Object { '"' + $_ + '"' }) -join ' '
    Write-Log "run: $exe $quoted"
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $env:ComSpec
    $psi.Arguments = '/d /s /c ""' + $exe + '" ' + $quoted + ' >> "' + $LaunchLog + '" 2>&1"'
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    while (-not $p.HasExited) {
        [System.Windows.Forms.Application]::DoEvents()
        Start-Sleep -Milliseconds 100
    }
    if ($p.ExitCode -ne 0) { throw "step failed ($($p.ExitCode)): $exe $quoted" }
}

# --- 1. install or update ----------------------------------------------------------------------
function Install-IfNeeded {
    $want = (Get-Content -Raw (Join-Path $Payload 'build-id')).Trim()
    $py = (Get-Content -Raw (Join-Path $Payload 'python-version')).Trim()
    $have = ''
    $marker = Join-Path $Runtime 'installed-build-id'
    if (Test-Path $marker) { $have = (Get-Content -Raw $marker).Trim() }
    $venvOk = $false
    if (Test-Path $VenvPy) {
        try {  # (PowerShell 5.1 turns a native program's stderr into an error under 'Stop')
            & $VenvPy -c "import sys; sys.exit(0 if '%d.%d' % sys.version_info[:2] == '$py' else 1)" 2>$null
            $venvOk = ($LASTEXITCODE -eq 0)
        } catch { $venvOk = $false }
    }
    if ($want -ne $have -or -not (Test-Path $Reachy) -or -not $venvOk) {
        if ($have -and $want -ne $have) { Write-Log "updating from $have to $want" }
        Remove-Item -Force -ErrorAction SilentlyContinue $marker
        if (-not $venvOk) {
            Show-Progress 'Getting Reachy ready' 'Setting up Python (first launch only)...'
            if (Test-Path $Venv) { Remove-Item -Recurse -Force $Venv }
            Invoke-Step $Uv @('venv', '--python', $py, '--managed-python', $Venv)
        }
        Show-Progress 'Getting Reachy ready' "Installing Reachy's software (the first time takes a few minutes)..."
        Invoke-Step $Uv @('pip', 'sync', '--python', $VenvPy, (Join-Path $Payload 'requirements.txt'))
        Show-Progress 'Getting Reachy ready' 'Installing Reachy...'
        $wheel = (Get-ChildItem -Path $Payload -Filter '*.whl' | Select-Object -First 1).FullName
        Invoke-Step $Uv @('pip', 'install', '--python', $VenvPy, '--no-deps', '--reinstall', $wheel)
        Show-Progress 'Getting Reachy ready' 'Checking the installation...'
        Invoke-Step $VenvPy @('-c', 'import reachy.dashboard, reachy.cli, fastapi, uvicorn, cv2, sounddevice, faster_whisper')
        Set-Content -LiteralPath $marker -Value $want -Encoding ASCII
        Write-Log "installed $want"
    }
    # every launch: defaults the owner may not have yet (never overwritten)
    New-Item -ItemType Directory -Force -Path $RHome, $env:REACHY_DATA | Out-Null
    $cal = Join-Path $RHome 'calibration.json'
    if ($env:REACHY_CALIBRATION -eq $cal -and -not (Test-Path $cal)) {
        Copy-Item (Join-Path $Payload 'calibration.default.json') $cal
        Write-Log "copied the default calibration to $cal"
    }
}

# --- 2. the server -------------------------------------------------------------------------------
function Test-PortFree([int]$port) {
    $l = New-Object System.Net.Sockets.TcpListener([System.Net.IPAddress]::Loopback, $port)
    try { $l.Start(); $l.Stop(); return $true } catch { return $false }
}

function Get-LogTail([int]$n = 6) {
    if (-not (Test-Path $ServerLog)) { return '' }
    $lines = Get-Content -Tail 200 $ServerLog
    $start = 0
    for ($i = $lines.Count - 1; $i -ge 0; $i--) { if ($lines[$i].StartsWith('=== ')) { $start = $i + 1; break } }
    $run = @($lines[$start..($lines.Count - 1)] | Where-Object { $_ -ne '' })
    return (($run | Select-Object -Last $n) -join "`r`n")
}

$script:server = $null
$script:url = $null
$script:ready = $false
$script:quitting = $false

function Start-Server {
    $port = [int](Get-Setting 'REACHY_PORT' '8780')
    $first = $port
    while (-not (Test-PortFree $port) -and $port -lt $first + 100) { $port++ }
    $script:url = "http://127.0.0.1:$port/"
    Rotate-Log $ServerLog
    $simText = ''
    if ($SimMode) { $simText = ' (simulated robot)' }
    Add-Content -LiteralPath $ServerLog -Value ("`r`n=== {0} starting on port {1}{2}" -f (Get-Date), $port, $simText) -Encoding UTF8
    $simArg = ''
    if ($SimMode) { $simArg = ' --sim' }
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $env:ComSpec
    # cmd passes its stdin (our pipe) on to reachy.exe; closing our end is the clean stop signal
    $psi.Arguments = '/d /s /c ""' + $Reachy + '" dashboard --host 127.0.0.1 --port ' + $port + ' --exit-with-stdin' + $simArg + ' >> "' + $ServerLog + '" 2>&1"'
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardInput = $true
    $psi.WorkingDirectory = $Runtime
    Write-Log "server: $($psi.Arguments)"
    $script:server = [System.Diagnostics.Process]::Start($psi)

    $deadline = (Get-Date).AddSeconds(180)
    while ((Get-Date) -lt $deadline -and -not $script:server.HasExited) {
        try {
            $r = Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 -Uri ($script:url + 'api/info')
            if ($r.StatusCode -eq 200) {
                $script:ready = $true
                @{ url = $script:url; pid = $script:server.Id; sim = [bool]$SimMode } | ConvertTo-Json | Set-Content -LiteralPath $State -Encoding UTF8
                Write-Log "server ready at $($script:url)"
                return $true
            }
        } catch { }
        [System.Windows.Forms.Application]::DoEvents()
        Start-Sleep -Milliseconds 300
    }
    if (-not $script:server.HasExited) {
        Write-Log 'server did not answer in time'
        Stop-Server
    }
    return $false
}

function Stop-Server {
    $p = $script:server
    if ($null -eq $p -or $p.HasExited) { return }
    Write-Log 'stopping server (closing its stdin)'
    try { $p.StandardInput.Close() } catch { }
    if (-not $p.WaitForExit(15000)) {
        Write-Log 'server still running: ending its process tree'
        & taskkill.exe /PID $p.Id /T /F | Out-Null
        [void]$p.WaitForExit(5000)
    } else {
        Write-Log 'server stopped cleanly'
    }
    Remove-Item -Force -ErrorAction SilentlyContinue $State
}

function Show-Problem([string]$text) {
    Hide-Progress
    $r = [System.Windows.Forms.MessageBox]::Show($text + "`r`n`r`nTry again?", 'Reachy',
        [System.Windows.Forms.MessageBoxButtons]::RetryCancel, [System.Windows.Forms.MessageBoxIcon]::Warning)
    return ($r -eq [System.Windows.Forms.DialogResult]::Retry)
}

# --- run: install, start, retry on trouble ----------------------------------------------------------
Write-Log "launch (sim: $SimMode)"
while ($true) {
    try {
        Install-IfNeeded
    } catch {
        Write-Log "install failed: $_"
        if (Show-Problem "Reachy could not finish installing. Check that this computer is connected to the internet.`r`n`r`n$_") { continue }
        exit 1
    }
    Show-Progress 'Reachy' 'Starting Reachy...'
    if (Start-Server) { break }
    $tail = Get-LogTail
    if ($tail -match 'No RP2040 found') {
        $msg = "Reachy isn't connected.`r`n`r`nPlug the robot's USB cable into this computer (the cable in the robot's foot)."
    } else {
        $msg = "Reachy could not start.`r`n`r`n$tail"
    }
    if (Show-Problem $msg) { continue }
    exit 1
}
Hide-Progress
Start-Process $script:url

# --- the notification-area icon and the message loop -------------------------------------------------
$tray = New-Object System.Windows.Forms.NotifyIcon
if ($icon) { $tray.Icon = $icon } else { $tray.Icon = [System.Drawing.SystemIcons]::Application }
$tray.Text = 'Reachy'
$menu = New-Object System.Windows.Forms.ContextMenuStrip
$open = $menu.Items.Add('Open Reachy')
$logsItem = $menu.Items.Add('Show logs')
[void]$menu.Items.Add('-')
$quit = $menu.Items.Add('Quit Reachy')
$tray.ContextMenuStrip = $menu
$tray.Visible = $true
$tray.ShowBalloonTip(5000, 'Reachy is running', 'Your browser shows Reachy. To stop, right-click the Reachy icon here and choose Quit.', 'Info')

$ctx = New-Object System.Windows.Forms.ApplicationContext
function Quit-Reachy {
    if ($script:quitting) { return }
    $script:quitting = $true
    Write-Log 'quit'
    $tray.Text = 'Reachy: going to sleep...'
    Stop-Server
    $tray.Visible = $false
    $tray.Dispose()
    $ctx.ExitThread()
}
$open.add_Click({ Start-Process $script:url })
$tray.add_DoubleClick({ Start-Process $script:url })
$logsItem.add_Click({ Start-Process explorer.exe $Logs })
$quit.add_Click({ Quit-Reachy })
[Microsoft.Win32.SystemEvents]::add_SessionEnding({ Quit-Reachy })

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 500
$timer.add_Tick({
    if ($script:quitting) { return }
    if ($quitEvent.WaitOne(0)) { Quit-Reachy; return }
    if ($script:server.HasExited) {
        $script:ready = $false
        Remove-Item -Force -ErrorAction SilentlyContinue $State
        Write-Log "server exited ($($script:server.ExitCode))"
        $timer.Stop()
        $tail = Get-LogTail
        if (Show-Problem "Reachy stopped unexpectedly.`r`n`r`n$tail") {
            if (Start-Server) { Start-Process $script:url; $timer.Start(); return }
        }
        Quit-Reachy
    }
})
$timer.Start()
[System.Windows.Forms.Application]::Run($ctx)
$quitEvent.Dispose()
try { $mutex.ReleaseMutex() } catch { }
exit 0
