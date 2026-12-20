@echo off
setlocal
cd /d "%~dp0"
echo Galaga firmware emulator
echo.
echo   1  Micro Player Pro   ^(your cabinet dump, Galaga/Galaxian^)
echo   2  Pocket Player Pro
echo   3  Pixel Pocket Pro
echo   4  Micro Player Pro, unrotated Genesis view
echo   5  Setup / repair emulator files
echo.
set /p choice=Select 1-5: 
if "%choice%"=="1" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_galaga_emulator.ps1" -Machine mygalag
if "%choice%"=="2" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_galaga_emulator.ps1" -Machine mygalaga
if "%choice%"=="3" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_galaga_emulator.ps1" -Machine mygalagb
if "%choice%"=="4" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\run_galaga_emulator.ps1" -Machine mygalag -NoRotate
if "%choice%"=="5" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup_emulator.ps1"
if errorlevel 1 pause
