@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Thiet lap moi truong Sprite Normalizer (Web Local)
cd /d "%~dp0"

echo ================================================================
echo   THIET LAP MOI TRUONG SPRITE NORMALIZER (WEB LOCAL)
echo ================================================================
echo.

REM 1. Kiem tra Python
where python >nul 2>&1
if errorlevel 1 (
    echo [CANH BAO] Khong tim thay Python trong PATH.
    where winget >nul 2>&1
    if not errorlevel 1 (
        echo Dang thu cai dat Python 3.12 bang winget...
        winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
        echo Vui long dong cua so nay va mo lai setup.bat sau khi cai xong Python.
    ) else (
        echo Vui long cai Python 3.11+ tai: https://www.python.org/downloads/
        echo (Nho tick "Add Python to PATH" khi cai dat).
    )
    pause
    exit /b 1
)
for /f "delims=" %%v in ('python --version 2^>^&1') do echo [OK] %%v

REM 2. Kiem tra Node.js / npm
where npm >nul 2>&1
if errorlevel 1 (
    echo [CANH BAO] Khong tim thay Node.js / npm trong PATH.
    where winget >nul 2>&1
    if not errorlevel 1 (
        echo Dang thu cai dat Node.js LTS bang winget...
        winget install --id OpenJS.NodeJS.LTS -e --source winget --accept-package-agreements --accept-source-agreements
        echo Vui long dong cua so nay va mo lai setup.bat sau khi cai xong Node.js.
    ) else (
        echo Vui long cai Node.js LTS tai: https://nodejs.org/
    )
    pause
    exit /b 1
)
for /f "delims=" %%v in ('node --version 2^>^&1') do echo [OK] Node.js %%v

REM 3. Tao moi truong ao Python (.venv) neu chua co
if not exist ".venv\Scripts\python.exe" (
    echo.
    echo [1/4] Dang tao moi truong ao Python ^(.venv^)...
    python -m venv .venv
    if errorlevel 1 (
        echo [LOI] Khong the tao moi truong ao .venv.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Da co moi truong ao .venv - giu nguyen.
)

REM 4. Cai dat thu vien Backend
echo.
echo [2/4] Dang cai dat thu vien Backend ^(backend\requirements.txt^)...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul 2>&1
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
if errorlevel 1 (
    echo [LOI] Cai dat dependencies Backend that bai.
    pause
    exit /b 1
)

REM 5. Cai dat thu vien Frontend
echo.
echo [3/4] Dang cai dat thu vien Frontend ^(frontend^)...
pushd frontend
if exist "package-lock.json" (
    call npm ci
) else (
    call npm install
)
set FRONTEND_ERR=!errorlevel!
popd
if not "!FRONTEND_ERR!"=="0" (
    echo [LOI] Cai dat dependencies Frontend that bai.
    pause
    exit /b 1
)

REM 6. Tao file .env tu .env.example neu chua ton tai (KHONG ghi de cau hinh hien co)
echo.
if not exist ".env" (
    if exist ".env.example" (
        echo [4/4] Dang tao file .env mac dinh ^(su dung SQLite, khong can cai MySQL^)...
        copy /Y ".env.example" ".env" >nul
    ) else (
        echo [4/4] Dang tao file .env toi thieu ^(SQLite^)...
        echo SPRITE_DB_BACKEND=sqlite>".env"
    )
) else (
    echo [4/4] Da ton tai file .env - giu nguyen cau hinh va du lieu hien co.
)

echo.
echo ================================================================
echo   HOAN TAT THIET LAP!
echo   - Chay ung dung  : nhap dup run.bat ^(hoac go: .\run.bat^)
echo   - Tai goi AI     : mo Cai dat chung -^> Quan Ly Goi AI Local
echo ================================================================
echo.
exit /b 0
