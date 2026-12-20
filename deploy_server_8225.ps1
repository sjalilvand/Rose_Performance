# ============================================================================
#  Rose Performance Radar  -  One-shot deployment for Windows Server 2025
#  FastAPI + React + SQLite  |  No Docker required  |  Port: 8225
#
#  WHAT IT DOES:
#    1. Gets the source code (local copy or downloads it from GitHub)
#    2. Installs Python 3.12 silently if it is not present
#    3. Creates the virtual environment and installs backend requirements
#    4. Opens inbound firewall rule for TCP port 8225
#    5. Installs a Windows Scheduled Task (SYSTEM, at startup) + watchdog loop
#       that keeps uvicorn running and auto-restarts it if it crashes
#    6. Starts the service now and health-checks http://127.0.0.1:8225/api/health
#
#  USAGE (PowerShell as Administrator on the server 130.185.73.157):
#    powershell -ExecutionPolicy Bypass -File .\deploy_server_8225.ps1
#
#  Optional parameters:
#    -ProjectDir "D:\Projects\Rose_Performance"   target folder on the server
#    -SourceDir  "D:\Rose_src"                    use a local copy of the source
#                                                 instead of downloading from GitHub
#    -Port       8225                             TCP port to serve on
# ============================================================================

param(
    [string]$ProjectDir = "D:\Projects\Rose_Performance",
    [string]$SourceDir  = "",
    [int]$Port          = 8225,
    [string]$RepoZip    = "https://github.com/sjalilvand/Rose_Performance/archive/refs/heads/main.zip"
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host " Rose Performance Radar - deployment on port $Port" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan

# --- 0) Must run as Administrator -------------------------------------------
$identity  = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "ERROR: Please run this script as Administrator." -ForegroundColor Red
    exit 1
}

# --- 1) Obtain the source code ----------------------------------------------
if ($SourceDir -and (Test-Path $SourceDir)) {
    Write-Host "[1/6] Copying source from '$SourceDir' to '$ProjectDir' ..."
    if (Test-Path $ProjectDir) { Remove-Item $ProjectDir -Recurse -Force }
    New-Item -ItemType Directory -Path (Split-Path -Parent $ProjectDir) -Force | Out-Null
    Copy-Item $SourceDir -Destination $ProjectDir -Recurse -Force
}
else {
    Write-Host "[1/6] Downloading source from GitHub ..."
    $tmpZip = Join-Path $env:TEMP "Rose_Performance_repo.zip"
    $tmpExt = Join-Path $env:TEMP "Rose_Performance_repo_ext"
    if (Test-Path $tmpExt) { Remove-Item $tmpExt -Recurse -Force }
    Invoke-WebRequest -Uri $RepoZip -OutFile $tmpZip -UseBasicParsing
    Expand-Archive -Path $tmpZip -DestinationPath $tmpExt -Force
    $inner = Get-ChildItem $tmpExt -Directory | Select-Object -First 1
    if (Test-Path $ProjectDir) { Remove-Item $ProjectDir -Recurse -Force }
    New-Item -ItemType Directory -Path (Split-Path -Parent $ProjectDir) -Force | Out-Null
    Move-Item -Path $inner.FullName -Destination $ProjectDir
    Remove-Item $tmpZip -Force -ErrorAction SilentlyContinue
    Remove-Item $tmpExt -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "      Source ready at: $ProjectDir" -ForegroundColor Green

# --- 2) Ensure Python 3.x is available --------------------------------------
Write-Host "[2/6] Checking Python ..."
$PyExe = $null
foreach ($c in @("C:\Python312\python.exe", "C:\Python311\python.exe", "C:\Python313\python.exe")) {
    if (Test-Path $c) { $PyExe = $c; break }
}
if (-not $PyExe) {
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd) { $PyExe = $cmd.Source }
}
if (-not $PyExe) {
    Write-Host "      Python not found -> installing Python 3.12.10 silently ..."
    $pySetup = Join-Path $env:TEMP "python-3.12.10-amd64.exe"
    $pyUrl   = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    Invoke-WebRequest -Uri $pyUrl -OutFile $pySetup -UseBasicParsing
    Start-Process -FilePath $pySetup -ArgumentList "/quiet", "InstallAllUsers=1", "PrependPath=1", "TargetDir=C:\Python312", "Include_launcher=1" -Wait
    $PyExe = "C:\Python312\python.exe"
    if (-not (Test-Path $PyExe)) {
        Write-Host "ERROR: Python installation failed. Install Python 3.12 manually and re-run." -ForegroundColor Red
        exit 1
    }
}
Write-Host "      Python found: $PyExe" -ForegroundColor Green

