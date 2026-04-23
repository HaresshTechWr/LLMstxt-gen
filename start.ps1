# llms.txt generator — Windows startup script
# Run with: .\start.ps1

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# Load .env from the project root if it exists (e.g. GITHUB_TOKEN)
$envFile = Join-Path $ScriptDir ".env"
if (Test-Path $envFile) {
  Get-Content $envFile | ForEach-Object {
    if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
      [System.Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), "Process")
    }
  }
}

Write-Host ""
Write-Host "  llms.txt generator" -ForegroundColor White
Write-Host "  ────────────────────────────────" -ForegroundColor DarkGray
Write-Host ""

# ── Check prerequisites ───────────────────────────────────────────────────────

function Check-Python {
  if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "  x Python not found." -ForegroundColor Red
    Write-Host "    Install it from https://python.org/downloads and re-run this script."
    exit 1
  }

  $versionString = python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
  $parts = $versionString.Split(".")
  $major = [int]$parts[0]
  $minor = [int]$parts[1]

  if ($major -lt 3 -or ($major -eq 3 -and $minor -lt 11)) {
    Write-Host "  x Python 3.11+ required (you have $versionString)." -ForegroundColor Red
    Write-Host "    Install it from https://python.org/downloads and re-run this script."
    exit 1
  }

  Write-Host "  + Python $versionString" -ForegroundColor Green
}

function Check-Node {
  if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Host "  x Node.js not found." -ForegroundColor Red
    Write-Host "    Install it from https://nodejs.org and re-run this script."
    exit 1
  }

  $versionString = (node --version).TrimStart("v")
  $major = [int]($versionString.Split(".")[0])

  if ($major -lt 20) {
    Write-Host "  x Node.js 20+ required (you have $versionString)." -ForegroundColor Red
    Write-Host "    Install it from https://nodejs.org and re-run this script."
    exit 1
  }

  Write-Host "  + Node.js $versionString" -ForegroundColor Green
}

function Check-Port($port) {
  $inUse = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
  if ($inUse) {
    Write-Host "  x Port $port is already in use." -ForegroundColor Red
    Write-Host "    Stop the process using that port and re-run this script."
    exit 1
  }
}

Check-Python
Check-Node
Check-Port 8000
Check-Port 3000

Write-Host ""

# ── Backend setup ─────────────────────────────────────────────────────────────

Set-Location "$ScriptDir\backend"

if (-not (Test-Path ".venv")) {
  Write-Host "  Creating Python virtual environment..." -ForegroundColor DarkGray
  python -m venv .venv
}

& ".venv\Scripts\Activate.ps1"

$fastApiInstalled = python -c "import fastapi" 2>$null
if ($LASTEXITCODE -ne 0) {
  Write-Host "  Installing backend dependencies (first run only)..." -ForegroundColor DarkGray
  pip install -q --disable-pip-version-check -r requirements.txt
}

Write-Host "  + Backend ready" -ForegroundColor Green

# ── Frontend setup ────────────────────────────────────────────────────────────

Set-Location "$ScriptDir\frontend"

if (-not (Test-Path ".env.local")) {
  Copy-Item ".env.local.example" ".env.local"
}

if (-not (Test-Path "node_modules")) {
  Write-Host "  Installing frontend dependencies (first run only, may take a minute)..." -ForegroundColor DarkGray
  npm install --silent
}

Write-Host "  + Frontend ready" -ForegroundColor Green
Write-Host ""
Write-Host "  Starting servers..." -ForegroundColor DarkGray
Write-Host ""

# ── Start backend ─────────────────────────────────────────────────────────────

Set-Location "$ScriptDir\backend"
& ".venv\Scripts\Activate.ps1"

$backendLog = "$env:TEMP\llmstxt-backend.log"
$backendProc = Start-Process -FilePath "uvicorn" `
  -ArgumentList "main:app --host 127.0.0.1 --port 8000" `
  -RedirectStandardOutput $backendLog `
  -RedirectStandardError $backendLog `
  -PassThru -WindowStyle Hidden

# Wait up to 10s for backend
$ready = $false
for ($i = 0; $i -lt 20; $i++) {
  try {
    $r = Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -ErrorAction Stop
    if ($r.StatusCode -eq 200) { $ready = $true; break }
  } catch {}
  Start-Sleep -Milliseconds 500
}

if (-not $ready) {
  Write-Host "  x Backend failed to start. Check $backendLog for details." -ForegroundColor Red
  Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
  exit 1
}

Write-Host "  + Backend  ->  http://localhost:8000" -ForegroundColor Green

# ── Start frontend ────────────────────────────────────────────────────────────

Set-Location "$ScriptDir\frontend"

$frontendLog = "$env:TEMP\llmstxt-frontend.log"
$frontendProc = Start-Process -FilePath "npm" `
  -ArgumentList "run dev -- --port 3000" `
  -RedirectStandardOutput $frontendLog `
  -RedirectStandardError $frontendLog `
  -PassThru -WindowStyle Hidden

# Wait up to 30s for frontend
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
  try {
    $r = Invoke-WebRequest -Uri "http://localhost:3000" -UseBasicParsing -ErrorAction Stop
    if ($r.StatusCode -eq 200) { $ready = $true; break }
  } catch {}
  Start-Sleep -Seconds 1
}

if (-not $ready) {
  Write-Host "  x Frontend failed to start. Check $frontendLog for details." -ForegroundColor Red
  Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
  Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
  exit 1
}

Write-Host "  + Frontend ->  http://localhost:3000" -ForegroundColor Green

# ── Open browser ──────────────────────────────────────────────────────────────

Start-Process "http://localhost:3000"

Write-Host ""
Write-Host "  Ready. Press Ctrl+C to stop." -ForegroundColor White
Write-Host ""

# ── Wait and cleanup ──────────────────────────────────────────────────────────

try {
  Wait-Process -Id $backendProc.Id, $frontendProc.Id
} finally {
  Write-Host ""
  Write-Host "  Stopping servers..." -ForegroundColor DarkGray
  Stop-Process -Id $backendProc.Id -Force -ErrorAction SilentlyContinue
  Stop-Process -Id $frontendProc.Id -Force -ErrorAction SilentlyContinue
  Write-Host "  Done." -ForegroundColor DarkGray
  Write-Host ""
}
