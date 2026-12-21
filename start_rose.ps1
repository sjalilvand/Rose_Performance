# رادار رز سفید — اسکریپت اجرای خودکار با PowerShell روی پورت 8226
param(
    [int]$Port = 8226,
    [string]$BindHost = "0.0.0.0"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if ($Port -gt 65535 -or $Port -lt 1) {
    Write-Host "[خطا] پورت $Port خارج از محدوده استاندارد TCP (1-65535) است." -ForegroundColor Red
    exit 1
}

# Create venv if missing
if (-not (Test-Path "$Root\.venv\Scripts\python.exe")) {
    Write-Host "در حال ساخت محیط مجازی Python..." -ForegroundColor Green
    python -m venv "$Root\.venv"
}

$Py = "$Root\.venv\Scripts\python.exe"
& $Py -m pip install -q --upgrade pip
& $Py -m pip install -q -r "$Root\backend\requirements.txt"

Write-Host "در حال اجرای رادار رز سفید روی http://$BindHost`:$Port ..." -ForegroundColor Green
Write-Host "حساب‌های اولیه پس از اولین اجرا در accounts.txt ساخته می‌شوند." -ForegroundColor Yellow

Set-Location "$Root\backend"
& $Py -m uvicorn main:app --host $BindHost --port $Port
