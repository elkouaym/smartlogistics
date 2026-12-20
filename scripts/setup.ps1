# One-command local setup for Windows PowerShell.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   then:  scripts\run.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
foreach ($tool in "python", "node", "npm") {
  if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { Write-Host "Missing: $tool. Install Python 3.13 (python.org) and Node.js 22 (nodejs.org)."; exit 1 }
}
if (-not (Test-Path .venv)) { python -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Push-Location frontend; npm install; npm run build; Pop-Location
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Push-Location backend; & ..\.venv\Scripts\python.exe -m smartlogistics.manage init-db --reset --seed; Pop-Location
Write-Host "`nDone. Start the app with:  scripts\run.ps1   then open http://127.0.0.1:8000"