# --- 3) Virtual environment + dependencies ----------------------------------
Write-Host "[3/6] Creating venv and installing requirements ..."
$VenvPy = Join-Path $ProjectDir ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPy)) {
    & $PyExe -m venv (Join-Path $ProjectDir ".venv")
}
& $VenvPy -m pip install --upgrade pip --quiet
& $VenvPy -m pip install -r (Join-Path $ProjectDir "backend\requirements.txt") --quiet
Write-Host "      Dependencies installed." -ForegroundColor Green

# --- 4) Firewall rule for the port ------------------------------------------
Write-Host "[4/6] Opening inbound TCP port $Port in Windows Firewall ..."
$fwName = "Rose Performance Radar - TCP $Port"
if (-not (Get-NetFirewallRule -DisplayName $fwName -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName $fwName -Direction Inbound -Protocol TCP `
        -LocalPort $Port -Action Allow -Profile Any | Out-Null
    Write-Host "      Firewall rule created." -ForegroundColor Green
}
else {
    Write-Host "      Firewall rule already exists." -ForegroundColor Yellow
}

# --- 5) Watchdog + Windows Scheduled Task (auto start at boot) --------------
Write-Host "[5/6] Registering Windows Scheduled Task (auto-restart watchdog) ..."
$svcCmd = Join-Path $ProjectDir "run_rose_service.cmd"
$cmdBody = @"
@echo off
title Rose Performance Radar (port $Port)
cd /d "$ProjectDir\backend"
:loop
"$VenvPy" -m uvicorn main:app --host 0.0.0.0 --port $Port >> "$ProjectDir\rose_service.log" 2>&1
timeout /t 5 /nobreak >nul
goto loop
"@
Set-Content -Path $svcCmd -Value $cmdBody -Encoding ASCII

$taskName = "RosePerformanceRadar"
$action    = New-ScheduledTaskAction -Execute "$env:ComSpec" -Argument "/c `"$svcCmd`""
$trigger   = New-ScheduledTaskTrigger -AtStartup
$taskUser  = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
                -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) `
                -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Principal $taskUser -Settings $settings -Force | Out-Null

# Stop anything old, then start fresh
Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
Get-Process python* -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$ProjectDir*" } | Stop-Process -Force -ErrorAction SilentlyContinue
Start-ScheduledTask -TaskName $taskName
Write-Host "      Task '$taskName' registered and started." -ForegroundColor Green

# --- 6) Health check ---------------------------------------------------------
Write-Host "[6/6] Waiting for the app to come up ..."
$ok = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 2
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/health" -UseBasicParsing -TimeoutSec 5
        if ($r.StatusCode -eq 200) { $ok = $true; break }
    } catch { }
}

Write-Host ""
if ($ok) {
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  DEPLOYMENT SUCCESSFUL" -ForegroundColor Green
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  Local URL   : http://127.0.0.1:$Port" 
    Write-Host "  Network URL : http://130.185.73.157:$Port"
    Write-Host "  Health      : http://130.185.73.157:$Port/api/health"
    Write-Host "  App (radar) : http://130.185.73.157:$Port/app   (after login)"
    Write-Host ""
    Write-Host "  IMPORTANT: user accounts were generated on first run in:" -ForegroundColor Yellow
    Write-Host "    $ProjectDir\accounts.txt   (username / password / role)" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "  Service commands:"
    Write-Host "    Start   : Start-ScheduledTask -TaskName $taskName"
    Write-Host "    Stop    : Stop-ScheduledTask  -TaskName $taskName"
    Write-Host "    Status  : Get-ScheduledTask  -TaskName $taskName | Get-ScheduledTaskInfo"
    Write-Host "    Logs    : Get-Content $ProjectDir\rose_service.log -Tail 50"
    Write-Host "============================================================" -ForegroundColor Green
}
else {
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host "  HEALTH CHECK FAILED - showing diagnostics" -ForegroundColor Red
    Write-Host "============================================================" -ForegroundColor Red
    Write-Host "  Scheduled task state:"
    Get-ScheduledTask -TaskName $taskName | Format-List TaskName, State
    Write-Host "  Last lines of rose_service.log:"
    if (Test-Path (Join-Path $ProjectDir "rose_service.log")) {
        Get-Content (Join-Path $ProjectDir "rose_service.log") -Tail 30
    } else {
        Write-Host "  (log file not created yet)"
    }
    Write-Host "  Try manually:" -ForegroundColor Yellow
    Write-Host "    & `"$VenvPy`" -m uvicorn main:app --host 0.0.0.0 --port $Port  (from $ProjectDir\backend)" -ForegroundColor Yellow
    exit 1
}
