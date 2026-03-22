@echo off
setlocal EnableExtensions EnableDelayedExpansion
set "ROOT=%~dp0.."
cd /d "%ROOT%" 2>nul
if errorlevel 1 (
  echo [pac-win] Cannot cd to: %ROOT%
  goto :pause_fail
)

if not exist "%ROOT%\.venv\Scripts\python.exe" (
  echo [pac-win] Missing .venv. Run bin\dev-win.bat once or: python -m venv .venv ^& pip install -e ".[dev]"
  goto :pause_fail
)

echo [pac-win] Ensuring deps and PyInstaller...
"%ROOT%\.venv\Scripts\python.exe" -m pip install -q -U pip
"%ROOT%\.venv\Scripts\python.exe" -m pip install -q -e ".[dev]"
"%ROOT%\.venv\Scripts\python.exe" -m pip install -q "pyinstaller>=6.0"

set "PREVIEW=%TEMP%\rdmpickture_pack_preview.txt"
"%ROOT%\.venv\Scripts\python.exe" "%ROOT%\bin\pack_resolve.py" preview "%ROOT%" > "%PREVIEW%"
if errorlevel 1 (
  echo [pac-win] pack_resolve.py preview failed.
  goto :pause_fail
)

for /f "usebackq tokens=1,2,3 delims=|" %%a in ("%PREVIEW%") do (
  set "EXENAME=%%a"
  set "PKVER=%%b"
  set "PKCNT=%%c"
)

if not defined EXENAME (
  echo [pac-win] Could not parse preview line.
  goto :pause_fail
)

echo [pac-win] Version from src: !PKVER!  pack# !PKCNT!  exe base: !EXENAME!
echo [pac-win] Building one-file GUI exe - may take a few minutes.
REM --onefile: single exe; --windowed: no console.
"%ROOT%\.venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name "!EXENAME!" --paths "%ROOT%\src" "%ROOT%\src\rdmpickture\__main__.py"

if errorlevel 1 (
  echo [pac-win] PyInstaller failed. pack_state.json not updated.
  goto :pause_fail
)

"%ROOT%\.venv\Scripts\python.exe" "%ROOT%\bin\pack_resolve.py" finalize "%ROOT%" "!PKVER!" "!PKCNT!"

echo.
echo [pac-win] Output: %ROOT%\dist\!EXENAME!.exe
goto :pause_ok

:pause_fail
echo.
pause
exit /b 1

:pause_ok
pause
exit /b 0
