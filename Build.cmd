@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0..\Teacher_Pigeonhole_Cabinet_v0.2.2\.venv\Scripts\python.exe"
if not exist "%PY%" goto fail
"%PY%" -m PyInstaller --version
if errorlevel 1 goto fail
"%PY%" -m PyInstaller --noconfirm --clean --distpath dist_streamlined --workpath build_streamlined --windowed --onedir --name Teacher_Pigeonhole_Cabinet --icon "icons\Teacher_Pigeonhole_Cabinet.ico" --version-file version_info.txt --add-data "icons;icons" --add-data "Help.html;." --hidden-import keyring.backends.Windows --collect-all openpyxl Teacher_Pigeonhole_Cabinet.py
if errorlevel 1 goto fail
"%PY%" "%~dp0Trim_Distribution.py"
if errorlevel 1 goto fail
"%PY%" "%~dp0Distribution_Inventory.py" dist_streamlined
if errorlevel 1 goto fail
echo Build complete. Open dist_streamlined\Teacher_Pigeonhole_Cabinet\Teacher_Pigeonhole_Cabinet.exe
echo Upload Distribution_Inventory_Streamlined.txt for licensing review.
pause
exit /b 0
:fail
echo Build failed. Check the Python environment and PyInstaller output.
pause
exit /b 1
