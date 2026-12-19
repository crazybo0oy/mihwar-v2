# Restarts MIHWAR from the in-app "update system" button: stop, then start (applies database updates).
# Started detached by the server (a one-off scheduled task), so it keeps running after the server stops.
# stop.ps1 and start.ps1 run in their own PowerShell with the output redirected by cmd.exe: redirecting inside
# PowerShell 5.1 turns the normal messages that python/alembic write to stderr into terminating errors.
. "$PSScriptRoot\common.ps1"
$ErrorActionPreference = "Continue"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$log = Join-Path $LogDir "restart.log"
$ps = Join-Path $PSHOME "powershell.exe"
function Log([string]$m) { "[$(Get-Date -Format s)] $m" | Out-File -Append -Encoding utf8 $log }
function Run([string]$script, [string]$extra = "") {
  & cmd.exe /d /c "`"$ps`" -NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\$script`" $extra >> `"$log`" 2>&1"
  return $LASTEXITCODE
}
Log "restart requested"
Start-Sleep -Seconds 2
$code = Run "stop.ps1"
if ($code -ne 0) { Log "stop failed (exit code $code)" }
$code = Run "start.ps1" "-NoBrowser"
if ($code -eq 0) { Log "restart finished" } else { Log "start failed (exit code $code): run start_mihwar_native.bat" }
