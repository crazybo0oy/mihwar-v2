# MIHWAR restore on Windows from a folder made by backup_mihwar.bat (or the Linux scripts).
# Replaces ALL current data; a safety backup of the current state is taken first.
param([string]$Root = (Resolve-Path "$PSScriptRoot\..\..").Path, [string]$From = "")
$ErrorActionPreference = "Stop"
Set-Location $Root
if (-not $From) {
  $list = Get-ChildItem (Join-Path $Root "backups") -Directory -Filter "mihwar-*" -ErrorAction SilentlyContinue | Sort-Object Name -Descending
  if (-not $list) { throw "No backups found in $Root\backups" }
  Write-Host "Available backups (newest first):"
  for ($i = 0; $i -lt [Math]::Min(15, $list.Count); $i++) { Write-Host ("  [{0}] {1}" -f ($i + 1), $list[$i].Name) }
  $n = Read-Host "Number of the backup to restore"
  $From = $list[[int]$n - 1].FullName
}
foreach ($f in "database.dump", "storage.tar.gz") { if (-not (Test-Path (Join-Path $From $f))) { throw "$From is not a MIHWAR backup" } }
$sumFile = Join-Path $From "SHA256SUMS"
if (Test-Path $sumFile) {
  foreach ($line in Get-Content $sumFile) {
    $parts = $line -split "\s+"; if ($parts.Count -lt 2) { continue }
    $h = (Get-FileHash -Algorithm SHA256 (Join-Path $From $parts[1])).Hash.ToLower()
    if ($h -ne $parts[0]) { throw "Checksum mismatch for $($parts[1])" }
  }
}
Write-Host "This replaces ALL current MIHWAR data with: $From" -ForegroundColor Yellow
Write-Host "سيتم استبدال جميع بيانات النظام الحالية بهذه النسخة." -ForegroundColor Yellow
$answer = Read-Host "Type RESTORE to continue"
if ($answer -ne "RESTORE") { Write-Host "Cancelled."; exit 1 }

Write-Host "[..] Safety backup of the current state"
& "$PSScriptRoot\backup.ps1" -Root $Root -Keep 1000 -Dest (Join-Path $Root "backups\before-restore")

Write-Host "[..] Stopping application (database stays up)"
docker compose stop web backend
docker compose cp (Join-Path $From "database.dump") db:/tmp/mihwar-restore.dump
# No double quotes inside native arguments: Windows PowerShell 5.1 strips them.
docker compose exec -T db sh -c 'dropdb -U $POSTGRES_USER --if-exists --force $POSTGRES_DB && createdb -U $POSTGRES_USER -O $POSTGRES_USER $POSTGRES_DB && pg_restore -U $POSTGRES_USER -d $POSTGRES_DB --no-owner --exit-on-error /tmp/mihwar-restore.dump; rc=$?; rm -f /tmp/mihwar-restore.dump; exit $rc'
if ($LASTEXITCODE -ne 0) { throw "Database restore failed. The safety backup is in backups\before-restore." }

Write-Host "[..] Restoring files"
$storage = Join-Path $Root "storage"
foreach ($d in "uploads", "branding") {
  $p = Join-Path $storage $d
  if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}
tar -xzf (Join-Path $From "storage.tar.gz") -C $storage
if ($LASTEXITCODE -ne 0) { throw "File restore failed. The safety backup is in backups\before-restore." }

Write-Host "[..] Starting application"
docker compose up -d backend web
Write-Host "[OK] Restore complete." -ForegroundColor Green
