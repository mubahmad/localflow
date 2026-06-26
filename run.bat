@echo off
REM ============================================================
REM  LocalFlow launcher.
REM  NOTE: For reliable global hotkeys and injection into elevated
REM  windows, run this as Administrator (right-click > Run as admin).
REM ============================================================
cd /d "%~dp0"
if not exist .venv (
  py -3.11 -m venv .venv
  call .venv\Scripts\activate
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate
)
python -m localflow
