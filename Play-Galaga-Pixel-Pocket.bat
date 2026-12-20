@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_galaga_emulator.ps1" -Machine mygalagb
if errorlevel 1 pause
