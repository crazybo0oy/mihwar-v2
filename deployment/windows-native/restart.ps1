# Restarts MIHWAR from the in-app "update system" button: stop, then start (applies database updates).
# Started detached by the server, so it keeps running after the server stops.
. "$PSScriptRoot\common.ps1"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$log = Join-Path $LogDir "restart.log"
"[$(Get-Date -Format s)] restart requested" | Out-File -Append -Encoding utf8 $log
Start-Sleep -Seconds 2
& "$PSScriptRoot\stop.ps1" *>> $log
& "$PSScriptRoot\start.ps1" -NoBrowser *>> $log
"[$(Get-Date -Format s)] restart finished" | Out-File -Append -Encoding utf8 $log
