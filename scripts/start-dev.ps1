# Opens three PowerShell windows: Zakera (8000), TTS (8001), frontend (5173).
$root = Split-Path -Parent $PSScriptRoot
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root\backend-zakera'; .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000"
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root\tts-service'; .\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8001"
Start-Process powershell -ArgumentList "-NoExit","-Command","cd '$root\frontend'; npm run dev"
Write-Host "Open http://127.0.0.1:5173 in Chrome or Edge."
