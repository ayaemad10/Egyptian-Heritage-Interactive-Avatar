# Run from the project root:  powershell -ExecutionPolicy Bypass -File .\scripts\setup-windows.ps1
# Needs Python 3.10+ and Node.js 18+ on PATH. Requires internet access for pip and npm.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

foreach ($svc in @("backend-zakera", "tts-service")) {
  Write-Host "== $svc ==" -ForegroundColor Yellow
  Push-Location "$root\$svc"
  if (-not (Test-Path ".venv")) { python -m venv .venv }
  & .\.venv\Scripts\python.exe -m pip install --upgrade pip
  & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  if ((Test-Path ".env.example") -and -not (Test-Path ".env")) { Copy-Item ".env.example" ".env" }
  Pop-Location
}

Write-Host "== frontend ==" -ForegroundColor Yellow
Push-Location "$root\frontend"
npm install
if (-not (Test-Path ".env.local")) { Copy-Item ".env.example" ".env.local" }
Pop-Location
Write-Host "Done. Start everything with: powershell -ExecutionPolicy Bypass -File .\scripts\start-dev.ps1" -ForegroundColor Green
