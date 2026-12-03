# 启动前后端（开两个窗口更直观，本脚本用两个后台进程）
# 用法：cd D:\rag\Zhiyan-Agent ; .\scripts\start.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$py = Join-Path $root 'backend\.venv\Scripts\python.exe'

if (-not (Test-Path $py)) {
    throw '未找到虚拟环境，请先运行 .\scripts\install.ps1'
}

Write-Host '=== 启动 知言 Agent ===' -ForegroundColor Cyan

# 端口占用检查
foreach ($p in 8000, 5173) {
    $busy = (Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue)
    if ($busy) {
        Write-Host "端口 $p 已被占用（PID: $($busy[0].OwningProcess)），请先关闭该进程" -ForegroundColor Red
        exit 1
    }
}

Write-Host '启动后端 http://127.0.0.1:8000 ...' -ForegroundColor Yellow
Start-Process -FilePath $py `
    -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' `
    -WorkingDirectory (Join-Path $root 'backend')

Write-Host '启动前端 http://127.0.0.1:5173 ...' -ForegroundColor Yellow
Start-Process -FilePath 'npm.cmd' `
    -ArgumentList 'run','dev' `
    -WorkingDirectory (Join-Path $root 'frontend')

# 等后端就绪
Write-Host '等待后端就绪...' -ForegroundColor Yellow
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 1000
    try {
        $r = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 3
        $ok = $true
        break
    } catch { }
}

if ($ok) {
    Write-Host "`n后端就绪：模型 $($r.llm.model)｜检索 $($r.retrieval.mode)｜索引 $($r.index.chunks) 块" -ForegroundColor Green
    Write-Host '打开浏览器：http://127.0.0.1:5173' -ForegroundColor Green
    Start-Process 'http://127.0.0.1:5173'
} else {
    Write-Host '后端 60 秒内未就绪，请查看窗口日志' -ForegroundColor Red
}
