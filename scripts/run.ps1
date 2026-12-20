# Start SmartLogistics locally after scripts\setup.ps1.
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\backend")
& ..\.venv\Scripts\python.exe -m smartlogistics.manage run
