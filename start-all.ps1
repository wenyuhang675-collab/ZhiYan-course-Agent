# ============================================================
# 一键启动四个服务（Windows PowerShell）
#
# 用法：
#   .\start-all.ps1            # 启动全部
#   .\start-all.ps1 -Only ai   # 只启动某个：ai | java | web | admin
#   .\start-all.ps1 -Stop      # 停止全部
# ============================================================

param(
    [ValidateSet("all", "ai", "java", "web", "admin")]
    [string]$Only = "all",
    [switch]$Stop
)

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$LogDir = Join-Path $Root ".logs"
if (-not (Test-Path $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }

$Services = @(
    [pscustomobject]@{
        Name  = "ai"
        Port  = 8000
        Dir   = "backend-ai\backend"
        Cmd   = ".\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
        Title = "backend-ai (FastAPI)"
        Url   = "http://127.0.0.1:8000/docs"
    }
    [pscustomobject]@{
        Name  = "java"
        Port  = 8081
        Dir   = "backend-java\backend"
        Cmd   = "mvn spring-boot:run -DskipTests"
        Title = "backend-java (Spring Boot)"
        Url   = "http://127.0.0.1:8081"
    }
    [pscustomobject]@{
        Name  = "web"
        Port  = 5173
        Dir   = "frontend"
        Cmd   = "npm run dev"
        Title = "frontend (host web)"
        Url   = "http://127.0.0.1:5173"
    }
    [pscustomobject]@{
        Name  = "admin"
        Port  = 5174
        Dir   = "admin"
        Cmd   = "npm run dev"
        Title = "admin (backoffice)"
        Url   = "http://127.0.0.1:5174"
    }
)

function Test-PortUp([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Stop-One($svc) {
    $conn = Get-NetTCPConnection -LocalPort $svc.Port -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        $procId = ($conn | Select-Object -First 1).OwningProcess
        Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
        Write-Host "  [STOP]  $($svc.Title)  port=$($svc.Port) pid=$procId" -ForegroundColor Yellow
    }
}

function Wait-Port($svc, [int]$timeoutSec = 90) {
    $elapsed = 0
    while ($elapsed -lt $timeoutSec) {
        Start-Sleep -Seconds 2
        $elapsed += 2
        if (Test-PortUp $svc.Port) { return $true }
    }
    return $false
}

if ($Stop) {
    Write-Host "Stopping all services..." -ForegroundColor Cyan
    foreach ($svc in $Services) { Stop-One $svc }
    Write-Host "Done" -ForegroundColor Green
    exit 0
}

$targets = if ($Only -eq "all") { $Services } else { $Services | Where-Object { $_.Name -eq $Only } }

Write-Host "Starting services..." -ForegroundColor Cyan
Write-Host ""

$failed = @()
foreach ($svc in $targets) {
    $dir = Join-Path $Root $svc.Dir
    if (-not (Test-Path $dir)) {
        Write-Host "  [SKIP]  $($svc.Title)  dir not found: $($svc.Dir)" -ForegroundColor Red
        $failed += $svc
        continue
    }

    if (Test-PortUp $svc.Port) {
        Write-Host "  [ALIVE] $($svc.Title)  port $($svc.Port) already listening" -ForegroundColor DarkGray
        continue
    }

    $log = Join-Path $LogDir "$($svc.Name).log"
    $inner = '{0} 1>"{1}" 2>&1' -f $svc.Cmd, $log
    Start-Process -FilePath "cmd.exe" -ArgumentList "/c", $inner `
        -WorkingDirectory $dir -WindowStyle Hidden

    Write-Host "  [START] $($svc.Title)  -> port $($svc.Port)  log: .logs\$($svc.Name).log" -ForegroundColor Green

    if (-not (Wait-Port $svc 90)) {
        Write-Host "  [FAIL]  $($svc.Title)  not listening in 90s, see .logs\$($svc.Name).log" -ForegroundColor Red
        $failed += $svc
    }
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Endpoints" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
foreach ($svc in $Services) {
    $mark = if (Test-PortUp $svc.Port) { "UP  " } else { "DOWN" }
    Write-Host ("  [{0}] {1,-28} {2}" -f $mark, $svc.Title, $svc.Url)
}

if ($failed.Count -gt 0) {
    Write-Host ""
    Write-Host "$($failed.Count) service(s) failed, check .logs\" -ForegroundColor Red
    exit 1
}
