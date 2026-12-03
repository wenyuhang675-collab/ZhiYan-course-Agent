# 一次性安装（在你自己的 PowerShell 里运行）
# 用法：右键 PowerShell「以管理员身份」不必要，普通窗口即可
#       cd D:\rag\Zhiyan-Agent
#       .\scripts\install.ps1

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root 'backend'
$mirror = 'https://pypi.tuna.tsinghua.edu.cn/simple'
$host_ = 'pypi.tuna.tsinghua.edu.cn'

Write-Host '=== 知言 Agent 依赖安装 ===' -ForegroundColor Cyan

# ---------- 1. 后端 venv ----------
Write-Host "`n[1/5] 准备 Python 虚拟环境" -ForegroundColor Yellow
$venv = Join-Path $backend '.venv'
if (-not (Test-Path $venv)) {
    Write-Host '  创建 venv ...'
    python -m venv $venv
}
$py = Join-Path $venv 'Scripts\python.exe'
& $py -m pip --version
Write-Host '  OK'

# ---------- 2. 构建工具 ----------
Write-Host "`n[2/5] 安装构建工具（setuptools / wheel）" -ForegroundColor Yellow
& $py -m pip install --upgrade "setuptools>=68" wheel -i $mirror --trusted-host $host_ --timeout 120
if ($LASTEXITCODE -ne 0) { throw '构建工具安装失败' }

# ---------- 3. jieba 单独装 ----------
# jieba 只有源码包，默认会开 build isolation 去默认源拉 setuptools 而卡死，
# 所以关掉隔离、直接用刚装好的 setuptools 构建。
Write-Host "`n[3/5] 安装 jieba（源码包，关闭构建隔离）" -ForegroundColor Yellow
& $py -m pip install jieba==0.42.1 --no-build-isolation -i $mirror --trusted-host $host_ --timeout 300
if ($LASTEXITCODE -ne 0) { throw 'jieba 安装失败' }

# ---------- 4. 其余依赖 ----------
Write-Host "`n[4/5] 安装后端依赖（LangChain / LangGraph / Chroma / fastembed 等）" -ForegroundColor Yellow
Write-Host '      约 150-250MB，首次 3-8 分钟，请耐心等待...'
& $py -m pip install -r (Join-Path $backend 'requirements.txt') -i $mirror --trusted-host $host_ --timeout 300
if ($LASTEXITCODE -ne 0) { throw '后端依赖安装失败' }

# ---------- 5. 前端 ----------
Write-Host "`n[5/5] 安装前端依赖" -ForegroundColor Yellow
$frontend = Join-Path $root 'frontend'
if (-not (Test-Path (Join-Path $frontend 'node_modules'))) {
    Push-Location $frontend
    npm install --no-audit --no-fund
    Pop-Location
}
Write-Host '  OK'

Write-Host "`n=== 安装完成 ===" -ForegroundColor Green
Write-Host '下一步：初始化索引（会下载 bge 嵌入模型约 90MB）'
Write-Host '  cd D:\rag\Zhiyan-Agent\backend'
Write-Host '  .\.venv\Scripts\python.exe scripts\bootstrap.py'
