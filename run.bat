@echo off
title Sprite Normalizer (FastAPI + React)
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" run.py
) else (
    python run.py
)
if errorlevel 1 (
    echo.
    echo Co loi xay ra khi chay he thong.
    pause
)
