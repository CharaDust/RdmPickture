@echo off
setlocal EnableExtensions
set "ROOT=%~dp0.."
cd /d "%ROOT%" 2>nul
if errorlevel 1 (
  echo [dev-win] Cannot cd to: %ROOT%
  goto :pause_fail
)

if exist "%ROOT%\.venv\Scripts\python.exe" goto :run_app

where python >nul 2>&1
if errorlevel 1 (
  echo [dev-win] python is not on PATH. Install Python 3.10+ or add it to PATH.
  goto :pause_fail
)

echo [dev-win] First run: creating .venv and installing deps - may take a minute.
python -m venv "%ROOT%\.venv"
if errorlevel 1 (
  echo [dev-win] python -m venv failed.
  goto :pause_fail
)

"%ROOT%\.venv\Scripts\python.exe" -m pip install -U pip
if errorlevel 1 (
  echo [dev-win] pip upgrade failed.
  goto :pause_fail
)

"%ROOT%\.venv\Scripts\python.exe" -m pip install -e ".[dev]"
if errorlevel 1 (
  echo [dev-win] pip install -e ".[dev]" failed. Check network and pyproject.toml.
  goto :pause_fail
)

echo [dev-win] Ready. Starting app...

:run_app
"%ROOT%\.venv\Scripts\python.exe" -m rdmpickture

:after_run
if errorlevel 1 (
  echo.
  echo [dev-win] Failed. See messages above.
  goto :pause_fail
)
exit /b 0

:pause_fail
echo.
pause
exit /b 1
