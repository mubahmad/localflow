@echo off
REM ============================================================
REM  LocalFlow build pipeline: assets -> PyInstaller -> Inno Setup
REM  Prereqs: venv with requirements + requirements-build.txt installed,
REM           Inno Setup 6 installed (ISCC.exe).
REM ============================================================
setlocal
cd /d "%~dp0\.."
call .venv\Scripts\activate

REM --- read version from VERSION file ---
set /p VERSION=<VERSION
echo Building LocalFlow %VERSION%

REM --- placeholder assets (no-op if you supplied real art) ---
python build\make_assets.py

REM --- clean previous build output ---
rmdir /s /q build_dist 2>nul
rmdir /s /q build\Output 2>nul

REM --- freeze with PyInstaller (one-folder, windowed) ---
pyinstaller --clean --noconfirm build\LocalFlow.spec --distpath build_dist
if errorlevel 1 (
  echo PyInstaller failed.
  exit /b 1
)

REM --- build the installer (adjust ISCC path if needed) ---
set ISCC="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not exist %ISCC% (
  echo Inno Setup not found at %ISCC%. Install it or edit this path.
  exit /b 1
)
%ISCC% build\installer.iss /DVersion=%VERSION%
if errorlevel 1 (
  echo Inno Setup failed.
  exit /b 1
)

echo.
echo Done. Installer in build\Output\LocalFlow-Setup-%VERSION%.exe
endlocal
