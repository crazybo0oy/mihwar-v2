# Shared helpers for running MIHWAR natively on Windows (no Docker). Dot-source this file.
$ErrorActionPreference = "Stop"
$script:Root = (Resolve-Path "$PSScriptRoot\..\..").Path
$script:EnvFile = Join-Path $Root "native.env"
$script:Venv = Join-Path $Root ".venv-native"
$script:Py = Join-Path $Venv "Scripts\python.exe"
$script:Backend = Join-Path $Root "backend"
$script:RunDir = Join-Path $Root "run"
$script:PidFile = Join-Path $RunDir "mihwar.pid"
$script:LogDir = Join-Path $Root "logs"

function Read-NativeEnv {
  if (-not (Test-Path $EnvFile)) { throw "native.env not found. Run install_mihwar_native.bat first." }
  $vals = @{}
  foreach ($line in [System.IO.File]::ReadAllLines($EnvFile)) {
    $t = $line.Trim()
    if (-not $t -or $t.StartsWith("#") -or -not $t.Contains("=")) { continue }
    $i = $t.IndexOf("=")
    $vals[$t.Substring(0, $i).Trim()] = $t.Substring($i + 1).Trim()
  }
  return $vals
}

function Set-ProcessEnv($vals) {
  foreach ($k in $vals.Keys) { [Environment]::SetEnvironmentVariable($k, $vals[$k], "Process") }
}

function Get-DbParts($vals) {
  # postgresql+psycopg://user:password@host:port/dbname
  $m = [regex]::Match($vals["MIHWAR_DATABASE_URL"], '^postgresql\+psycopg://([^:]+):([^@]+)@([^:/]+):(\d+)/(.+)$')
  if (-not $m.Success) { throw "MIHWAR_DATABASE_URL has an unexpected format" }
  return @{ User = $m.Groups[1].Value; Password = [uri]::UnescapeDataString($m.Groups[2].Value);
            Host = $m.Groups[3].Value; Port = $m.Groups[4].Value; Name = $m.Groups[5].Value }
}

function Get-PgTool($vals, [string]$tool) {
  $exe = Join-Path $vals["MIHWAR_PG_BIN"] "$tool.exe"
  if (-not (Test-Path $exe)) { throw "PostgreSQL tool not found: $exe (check MIHWAR_PG_BIN in native.env)" }
  return $exe
}

# Runs a PostgreSQL client tool as the application user; the password is passed only to that process.
function Invoke-PgTool($vals, [string]$tool, [string[]]$ToolArgs, [string]$Database = "") {
  $db = Get-DbParts $vals
  if (-not $Database) { $Database = $db.Name }
  $exe = Get-PgTool $vals $tool
  $env:PGPASSWORD = $db.Password
  try {
    $common = @("-h", $db.Host, "-p", $db.Port, "-U", $db.User)
    if ($tool -in @("psql", "pg_dump", "pg_restore")) { $common += @("-d", $Database) }
    & $exe @common @ToolArgs
    if ($LASTEXITCODE -ne 0) { throw "$tool failed (exit code $LASTEXITCODE)" }
  } finally { Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue }
}

function Get-MihwarPid {
  if (-not (Test-Path $PidFile)) { return $null }
  $id = [int]([System.IO.File]::ReadAllText($PidFile).Trim())
  if (Get-Process -Id $id -ErrorAction SilentlyContinue) { return $id }
  Remove-Item $PidFile -Force
  return $null
}

function Wait-MihwarReady([string]$Port, [int]$TimeoutSec = 120) {
  $deadline = (Get-Date).AddSeconds($TimeoutSec)
  while ((Get-Date) -lt $deadline) {
    try {
      $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/health" -UseBasicParsing -TimeoutSec 5
      if ($r.StatusCode -eq 200) { return $true }
    } catch { }
    Start-Sleep -Seconds 2
  }
  return $false
}

function Invoke-Backend([string[]]$ToolArgs) {
  Push-Location $Backend
  try {
    & $Py @ToolArgs
    if ($LASTEXITCODE -ne 0) { throw "python $($ToolArgs -join ' ') failed (exit code $LASTEXITCODE)" }
  } finally { Pop-Location }
}
