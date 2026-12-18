# Registers (or removes with -Remove) a Windows task that starts MIHWAR when you log on.
param([switch]$Remove)
. "$PSScriptRoot\common.ps1"
$name = "MIHWAR2"
if ($Remove) {
  Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction SilentlyContinue
  Write-Host "[OK] Automatic start removed."
  exit 0
}
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
  -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSScriptRoot\start.ps1`" -NoBrowser"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit 0
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Host "[OK] MIHWAR will start automatically when $env:USERNAME logs on." -ForegroundColor Green
