@echo off
setlocal
title Transcriber
echo Starting Transcriber...
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" -SetupIfNeeded %*
if not errorlevel 1 exit /b 0
echo.
echo Transcriber could not start. Check the error above and the requirements in README.md.
pause
exit /b 1
