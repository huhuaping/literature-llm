# Run all literature-llm unit tests (Windows PowerShell)
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot
$env:UV_CACHE_DIR = Join-Path $RepoRoot ".uv-cache"

Write-Host "Running unit tests from $RepoRoot ..."
uv run python -m unittest discover -s tests -v
exit $LASTEXITCODE
