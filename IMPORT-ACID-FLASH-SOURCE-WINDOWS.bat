@echo off
setlocal EnableExtensions
title ACID FLASH - Import source into GitHub repository

set "ARCHIVE=ACID-Flash-v0.36.0-source.zip"
set "TEMP_DIR=%TEMP%\ACID-FLASH-IMPORT"

if not exist "%ARCHIVE%" (
  echo.
  echo Missing %ARCHIVE%
  echo Download the ACID FLASH 0.36.0 source ZIP from the ChatGPT conversation
  echo and place it in this repository folder, then run this script again.
  pause
  exit /b 1
)

if not exist ".git" (
  echo This script must run from the root of a cloned ACID-FLASH repository.
  pause
  exit /b 1
)

if exist "%TEMP_DIR%" rmdir /s /q "%TEMP_DIR%"
mkdir "%TEMP_DIR%" || exit /b 1
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath '%CD%\%ARCHIVE%' -DestinationPath '%TEMP_DIR%' -Force"
if errorlevel 1 (
  echo Could not extract source archive.
  pause
  exit /b 1
)

set "SOURCE_DIR=%TEMP_DIR%\ACID-Flash"
if not exist "%SOURCE_DIR%\main.py" (
  echo Expected source folder was not found inside the ZIP.
  pause
  exit /b 1
)

robocopy "%SOURCE_DIR%" "%CD%" /E /R:2 /W:1 /XD .git __pycache__ .pytest_cache .mypy_cache .ruff_cache
if errorlevel 8 (
  echo Source copy failed.
  pause
  exit /b 1
)

git add -A
git status --short
echo.
echo Review the staged changes above.
set /p CONFIRM=Commit and push these source files to origin/main? (Y/N): 
if /I not "%CONFIRM%"=="Y" (
  echo Changes are staged but not committed.
  pause
  exit /b 0
)

git commit -m "Import ACID FLASH 0.36.0 source project"
if errorlevel 1 (
  echo Commit failed. Check whether there are staged changes or configure git identity.
  pause
  exit /b 1
)
git push origin main
if errorlevel 1 (
  echo Push failed. Authenticate with GitHub and run git push origin main manually.
  pause
  exit /b 1
)

echo ACID FLASH 0.36.0 source imported and pushed.
pause
