@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
set "PYEXE="
call :probe "%~dp0.venv\Scripts\python.exe"
if defined PYEXE goto ready
call :probe "%~dp0..\.venv\Scripts\python.exe"
if defined PYEXE goto ready
for /d %%D in ("%~dp0..\*") do (
    call :probe "%%~fD\.venv\Scripts\python.exe"
    if defined PYEXE goto ready
)
if /i "%~1"=="--check" exit /b 1
echo No compatible Python environment was found.
echo Run Setup.cmd once in this folder.
pause
exit /b 1
:ready
if /i "%~1"=="--check" exit /b 0
echo Using existing Python environment: "%PYEXE%"
"%PYEXE%" "%~dp0Teacher_Pigeonhole_Cabinet.py"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
:probe
if not exist "%~1" exit /b 1
"%~1" -c "import sys, PySide6, openpyxl, keyring; from PySide6 import QtCore, QtGui, QtWidgets; assert sys.version_info[:2] == (3,12) and PySide6.__version__ == '6.8.3'" >nul 2>&1
if errorlevel 1 exit /b 1
set "PYEXE=%~f1"
exit /b 0
