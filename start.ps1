# ResumeIQ — Single startup script
# Launches backend + frontend together

$ROOT = $PSScriptRoot

Write-Host ""
Write-Host "  ██████╗ ███████╗███████╗██╗   ██╗███╗   ███╗███████╗██╗ ██████╗ " -ForegroundColor Cyan
Write-Host "  ██╔══██╗██╔════╝██╔════╝██║   ██║████╗ ████║██╔════╝██║██╔═══██╗" -ForegroundColor Cyan
Write-Host "  ██████╔╝█████╗  ███████╗██║   ██║██╔████╔██║█████╗  ██║██║   ██║" -ForegroundColor Cyan
Write-Host "  ██╔══██╗██╔══╝  ╚════██║██║   ██║██║╚██╔╝██║██╔══╝  ██║██║▄▄ ██║" -ForegroundColor Cyan
Write-Host "  ██║  ██║███████╗███████║╚██████╔╝██║ ╚═╝ ██║███████╗██║╚██████╔╝" -ForegroundColor Cyan
Write-Host "  ╚═╝  ╚═╝╚══════╝╚══════╝ ╚═════╝ ╚═╝     ╚═╝╚══════╝╚═╝ ╚══▀▀═╝ " -ForegroundColor Cyan
Write-Host ""
Write-Host "  AI-Powered Resume Intelligence & Optimization Platform" -ForegroundColor Gray
Write-Host ""

# ── Ports ────────────────────────────────────────────────────────────────────
$BACKEND_PORT = 8001
$FRONTEND_PORT = 5173

# ── Check dependencies ────────────────────────────────────────────────────────
Write-Host "[1/4] Checking dependencies..." -ForegroundColor Yellow

if (-not (Test-Path "$ROOT\backend\venv\Scripts\python.exe")) {
    Write-Host "  ERROR: Python venv not found. Run setup first:" -ForegroundColor Red
    Write-Host "    cd backend" -ForegroundColor White
    Write-Host "    python -m venv venv" -ForegroundColor White
    Write-Host "    .\venv\Scripts\pip install -r requirements.txt --prefer-binary" -ForegroundColor White
    exit 1
}

if (-not (Test-Path "$ROOT\frontend\node_modules")) {
    Write-Host "  node_modules not found — running npm install..." -ForegroundColor Yellow
    Push-Location "$ROOT\frontend"
    npm install --silent
    Pop-Location
}

Write-Host "  OK" -ForegroundColor Green

# ── Check if ports are free ───────────────────────────────────────────────────
Write-Host "[2/4] Checking ports..." -ForegroundColor Yellow

$backendBusy = netstat -ano | Select-String ":$BACKEND_PORT " | Where-Object { $_ -match "LISTENING" }
$frontendBusy = netstat -ano | Select-String ":$FRONTEND_PORT " | Where-Object { $_ -match "LISTENING" }

if ($backendBusy) {
    Write-Host "  Port $BACKEND_PORT already in use — backend may already be running" -ForegroundColor DarkYellow
} else {
    Write-Host "  Port $BACKEND_PORT  free" -ForegroundColor Green
}

if ($frontendBusy) {
    Write-Host "  Port $FRONTEND_PORT already in use — frontend may already be running" -ForegroundColor DarkYellow
} else {
    Write-Host "  Port $FRONTEND_PORT  free" -ForegroundColor Green
}

# ── Start Ollama (if installed) ───────────────────────────────────────────────
Write-Host "[3/4] Starting Ollama..." -ForegroundColor Yellow

$ollamaRunning = $false
try {
    $ollamaCheck = Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 2 -ErrorAction Stop
    Write-Host "  Ollama already running" -ForegroundColor Green
    $ollamaRunning = $true
} catch {
    if (Get-Command ollama -ErrorAction SilentlyContinue) {
        Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 2
        Write-Host "  Ollama started" -ForegroundColor Green
        $ollamaRunning = $true
    } else {
        Write-Host "  Ollama not installed — LLM features will be disabled" -ForegroundColor DarkYellow
    }
}

# ── Start Backend ─────────────────────────────────────────────────────────────
Write-Host "[4/4] Starting services..." -ForegroundColor Yellow

if (-not $backendBusy) {
    $backendJob = Start-Process -FilePath "powershell.exe" `
        -ArgumentList "-NoProfile -Command `"cd '$ROOT\backend'; .\venv\Scripts\uvicorn app.main:app --port $BACKEND_PORT`"" `
        -WindowStyle Minimized `
        -PassThru

    # Wait for backend to be ready (up to 15s)
    $ready = $false
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        try {
            Invoke-RestMethod -Uri "http://localhost:$BACKEND_PORT/health" -TimeoutSec 1 -ErrorAction Stop | Out-Null
            $ready = $true
            break
        } catch {}
    }

    if ($ready) {
        Write-Host "  Backend  ready  → http://localhost:$BACKEND_PORT" -ForegroundColor Green
        Write-Host "  API Docs        → http://localhost:$BACKEND_PORT/docs" -ForegroundColor Gray
    } else {
        Write-Host "  Backend took too long to start — check the backend window" -ForegroundColor Red
    }
} else {
    Write-Host "  Backend  already running on port $BACKEND_PORT" -ForegroundColor Green
}

# ── Start Frontend ────────────────────────────────────────────────────────────
if (-not $frontendBusy) {
    $frontendJob = Start-Process -FilePath "powershell.exe" `
        -ArgumentList "-NoProfile -Command `"cd '$ROOT\frontend'; npm run dev`"" `
        -WindowStyle Minimized `
        -PassThru

    # Wait for frontend to be ready (up to 15s)
    $feReady = $false
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 1
        try {
            Invoke-WebRequest -Uri "http://localhost:$FRONTEND_PORT" -TimeoutSec 1 -ErrorAction Stop | Out-Null
            $feReady = $true
            break
        } catch {}
    }

    if ($feReady) {
        Write-Host "  Frontend ready  → http://localhost:$FRONTEND_PORT" -ForegroundColor Green
    } else {
        Write-Host "  Frontend took too long — check the frontend window" -ForegroundColor Red
    }
} else {
    Write-Host "  Frontend already running on port $FRONTEND_PORT" -ForegroundColor Green
}

# ── Summary ───────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host "  ResumeIQ is running!" -ForegroundColor White
Write-Host ""
Write-Host "  App     →  http://localhost:$FRONTEND_PORT" -ForegroundColor Cyan
Write-Host "  API     →  http://localhost:$BACKEND_PORT" -ForegroundColor Gray
Write-Host "  Docs    →  http://localhost:$BACKEND_PORT/docs" -ForegroundColor Gray
Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Opening app in browser..." -ForegroundColor Gray
Start-Sleep -Seconds 1
Start-Process "http://localhost:$FRONTEND_PORT"

Write-Host ""
Write-Host "  Both services are running in minimized windows." -ForegroundColor Gray
Write-Host "  Close those windows (or press Ctrl+C here) to stop." -ForegroundColor Gray
Write-Host ""

# Keep this window alive so user knows things are running
Write-Host "Press Enter to stop all services and exit..." -ForegroundColor DarkGray
Read-Host | Out-Null

# ── Cleanup on exit ───────────────────────────────────────────────────────────
Write-Host "Stopping services..." -ForegroundColor Yellow
if ($backendJob) { Stop-Process -Id $backendJob.Id -Force -ErrorAction SilentlyContinue }
if ($frontendJob) { Stop-Process -Id $frontendJob.Id -Force -ErrorAction SilentlyContinue }
Write-Host "Done. Goodbye!" -ForegroundColor Green
