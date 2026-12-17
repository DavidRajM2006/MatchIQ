# Start MatchIQ locally: database (Docker), backend API and frontend, each in its own window.
# Usage: double-click start.cmd, or in PowerShell from the repo folder:
#   powershell -ExecutionPolicy Bypass -File .\start.ps1
# Then open http://localhost:5173 . Close the two new windows to stop the app.

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

Write-Host 'Starting the database (Docker Desktop must be running)...'
docker compose -f "$root\docker-compose.yml" up -d
if ($LASTEXITCODE -ne 0) { throw 'Could not start the database. Is Docker Desktop open?' }

Write-Host 'Applying database migrations...'
Push-Location "$root\backend"
& .\.venv\Scripts\alembic.exe upgrade head
Pop-Location

Write-Host 'Starting the backend API on http://localhost:8000 ...'
Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', "Set-Location '$root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --reload"

Write-Host 'Starting the website on http://localhost:5173 ...'
Start-Process powershell -ArgumentList '-NoExit', '-ExecutionPolicy', 'Bypass', '-Command', "Set-Location '$root\frontend'; npm.cmd run dev"

Start-Sleep -Seconds 6
Start-Process 'http://localhost:5173'
Write-Host 'MatchIQ is starting. If the page is blank, wait a few seconds and refresh.'
