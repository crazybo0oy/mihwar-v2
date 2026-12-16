# MIHWAR backup on Windows: database dump + protected files into backups\mihwar-<UTC stamp>.
# Called by backup_mihwar.bat. Keeps the newest $Keep backups.
param([string]$Root = (Resolve-Path "$PSScriptRoot\..\..").Path, [int]$Keep = 14, [string]$Dest = "")
$ErrorActionPreference = "Stop"
Set-Location $Root
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd-HHmmss")
if (-not $Dest) { $Dest = Join-Path $Root "backups" }
$target = Join-Path $Dest "mihwar-$stamp"
New-Item -ItemType Directory -Force -Path $target | Out-Null

Write-Host "[..] Database dump"
# No double quotes inside native arguments: Windows PowerShell 5.1 strips them.
docker compose exec -T db sh -c 'pg_dump -U $POSTGRES_USER -d $POSTGRES_DB -Fc --no-owner -f /tmp/mihwar-backup.dump && pg_restore --list /tmp/mihwar-backup.dump > /dev/null'
if ($LASTEXITCODE -ne 0) { throw "pg_dump failed" }
docker compose cp db:/tmp/mihwar-backup.dump (Join-Path $target "database.dump")
if ($LASTEXITCODE -ne 0) { throw "copy of the dump failed" }
docker compose exec -T db rm -f /tmp/mihwar-backup.dump | Out-Null

Write-Host "[..] Files (uploads, branding)"
foreach ($d in "uploads", "branding") { New-Item -ItemType Directory -Force -Path (Join-Path $Root "storage\$d") | Out-Null }
tar -czf (Join-Path $target "storage.tar.gz") -C (Join-Path $Root "storage") uploads branding
if ($LASTEXITCODE -ne 0) { throw "tar failed" }

$rev = (docker compose exec -T db sh -c "psql -U `$POSTGRES_USER -d `$POSTGRES_DB -tAc 'SELECT version_num FROM alembic_version'").Trim()
$info = "system=MIHWAR`ncreated_utc=$stamp`nschema_revision=$rev`nsource=backup_mihwar.bat`n"
[System.IO.File]::WriteAllText((Join-Path $target "backup-info.txt"), $info)
$sums = foreach ($f in "database.dump", "storage.tar.gz") {
  (Get-FileHash -Algorithm SHA256 (Join-Path $target $f)).Hash.ToLower() + "  " + $f
}
[System.IO.File]::WriteAllText((Join-Path $target "SHA256SUMS"), ($sums -join "`n") + "`n")

Get-ChildItem $Dest -Directory -Filter "mihwar-*" | Sort-Object Name -Descending | Select-Object -Skip $Keep |
  ForEach-Object { Write-Host "[..] Removing old backup $($_.Name)"; Remove-Item -Recurse -Force $_.FullName }
Write-Host "[OK] Backup complete: $target" -ForegroundColor Green
