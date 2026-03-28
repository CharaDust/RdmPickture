@echo off

setlocal EnableExtensions EnableDelayedExpansion

set "ROOT=%~dp0.."

cd /d "%ROOT%" 2>nul

if errorlevel 1 (

  echo [pac-win] Cannot cd to: %ROOT%

  goto :pause_fail

)



if /i "%~1"=="help" goto :show_help

if "%~1"=="/?" goto :show_help



set "MODE="

if /i "%~1"=="full" set "MODE=full"

if /i "%~1"=="py" set "MODE=py"

if /i "%~1"=="python" set "MODE=py"

if defined MODE goto :mode_ok



echo.

echo Pack mode:

echo   1  Full  - include ui/resources ^(SVG icons + theme assets^), for release

echo   2  Py-only - no --add-data; smaller/faster build; UI assets may be missing

set /p MODECHOICE=Choose [1/2], default 1: 

if "!MODECHOICE!"=="" set "MODECHOICE=1"

if "!MODECHOICE!"=="1" set "MODE=full"

if "!MODECHOICE!"=="2" set "MODE=py"

if not defined MODE (

  echo [pac-win] Invalid choice.

  goto :pause_fail

)



:mode_ok

if "!MODE!"=="full" (

  echo [pac-win] Mode: full ^(with resources^)

) else (

  echo [pac-win] Mode: Python only ^(no ui/resources^)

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

if "!MODE!"=="full" (

  REM --add-data: non-.py assets; PyInstaller does not bundle them by default.

  "%ROOT%\.venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name "!EXENAME!" --paths "%ROOT%\src" --add-data "%ROOT%\src\rdmpickture\ui\resources;rdmpickture\ui\resources" "%ROOT%\src\rdmpickture\__main__.py"

) else (

  "%ROOT%\.venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed --name "!EXENAME!" --paths "%ROOT%\src" "%ROOT%\src\rdmpickture\__main__.py"

)



if errorlevel 1 (

  echo [pac-win] PyInstaller failed. pack_state.json not updated.

  goto :pause_fail

)



"%ROOT%\.venv\Scripts\python.exe" "%ROOT%\bin\pack_resolve.py" finalize "%ROOT%" "!PKVER!" "!PKCNT!"



echo.

echo [pac-win] Output: %ROOT%\dist\!EXENAME!.exe

goto :pause_ok



:show_help

echo Usage: %~nx0 [full ^| py ^| help]

echo   full   Full pack with ui/resources

echo   py     Python-only ^(no --add-data^)

echo   ^(no arg^)  Interactive choice

exit /b 0



:pause_fail

echo.

pause

exit /b 1



:pause_ok

pause

exit /b 0

