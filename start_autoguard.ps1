# One-click local launcher for AutoGuard AI (Windows PowerShell)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting AutoGuard AI Backend (FastAPI + SQLite) on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\backend'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"

Start-Sleep -Seconds 2

Write-Host "Starting AutoGuard AI Frontend (React + Vite) on http://localhost:5173 ..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\frontend'; npm run dev"

Write-Host "AutoGuard AI launched! Open http://localhost:5173 in your browser." -ForegroundColor Yellow
