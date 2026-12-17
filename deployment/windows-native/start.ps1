# Starts MIHWAR without Docker: applies pending migrations, then runs the server in the background.
param([switch]$NoBrowser)
. "$PSScriptRoot\common.ps1"
Set-Location $Root
if (-not (Test-Path $Py)) { throw "MIHWAR is not installed yet. Run install_mihwar_native.bat first." }
$vals = Read-NativeEnv
$port = $vals["MIHWAR_HTTP_PORT"]; if (-not $port) { $port = "8081" }
$bind = $vals["MIHWAR_BIND"]; if (-not $bind) { $bind = "127.0.0.1" }

if (Get-MihwarPid) {
  Write-Host "[OK] MIHWAR is already running at http://localhost:$port"
} else {
  foreach ($d in "logs", "run") { New-Item -ItemType Directory -Force -Path (Join-Path $Root $d) | Out-Null }
  Set-ProcessEnv $vals
  Write-Host "[..] Applying database updates"
  Invoke-Backend @("-m", "alembic", "upgrade", "head")
  Invoke-Backend @("-m", "app.cli", "bootstrap")

  Write-Host "[..] Starting the server"
  $stamp = Get-Date -Format "yyyyMMdd"
  $out = Join-Path $LogDir "mihwar-$stamp.log"
  $err = Join-Path $LogDir "mihwar-$stamp.err.log"
  # One worker: enough for a small team and keeps the due-date reminders from running twice.
  $hidden = @{}
  if ($PSVersionTable.PSEdition -ne "Core" -or $IsWindows) { $hidden["WindowStyle"] = "Hidden" }
  $p = Start-Process -FilePath $Py -WorkingDirectory $Backend -PassThru @hidden `
    -RedirectStandardOutput $out -RedirectStandardError $err `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", $bind, "--port", $port, "--workers", "1")
  [System.IO.File]::WriteAllText($PidFile, "$($p.Id)")

  if (-not (Wait-MihwarReady $port)) {
    Write-Host "[X] MIHWAR did not become ready. See $err" -ForegroundColor Red
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    exit 1
  }
  # Delete old logs (older than 30 days).
  Get-ChildItem $LogDir -Filter "mihwar-*.log" | Where-Object { $_.LastWriteTime -lt (Get-Date).AddDays(-30) } | Remove-Item -Force
  Write-Host "[OK] MIHWAR is running at http://localhost:$port" -ForegroundColor Green
  if ($bind -ne "127.0.0.1") { Write-Host "     Other computers on the network: http://$($env:COMPUTERNAME):$port" }
}
if (Test-Path (Join-Path $Root "initial-admin-password.txt")) {
  Write-Host "[!] initial-admin-password.txt still exists. Delete it once you have changed the admin password." -ForegroundColor Yellow
}
if (-not $NoBrowser) { Start-Process "http://localhost:$port" }
