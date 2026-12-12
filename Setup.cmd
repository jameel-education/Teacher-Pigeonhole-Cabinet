@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Start.cmd" --check
if not errorlevel 1 (
 echo Setup already complete. Open Start.cmd.
 pause
 exit /b 0
)
if not exist ".venv\Scripts\python.exe" py -3.12 -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install PySide6==6.8.3 openpyxl keyring
if errorlevel 1 goto fail
call "%~dp0Start.cmd" --check
if errorlevel 1 goto fail
echo Setup complete. Open Start.cmd.
pause
exit /b 0
:fail
echo Setup failed. Check Python 3.12 and internet connection.
pause
exit /b 1
