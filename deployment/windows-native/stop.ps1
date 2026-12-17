# Stops the MIHWAR server started by start.ps1. Data stays in PostgreSQL and storage\.
. "$PSScriptRoot\common.ps1"
$id = Get-MihwarPid
if (-not $id) { Write-Host "[OK] MIHWAR is not running."; exit 0 }
# taskkill /T also stops the worker processes uvicorn started.
& taskkill.exe /PID $id /T /F | Out-Null
Start-Sleep -Seconds 1
if (Get-Process -Id $id -ErrorAction SilentlyContinue) { Write-Host "[X] Could not stop process $id" -ForegroundColor Red; exit 1 }
Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
Write-Host "[OK] MIHWAR stopped. Your data is kept." -ForegroundColor Green
