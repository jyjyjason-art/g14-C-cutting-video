$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

$PythonExe = Join-Path $ScriptDir ".venv\Scripts\python.exe"
if (!(Test-Path -LiteralPath $PythonExe)) {
    Write-Host "Missing .venv. Run these commands first:"
    Write-Host "python -m venv .venv"
    Write-Host ".\.venv\Scripts\python.exe -m pip install -r requirements.txt"
    Write-Host ".\.venv\Scripts\python.exe -m playwright install chromium"
    exit 1
}

$Existing = Get-CimInstance Win32_Process |
    Where-Object {
        $_.CommandLine -match "run_publish\.py" -and
        $_.CommandLine -match "--slots all" -and
        $_.CommandLine -match "--keep-open"
    } |
    Select-Object -ExpandProperty CommandLine

if ($Existing) {
    Write-Host "A full-slot publish automation is already running."
    Write-Host "Review the open browser tabs first. Stop the old process before rerunning."
    Write-Host ""
    $Existing | ForEach-Object { Write-Host $_ }
    exit 0
}

New-Item -ItemType Directory -Force -Path "artifacts" | Out-Null
$LogPath = Join-Path "artifacts" ("one_click_win_{0}.log" -f (Get-Date -Format "yyyyMMdd_HHmmss"))

Write-Host "Douyin 01..10 Windows run"
Write-Host "Project: $ScriptDir"
Write-Host "Log: $LogPath"
Write-Host ""

Write-Host "Step 1/3: sync publish mapping"
& $PythonExe "sync_publish_mapping.py" 2>&1 | Tee-Object -FilePath $LogPath -Append
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Step 2/3: precheck and fix schedule times"
& $PythonExe "precheck_batch.py" "--apply-time-fixes" 2>&1 | Tee-Object -FilePath $LogPath -Append
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "Step 3/3: run slots 01..10 and keep browser open"
Write-Host "Safety: dry_run stops before final publish."
Write-Host ""

$RunArgs = @("run_publish.py", "--slots", "all", "--keep-open")
$CdpUrl = $env:DOUYIN_CDP_URL
if (!$CdpUrl) {
    try {
        Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:9222/json/version" -TimeoutSec 3 | Out-Null
        $CdpUrl = "http://127.0.0.1:9222"
    } catch {
        Write-Host "Chrome CDP port 9222 was not detected."
        Write-Host "Run the Chrome debug launcher first, then log in to Douyin Creator Center."
        exit 1
    }
}

$RunArgs += @("--cdp-url", $CdpUrl, "--require-cdp")
Write-Host "Using Chrome CDP: $CdpUrl"

$env:PYTHONUNBUFFERED = "1"
& $PythonExe $RunArgs 2>&1 | Tee-Object -FilePath $LogPath -Append
exit $LASTEXITCODE
