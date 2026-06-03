# Reachforge Setup Script
# Run this ONCE to install all dependencies

Write-Host "=== Reachforge Setup ===" -ForegroundColor Cyan

# Backend deps
Write-Host "`n[1/3] Installing Python packages..." -ForegroundColor Yellow
Set-Location backend
.\venv\Scripts\pip install -r requirements.txt --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "pip install failed. Trying with python -m pip..." -ForegroundColor Yellow
    python -m pip install -r requirements.txt
}

# Install Playwright browsers
Write-Host "`n[2/3] Installing Playwright Chromium browser..." -ForegroundColor Yellow
.\venv\Scripts\playwright install chromium
if ($LASTEXITCODE -ne 0) {
    python -m playwright install chromium
}

# Frontend deps
Write-Host "`n[3/3] Installing Node packages..." -ForegroundColor Yellow
Set-Location ..\frontend
npm install --legacy-peer-deps

Set-Location ..
Write-Host "`n=== Setup complete! Run start.ps1 to launch the app ===" -ForegroundColor Green
