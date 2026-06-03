# Reachforge - Start backend + frontend (no Docker needed)
$root = "c:\Users\HP\Desktop\shayan work\New folder"

Write-Host "=== Starting Reachforge ===" -ForegroundColor Cyan
Write-Host ""

# ── Backend ──────────────────────────────────────────────────────────────────
Write-Host "[1/2] Starting FastAPI backend on :8000 ..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$root\backend'; Write-Host 'Backend starting...' -ForegroundColor Green; .\venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000"
) -WindowStyle Normal

Start-Sleep -Seconds 3

# ── Frontend ─────────────────────────────────────────────────────────────────
Write-Host "[2/2] Starting Next.js frontend on :3000 ..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$root\frontend'; Write-Host 'Frontend starting...' -ForegroundColor Green; npm run dev"
) -WindowStyle Normal

Write-Host ""
Write-Host "=== Servers starting in new windows ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Frontend  ->  http://localhost:3000" -ForegroundColor White
Write-Host "  Backend   ->  http://localhost:8000" -ForegroundColor White
Write-Host "  API Docs  ->  http://localhost:8000/docs" -ForegroundColor White
Write-Host ""
Write-Host "Opening browser in 8 seconds..." -ForegroundColor Gray
Start-Sleep -Seconds 8
Start-Process "http://localhost:3000"
