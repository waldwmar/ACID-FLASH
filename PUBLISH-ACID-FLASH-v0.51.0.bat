@echo off
setlocal
title Publish ACID FLASH v0.51.0 to GitHub
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0PUBLISH-ACID-FLASH-v0.51.0.ps1"
if errorlevel 1 (
  echo.
  echo Publish failed. Read the error above. No success is assumed.
  pause
  exit /b 1
)
echo.
echo ACID FLASH v0.51.0 publish completed.
pause
