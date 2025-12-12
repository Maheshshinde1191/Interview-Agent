# Teams Bot Web Integration Startup Script
# PowerShell version for Windows

Write-Host "Teams Bot Web Integration Startup" -ForegroundColor Cyan
Write-Host ("=" * 50) -ForegroundColor Cyan

# Check if Python is available
try {
    $pythonVersion = python --version 2>&1
    Write-Host "Python found: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "Python not found. Please install Python first." -ForegroundColor Red
    exit 1
}

# Check if Node.js is available
try {
    $nodeVersion = node --version 2>&1
    Write-Host "Node.js found: $nodeVersion" -ForegroundColor Green
} catch {
    Write-Host "Node.js not found. Please install Node.js first." -ForegroundColor Red
    exit 1
}

# Check if web directory exists
if (-not (Test-Path "web")) {
    Write-Host "Web directory not found!" -ForegroundColor Red
    exit 1
}

# Install web dependencies if needed
if (-not (Test-Path "web/node_modules")) {
    Write-Host "Installing web dependencies..." -ForegroundColor Yellow
    Set-Location web
    npm install
    Set-Location ..
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Failed to install web dependencies" -ForegroundColor Red
        exit 1
    }
    Write-Host "Web dependencies installed" -ForegroundColor Green
}

# Start the coordinator
Write-Host "Starting Teams Bot with Web Integration..." -ForegroundColor Cyan
python start_bot_with_web.py

Write-Host "Goodbye!" -ForegroundColor Cyan
