@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python -B Preview.py
) else (
    py -3 -B Preview.py
)
if errorlevel 1 pause
