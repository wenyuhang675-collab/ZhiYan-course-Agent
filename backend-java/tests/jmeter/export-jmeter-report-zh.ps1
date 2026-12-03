param(
    [Parameter(Mandatory = $true)]
    [string]$ReportDir,
    [string]$JtlFile = ""
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $ReportDir)) {
    throw "Report directory not found: $ReportDir"
}

$statisticsFile = Join-Path $ReportDir "statistics.json"
if (-not (Test-Path $statisticsFile)) {
    throw "statistics.json not found: $statisticsFile"
}

$stats = Get-Content -Raw -Encoding UTF8 $statisticsFile | ConvertFrom-Json

$rows = @()
foreach ($item in $stats.PSObject.Properties) {
    $name = if ($item.Name -eq "Total") { "总计" } else { $item.Name }
    $value = $item.Value
    $rows += [pscustomobject]@{
        display_name = $name
        sample_count = [int]$value.sampleCount
        error_count = [int]$value.errorCount
        error_pct = [double]$value.errorPct
        mean_res_time = [double]$value.meanResTime
        median_res_time = [double]$value.medianResTime
        min_res_time = [double]$value.minResTime
        max_res_time = [double]$value.maxResTime
        p90_res_time = [double]$value.pct1ResTime
        p95_res_time = [double]$value.pct2ResTime
        p99_res_time = [double]$value.pct3ResTime
        throughput = [double]$value.throughput
        received_kb_per_sec = [double]$value.receivedKBytesPerSec
        sent_kb_per_sec = [double]$value.sentKBytesPerSec
    }
}

$jsonOut = Join-Path $ReportDir "statistics-zh.json"
$csvOut = Join-Path $ReportDir "statistics-zh.csv"
$mdOut = Join-Path $ReportDir "summary-zh.md"

$zhRows = $rows | ForEach-Object {
    [pscustomobject]@{
        '接口或事务' = $_.display_name
        '样本数' = $_.sample_count
        '错误数' = $_.error_count
        '错误率百分比' = $_.error_pct
        '平均响应时间毫秒' = $_.mean_res_time
        '中位响应时间毫秒' = $_.median_res_time
        '最小响应时间毫秒' = $_.min_res_time
        '最大响应时间毫秒' = $_.max_res_time
        'P90响应时间毫秒' = $_.p90_res_time
        'P95响应时间毫秒' = $_.p95_res_time
        'P99响应时间毫秒' = $_.p99_res_time
        '吞吐量每秒请求数' = $_.throughput
        '每秒接收KB' = $_.received_kb_per_sec
        '每秒发送KB' = $_.sent_kb_per_sec
    }
}

$zhRows | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 $jsonOut
$zhRows | Export-Csv -Path $csvOut -Encoding UTF8 -NoTypeInformation

$summaryLines = @()
$summaryLines += "# JMeter 中文统计摘要"
$summaryLines += ""
$summaryLines += "| 接口或事务 | 样本数 | 错误数 | 错误率% | 平均响应时间ms | P90ms | P95ms | P99ms | 吞吐量req/s |"
$summaryLines += "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
foreach ($row in $rows) {
    $summaryLines += "| $($row.display_name) | $($row.sample_count) | $($row.error_count) | $([math]::Round($row.error_pct, 2)) | $([math]::Round($row.mean_res_time, 2)) | $([math]::Round($row.p90_res_time, 2)) | $([math]::Round($row.p95_res_time, 2)) | $([math]::Round($row.p99_res_time, 2)) | $([math]::Round($row.throughput, 2)) |"
}
$summaryLines | Set-Content -Encoding UTF8 $mdOut

if (-not [string]::IsNullOrWhiteSpace($JtlFile) -and (Test-Path $JtlFile)) {
    $jtlCsvOut = [System.IO.Path]::ChangeExtension($JtlFile, $null) + "-zh.csv"
    $rawRows = Import-Csv -Path $JtlFile
    $translatedRawRows = foreach ($row in $rawRows) {
        $timeText = $row.timeStamp
        if ($row.timeStamp -match '^\d+$') {
            try {
                $timeText = [DateTimeOffset]::FromUnixTimeMilliseconds([int64]$row.timeStamp).ToLocalTime().ToString("yyyy-MM-dd HH:mm:ss.fff")
            } catch {
                $timeText = $row.timeStamp
            }
        }

        [pscustomobject]@{
            '时间戳' = $timeText
            '耗时毫秒' = $row.elapsed
            '请求名称' = $row.label
            '响应码' = $row.responseCode
            '响应信息' = $row.responseMessage
            '线程名称' = $row.threadName
            '数据类型' = $row.dataType
            '是否成功' = $row.success
            '失败信息' = $row.failureMessage
            '响应字节数' = $row.bytes
            '发送字节数' = $row.sentBytes
            '当前线程组线程数' = $row.grpThreads
            '全部线程数' = $row.allThreads
            '请求地址' = $row.URL
            '延迟毫秒' = $row.Latency
            '空闲时间毫秒' = $row.IdleTime
            '连接时间毫秒' = $row.Connect
        }
    }

    $translatedRawRows | Export-Csv -Path $jtlCsvOut -Encoding UTF8 -NoTypeInformation
}

Write-Host "Chinese report files generated:"
Write-Host "  $jsonOut"
Write-Host "  $csvOut"
Write-Host "  $mdOut"
