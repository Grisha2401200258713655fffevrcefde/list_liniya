@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run INSTALL_AND_RUN.bat first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pytest -q tests
if errorlevel 1 goto failed
".venv\Scripts\python.exe" check_database.py
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Tests failed. Read errors above.
pause
exit /b 1
