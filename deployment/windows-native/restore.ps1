# MIHWAR native restore from a backup folder (made by the native or the Docker backup scripts).
# Order of work, so that a failure never leaves you without a database:
#   1. verify the backup (checksums are required)   2. safety backup of the current state
#   3. restore into a NEW temporary database         4. only then swap it in (the old one is kept until success)
param([Parameter(Mandatory = $true)][string]$BackupDir, [switch]$Force)
. "$PSScriptRoot\common.ps1"
Set-Location $Root
$vals = Read-NativeEnv
$db = Get-DbParts $vals
$port = $vals["MIHWAR_HTTP_PORT"]; if (-not $port) { $port = "8081" }
$BackupDir = (Resolve-Path $BackupDir).Path
$dump = Join-Path $BackupDir "database.dump"
$files = Join-Path $BackupDir "storage.tar.gz"
$sumsFile = Join-Path $BackupDir "SHA256SUMS"

Write-Host "[1/5] Checking the backup"
foreach ($f in $dump, $files) { if (-not (Test-Path $f)) { throw "Missing file in the backup: $f" } }
if (Test-Path $sumsFile) {
  $listed = @{}
  foreach ($line in [System.IO.File]::ReadAllLines($sumsFile)) {
    $parts = $line -split '\s+', 2
    if ($parts.Count -eq 2) { $listed[$parts[1].Trim()] = $parts[0].Trim().ToLower() }
  }
  foreach ($n in "database.dump", "storage.tar.gz") {
    if (-not $listed.ContainsKey($n)) { throw "$n is not listed in SHA256SUMS: refusing to restore" }
    $actual = (Get-FileHash -Algorithm SHA256 (Join-Path $BackupDir $n)).Hash.ToLower()
    if ($actual -ne $listed[$n]) { throw "$n is damaged (checksum mismatch): refusing to restore" }
  }
  Write-Host "      checksums OK"
} elseif (-not $Force) {
  throw "SHA256SUMS is missing, so the backup cannot be verified. Use -Force only if you are sure."
} else { Write-Host "      [!] SHA256SUMS missing - continuing because -Force was given" -ForegroundColor Yellow }
& (Get-PgTool $vals "pg_restore") --list $dump | Out-Null
if ($LASTEXITCODE -ne 0) { throw "database.dump cannot be read" }

# Refuse a backup made by a newer version of MIHWAR than this one.
$infoFile = Join-Path $BackupDir "backup-info.txt"
if (Test-Path $infoFile) {
  $rev = ([System.IO.File]::ReadAllLines($infoFile) | Where-Object { $_ -like "schema_revision=*" }) -replace '^schema_revision=', ''
  if ($rev) {
    Set-ProcessEnv $vals
    Push-Location $Backend
    try { $known = & $Py -m alembic history 2>$null | Out-String } finally { Pop-Location }
    if ($known -notmatch [regex]::Escape($rev)) {
      throw "The backup comes from a newer MIHWAR (schema $rev). Update MIHWAR first, then restore."
    }
  }
}

Write-Host "[2/5] Stopping MIHWAR and taking a safety backup of the current state"
& "$PSScriptRoot\stop.ps1"
& "$PSScriptRoot\backup.ps1" -Prefix "before-restore" -Keep 5
if ($LASTEXITCODE -ne 0) { throw "Safety backup failed: nothing was changed." }

Write-Host "[3/5] Restoring into a temporary database"
$tmp = "$($db.Name)_restore_tmp"
$old = "$($db.Name)_old_" + (Get-Date).ToUniversalTime().ToString("yyyyMMddHHmmss")
Invoke-PgTool $vals "dropdb" @("--if-exists", $tmp)
Invoke-PgTool $vals "createdb" @("-O", $db.User, "-E", "UTF8", "-T", "template0", $tmp)
try {
  Invoke-PgTool $vals "pg_restore" @("--no-owner", "--role=$($db.User)", "--single-transaction", "--exit-on-error", $dump) -Database $tmp
} catch {
  Invoke-PgTool $vals "dropdb" @("--if-exists", $tmp)
  throw "Restore failed; your current database was NOT changed. Start MIHWAR again with start_mihwar_native.bat. ($($_.Exception.Message))"
}

Write-Host "[4/5] Switching to the restored database and files"
Invoke-PgTool $vals "psql" @("-v", "ON_ERROR_STOP=1", "-c", "ALTER DATABASE $($db.Name) RENAME TO $old") -Database "postgres"
Invoke-PgTool $vals "psql" @("-v", "ON_ERROR_STOP=1", "-c", "ALTER DATABASE $tmp RENAME TO $($db.Name)") -Database "postgres"

$storage = Join-Path $Root "storage"
$staging = Join-Path $storage ".restore-tmp"
Remove-Item -Recurse -Force $staging -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $staging | Out-Null
& tar.exe -xzf $files -C $staging
if ($LASTEXITCODE -ne 0) { throw "Could not unpack the files. The previous database is kept as '$old'." }
foreach ($d in "uploads", "branding") {
  $cur = Join-Path $storage $d
  if (Test-Path $cur) { Rename-Item $cur "$d.old-$old" }
  $new = Join-Path $staging $d
  if (Test-Path $new) { Move-Item $new $cur } else { New-Item -ItemType Directory -Force -Path $cur | Out-Null }
}
Remove-Item -Recurse -Force $staging -ErrorAction SilentlyContinue

Write-Host "[5/5] Starting MIHWAR"
& "$PSScriptRoot\start.ps1" -NoBrowser
if ($LASTEXITCODE -ne 0) {
  Write-Host "[X] MIHWAR did not start after the restore." -ForegroundColor Red
  Write-Host "    Your previous database is kept as '$old' and your previous files as storage\*.old-$old" -ForegroundColor Red
  Write-Host "    A safety backup is in the before-restore-* folder in $($vals['MIHWAR_BACKUP_DIR'])." -ForegroundColor Red
  exit 1
}
# Everything works: remove the previous copies.
Invoke-PgTool $vals "dropdb" @("--if-exists", $old)
Get-ChildItem $storage -Directory -Filter "*.old-$old" | Remove-Item -Recurse -Force
Write-Host "[OK] Restore complete." -ForegroundColor Green
