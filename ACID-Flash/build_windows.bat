@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================
echo ACID FLASH - Windows x64 build
 echo ============================================

where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher ^(py^) was not found. Install Python 3.12 x64 first.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 exit /b 1
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 exit /b 1
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 exit /b 1

python -m compileall -q .
if errorlevel 1 exit /b 1
python -m unittest discover -s tests -v
if errorlevel 1 exit /b 1

python -m PyInstaller --noconfirm --clean --windowed --onedir --name "ACID-Flash" --hidden-import pyzipper --collect-all pyzipper --collect-all Cryptodome --hidden-import py7zr --collect-all py7zr --hidden-import keyring --collect-all keyring --hidden-import google.auth --hidden-import google.auth.transport.requests --hidden-import google.oauth2.service_account --collect-submodules google.auth --collect-submodules google.oauth2 main.py
if errorlevel 1 exit /b 1

if exist "installer\ACIDFlash.iss" (
  where ISCC.exe >nul 2>nul
  if not errorlevel 1 (
    ISCC.exe "installer\ACIDFlash.iss"
    if errorlevel 1 exit /b 1
  ) else (
    echo Inno Setup not found. Portable build is ready in dist\ACID-Flash.
  )
)

echo Build completed. Output: %CD%\dist
exit /b 0
