# Reproducible Windows x64 Release Build Script for FORENSIC v1.0.0
$ErrorActionPreference = "Stop"

Write-Host "=== FORENSIC v1.0.0 Release Build ===" -ForegroundColor Green

# 1. Verify PyInstaller
if (-not (python -m PyInstaller --version 2>$null)) {
    Write-Host "PyInstaller not installed. Install with: pip install pyinstaller" -ForegroundColor Yellow
    exit 1
}

# 2. Clean previous build artifacts (never touches user forensic images or data/)
if (Test-Path "build") { Remove-Item "build" -Recurse -Force }
if (Test-Path "dist\FORENSIC") { Remove-Item "dist\FORENSIC" -Recurse -Force }

# 3. Build standalone one-directory Windows app
python -m PyInstaller FORENSIC.spec --noconfirm
if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed." }

# 4. Build Inno Setup installer if ISCC.exe is installed
$iscc = Get-ChildItem "C:\Program Files (x86)\Inno Setup*","C:\Program Files\Inno Setup*" -Recurse -Filter "ISCC.exe" -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
if ($iscc) {
    & $iscc "FORENSIC_Setup.iss"
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup build failed." }
    $setup = "release\FORENSIC_Setup_v1.0.0_x64.exe"
    if (Test-Path $setup) {
        $hash = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
        $size = (Get-Item $setup).Length
        Set-Content -Path "release\SHA256SUMS.txt" -Value "$hash  FORENSIC_Setup_v1.0.0_x64.exe"
        Write-Host "Installer built: $setup ($size bytes)" -ForegroundColor Green
        Write-Host "SHA-256: $hash" -ForegroundColor Cyan
    }
} else {
    Write-Host "Inno Setup (ISCC.exe) not found. Install Inno Setup 6 to build FORENSIC_Setup_v1.0.0_x64.exe." -ForegroundColor Yellow
}
