param(
    [switch]$Gui,
    [string]$Protocol = "http",
    [string]$TargetHost = "localhost",
    [int]$Port = 8081,
    [int]$Threads = 1500,
    [int]$RampUp = 100,
    [int]$Loops = 10,
    [string]$TestPlan = "",
    [string]$OutputRoot = "",
    [ValidateSet("", "HighConcurrency", "HighRequests")]
    [string]$Scenario = ""
)

$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$jmeterBat = Join-Path $projectRoot "tools\apache-jmeter-5.6.3\bin\jmeter.bat"
$zhExporter = Join-Path $PSScriptRoot "export-jmeter-report-zh.ps1"

if (-not (Test-Path $jmeterBat)) {
    throw "JMeter not found: $jmeterBat"
}

if ([string]::IsNullOrWhiteSpace($TestPlan)) {
    $TestPlan = Join-Path $PSScriptRoot "backend-api-performance.jmx"
}

if (-not (Test-Path $TestPlan)) {
    throw "Test plan not found: $TestPlan"
}

if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $OutputRoot = Join-Path $PSScriptRoot "runs"
}

New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$resultsFile = Join-Path $OutputRoot "results-$timestamp.jtl"
$reportDir = Join-Path $OutputRoot "report-$timestamp"

if ($Scenario -eq "HighConcurrency") {
    Write-Host "Scenario: High Concurrency (1500+ threads)" -ForegroundColor Cyan
    $Threads = 1500
    $RampUp = 100
    $Loops = 5
} elseif ($Scenario -eq "HighRequests") {
    Write-Host "Scenario: High Requests (massive total requests)" -ForegroundColor Cyan
    $Threads = 200
    $RampUp = 30
    $Loops = 50
}

$commonArgs = @(
    "-t", $TestPlan,
    "-Jprotocol=$Protocol",
    "-Jhost=$TargetHost",
    "-Jport=$Port",
    "-Jthreads=$Threads",
    "-Jramp_up=$RampUp",
    "-Jloops=$Loops"
)

if ($Gui) {
    Write-Host "Starting JMeter GUI..."
    Write-Host "Test plan: $TestPlan"
    & $jmeterBat @commonArgs
    exit $LASTEXITCODE
}

Write-Host "Running JMeter in non-GUI mode..." -ForegroundColor Green
Write-Host "Test plan:   $TestPlan"
Write-Host "Threads:     $Threads"
Write-Host "Ramp-up:     $RampUp sec"
Write-Host "Loops:       $Loops"
Write-Host "Results JTL: $resultsFile"
Write-Host "HTML report: $reportDir"

$nonGuiArgs = @(
    "-n",
    "-l", $resultsFile,
    "-e",
    "-o", $reportDir
) + $commonArgs

& $jmeterBat @nonGuiArgs
$exitCode = $LASTEXITCODE

Write-Host "JMeter exit code: $exitCode"
if ($exitCode -eq 0) {
    if ((Test-Path $zhExporter) -and (Test-Path $reportDir)) {
        & $zhExporter -ReportDir $reportDir -JtlFile $resultsFile
    }
    Write-Host "Done."
}

exit $exitCode
