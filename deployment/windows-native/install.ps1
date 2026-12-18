# One-time setup of MIHWAR without Docker: Python environment, PostgreSQL database, native.env, schema.
# Safe to run again: it keeps an existing native.env, database and data.
param([string]$PgSuperUser = "postgres", [int]$PgPort = 5432)
. "$PSScriptRoot\common.ps1"
Set-Location $Root

function New-Secret([int]$len) {
  $chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789".ToCharArray()
  $bytes = New-Object byte[] $len
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] })
}

Write-Host "[1/6] Python"
$pyCmd = $null
foreach ($c in @(@("py", "-3.12"), @("py", "-3"), @("python"))) {
  try {
    $v = & $c[0] @($c | Select-Object -Skip 1) -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
    if ($LASTEXITCODE -eq 0 -and [version]$v -ge [version]"3.11") { $pyCmd = $c; break }
  } catch { }
}
if (-not $pyCmd) { throw "Python 3.11 or newer was not found. Install Python 3.12 from python.org (tick 'Add python.exe to PATH')." }
Write-Host "      using: $($pyCmd -join ' ') ($v)"

Write-Host "[2/6] PostgreSQL"
$psqlExe = Get-ChildItem "$env:ProgramFiles\PostgreSQL\*\bin\psql.exe" -ErrorAction SilentlyContinue |
  Sort-Object { [int]($_.Directory.Parent.Name -replace '\D', '') } -Descending | Select-Object -First 1
if (-not $psqlExe) { throw "PostgreSQL was not found in '$env:ProgramFiles\PostgreSQL'. Install PostgreSQL 16 (or newer) for Windows first." }
$pgBin = $psqlExe.Directory.FullName
$pgMajor = [int]($psqlExe.Directory.Parent.Name -replace '\D', '')
if ($pgMajor -lt 16) { throw "PostgreSQL $pgMajor found; version 16 or newer is required." }
Write-Host "      using: $pgBin"

Write-Host "[3/6] Settings file native.env"
$created = $false
if (-not (Test-Path $EnvFile)) {
  $dbPw = New-Secret 32
  $adminPw = (New-Secret 10) + "-" + (Get-Random -Minimum 10 -Maximum 99)
  $content = @"
# MIHWAR native (no Docker) settings. Generated $(Get-Date -Format s). Keep this file private; never share or sync it.
MIHWAR_ENVIRONMENT=development
MIHWAR_DATABASE_URL=postgresql+psycopg://mihwar2:$dbPw@127.0.0.1:$PgPort/mihwar2
MIHWAR_SECRET_KEY=$(New-Secret 48)
MIHWAR_COOKIE_SECURE=false
MIHWAR_SESSION_IDLE_MINUTES=30
MIHWAR_UPLOAD_MAX_MB=20
MIHWAR_STORAGE_DIR=$Root\storage
MIHWAR_FRONTEND_DIR=$Root\frontend
MIHWAR_PG_BIN=$pgBin
# 127.0.0.1 = this computer only. 0.0.0.0 = other computers on your network too (see docs\NATIVE_WINDOWS.md).
MIHWAR_BIND=127.0.0.1
MIHWAR_HTTP_PORT=8081
# Keep backups outside OneDrive and outside the project folder.
MIHWAR_BACKUP_DIR=C:\MIHWAR2-Backups
MIHWAR_INITIAL_ADMIN_USERNAME=admin
MIHWAR_INITIAL_ADMIN_PASSWORD=$adminPw
"@
  [System.IO.File]::WriteAllText($EnvFile, $content, (New-Object System.Text.UTF8Encoding($false)))
  $created = $true
  Write-Host "      created with new random secrets"
} else { Write-Host "      kept the existing file" }
$vals = Read-NativeEnv
$db = Get-DbParts $vals

Write-Host "[4/6] Python packages (first time takes a few minutes)"
if (-not (Test-Path $Py)) {
  & $pyCmd[0] @($pyCmd | Select-Object -Skip 1) -m venv $Venv
  if ($LASTEXITCODE -ne 0) { throw "Could not create the Python environment" }
}
& $Py -m pip install --disable-pip-version-check -q -r (Join-Path $Backend "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install failed (check the internet connection)" }

Write-Host "[5/6] Database"
$sec = Read-Host "      Password of the PostgreSQL '$PgSuperUser' account (chosen when PostgreSQL was installed)" -AsSecureString
$superPw = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
$env:PGPASSWORD = $superPw
try {
  $q = { param($sql) & (Join-Path $pgBin "psql.exe") -h $db.Host -p $db.Port -U $PgSuperUser -d postgres -tAX -v ON_ERROR_STOP=1 -c $sql }
  $hasRole = & $q "SELECT 1 FROM pg_roles WHERE rolname = '$($db.User)'"
  if ($LASTEXITCODE -ne 0) { throw "Could not connect to PostgreSQL as '$PgSuperUser' (wrong password or service not running)" }
  if ("$hasRole".Trim() -ne "1") {
    & $q "CREATE ROLE $($db.User) LOGIN CREATEDB PASSWORD '$($db.Password)'" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not create the database user" }
    Write-Host "      created user $($db.User)"
  } elseif ($created) {
    # A fresh native.env carries a new password: align the existing user with it.
    & $q "ALTER ROLE $($db.User) LOGIN CREATEDB PASSWORD '$($db.Password)'" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not update the database user" }
  }
  $hasDb = & $q "SELECT 1 FROM pg_database WHERE datname = '$($db.Name)'"
  if ("$hasDb".Trim() -ne "1") {
    & $q "CREATE DATABASE $($db.Name) OWNER $($db.User) ENCODING 'UTF8' TEMPLATE template0" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not create the database" }
    Write-Host "      created database $($db.Name)"
  } else { Write-Host "      database $($db.Name) already exists (kept)" }
} finally {
  Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
  $superPw = $null
}

Write-Host "[6/6] Schema and reference data"
foreach ($d in "storage\uploads", "storage\reports", "storage\branding", "logs", "run") {
  New-Item -ItemType Directory -Force -Path (Join-Path $Root $d) | Out-Null
}
Set-ProcessEnv $vals
Invoke-Backend @("-m", "alembic", "upgrade", "head")
Invoke-Backend @("-m", "app.cli", "bootstrap")

# The temporary administrator password is needed only for the very first start: show it once, then remove it.
if ($vals.ContainsKey("MIHWAR_INITIAL_ADMIN_PASSWORD") -and $vals["MIHWAR_INITIAL_ADMIN_PASSWORD"]) {
  Write-Host ""
  Write-Host "Initial administrator -> username: $($vals['MIHWAR_INITIAL_ADMIN_USERNAME'])   temporary password: $($vals['MIHWAR_INITIAL_ADMIN_PASSWORD'])" -ForegroundColor Yellow
  Write-Host "Write it down now. You must change it at first login. It is not stored anywhere after this window." -ForegroundColor Yellow
  Write-Host "(If the database already had users, this password is not used: keep your existing one.)"
  $kept = [System.IO.File]::ReadAllLines($EnvFile) | Where-Object { -not $_.StartsWith("MIHWAR_INITIAL_ADMIN_PASSWORD=") }
  [System.IO.File]::WriteAllLines($EnvFile, $kept, (New-Object System.Text.UTF8Encoding($false)))
}
Write-Host ""
Write-Host "[OK] Installation complete. Start MIHWAR with start_mihwar_native.bat" -ForegroundColor Green
