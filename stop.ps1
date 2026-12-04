# ResumeIQ — Stop all services

Write-Host "Stopping ResumeIQ services..." -ForegroundColor Yellow

# Kill processes on our ports
$processes = @()

# Backend (port 8001)
$backend = netstat -ano | Select-String ":8001 " | Where-Object { $_ -match "LISTENING" }
if ($backend) {
    $pid = ($backend -split '\s+')[-1]
    $processes += $pid
    Write-Host "  Stopping backend (PID $pid)..." -ForegroundColor Gray
}

# Frontend (port 5173)
$frontend = netstat -ano | Select-String ":5173 " | Where-Object { $_ -match "LISTENING" }
if ($frontend) {
    $pid = ($frontend -split '\s+')[-1]
    $processes += $pid
    Write-Host "  Stopping frontend (PID $pid)..." -ForegroundColor Gray
}

# Kill all found processes
foreach ($pid in $processes) {
    try {
        Stop-Process -Id $pid -Force -ErrorAction Stop
        Write-Host "  Stopped PID $pid" -ForegroundColor Green
    } catch {
        Write-Host "  Could not stop PID $pid" -ForegroundColor Red
    }
}

if ($processes.Count -eq 0) {
    Write-Host "  No services were running." -ForegroundColor Gray
}

Write-Host ""
Write-Host "Done." -ForegroundColor Green
