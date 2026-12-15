# Waits until MIHWAR answers on its health endpoint.
param([int]$Port = 8080, [int]$TimeoutSec = 180)
$deadline = (Get-Date).AddSeconds($TimeoutSec)
while ((Get-Date) -lt $deadline) {
  try {
    $r = Invoke-WebRequest -Uri "http://localhost:$Port/api/health" -UseBasicParsing -TimeoutSec 5
    if ($r.StatusCode -eq 200) { exit 0 }
  } catch { }
  Start-Sleep -Seconds 3
}
exit 1
