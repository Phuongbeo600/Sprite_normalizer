<#
.SYNOPSIS
    Tự động hóa quy trình đóng gói bản Desktop Windows cho Sprite Normalizer:
    1. Build giao diện Frontend (React + Vite).
    2. Đóng gói Backend + Frontend bằng PyInstaller (--onedir).
    3. Biên dịch bộ cài đặt Setup.exe bằng Inno Setup (ISCC.exe).
#>

param(
    [switch]$SkipFrontendBuild,
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $ProjectRoot

Write-Host "=== [1/3] Build Frontend (React + Vite) ===" -ForegroundColor Cyan
if (-not $SkipFrontendBuild) {
    Push-Location (Join-Path $ProjectRoot "frontend")
    try {
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Build Frontend thất bại." }
    } finally {
        Pop-Location
    }
} else {
    Write-Host "Bỏ qua bước build Frontend theo tham số -SkipFrontendBuild." -ForegroundColor Yellow
}

if (-not (Test-Path (Join-Path $ProjectRoot "frontend\dist\index.html"))) {
    throw "Không tìm thấy frontend\dist\index.html sau khi build."
}

Write-Host "=== [2/3] Đóng gói PyInstaller (--onedir) ===" -ForegroundColor Cyan
python -m PyInstaller --clean --noconfirm (Join-Path $PSScriptRoot "sprite_normalizer.spec")
if ($LASTEXITCODE -ne 0) { throw "Đóng gói PyInstaller thất bại." }

$DistAppDir = Join-Path $ProjectRoot "dist\SpriteNormalizer"
$DistExe = Join-Path $DistAppDir "SpriteNormalizer.exe"
if (-not (Test-Path $DistExe)) {
    throw "Không tìm thấy tệp thực thi đầu ra tại $DistExe"
}

if (-not $SkipInstaller) {
    Write-Host "=== [3/3] Biên dịch bộ cài đặt Inno Setup (Setup.exe) ===" -ForegroundColor Cyan
    $IsccCandidates = @(
        (Get-Command "ISCC.exe" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
        "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe"
    ) | Where-Object { $_ -and (Test-Path $_) }

    $IsccPath = $IsccCandidates | Select-Object -First 1
    if (-not $IsccPath) {
        throw "Không tìm thấy Inno Setup (ISCC.exe). Vui lòng cài đặt Inno Setup 6."
    }

    & $IsccPath (Join-Path $PSScriptRoot "installer.iss")
    if ($LASTEXITCODE -ne 0) { throw "Biên dịch Inno Setup thất bại." }
}

Write-Host "=== Hoàn tất đóng gói Desktop ===" -ForegroundColor Green
Write-Host "Thư mục --onedir : $DistAppDir"
if (-not $SkipInstaller) {
    $SetupFile = Get-ChildItem (Join-Path $ProjectRoot "dist\installer") -Filter "*.exe" | Select-Object -First 1
    if ($SetupFile) {
        $SizeMB = [math]::Round($SetupFile.Length / 1MB, 2)
        Write-Host "Bộ cài Setup.exe : $($SetupFile.FullName) ($SizeMB MB)"
    }
}
