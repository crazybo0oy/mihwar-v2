# MIHWAR native backup: database dump + uploaded files, verified, into MIHWAR_BACKUP_DIR\mihwar-<UTC stamp>.
# Written to a ".partial" folder first and renamed only when everything succeeded, so a failed run
# never counts as a backup and never pushes a good one out of the rotation.
param([int]$Keep = 14, [string]$Dest = "", [string]$Prefix = "mihwar")
. "$PSScriptRoot\common.ps1"
Set-Location $Root
$vals = Read-NativeEnv
if (-not $Dest) { $Dest = $vals["MIHWAR_BACKUP_DIR"] }
if (-not $Dest) { $Dest = "C:\MIHWAR2-Backups" }
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
$stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMdd-HHmmss")
$final = Join-Path $Dest "$Prefix-$stamp"
$work = "$final.partial"
New-Item -ItemType Directory -Force -Path $work | Out-Null
try {
  Write-Host "[..] Database dump"
  $dump = Join-Path $work "database.dump"
  Invoke-PgTool $vals "pg_dump" @("-Fc", "--no-owner", "-f", $dump)
  & (Get-PgTool $vals "pg_restore") --list $dump | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "the dump file could not be read back" }

  Write-Host "[..] Files (uploads, branding)"
  $storage = Join-Path $Root "storage"
  foreach ($d in "uploads", "branding") { New-Item -ItemType Directory -Force -Path (Join-Path $storage $d) | Out-Null }
  & tar.exe -czf (Join-Path $work "storage.tar.gz") -C $storage uploads branding
  if ($LASTEXITCODE -ne 0) { throw "tar failed" }

  $rev = (Invoke-PgTool $vals "psql" @("-tAX", "-c", "SELECT version_num FROM alembic_version") | Out-String).Trim()
  $info = "system=MIHWAR`ncreated_utc=$stamp`nschema_revision=$rev`nsource=backup_mihwar_native.bat`n"
  [System.IO.File]::WriteAllText((Join-Path $work "backup-info.txt"), $info)
  $sums = foreach ($f in "database.dump", "storage.tar.gz") {
    (Get-FileHash -Algorithm SHA256 (Join-Path $work $f)).Hash.ToLower() + "  " + $f
  }
  [System.IO.File]::WriteAllText((Join-Path $work "SHA256SUMS"), ($sums -join "`n") + "`n")
  Rename-Item $work (Split-Path $final -Leaf)
} catch {
  Write-Host "[X] Backup failed: $($_.Exception.Message)" -ForegroundColor Red
  Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
  exit 1
}

# Rotation counts complete backups of this kind only.
Get-ChildItem $Dest -Directory -Filter "$Prefix-*" | Where-Object { $_.Name -notlike "*.partial" } |
  Sort-Object Name -Descending | Select-Object -Skip $Keep |
  ForEach-Object { Write-Host "[..] Removing old backup $($_.Name)"; Remove-Item -Recurse -Force $_.FullName }
Write-Host "[OK] Backup complete: $final" -ForegroundColor Green
