<#
.SYNOPSIS
One-step lab setup script for CodeGuard AI in VS Code.
Creates a virtual environment (.venv), installs requirements, trains the ML model,
and runs unit tests.
#>

$ErrorActionPreference = "Stop"

# Find working Python executable
$pythonExe = $null
foreach ($candidate in @(
    "$env:LOCALAPPDATA\Python\pythoncore-3.14-64\python.exe",
    "python",
    "py"
)) {
    try {
        $ver = & $candidate --version 2>$null
        if ($LASTEXITCODE -eq 0 -and $ver) {
            $pythonExe = $candidate
            break
        }
    } catch {}
}

if (-not $pythonExe) {
    Write-Error "Python 3.10+ not found. Please install Python first."
    exit 1
}

Write-Host "Using Python: $pythonExe" -ForegroundColor Cyan

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Creating virtual environment (.venv)..." -ForegroundColor Yellow
    & $pythonExe -m venv .venv
}

$venvPy = ".\.venv\Scripts\python.exe"
Write-Host "Installing dependencies from requirements.txt..." -ForegroundColor Yellow
& $venvPy -m pip install -r requirements.txt

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (add your GEMINI_API_KEY in .env if desired)." -ForegroundColor Green
}

Write-Host "Training Random Forest classifier..." -ForegroundColor Yellow
& $venvPy -m ml.train_model

Write-Host "Running unit tests..." -ForegroundColor Yellow
& $venvPy -m unittest discover -s tests -v

Write-Host ""
Write-Host "Setup complete! Start server anytime with:" -ForegroundColor Green
Write-Host "  .\.venv\Scripts\python.exe -m app.server" -ForegroundColor White
