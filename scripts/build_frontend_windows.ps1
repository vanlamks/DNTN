# Run in PowerShell from the repository root on Windows 11.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root 'frontend'
Set-Location $frontend
Write-Host 'Node:' -NoNewline; node --version
Write-Host 'npm:' -NoNewline; npm --version
npm ci --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw 'npm ci failed; no production build was generated' }
npm run build
if ($LASTEXITCODE -ne 0) { throw 'vite build failed' }
$entry = Join-Path $frontend 'dist/index.html'
if (-not (Test-Path $entry)) { throw 'Missing frontend/dist/index.html' }
Write-Host 'PRODUCTION BUILD VERIFIED:' $entry -ForegroundColor Green
Get-ChildItem (Join-Path $frontend 'dist') -Recurse -File | Select-Object FullName,Length
