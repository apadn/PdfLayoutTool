# PdfLayoutTool build script
# Usage: powershell -ExecutionPolicy Bypass -File build.ps1
$ErrorActionPreference = "Stop"
chcp 65001 > $null
[Console]::InputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "==> [1/5] Check dependencies" -ForegroundColor Cyan
python -c "import PySide6, pymupdf, PyInstaller; print('PySide6', PySide6.__version__, '| PyMuPDF', pymupdf.__version__, '| PyInstaller', PyInstaller.__version__)"
if ($LASTEXITCODE -ne 0) { throw "Missing dependencies. Run: pip install -r requirements.txt" }

Write-Host "==> [2/5] Compile check" -ForegroundColor Cyan
python -m compileall -q pdflayout main.py
if ($LASTEXITCODE -ne 0) { throw "Compile check failed" }

Write-Host "==> [3/5] Generate icon and version info" -ForegroundColor Cyan
python make_icon.py
python make_version_info.py

Write-Host "==> [4/5] PyInstaller packaging (single file / no console)" -ForegroundColor Cyan
python -m PyInstaller --noconfirm --clean PdfLayoutTool.spec
if ($LASTEXITCODE -ne 0) { throw "Packaging failed" }

$Exe = Join-Path $Root "dist\PdfLayoutTool.exe"
if (Test-Path $Exe) {
    Write-Host ""
    Write-Host "==> Build complete: $Exe" -ForegroundColor Green
    $size = [math]::Round((Get-Item $Exe).Length / 1MB, 1)
    Write-Host "    Size: $size MB" -ForegroundColor Green
} else {
    throw "Output not found: dist\PdfLayoutTool.exe"
}
